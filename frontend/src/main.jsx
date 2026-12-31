import React, { useEffect, useRef, useState } from 'react'
import {createRoot} from 'react-dom/client'
import {makeApi} from './api.js'
import {EMPTY, LEVELS, COMPONENTS, PRESETS, filterIncidents, chooseIncident, utc, percent, formatStatus, timeline} from './domain.js'
import './styles.css'

const api=makeApi()
const shortId = s => s.slice(0,8)
const Sev=({severity})=><span className={'severity '+severity.toLowerCase()}><span className="dot"/>{severity}</span>
const Status=({value})=><span className={'status '+value}>{formatStatus(value)}</span>
function Metric({name,value,detail,accent}){return <article className={'metric '+(accent||'')}><span>{name}</span><strong>{value}</strong><small>{detail}</small></article>}
function Heading({tag,title,description,children}){return <header className="section-heading"><div><span className="kicker">{tag}</span><h2>{title}</h2>{description&&<p>{description}</p>}</div>{children}</header>}

function EventRows({events, all=false}) {
  return <div className="event-list">
    {events.length===0&&<p className="empty">No matching evidence.</p>}
    {events.map(e=><article key={e.event_id} className="event">
      <div className="event-time"><time dateTime={e.timestamp_utc}>{utc(e.timestamp_utc,all)}</time><span className="event-node" aria-hidden="true"/></div>
      <div className="event-body"><div className="row-between"><strong>{e.component}</strong><Sev severity={e.severity}/></div>
        <p>{e.evidence.length?e.evidence.join(' · '):'No matching indicator; severity retained.'}</p>
        <details><summary>Evidence ID <code>{shortId(e.event_id)}</code></summary><code className="long-code">{e.event_id}</code></details>
      </div></article>)}
  </div>
}

function IncidentPanel({item,busy,onReview,confirmation,setConfirmation}){
  if(!item) return <article className="panel detail empty">Select a matching incident group to inspect its evidence.</article>
  return <article className="panel detail">
    <div className="detail-title"><div><span className="kicker">GROUP {shortId(item.incident_id)}</span><h3>{item.component} investigation</h3><p>Fixed 10-minute UTC window · {utc(item.window_start,true)} – {utc(item.window_end)}</p></div><Sev severity={item.severity}/></div>
    <div className="detail-state"><Status value={item.review_status}/><span>{item.event_count} linked {item.event_count===1?'event':'events'}</span><span className="safe">No execution</span></div>
    <div className="info"><strong>Evidence, not conclusions</strong><p>{item.uncertainty} Suggestions below are deterministic checks, not generated diagnoses.</p></div>
    <div className="subheading"><h4>Suggested investigation</h4><span>{item.suggestions.length} checks</span></div>
    <div className="suggestions">{item.suggestions.map((s,index)=><section className="suggestion" key={s.basis}><span className="number">{String(index+1).padStart(2,'0')}</span><div><h5>{s.investigation}</h5><p>{s.basis}</p><details><summary>Supporting evidence ({s.supporting_event_ids.length})</summary>{s.supporting_event_ids.map(id=><code className="long-code" key={id}>{id}</code>)}</details></div></section>)}</div>
    <div className="subheading"><h4>Linked evidence</h4><span>Sanitized observations</span></div>
    <EventRows events={item.evidence}/>
    <section className="review-box"><div><h4>Human review</h4><p>Record whether the draft investigation is appropriate. No command, notification or remediation is executed.</p></div>
    {item.review_status!=='pending'?<div className="recorded"><Status value={item.review_status}/><span>Recorded {utc(item.reviewed_at,true)} · new evidence reopens review.</span></div>
    :confirmation?.id===item.incident_id?<div className="confirm"><p>Confirm <strong>{confirmation.decision}</strong> of this simulated investigation draft?</p><div className="actions"><button className="secondary" disabled={busy} onClick={()=>setConfirmation(null)}>Cancel</button><button className={confirmation.decision==='approve'?'primary':'danger'} disabled={busy} onClick={()=>onReview(item.incident_id,confirmation.decision,confirmation.evidenceVersion)}>Confirm {confirmation.decision}</button></div></div>
    :<div className="actions"><button className="secondary" disabled={busy} onClick={()=>setConfirmation({id:item.incident_id,decision:'reject',evidenceVersion:item.evidence_version})}>Reject draft</button><button className="primary" disabled={busy} onClick={()=>setConfirmation({id:item.incident_id,decision:'approve',evidenceVersion:item.evidence_version})}>Approve draft</button></div>}
    </section>
  </article>
}

