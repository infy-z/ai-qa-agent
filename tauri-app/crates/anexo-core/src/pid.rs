//! Minimal, std-only process inspection and process running.
//!
//! Honest scope: on Linux, process data is read directly from `/proc`.
//! On other platforms std exposes no process-table API, so
//! [`process_info`] / [`list_processes`] return
//! [`io::ErrorKind::Unsupported`] rather than pretending (a later
//! milestone can swap in `sysinfo` behind these same signatures).
//! The process runner ([`run_capture`], [`run_capture_timeout`]) is
//! fully cross-platform via [`std::process`].

use std::io::{self, Read};
use std::process::{Child, Command, Stdio};
use std::thread;
use std::time::{Duration, Instant};

/// Snapshot of one process. Fields that the platform does not expose
/// (or that vanish mid-read) are `None`.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct ProcessInfo {
    /// Process ID.
    pub pid: u32,
    /// Short process name (`/proc/<pid>/comm` on Linux).
    pub name: String,
    /// Parent process ID, when known.
    pub ppid: Option<u32>,
    /// Single-letter scheduler state on Linux (`R`, `S`, `D`, `Z`, …).
    pub state: Option<char>,
    /// Resident set size in KiB, when known.
    pub rss_kb: Option<u64>,
    /// User + system CPU time in clock ticks, when known.
    pub cpu_ticks: Option<u64>,
}

/// One timestamped sample taken by [`PidMonitor`].
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct ProcessSample {
    /// Milliseconds since the monitor was created.
    pub elapsed_ms: u128,
    /// Resident set size in KiB at sample time, when known.
    pub rss_kb: Option<u64>,
    /// User + system CPU ticks at sample time, when known.
    pub cpu_ticks: Option<u64>,
    /// Scheduler state letter at sample time, when known.
    pub state: Option<char>,
}

/// Read information about `pid`.
///
/// Linux: parses `/proc/<pid>/stat`, `/proc/<pid>/comm`, and `VmRSS`
/// from `/proc/<pid>/status`. Other platforms: `Unsupported` error.
/// `pid == 0` is `InvalidInput`; a missing process is `NotFound`.
pub fn process_info(pid: u32) -> io::Result<ProcessInfo> {
    if pid == 0 {
        return Err(io::Error::new(io::ErrorKind::InvalidInput, "pid must be > 0"));
    }
    #[cfg(target_os = "linux")]
    {
        linux::process_info(pid)
    }
    #[cfg(not(target_os = "linux"))]
    {
        let _ = pid;
        Err(io::Error::new(
            io::ErrorKind::Unsupported,
            "process_info requires /proc (Linux) in this std-only module",
        ))
    }
}

/// Whether `pid` currently exists. On non-Linux this returns `false`
/// because std cannot answer (see module docs) — do not treat that as
/// proof a process is dead on those platforms.
pub fn is_alive(pid: u32) -> bool {
    pid != 0 && process_info(pid).is_ok()
}

/// List all visible processes (Linux `/proc` scan; `Unsupported` elsewhere).
/// Processes that exit mid-scan are skipped, not an error.
pub fn list_processes() -> io::Result<Vec<ProcessInfo>> {
    #[cfg(target_os = "linux")]
    {
        linux::list_processes()
    }
    #[cfg(not(target_os = "linux"))]
    {
        Err(io::Error::new(
            io::ErrorKind::Unsupported,
            "list_processes requires /proc (Linux) in this std-only module",
        ))
    }
}

/// Polls one PID, keeping every [`ProcessSample`] it takes.
#[derive(Debug)]
pub struct PidMonitor {
    pid: u32,
    started: Instant,
    samples: Vec<ProcessSample>,
}

impl PidMonitor {
    /// Start monitoring `pid` (does not check that it exists yet).
    pub fn new(pid: u32) -> Self {
        Self { pid, started: Instant::now(), samples: Vec::new() }
    }

    /// The monitored PID.
    pub fn pid(&self) -> u32 {
        self.pid
    }

    /// All samples taken so far, oldest first.
    pub fn samples(&self) -> &[ProcessSample] {
        &self.samples
    }

