# Anexo Python capture sidecar (NDJSON v1)

Entry point: `main.py` (packaged as `anexo-sidecar-<target-triple>[.exe]`
via `anexo-sidecar.spec` / `build-sidecar.sh`). `audit_sidecar.py` is a
legacy one-shot shim for migration only — new code must not spawn it.

## Protocol
- stdin: one JSON command per line — `{"cmd": "...", "args": {...}}`
  (flat fields next to `cmd` are also accepted as args).
- stdout: NDJSON v1 envelopes
  `{"v":1,"id":"<uuid>","type":"ready|progress|log|network|exception|screenshot|page_state|memory_delta|error|done","ts":<unix_ms>,"run_id":"...","payload":{...}}`
- stderr: human logs only, never protocol frames.
- `anexo-sidecar --healthcheck` prints `{"status":"ok","v":1,...}`, exits 0.

Commands: `healthcheck`, `discover_browsers`, `start_url_run`
(`run_id`, `url`, optional `preset`/`max_pages`/`max_links`/`out_dir`/
`store_path`/`project`), `attach_live_browser` (`run_id`, loopback-only
`cdp_endpoint`, `ring_seconds`), `inspect_page_state`
(`run_id`, optional `selector_or_expr`), `capture_memory_delta`
(`run_id`, `label`), `cancel_run` (`run_id`), `shutdown`,
`list_projects` (legacy surface).

`start_url_run` runs in a worker thread so `cancel_run`/`shutdown` stay
responsive; cancellation is honoured at the engine's progress points.
Live attach uses Playwright `connect_over_cdp` when installed, else
stdlib CDP-HTTP target discovery with an explicit capability note —
never a faked success. Debugging scope only: legacy marketing-audit
categories are scrubbed at this boundary before anything is emitted.
