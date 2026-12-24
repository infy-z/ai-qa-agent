pub const PRODUCT:&str="Anexo - Debug Agent"; pub const OTLP:&str="127.0.0.1:4318"; pub const MCP:&str="127.0.0.1:4319";
pub fn redact(s:&str)->String{let mut o=s.to_string();for k in ["Bearer ","api_key=","token=","password="]{if let Some(i)=o.find(k){let e=o[i+k.len()..].find(|c:char|c.is_whitespace()||c=='&').map(|x|i+k.len()+x).unwrap_or(o.len());o.replace_range(i+k.len()..e,"[REDACTED]");}}o}
pub fn ewma_anomaly(xs:&[f64],a:f64)->Vec<bool>{let mut m=xs.first().copied().unwrap_or(0.);xs.iter().map(|x|{let f=m>0.&&*x>m*2.;m=a*x+(1.-a)*m;f}).collect()}
pub fn cluster_template(s:&str)->String{s.split_whitespace().map(|w|if w.chars().any(|c|c.is_ascii_digit()){"<n>"}else{w}).collect::<Vec<_>>().join(" ")}
pub fn safe_debugpack_path(p:&str)->bool{!p.starts_with('/')&&!p.split('/').any(|x|x=="..")}
pub fn parse_stack(s:&str)->Vec<String>{s.lines().filter(|l|l.contains(':')).map(|l|l.trim().to_string()).collect()}
#[cfg(test)]mod tests{use super::*;#[test]fn t(){assert!(redact("token=abc x").contains("[REDACTED]"));assert!(safe_debugpack_path("a/b"));assert!(!safe_debugpack_path("../x"));assert_eq!(cluster_template("err 42"),"err <n>");assert!(ewma_anomaly(&[1.,1.,10.],0.3)[2]);}}

pub mod servers;
pub mod pid;
pub mod delivery;
pub mod byok;
pub mod stack;
pub mod debugpack;

pub mod deps;
