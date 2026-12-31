"""Generate a bounded offline walkthrough from the v0.4.0 FastAPI app.
Run from a checkout with `PYTHONPATH=src python path/to/build_walkthrough.py`.
The rendered page has no API calls, credentials, raw log text or stored input.
"""
import html
import json
from pathlib import Path
from fastapi.testclient import TestClient
from opsguard.api import create_app

OUT = Path(__file__).resolve().parent
REPO = "https://github.com/Tharun-111/opsguard-ai"

def esc(value):
    return html.escape(str(value), quote=True)

def capture():
    # Capture actual API results rather than fabricate states in the static site.
    with TestClient(create_app()) as c:
        r = c.post("/api/session")
        r.raise_for_status()
        h = {"X-Demo-Session": r.json()["session_token"]}
        def snapshot():
            resp = c.get("/api/snapshot", headers=h)
            resp.raise_for_status()
            return resp.json()
        def review(s, component, decision):
            group = next(i for i in s["incidents"] if i["component"] == component)
            r = c.post(f"/api/incidents/{group['incident_id']}/review", headers=h,
                json={"decision":decision,"evidence_version":group["evidence_version"]})
            r.raise_for_status()
        def ingest(batch):
            r = c.post("/api/events",headers=h,json={"fictional_demo":True,"events":batch})
            r.raise_for_status()
            return r.json()
        payment = [
            {"timestamp_utc":"2026-12-29T09:05:00Z","severity":"CRITICAL","component":"PAYMENT","message":"Fictional demo: connection refused and dependency timeout"},
            {"timestamp_utc":"2026-12-29T09:06:00Z","severity":"ERROR","component":"PAYMENT","message":"Fictional demo: high latency and slow response"}]
        database = [
            {"timestamp_utc":"2026-12-29T09:12:00Z","severity":"WARNING","component":"DATABASE","message":"Fictional demo: high CPU and memory capacity"},
            {"timestamp_utc":"2026-12-29T09:14:00Z","severity":"ERROR","component":"DATABASE","message":"Fictional demo: health probe timeout"}]
        steps=[("Inspect seeded events","The local API seeded three fictional events, grouped two warnings/errors into investigations and linked sanitized evidence.",snapshot())]
        review(steps[-1][2],"PAYMENT","approve")
        steps.append(("Approve draft","The local API recorded approval; no real command or notification was executed.",snapshot()))
        assert ingest(payment) == {"accepted":2,"duplicates":0}
        steps.append(("Add escalation","Two new fictional payment events increase severity and reopen the existing approval.",snapshot()))
        assert ingest(payment) == {"accepted":0,"duplicates":2}
        steps.append(("Replay the same batch","The local API accepted no duplicate events. The existing group and evidence count stay unchanged.",snapshot()))
        assert ingest(database) == {"accepted":2,"duplicates":0}
        steps.append(("Add database pressure","Two database observations land in a separate 10-minute investigation window.",snapshot()))
        review(steps[-1][2],"DATABASE","reject")
        steps.append(("Reject draft","The local API recorded a rejection without executing a remediation or contacting infrastructure.",snapshot()))
        b = c.get("/api/benchmark").json()
        c.delete("/api/session",headers=h).raise_for_status()
    return steps,b

