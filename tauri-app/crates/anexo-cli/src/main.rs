use anexo_core::{pid,servers};
use std::io::{stdin,stdout,BufReader};
fn main(){let a:Vec<String>=std::env::args().collect();match a.get(1).map(|s|s.as_str()){
Some("--healthcheck")=>println!("{{\"status\":\"ok\",\"v\":1,\"product\":\"Anexo - Debug Agent\"}}"),
Some("mcp")=>{let l=servers::new_shared_lines();let f=servers::new_shared_lines();let _=servers::run_mcp_stdio(BufReader::new(stdin()),stdout(),&l,&f);}
Some("serve")=>{let l=servers::new_shared_lines();let f=servers::new_shared_lines();let _o=servers::OtlpServer::start_default(l.clone()).expect("OTLP 4318");let _m=servers::McpServer::start_default(l,f).expect("MCP 4319");eprintln!("Anexo OTLP 127.0.0.1:4318 MCP 127.0.0.1:4319/mcp");loop{std::thread::sleep(std::time::Duration::from_secs(3600));}}
Some("pid")=>{let id:u32=a.get(2).and_then(|s|s.parse().ok()).unwrap_or(0);match pid::process_info(id){Ok(i)=>println!("pid={} name={} rss_kb={:?} state={:?}",i.pid,i.name,i.rss_kb,i.state),Err(e)=>{eprintln!("{e:?}");std::process::exit(1);}}}
Some("run")=>{if a.len()<3{eprintln!("usage: anexo-cli run <program> [args]");std::process::exit(2);}match pid::run_capture(&a[2],&a[3..].iter().map(|s|s.as_str()).collect::<Vec<_>>()){Ok(o)=>{print!("{}",anexo_core::redact(&o.stdout));eprint!("{}",anexo_core::redact(&o.stderr));std::process::exit(o.status_code.unwrap_or(1));}Err(e)=>{eprintln!("{e:?}");std::process::exit(1);}}}
_=>println!("Anexo - Debug Agent CLI\n  --healthcheck\n  mcp        MCP stdio bridge\n  serve      OTLP :4318 + MCP :4319\n  pid <pid>  process info\n  run <cmd>  run & capture software")}}
