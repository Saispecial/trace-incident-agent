"""Local replay console. No outbound requests or write endpoints."""
import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from agent import investigate

PAGE = """<!doctype html><meta charset=utf-8><title>TRACE / Incident lab</title>
<style>
body{background:#0b1929;color:#ebf2fc;font:17px system-ui;margin:5% auto;width:min(1120px,92%)}
b,small{color:#5fe6bd;letter-spacing:2px}h1{font-size:44px;margin:16px 0}
main{display:grid;grid-template-columns:1fr 1fr;gap:25px}article,textarea,button,pre{background:#14283d;color:inherit;padding:15px;border:1px solid #30506a;border-radius:9px}
textarea,pre{width:100%;box-sizing:border-box;font:14px/1.6 monospace;white-space:pre-wrap;overflow-wrap:anywhere}
button{cursor:pointer;font-weight:700;margin:6px 4px 12px 0}button:first-child{background:#5fe6bd;color:#102437}
@media(max-width:800px){main{display:block}}
</style><small>TRACE &nbsp; / &nbsp; LEVEL 01 &nbsp; / &nbsp; SYNTHETIC REPLAY</small>
<h1>Why did throughput fall?</h1><p>Change the observations or edit the snapshot. Each run starts with an empty evidence list.</p>
<div><button onclick="run()">Investigate</button><button onclick="loadCase(1)">Remove feed evidence</button>
<button onclick="loadCase(2)">Normal traffic</button><button onclick="loadCase(3)">Scheduled dip</button>
<button onclick="loadCase(4)">Missed peak</button><button onclick="loadCase(0)">Reset</button></div>
<main><section><textarea aria-label="Snapshot" id="input" rows="25"></textarea></section>
<section><article><b id="status"></b><h2 id="finding"></h2><div id="detail"></div></article>
<details open><summary>Evidence and investigation record</summary><pre id="record"></pre></details></section></main>
<script>
const el=id=>document.getElementById(id)
async function loadCase(mode){
 const d=await (await fetch('/sample')).json()
 if(mode===1)d.events=d.events.filter(e=>e[1]!=='feed')
 if(mode===2)d.value=101
 if(mode>=3){
   d.history=Array.from({length:30},(_,i)=>[37,100,100][(i+(mode===4?1:0))%3])
 }
 el('input').value=JSON.stringify(d,null,1).replace(/\\[\\s+(\\d+),\\s+"(.*?)",\\s+"(.*?)",\\s+"(.*?)",\\s+"(.*?)"\\s+\\]/g,'[$1,"$2","$3","$4","$5"]')
 run()
}
async function run(){
 const res=await fetch('/inspect',{method:'POST',body:el('input').value})
 el('record').textContent=el('finding').textContent=el('detail').textContent=''
 if(!res.ok){el('status').textContent='Check the input format';return}
 const r=await res.json()
 el('status').textContent=r.outcome.toUpperCase()+' / '+r.severity
 el('finding').textContent=r.root?r.root.domain+' / '+r.root.chain.join(' -> '):r.missing.join(' ')||'Within baseline tolerance'
 el('detail').textContent='Expected '+r.signal.baseline+' / observed '+r.signal.observed+
   (r.signal.period?' | learned cycle '+r.signal.period:'')+' | '+
   (r.root?r.confidence+' confidence | '+r.root.citations.join(' / ')+' | ':'')+r.usage.tool_calls+' node checks'
 el('record').textContent=JSON.stringify(r,null,2)
}
loadCase(0)
</script>"""


class Handler(BaseHTTPRequestHandler):
    def respond(self, body, mime):
        self.send_response(200)
        self.send_header("Content-Type", mime+"; charset=utf-8")
        self.end_headers()
        self.wfile.write(body.encode())

    def do_GET(self):
        if self.path == "/sample":
            self.respond(Path("incident.json").read_text(),"application/json")
        elif self.path == "/":
            self.respond(PAGE,"text/html")
        else:
            self.send_error(404)

    def do_POST(self):
        try:
            size = int(self.headers["Content-Length"])
            if self.path != "/inspect" or not 0 < size <= 65536:
                raise ValueError
            result = investigate(json.loads(self.rfile.read(size)))
            self.respond(json.dumps(result,allow_nan=False),"application/json")
        except (ValueError, TypeError, KeyError, IndexError, RecursionError):
            self.send_error(400)


if __name__ == "__main__":
    print("Open http://127.0.0.1:8765")
    HTTPServer(("127.0.0.1",8765),Handler).serve_forever()