def render_steps(steps):
    def fmt_timestamp(t):
        return str(t).replace("T"," ")[:16] + " UTC"
    actions={"incident_created":"Incident group created","batch_ingested":"Fictional batch ingested",
        "review_approved":"Draft approved","review_rejected":"Draft rejected","review_reopened":"Review reopened: new evidence"}
    output=[]
    group_names = {}
    for no,(title,desc,snapshot) in enumerate(steps):
        m=snapshot["metrics"]
        assert all(e["source"]=="fictional_demo" for e in snapshot["events"])
        for g in snapshot["incidents"]:
            group_names[g["incident_id"]] = f"{g['component']} · {fmt_timestamp(g['window_start'])}"
        ids={e['event_id']:f"E{n:02}" for n,e in enumerate(snapshot['events'],1)}
        metrics="".join(f'<div class="metric"><span>{name}</span><strong>{value}</strong></div>' for name,value in [
            ("Accepted events",m["accepted"]),("Investigation groups",m["incidents"]),("Pending review",m["review_status"].get("pending",0)),("Duplicates",m["duplicates"])])
        groups=[]
        for group in snapshot['incidents']:
            details=[]
            for suggestion in group["suggestions"]:
                details.append(f"<li>{esc(suggestion['investigation'])}<small>{esc(suggestion['basis'])} · {esc(', '.join(ids[e] for e in suggestion['supporting_event_ids']))}</small></li>")
            evidence=[]
            for e in group["evidence"]:
                evidence.append(f"<li>{esc(ids[e['event_id']])} · {esc(e['severity'])} · {esc(fmt_timestamp(e['timestamp_utc']))}<small>{esc(' · '.join(e['evidence']) or 'No matching indicator')}</small></li>")
            groups.append(f"""<article class="group"><div class="group-head"><h3>{esc(group['component'])}</h3><span class="tag {esc(group['review_status'])}">{esc(group['review_status'].upper())}</span></div><p>{esc(group['severity'])} · {esc(group['event_count'])} linked events · {esc(fmt_timestamp(group['window_start']))}</p><details><summary>Inspect linked evidence and suggested checks</summary><h4>Sanitized evidence</h4><ul>{''.join(evidence)}</ul><h4>Suggested investigation checks</h4><ul>{''.join(details)}</ul><p class="muted">{esc(group['uncertainty'])}</p></details></article>""")
        audit="".join(f"<li><span>{esc(actions.get(a['action'],a['action']))}</span><small>{esc(group_names.get(a['target'], a['target']+' records' if a['action']=='batch_ingested' else 'Fictional group'))}</small></li>" for a in snapshot["audit"])
        output.append(f"""<section class="step" id="step-{no}" {'hidden' if no else ''} data-step="{no}"><div class="section-heading"><span>STEP {no+1} / {len(steps)}</span><h2>{esc(title)}</h2><p>{esc(desc)}</p></div><div class="metrics">{metrics}</div><div class="section-grid"><div><h3>Investigation queue</h3>{''.join(groups)}</div><aside><h3>Captured audit activity</h3><ol class="audit">{audit}</ol></aside></div></section>""")
    return "".join(output)

def render_benchmark(b):
    selected=b["test"][b["selected_model"]]; baseline=b["test"]["Severity-rate baseline"]
    return f"""<section class="benchmark"><div class="section-heading"><span>RESEARCH RESULTS · REFERENCE</span><h2>Historical BGL annotation benchmark</h2><p>Precomputed held-out metrics from the released 2,000-record LogHub BGL sample, separate from the fictional replay.</p></div><div class="metrics"><div class="metric"><span>Precision</span><strong>{selected['precision']:.1%}</strong></div><div class="metric"><span>Recall</span><strong>{selected['recall']:.1%}</strong></div><div class="metric"><span>Average precision</span><strong>{selected['average_precision']:.3f}</strong></div><div class="metric"><span>False positives</span><strong>{selected['fp']} vs {baseline['fp']}</strong></div></div><p class="warning">The held-out sample contains only {b['splits']['test']['alerts']} positive labels among {b['splits']['test']['rows']} records. These metrics reconstruct alert annotations from emitted logs, not outage forecasts, diagnoses or production guarantees. No model is executing on this page.</p><p>Data: <a href="https://github.com/logpai/loghub">LogHub BGL</a> · <a href="https://arxiv.org/abs/2008.06448">LogHub paper</a>. No raw historical logs or fitted models are included in this walkthrough.</p></section>"""