function Research({data,error,loading,onRetry}){
  if(loading)return <section className="panel empty" role="status">Loading research evaluation…</section>
  if(error)return <section className="panel empty"><p role="alert">{error}</p><button className="secondary" onClick={onRetry}>Retry evaluation</button></section>
  if(!data)return null
  const model=data.test[data.selected_model], baseline=data.test['Severity-rate baseline']
  return <div className="research">
    <Heading tag="RESEARCH EVALUATION" title="Log annotation benchmark" description="Historical LogHub BGL data · independent of the fictional operations demo"/>
    <div className="info warning"><strong>Small-sample limitation</strong><p>Official BGL 2,000-record sample only; test set contains exactly {data.splits.test.alerts} positive labels among {data.splits.test.rows} records. Perfect AP does not prove generalizable performance. Labels describe already emitted log records, not outages or root causes. The full archive was unavailable.</p></div>
    <div className="metrics"><Metric name="Sample records" value={data.population.valid.toLocaleString()} detail={data.population.alerts+' alert labels'}/><Metric name="Held-out precision" value={percent(model.precision)} detail={model.tp+' TP · '+model.fp+' FP'}/><Metric name="Held-out recall" value={percent(model.recall)} detail={model.tp+' detected of '+data.splits.test.alerts} /><Metric name="Average precision" value={model.average_precision.toFixed(3)} detail="Ranking, not accuracy"/></div>
    <div className="research-grid">
      <article className="panel"><div className="panel-heading"><h3>False alerts comparison</h3><p>Same held-out dataset · threshold selected on validation</p></div>
       {[['Severity baseline',baseline],['Message + metadata',model]].map(([name,m])=><div className="bar-row" key={name}><div className="row-between"><b>{name}</b><span>{m.fp} false positives</span></div><div className="bar-track"><span className="bar" style={{width: (100*m.fp/Math.max(baseline.fp,model.fp,1))+'%'}}/></div><small>{m.tp} true positive · {m.fn} false negative</small></div>)}
      </article>
      <article className="panel"><div className="panel-heading"><h3>Chronological split</h3><p>{data.population_observed_days} observed days · no random log split</p></div>
      <div className="split-bar" role="img" aria-label="Training 1514, validation 275, test 211 records">{Object.entries(data.splits).map(([k,v])=><span key={k} style={{flex:v.rows}} className={k}/>)}</div>
      {Object.entries(data.splits).map(([k,s])=><div className="split-row" key={k}><span className={'split-key '+k}/><div><b>{k[0].toUpperCase()+k.slice(1)}</b><small>{s.start_date} → {s.end_date}</small></div><strong>{s.rows.toLocaleString()}</strong><span>{s.alerts} alerts</span></div>)}
      </article>
    </div>
    <article className="panel"><div className="panel-heading"><h3>Held-out comparison</h3><p>Selected model: {data.selected_model} · validation AP model selection · validation F2 threshold</p></div><div className="table-scroll"><table><caption className="sr-only">Held-out BGL model comparison</caption><thead><tr><th>Model</th><th>AP</th><th>Precision</th><th>Recall</th><th>TP</th><th>FP</th><th>FN</th><th>TN</th></tr></thead><tbody>{Object.entries(data.test).map(([name,m])=><tr key={name}><th scope="row">{name}</th><td>{m.average_precision.toFixed(3)}</td><td>{percent(m.precision)}</td><td>{percent(m.recall)}</td><td>{m.tp}</td><td>{m.fp}</td><td>{m.fn}</td><td>{m.tn}</td></tr>)}</tbody></table></div><p className="footnote">Data: <a href="https://github.com/logpai/loghub/tree/master/BGL" target="_blank" rel="noreferrer">LogHub BGL</a> · <a href="https://arxiv.org/abs/2008.06448" target="_blank" rel="noreferrer">research paper</a> · SHA-256 verified against pinned sample. No raw log text or fitted weights are served.</p></article>
  </div>
}

const auditNames={incident_created:'Incident group created',batch_ingested:'Fictional batch ingested',review_approved:'Draft approved',review_rejected:'Draft rejected',review_reopened:'Review reopened: new evidence'}
function Audit({events}){return <section><Heading tag="SESSION AUDIT" title="Decision activity" description="Session-local, in-memory record; not a durable production audit log."/><article className="panel audit-list">{[...events].reverse().map(e=><div className="audit-row" key={e.sequence}><span className="audit-index">{String(e.sequence).padStart(2,'0')}</span><div><strong>{auditNames[e.action]||e.action}</strong><p>{e.action==='batch_ingested'?e.target+' accepted records':'Group '+shortId(e.target)} · demo session owner</p></div><time dateTime={e.timestamp_utc}>{utc(e.timestamp_utc,true)}</time></div>)}{events.length===0&&<p className="empty">No activity yet.</p>}</article></section>}