    /// Whether the process currently exists (see [`is_alive`] caveats).
    pub fn is_alive(&self) -> bool {
        is_alive(self.pid)
    }

    /// Take one sample now and store it. Errors if the process is gone
    /// (or unsupported on this platform); nothing is stored then.
    pub fn sample(&mut self) -> io::Result<ProcessSample> {
        let info = process_info(self.pid)?;
        let sample = ProcessSample {
            elapsed_ms: self.started.elapsed().as_millis(),
            rss_kb: info.rss_kb,
            cpu_ticks: info.cpu_ticks,
            state: info.state,
        };
        self.samples.push(sample.clone());
        Ok(sample)
    }

    /// Take up to `count` samples, sleeping `interval` between them.
    /// Stops early (returning samples taken) if the process disappears.
    pub fn poll_n(&mut self, count: usize, interval: Duration) -> Vec<ProcessSample> {
        let mut taken = Vec::new();
        for i in 0..count {
            if i > 0 && !interval.is_zero() {
                thread::sleep(interval);
            }
            match self.sample() {
                Ok(s) => taken.push(s),
                Err(_) => break,
            }
        }
        taken
    }
}

/// Captured result of running a child process to completion.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct RunOutput {
    /// Child process ID.
    pub pid: u32,
    /// Exit code, or `None` if killed by a signal / timeout.
    pub status_code: Option<i32>,
    /// True only for a clean zero exit that did not time out.
    pub success: bool,
    /// True if [`run_capture_timeout`] killed the child.
    pub timed_out: bool,
    /// Captured stdout, lossy UTF-8.
    pub stdout: String,
    /// Captured stderr, lossy UTF-8.
    pub stderr: String,
    /// Wall-clock runtime in milliseconds.
    pub duration_ms: u128,
}

/// Run `program args…` (no shell), capturing stdout and stderr.
/// Blocks until the child exits. Stdout/stderr are drained on threads
/// so a chatty child cannot deadlock on a full pipe.
pub fn run_capture(program: &str, args: &[&str]) -> io::Result<RunOutput> {
    run_inner(program, args, None)
}

/// Like [`run_capture`], but kills the child after `timeout` and
/// returns `timed_out: true` with whatever output was captured.
pub fn run_capture_timeout(
    program: &str,
    args: &[&str],
    timeout: Duration,
) -> io::Result<RunOutput> {
    run_inner(program, args, Some(timeout))
}

fn run_inner(program: &str, args: &[&str], timeout: Option<Duration>) -> io::Result<RunOutput> {
    let started = Instant::now();
    let mut child: Child = Command::new(program)
        .args(args)
        .stdin(Stdio::null())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()?;
    let pid = child.id();
    let stdout_thread = child.stdout.take().map(|mut pipe| {
        thread::spawn(move || {
            let mut buf = Vec::new();
            let _ = pipe.read_to_end(&mut buf);
            buf
        })
    });
    let stderr_thread = child.stderr.take().map(|mut pipe| {
        thread::spawn(move || {
            let mut buf = Vec::new();
            let _ = pipe.read_to_end(&mut buf);
            buf
        })
    });

    let mut timed_out = false;
    let status = loop {
        match child.try_wait()? {
            Some(status) => break Some(status),
            None => {
                if let Some(limit) = timeout {
                    if started.elapsed() >= limit {
                        timed_out = true;
                        let _ = child.kill();
                        break child.wait().ok();
                    }
                }
                thread::sleep(Duration::from_millis(5));
            }
        }
    };

    let stdout = stdout_thread
        .and_then(|t| t.join().ok())
        .unwrap_or_default();
    let stderr = stderr_thread
        .and_then(|t| t.join().ok())
        .unwrap_or_default();
    let status_code = status.and_then(|s| s.code());
    Ok(RunOutput {
        pid,
        status_code,
        success: !timed_out && status_code == Some(0),
        timed_out,
        stdout: String::from_utf8_lossy(&stdout).into_owned(),
        stderr: String::from_utf8_lossy(&stderr).into_owned(),
        duration_ms: started.elapsed().as_millis(),
    })
}

#[cfg(target_os = "linux")]
mod linux {
    use super::ProcessInfo;
    use std::fs;
    use std::io;

