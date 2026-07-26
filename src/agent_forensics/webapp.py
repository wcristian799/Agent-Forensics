from __future__ import annotations

import html
import json
import mimetypes
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

from .interventions import target_id
from .storage import TraceBundle


def trace_payload(trace: str | Path) -> dict[str, object]:
    bundle = TraceBundle(trace)
    manifest = bundle.load_manifest()
    events = bundle.load_events()
    diagnosis = None
    diagnosis_path = bundle.artifact("diagnosis.json")
    if diagnosis_path.exists():
        diagnosis = json.loads(diagnosis_path.read_text(encoding="utf-8"))
    nodes = []
    edges = []
    previous: str | None = None
    for event in events:
        nodes.append(
            {
                "id": event.id,
                "seq": event.seq,
                "type": event.type,
                "name": event.name,
                "target_id": target_id(event),
                "timestamp": event.timestamp,
                "payload": event.payload,
            }
        )
        if event.parent_id:
            edges.append({"source": event.parent_id, "target": event.id, "kind": "parent"})
        elif previous:
            edges.append({"source": previous, "target": event.id, "kind": "sequence"})
        previous = event.id
    return {
        "manifest": manifest.to_dict(),
        "nodes": nodes,
        "edges": edges,
        "diagnosis": diagnosis,
        "artifacts": sorted(path.name for path in bundle.path.iterdir() if path.is_file()),
    }


def render_trace_html(trace: str | Path) -> str:
    payload = json.dumps(trace_payload(trace), ensure_ascii=False).replace("</", "<\\/")
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Agent Forensics Trace Explorer</title>
<style>
:root{{--bg:#07111f;--panel:#0d1b2a;--panel2:#10253a;--text:#e8f0f8;--muted:#8da4b8;--accent:#54d6c8;--bad:#ff6b7a;--good:#74e39a;--line:#27455f}}
*{{box-sizing:border-box}} body{{margin:0;background:var(--bg);color:var(--text);font:14px/1.45 system-ui,sans-serif}}
header{{padding:22px 28px;border-bottom:1px solid var(--line);background:linear-gradient(120deg,#0d2034,#112b43)}}
h1{{margin:0 0 4px;font-size:25px}} .muted{{color:var(--muted)}}
main{{display:grid;grid-template-columns:minmax(0,1fr) 380px;height:calc(100vh - 91px)}}
#graph{{overflow:auto;padding:24px;position:relative}} aside{{border-left:1px solid var(--line);padding:18px;overflow:auto;background:var(--panel)}}
.node{{position:absolute;width:210px;min-height:84px;padding:10px;border:1px solid var(--line);border-radius:10px;background:var(--panel2);cursor:pointer;box-shadow:0 6px 20px #0005}}
.node:hover,.node.active{{border-color:var(--accent)}} .node .seq{{color:var(--accent);font-weight:700}} .node .type{{font-size:12px;color:var(--muted)}}
svg{{position:absolute;inset:0;pointer-events:none}} line{{stroke:var(--line);stroke-width:2}} pre{{white-space:pre-wrap;word-break:break-word;background:#07131f;padding:12px;border-radius:8px;overflow:auto}}
.badge{{display:inline-block;padding:3px 8px;border-radius:999px;background:#19364f;color:var(--accent);margin-right:5px}} a{{color:var(--accent)}}
@media(max-width:900px){{main{{grid-template-columns:1fr}}aside{{display:none}}}}
</style>
</head>
<body>
<header><h1>Agent Forensics</h1><div id="subtitle" class="muted">Trace explorer and causal graph</div></header>
<main><section id="graph"><svg id="edges"></svg></section><aside><h2>Inspector</h2><div id="summary"></div><pre id="details">Select an event.</pre><h3>Artifacts</h3><div id="artifacts"></div></aside></main>
<script id="trace-data" type="application/json">{payload}</script>
<script>
const data=JSON.parse(document.getElementById('trace-data').textContent); const graph=document.getElementById('graph');
document.getElementById('subtitle').textContent=`${{data.manifest.trace_id}} · ${{data.manifest.status}} · exit=${{data.manifest.exit_code}}`;
document.getElementById('summary').innerHTML=`<span class="badge">${{data.nodes.length}} events</span><span class="badge">${{data.manifest.duration_ms||0}} ms</span>`;
const cols=4,w=240,h=125,pad=24; graph.style.minHeight=(Math.ceil(data.nodes.length/cols)*h+pad*2)+'px'; graph.style.minWidth=(cols*w+pad*2)+'px';
const positions={{}}; data.nodes.forEach((n,i)=>{{const x=pad+(i%cols)*w,y=pad+Math.floor(i/cols)*h; positions[n.id]={{x,y}}; const el=document.createElement('article'); el.className='node'; el.style.left=x+'px';el.style.top=y+'px';el.dataset.id=n.id;el.innerHTML=`<div><span class="seq">#${{n.seq}}</span> <span class="type">${{escapeHtml(n.type)}}</span></div><strong>${{escapeHtml(n.name)}}</strong><div class="muted">${{escapeHtml(n.target_id)}}</div>`; el.onclick=()=>select(n,el); graph.appendChild(el);}});
const svg=document.getElementById('edges');svg.setAttribute('width',graph.scrollWidth);svg.setAttribute('height',graph.scrollHeight);data.edges.forEach(e=>{{const a=positions[e.source],b=positions[e.target];if(!a||!b)return;const line=document.createElementNS('http://www.w3.org/2000/svg','line');line.setAttribute('x1',a.x+105);line.setAttribute('y1',a.y+84);line.setAttribute('x2',b.x+105);line.setAttribute('y2',b.y);svg.appendChild(line);}});
function select(n,el){{document.querySelectorAll('.node').forEach(x=>x.classList.remove('active'));el.classList.add('active');document.getElementById('details').textContent=JSON.stringify(n,null,2)}}
document.getElementById('artifacts').innerHTML=data.artifacts.map(a=>`<div><a href="artifact/${{encodeURIComponent(a)}}">${{escapeHtml(a)}}</a></div>`).join('');
function escapeHtml(v){{return String(v).replace(/[&<>"']/g,c=>({{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#039;'}}[c]))}}
</script></body></html>"""


def serve_trace(trace: str | Path, listen: str = "127.0.0.1:8765") -> None:
    bundle = TraceBundle(trace)
    host, port_text = listen.rsplit(":", 1)

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802
            parsed = urlparse(self.path)
            if parsed.path in {"/", "/index.html"}:
                self._send(render_trace_html(bundle.path).encode("utf-8"), "text/html; charset=utf-8")
                return
            if parsed.path == "/api/trace":
                self._send(json.dumps(trace_payload(bundle.path), ensure_ascii=False).encode("utf-8"), "application/json")
                return
            if parsed.path.startswith("/artifact/"):
                name = unquote(parsed.path.removeprefix("/artifact/"))
                if Path(name).name != name:
                    self.send_error(400, "invalid artifact")
                    return
                artifact = bundle.artifact(name)
                if not artifact.is_file():
                    self.send_error(404)
                    return
                self._send(artifact.read_bytes(), mimetypes.guess_type(name)[0] or "application/octet-stream")
                return
            self.send_error(404)

        def _send(self, body: bytes, content_type: str) -> None:
            self.send_response(200)
            self.send_header("content-type", content_type)
            self.send_header("content-length", str(len(body)))
            self.send_header("cache-control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, fmt: str, *args: object) -> None:
            print(f"[web] {fmt % args}")

    server = ThreadingHTTPServer((host, int(port_text)), Handler)
    print(f"Trace explorer: http://{listen}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