function App(){
  const [view,setView]=useState('incident')
  const [data,setData]=useState(EMPTY), [token,setToken]=useState(null), [busy,setBusy]=useState(true)
  const [error,setError]=useState(''), [notice,setNotice]=useState('')
  const [filters,setFilters]=useState({status:'all',component:'all',severity:'all'})
  const [selected,setSelected]=useState(''), [confirmation,setConfirmation]=useState(null)
  const [bench,setBench]=useState({data:null,loading:true,error:''})
  const mounted=useRef(true)
  const latest=useRef(0)
  async function start(){
    const seq=++latest.current
    setBusy(true);setError('');setNotice('');setToken(null);setData(EMPTY);setConfirmation(null);setSelected('');setFilters({status:'all',component:'all',severity:'all'})
    try{
      // Explicit reset releases the prior demo state; an expired or lost
      // session may already be gone. Unloaded tabs still expire via TTL.
      if(token){try{await api.releaseSession(token)}catch{}}
      const s=await api.createSession(), d=await api.snapshot(s.session_token)
      if(mounted.current&&seq===latest.current){setToken(s.session_token);setData(d);setNotice('Fictional session ready.')}
    }catch(e){if(mounted.current&&seq===latest.current)setError(e.message)}
    finally{if(mounted.current&&seq===latest.current)setBusy(false)}
  }
  async function loadBenchmark(){
    setBench({data:null,loading:true,error:''})
    try{const b=await api.benchmark();if(mounted.current)setBench({data:b,loading:false,error:''})}
    catch(e){if(mounted.current)setBench({data:null,loading:false,error:e.message})}
  }
  useEffect(()=>{mounted.current=true;start();loadBenchmark();return()=>{mounted.current=false;latest.current++}},[])
  async function transact(action,success){
    if(!token||busy)return
    const seq=++latest.current
    setBusy(true);setError('');setNotice('');setConfirmation(null)
    try{
      const result=await action(token)
      const d=await api.snapshot(token)
      if(mounted.current&&seq===latest.current){setData(d);setNotice(success(result))}
    }catch(e){
      if(mounted.current&&seq===latest.current){setError(e.message);if(e.status===401){setToken(null);setData(EMPTY)}}
    }finally{if(mounted.current&&seq===latest.current)setBusy(false)}
  }
  const visible=filterIncidents(data.incidents,filters), incident=chooseIncident(visible,selected)
  function changeFilter(key,value){setFilters(f=>({...f,[key]:value}));setConfirmation(null)}
  const m=data.metrics
  return <div className="app">
    <a href="#main" className="skip-link">Skip to main content</a>
    <aside className="sidebar">
      <div className="brand"><span className="brand-mark" aria-hidden="true">✦</span><div>OpsGuard<span>AI</span><small>INCIDENT INTELLIGENCE</small></div></div>
      <div className="workspace"><span className="workspace-icon" aria-hidden="true">▣</span><div><strong>Demo workspace</strong><small>Fictional environment</small></div></div>
      <nav aria-label="Main navigation">{[['incident','◈','Investigations'],['timeline','≋','Event timeline'],['audit','☷','Review activity'],['research','▥','ML benchmark']].map(([id,icon,label])=><button key={id} aria-current={view===id?'page':undefined} className={view===id?'nav-active':''} onClick={()=>{setView(id);setConfirmation(null)}}><span aria-hidden="true">{icon}</span>{label}</button>)}</nav>
      <div className="sidebar-bottom"><span className="environment"><i/>Fictional data only</span><p>Isolated sessions · no real telemetry or infrastructure actions</p><small>OpsGuard AI / v0.4</small></div>
    </aside>
    <main id="main" className="main">
      <div className="topbar"><div><span className="breadcrumb">Operations / {view==='incident'?'Investigations':view==='timeline'?'Event timeline':view==='audit'?'Review activity':'ML benchmark'}</span><h1>Incident investigation</h1></div><div className="top-actions"><span className="demo-badge"><i/> DEMO MODE</span><button className="secondary" disabled={busy} onClick={start}>New session</button></div></div>
      <div className="notice-strip"><strong>Safe simulation</strong><span>Fictional data; records expire after one hour. No real systems are connected.</span></div>
      {error&&<div className="error-banner" role="alert">{error} <button className="secondary" disabled={busy} onClick={token?()=>transact(async()=>null,()=> 'Session refreshed.'):start}>{token?'Refresh':'Start session'}</button></div>}
      <div className="live" aria-live="polite" role="status">{busy?'Working on demo session…':notice}</div>
      {view==='research'?<Research {...bench} onRetry={loadBenchmark}/>:<>
      <div className="metrics"><Metric name="Events accepted" value={m?.accepted??'—'} detail="Fictional observations"/><Metric name="Incident groups" value={m?.incidents??'—'} detail="Component / 10-minute window"/><Metric name="Pending review" value={m?(m.review_status.pending??0):'—'} detail="Needs a human decision" accent="amber"/><Metric name="Duplicates" value={m?.duplicates??'—'} detail="Session-keyed deduplication"/><Metric name="Last ingest" value={m?m.last_ingestion_processing_ms.toFixed(2)+' ms':'—'} detail="Server processing only"/></div>
      {view==='incident'&&<section>
        <Heading tag="EVIDENCE-LED REVIEW" title="Investigation queue" description="Inspect suggested checks and make an explicit review decision."><button className="secondary" disabled={busy||!token} onClick={()=>transact(async()=>null,()=> 'Session refreshed.')}>↻ Refresh</button></Heading>
        <div className="investigation-grid">
          <article className="panel queue">
            <div className="panel-heading"><div className="row-between"><h3>Groups</h3><span className="count">{visible.length} of {data.incidents.length}</span></div><p>Prioritized by review status and severity</p></div>
            <div className="filters"><label>Status<select aria-label="Status" value={filters.status} onChange={e=>changeFilter('status',e.target.value)}><option value="all">All statuses</option><option value="pending">Pending review</option><option value="approved">Approved</option><option value="rejected">Rejected</option></select></label><label>Component<select aria-label="Component" value={filters.component} onChange={e=>changeFilter('component',e.target.value)}><option value="all">All components</option>{COMPONENTS.map(c=><option key={c}>{c}</option>)}</select></label><label>Severity<select aria-label="Severity" value={filters.severity} onChange={e=>changeFilter('severity',e.target.value)}><option value="all">All severities</option>{LEVELS.map(l=><option key={l}>{l}</option>)}</select></label></div>
            <div className="queue-items">{visible.map(i=><button key={i.incident_id} aria-pressed={i===incident} className={'queue-item '+(i===incident?'active':'')} onClick={()=>{setSelected(i.incident_id);setConfirmation(null)}}><div className="row-between"><strong>{i.component}</strong><Sev severity={i.severity}/></div><p>{utc(i.window_start)} · {i.event_count} {i.event_count===1?'event':'events'}</p><Status value={i.review_status}/></button>)}{!visible.length&&<p className="empty">{busy?'Loading groups…':'No matching groups.'}</p>}</div>
            <div className="preset"><span className="kicker">TRY THE WORKFLOW</span><h4>Simulated incoming evidence</h4><p>Only fixed, original examples. Adding evidence to a reviewed group reopens its review; repeating the same batch deduplicates it.</p><button disabled={busy||!token} className="secondary" onClick={()=>transact(t=>api.ingest(t,PRESETS.payment),r=>r.accepted+' accepted, '+r.duplicates+' duplicates.')}>+ Payment escalation</button><button disabled={busy||!token} className="secondary" onClick={()=>transact(t=>api.ingest(t,PRESETS.database),r=>r.accepted+' accepted, '+r.duplicates+' duplicates.')}>+ Database pressure</button></div>
          </article>
          <IncidentPanel item={incident} busy={busy||!token} confirmation={confirmation} setConfirmation={setConfirmation} onReview={(id,decision,evidenceVersion)=>transact(t=>api.review(t,id,decision,evidenceVersion),()=> 'Draft '+(decision==='approve'?'approved.':'rejected.')+' Review recorded; no action executed.')}/>
        </div>
      </section>}
      {view==='timeline'&&<section><Heading tag="FICTIONAL TELEMETRY" title="Event timeline" description="Sanitized indicator categories. Original message text is discarded."/><article className="panel"><EventRows events={timeline(data.events)} all/></article></section>}
      {view==='audit'&&<Audit events={data.audit}/>}
      </>}
      <footer>OpsGuard AI · Portfolio research prototype <span>Not a production monitoring or incident-response service</span></footer>
    </main>
  </div>
}
createRoot(document.getElementById('root')).render(<App/>)