STYLE="""
:root{color-scheme:dark;font:16px/1.6 system-ui,sans-serif;background:#101925;color:#e8f2ff;--muted:#aebed1;--mint:#75e6d0;--line:#314257}*{box-sizing:border-box}body{margin:0}main{max-width:1160px;margin:auto;padding:clamp(16px,4vw,48px)}a{color:var(--mint);text-underline-offset:4px}button{font:inherit;cursor:pointer;background:#1c3144;color:#dceaff;border:1px solid #49637f;border-radius:9px;padding:8px 14px}button[aria-current="step"]{background:var(--mint);color:#101925;border-color:var(--mint);font-weight:700}button:disabled{opacity:.5;cursor:default}:focus-visible{outline:3px solid #e5ac6b;outline-offset:3px}h1,h2,h3,h4,p{margin:.4rem 0}h1{font-size:clamp(2rem,5vw,3.4rem);letter-spacing:-.05em;color:#eef8ff}h2{font-size:clamp(1.4rem,3vw,2rem);line-height:1.2}h3{font-size:1.1rem}.label{color:var(--mint);font-size:.8rem;text-transform:uppercase;letter-spacing:.15em}.lede{max-width:760px;color:var(--muted)}header{border-bottom:1px solid var(--line);padding-bottom:20px}header nav{display:flex;flex-wrap:wrap;gap:16px;margin-top:12px}.warning{background:#342b20;color:#fff0d6;padding:13px;border:1px solid #845e39;border-radius:8px;margin:16px 0}.toolbar{display:flex;align-items:center;flex-wrap:wrap;gap:8px;margin:10px 0 28px}.step{padding:20px 0}.section-heading{padding-bottom:9px}.section-heading>span{font-size:.76rem;letter-spacing:.08em;color:var(--mint)}.section-heading>p,.muted{color:var(--muted)}.metrics{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px;margin:16px 0}.metric,.group,aside,.benchmark{border:1px solid var(--line);border-radius:10px;background:#172637;padding:14px}.metric span{display:block;color:var(--muted);font-size:.83rem}.metric strong{display:block;font-size:clamp(1.3rem,4vw,2rem);font-weight:750;line-height:1.15;margin-top:6px}.section-grid{display:grid;grid-template-columns:2fr 1fr;gap:16px}.group{margin:10px 0}.group-head{display:flex;flex-wrap:wrap;gap:8px;align-items:center;justify-content:space-between}.tag{font-size:.74rem;letter-spacing:.05em;background:#485466;color:white;padding:3px 9px;border-radius:20px}.pending{background:#614a16;color:#fff2b4}.approved{background:#175442;color:#ccffdf}.rejected{background:#6b323a;color:#ffdfdf}summary{cursor:pointer;color:var(--mint);margin:9px 0}ul,ol{padding-left:1.4rem}li{margin:6px 0}small{display:block;color:var(--muted);font-size:.82rem}.audit{max-height:440px;overflow:auto}.benchmark{margin:25px 0}footer{border-top:1px solid var(--line);padding:16px 0;color:var(--muted)}@media(max-width:730px){.section-grid{grid-template-columns:1fr}.metrics{grid-template-columns:repeat(2,minmax(0,1fr))}}@media(max-width:380px){main{padding:10px}.metric,.group,aside{padding:10px}}[hidden]{display:none!important}
"""
JS="""
let index=0;
const panels=[...document.querySelectorAll('[data-step]')],buttons=[...document.querySelectorAll('[data-go]')],prev=document.querySelector('#prev'),next=document.querySelector('#next');
function show(i){index=Math.min(panels.length-1,Math.max(0,i));panels.forEach((panel,n)=>panel.hidden=n!==index);buttons.forEach((button,n)=>{if(n===index)button.setAttribute('aria-current','step');else button.removeAttribute('aria-current')});prev.disabled=index===0;next.disabled=index===panels.length-1;document.querySelector('#status').textContent='Showing captured step '+(index+1)+' of '+panels.length;}
buttons.forEach((button,n)=>button.addEventListener('click',()=>show(n)));prev.addEventListener('click',()=>show(index-1));next.addEventListener('click',()=>show(index+1));show(0);
"""
def build():
    steps,b=capture()
    assert [s[2]['metrics']['accepted'] for s in steps]==[3,3,5,5,7,7]
    assert [s[2]['metrics']['duplicates'] for s in steps]==[0,0,0,2,2,2]
    assert next(g for g in steps[2][2]['incidents'] if g['component']=='PAYMENT')['review_status']=='pending'
    assert next(g for g in steps[5][2]['incidents'] if g['component']=='DATABASE')['review_status']=='rejected'
    controls="".join(f'<button data-go="{n}" {"aria-current=step" if not n else ""}>{esc(title)}</button>' for n,(title,_,_) in enumerate(steps))
    # Page is a structured captured replay, not a client-side replacement API.
    doc=f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri 'none'; form-action 'none'; connect-src 'none'"><title>OpsGuard AI — captured offline walkthrough</title><style>{STYLE}</style></head><body><main><header><div class="label">OpsGuard AI / portfolio research prototype v0.4.0</div><h1>Evidence-led incident triage</h1><p class="lede">Inspect a deterministic, six-step walkthrough captured from the released local FastAPI demo using fictional telemetry.</p><div class="warning"><strong>Offline walkthrough, not a hosted backend.</strong> Navigation reveals captured API states. It sends no requests, records no new reviews, executes no model or infrastructure action, and accepts no logs. Run the full React + FastAPI application locally using its source.</div><nav><a href="{REPO}">Repository and local setup</a><a href="{REPO}/releases/tag/v0.4.0">Tested source release v0.4.0</a></nav></header><div class="toolbar" aria-label="Walkthrough steps">{controls}</div><div class="toolbar"><button id="prev" disabled>← Previous</button><button id="next">Next step →</button><span id="status" role="status" aria-live="polite">Showing captured step 1 of 6.</span></div><div id="steps">{render_steps(steps)}</div>{render_benchmark(b)}<footer>Captured from the v0.4.0 API; historical benchmark results are disclosed with limitations. No live backend or production service.</footer></main><script>{JS}</script></body></html>"""
    (OUT/"index.html").write_text(doc,encoding="utf-8")
    (OUT/"replay-summary.json").write_text(json.dumps([{"title":title,"accepted":s["metrics"]["accepted"],"groups":s["metrics"]["incidents"],"duplicates":s["metrics"]["duplicates"],"review_status":s["metrics"]["review_status"]} for title,_,s in steps],indent=2)+"\n")
if __name__=="__main__":
    build()
