'use strict';
const $ = id => document.getElementById(id);
const esc = x => String(x ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const pretty = x => String(x).replaceAll('_', ' ').toLowerCase();
let selected = null, generation = 0, queue = [], observations = [], report = null;
async function api(url, options = {}) {
  const controller = new AbortController(), timer = setTimeout(() => controller.abort(), 120000);
  try {
    const r = await fetch(url, {...options, signal: controller.signal});
    if (!r.ok) throw Error('Request failed (' + r.status + '). Please retry.');
    return await r.json();
  } catch (e) {
    if (e.name === 'AbortError') throw Error('Request timed out. Check the server and retry.');
    throw e;
  } finally { clearTimeout(timer); }
}
function resetResult() {
  report = null;
  $('review-state').textContent = 'AWAITING REVIEW';
  $('review-state').className = 'tag';
  $('result').className = 'empty';
  $('result').textContent = 'Run a review to inspect grounded excerpts, source citations and verification decisions.';
  $('review-panel').setAttribute('aria-busy', 'false');
}
function renderQueue() {
  const filtered = queue.filter(a => !$('patient').value || a.patient === $('patient').value);
  $('queue-count').textContent = filtered.length;
  $('alerts').innerHTML = filtered.length ? '' : '<p class="muted">No simulated alerts for this patient.</p>';
  for (const item of filtered) {
    const b = document.createElement('button'); b.className = 'alert';
    b.setAttribute('aria-pressed', String(selected?.id === item.id));
    b.innerHTML = '<strong>' + esc(item.label) + '</strong><small>' + esc(item.patient) + ' · ' + esc(item.id) + '</small>';
    b.onclick = () => selectAlert(item);
    $('alerts').append(b);
  }
}
async function loadFacility() {
  const g = ++generation, facility = $('facility').value;
  selected = null; observations = []; queue = [];
  $('run').disabled = true; resetResult();
  $('patient-title').textContent = 'Select a simulated alert'; $('alert-info').textContent = 'Loading workspace…';
  $('history').replaceChildren(); $('metric').replaceChildren(); $('chart').textContent = 'No alert selected.';
  $('alerts').textContent = 'Loading alerts…'; $('audit-list').textContent = 'Loading audit history…';
  try {
    const [alerts, patients] = await Promise.all([api('/api/facilities/' + facility + '/alerts'), api('/api/facilities/' + facility + '/patients')]);
    if (g !== generation) return;
    queue = alerts;
    $('patient').innerHTML = '<option value="">All synthetic patients</option>' + patients.map(p => '<option value="'+esc(p.id)+'">'+esc(p.name)+'</option>').join('');
    renderQueue(); $('alert-info').textContent = 'Select an alert from the queue.';
    await loadAudit();
  } catch (e) { if (g === generation) { $('alerts').textContent = e.message; $('alert-info').textContent = 'Workspace unavailable. Change facility or refresh to retry.'; } }
}
async function selectAlert(item) {
  const g = ++generation; selected = item; resetResult(); renderQueue();
  $('run').disabled = true; $('patient-title').textContent = 'Synthetic resident ' + item.patient;
  $('alert-info').textContent = item.label + ' · ' + item.id + ' · Alert time ' + item.timestamp;
  $('chart').textContent = 'Loading source observations…'; $('history').replaceChildren(); $('metric').replaceChildren();
  try {
    const result = await api('/api/ehr/' + item.facility + '/patients/' + item.patient + '/records');
    if (g !== generation) return;
    // Recreate the chart as-of the selected alert; no synthetic interpolation or future data.
    const records = result.records.filter(r => Date.parse(r.timestamp) <= Date.parse(item.timestamp));
    observations = records.filter(r => r.category === 'Observation' && Number.isFinite(Number(r.value)));
    $('history').innerHTML = records.filter(r => r.category === 'History').map(r => '<p class="context-history">'+esc(r.text)+' <small>['+esc(r.id)+']</small></p>').join('');
    const metrics = [...new Set(observations.map(r => r.observation_key))];
    $('metric').innerHTML = metrics.map(m => '<option value="'+esc(m)+'">'+esc(pretty(m))+'</option>').join('');
    drawChart();
  } catch(e) { if (g === generation) $('chart').textContent = e.message; }
  finally { if (g === generation) $('run').disabled = false; }
}
function drawChart() {
  const records = observations.filter(r => r.observation_key === $('metric').value).sort((a,b) => Date.parse(a.timestamp) - Date.parse(b.timestamp));
  if (!records.length) { $('chart').innerHTML = '<div class="empty">No recorded observations available before this alert.</div>'; return; }
  const values = records.map(r => Number(r.value)), times = records.map(r => Date.parse(r.timestamp));
  const min = Math.min(...values), max = Math.max(...values), pad = Math.max((max-min)*.25, 1);
  const low = min-pad, high = max+pad, t0 = times[0], dt = times[times.length-1]-t0;
  const x = t => dt ? 54+(t-t0)/dt*606 : 357;
  const y = v => 155-(v-low)/(high-low)*125;
  let svg = '<svg viewBox="0 0 710 200" role="img" aria-label="Recorded '+esc(pretty($('metric').value))+' observations. Exact data in table below.">';
  [0,.5,1].forEach(f => { const yy = 30+125*f; svg += '<line x1="54" x2="665" y1="'+yy+'" y2="'+yy+'" stroke="#e6eeee"/><text x="42" y="'+(yy+4)+'" text-anchor="end" fill="#71868a" font-size="10">'+(high-(high-low)*f).toFixed(1)+'</text>'; });
  // Scatter points only: no invented intermediate measurements.
  records.forEach(r => { const xx = x(Date.parse(r.timestamp)), yy = y(Number(r.value)); svg += '<circle cx="'+xx+'" cy="'+yy+'" r="5" fill="#168879"><title>'+esc(r.id+' · '+r.value+' '+r.unit+' · '+r.timestamp)+'</title></circle><text x="'+xx+'" y="'+(yy-11)+'" text-anchor="middle" font-size="11" fill="#176f64">'+esc(r.value)+'</text>'; });
  svg += '<text x="54" y="184" font-size="10" fill="#71868a">'+esc(records[0].timestamp.replace('T',' ').replace('Z',' UTC'))+'</text><text x="665" y="184" text-anchor="end" font-size="10" fill="#71868a">'+esc(records[records.length-1].timestamp.replace('T',' ').replace('Z',' UTC'))+'</text></svg>';
  $('chart').innerHTML = '<div class="chart-wrap">'+svg+'</div><p class="muted">'+esc(records[0].unit)+' · '+records.length+' source observations · UTC · points are recorded values</p><details><summary>Inspect chart source values</summary><div class="chart-table">'+records.map(r=>'<div>'+esc(r.id+' · '+r.timestamp+' · '+r.value+' '+r.unit)+'</div>').join('')+'</div></details>';
}
function showReport(r) {
  $('review-panel').setAttribute('aria-busy', 'false');
  report = r; $('result').className = '';
  $('review-state').textContent = r.flags.length ? 'DATA QUALITY REVIEW' : 'READY FOR HUMAN REVIEW';
  $('review-state').className = 'tag' + (r.flags.length ? ' warn' : '');
  const mode = r.mode === 'llm' ? 'LIVE LLM · source verified' : 'DETERMINISTIC · no live LLM result';
  $('result').innerHTML = '<p class="muted">'+esc(mode)+'</p>'+(r.notice?'<p class="notice">'+esc(r.notice)+'</p>':'')+
    '<div class="stats">'+[[r.evidence.length,'SOURCE RECORDS'],[r.summary.length,'GROUNDED EXCERPTS'],[r.rejected_claims,'REJECTED CLAIMS'],[r.latency_ms.toFixed(1)+' ms','WORKFLOW LATENCY']].map(s=>'<div class="stat"><strong>'+esc(s[0])+'</strong><small>'+esc(s[1])+'</small></div>').join('')+'</div>'+
    r.flags.map(f=>'<div class="flag">'+esc(pretty(f))+'</div>').join('')+
    '<p class="muted">The summary uses exact source excerpts. Missing and uncertain information is flagged above; retained sources can still contain errors.</p>'+
    (r.summary.length ? r.summary.map(c=>'<article class="claim"><p>'+esc(c.text)+'</p><a class="citation" href="#source-'+esc(c.source_id)+'">'+esc(c.source_id)+' ↗</a><small>'+esc(c.timestamp)+' · '+esc(pretty(c.origin))+'</small></article>').join('') : '<div class="empty">No usable evidence to summarize. Review missing records and quality warnings.</div>')+
    '<div class="two-col"><div><h3>Verification decisions</h3><p class="muted">'+esc(r.verification_scope)+'</p><p class="muted">'+r.restored_sources+' omitted sources retained for inspection. Restored records are not accepted AI claims.</p>'+
    (r.rejected_details.length ? r.rejected_details.map(c=>'<div class="rejected">REJECTED · '+esc(c.source_id || 'malformed claim')+'<br>'+esc(pretty(c.reason))+'</div>').join('') : '<span class="tag">NO UNSUPPORTED CLAIMS FOUND</span>')+'</div><div><h3>Agent execution timeline</h3>'+r.timeline.map(t=>'<div class="step"><span>'+esc(t.agent)+'</span><strong>'+t.latency_ms.toFixed(1)+' ms</strong><small>'+esc(pretty(t.kind))+' · '+esc(t.status)+' · '+esc(t.detail)+'</small></div>').join('')+'</div></div>'+
    '<div class="review-box"><strong>Human review: <span id="human-state">'+esc(pretty(r.human_review_status))+'</span></strong><p class="muted">Acknowledgment records a demo workflow action; it does not approve clinical care. Freshness policy: '+r.freshness_hours+' hours relative to the alert.</p><div class="review-actions"><button id="acknowledge">Acknowledge review</button><button class="secondary" id="follow-up">Needs follow-up</button></div><p class="muted" id="decision-message"></p></div>'+
    '<details open><summary>Original source records ('+r.evidence.length+')</summary>'+r.evidence.map(e=>'<article class="source" id="source-'+esc(e.id)+'"><strong>'+esc(e.id)+' · '+esc(e.category)+'</strong><p class="muted">'+esc(e.patient)+' · '+esc(e.facility)+' · '+esc(e.timestamp)+'</p><pre>'+esc(JSON.stringify(e,null,2))+'</pre></article>').join('')+'</details><p class="muted">Audit run '+esc(r.run_id)+'</p>';
  $('acknowledge').onclick=()=>saveDecision('acknowledged'); $('follow-up').onclick=()=>saveDecision('needs_follow_up');
}
async function saveDecision(decision) {
  if (!report) return;
  const r=report, g=generation;
  $('acknowledge').disabled=true; $('follow-up').disabled=true;
  try {
    const saved=await api('/api/facilities/'+r.alert.facility+'/reports/'+r.run_id+'/decision', {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({decision})});
    if(g!==generation || report?.run_id!==r.run_id)return;
    report.human_review_status=saved.human_review_status; $('human-state').textContent=pretty(saved.human_review_status);
    $('decision-message').textContent='Review event saved at '+saved.created_at; await loadAudit();
  }catch(e){if(g===generation && report?.run_id===r.run_id)$('decision-message').textContent=e.message;}
  finally{if(g===generation && report?.run_id===r.run_id){$('acknowledge').disabled=false;$('follow-up').disabled=false;}}
}
async function loadAudit() {
  const facility=$('facility').value;
  try {
    const rows=await api('/api/facilities/'+facility+'/audit');
    if(facility!==$('facility').value)return;
    $('audit-list').innerHTML=rows.length ? rows.map(r=>'<div class="audit-row"><div><strong>'+esc(r.alert_id)+' · '+esc(r.patient)+'</strong><br>'+esc(r.created_at)+' · '+esc(r.mode)+' · '+esc(pretty(r.human_review_status))+'</div><button class="secondary compact" data-run="'+esc(r.run_id)+'">Inspect run</button></div>').join('') : 'No reviews yet. Run an evidence review to begin the audit history.';
    $('audit-list').querySelectorAll('[data-run]').forEach(b=>b.onclick=async()=>{const g=++generation;$('run').disabled=true;try{const r=await api('/api/facilities/'+facility+'/reports/'+encodeURIComponent(b.dataset.run));if(g!==generation)return;selected=r.alert;renderQueue();$('patient-title').textContent='Synthetic resident '+r.alert.patient;$('alert-info').textContent=r.alert.label+' · '+r.alert.id+' · '+r.alert.timestamp;observations=[];$('history').replaceChildren();$('metric').replaceChildren();$('chart').textContent='Saved run. Select its alert in the queue to load patient charts.';showReport(r);$('review-panel').scrollIntoView({behavior:'smooth'});}catch(e){if(g===generation)$('audit-list').textContent=e.message;}finally{if(g===generation)$('run').disabled=!selected;}});
  }catch(e){if(facility===$('facility').value)$('audit-list').textContent=e.message;}
}
$('facility').onchange=loadFacility;
$('patient').onchange=()=>{generation++;selected=null;observations=[];resetResult();$('run').disabled=true;$('patient-title').textContent='Select a simulated alert';$('alert-info').textContent='Choose an alert for the selected patient.';$('history').replaceChildren();$('metric').replaceChildren();$('chart').textContent='No alert selected.';renderQueue();};
$('metric').onchange=drawChart;$('refresh-audit').onclick=loadAudit;
$('run').onclick=async()=>{
  if(!selected)return;
  const item=selected,g=++generation;$('run').disabled=true;$('review-panel').setAttribute('aria-busy','true');
  $('result').className='empty';$('result').textContent='Retrieving evidence, checking source quality and verifying proposed claims…';
  try{const r=await api('/api/facilities/'+item.facility+'/alerts/'+item.id+'/review?mode='+$('mode').value+'&demo_unsupported='+$('challenge').checked,{method:'POST'});if(g===generation){showReport(r);await loadAudit();}}
  catch(e){if(g===generation){$('result').className='error';$('result').textContent=e.message;}}
  finally{if(g===generation){$('run').disabled=false;$('review-panel').setAttribute('aria-busy','false');}}
};
api('/api/config').then(c=>{$('asof').textContent='Fixture date '+c.synthetic_as_of.slice(0,10);$('llm-config').textContent=c.llm_configured?'Provider configured · '+c.model:'No key configured · LLM requests use deterministic fallback';}).catch(()=>{$('llm-config').textContent='Provider configuration unavailable.';});
loadFacility();