    pub fn process_info(pid: u32) -> io::Result<ProcessInfo> {
        let stat = fs::read_to_string(format!("/proc/{pid}/stat"))?;
        // comm is parenthesised and may contain spaces/parens: split at last ')'.
        let close = stat
            .rfind(')')
            .ok_or_else(|| io::Error::new(io::ErrorKind::InvalidData, "bad /proc stat"))?;
        let open = stat
            .find('(')
            .ok_or_else(|| io::Error::new(io::ErrorKind::InvalidData, "bad /proc stat"))?;
        let comm = stat[open + 1..close].to_string();
        // Fields after comm start at field 3 (state). utime=14, stime=15.
        let rest: Vec<&str> = stat[close + 1..].split_whitespace().collect();
        let state = rest.first().and_then(|s| s.chars().next());
        let ppid = rest.get(1).and_then(|s| s.parse().ok());
        let utime: Option<u64> = rest.get(11).and_then(|s| s.parse().ok());
        let stime: Option<u64> = rest.get(12).and_then(|s| s.parse().ok());
        let cpu_ticks = match (utime, stime) {
            (Some(u), Some(s)) => Some(u + s),
            _ => None,
        };
        let name = fs::read_to_string(format!("/proc/{pid}/comm"))
            .map(|s| s.trim().to_string())
            .ok()
            .filter(|s| !s.is_empty())
            .unwrap_or(comm);
        let rss_kb = fs::read_to_string(format!("/proc/{pid}/status"))
            .ok()
            .and_then(|status| {
                status.lines().find_map(|line| {
                    line.strip_prefix("VmRSS:")?
                        .split_whitespace()
                        .next()?
                        .parse::<u64>()
                        .ok()
                })
            });
        Ok(ProcessInfo { pid, name, ppid, state, rss_kb, cpu_ticks })
    }

    pub fn list_processes() -> io::Result<Vec<ProcessInfo>> {
        let mut out = Vec::new();
        for entry in fs::read_dir("/proc")? {
            let entry = entry?;
            let name = entry.file_name();
            let Some(pid) = name.to_str().and_then(|s| s.parse::<u32>().ok()) else {
                continue;
            };
            if let Ok(info) = process_info(pid) {
                out.push(info);
            }
        }
        out.sort_by_key(|p| p.pid);
        Ok(out)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn rejects_zero_pid() {
        assert_eq!(
            process_info(0).unwrap_err().kind(),
            io::ErrorKind::InvalidInput
        );
        assert!(!is_alive(0));
    }

    #[cfg(target_os = "linux")]
    #[test]
    fn own_process_is_visible() {
        let pid = std::process::id();
        let info = process_info(pid).unwrap();
        assert_eq!(info.pid, pid);
        assert!(!info.name.is_empty());
        assert!(info.state.is_some());
        assert!(is_alive(pid));
        assert!(!is_alive(u32::MAX - 1));

        let all = list_processes().unwrap();
        assert!(all.iter().any(|p| p.pid == pid));

        let mut monitor = PidMonitor::new(pid);
        let taken = monitor.poll_n(2, Duration::from_millis(1));
        assert_eq!(taken.len(), 2);
        assert_eq!(monitor.samples().len(), 2);
        assert!(monitor.is_alive());
    }

    #[cfg(unix)]
    #[test]
    fn run_capture_collects_output() {
        let out = run_capture("printf", &["hello-%s", "world"]).unwrap();
        assert!(out.success);
        assert_eq!(out.status_code, Some(0));
        assert!(!out.timed_out);
        assert_eq!(out.stdout, "hello-world");
        assert!(out.pid > 0);
    }

    #[cfg(unix)]
    #[test]
    fn run_capture_timeout_kills_child() {
        let out = run_capture_timeout("sleep", &["5"], Duration::from_millis(50)).unwrap();
        assert!(out.timed_out);
        assert!(!out.success);
        assert!(out.duration_ms < 4_000, "took {}ms", out.duration_ms);
    }

    #[test]
    fn run_capture_missing_program_errors() {
        assert!(run_capture("anexo-no-such-program-xyz", &[]).is_err());
    }
}
