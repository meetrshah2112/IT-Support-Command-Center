const $ = id => document.getElementById(id);
const users = ['amit.s','neha.r','rahul.m','sana.k','vikram.p','divya.n','arjun.t'];
users.forEach(u => $('user').add(new Option(u,u)));

const pageMeta = {
  overview: {title:'IT Support Command Center', kicker:'OVERVIEW', description:'Monitor employee requests and support decisions.'},
  conversations: {title:'Conversations', kicker:'CONVERSATIONS', description:'Review employee messages, AI decisions and supporting evidence.'},
  tickets: {title:'Tickets', kicker:'TICKETS', description:'Track ticket IDs, ownership, priority and support status.'}
};
function showPage(name, updateHash=true) {
  if (!pageMeta[name]) name = 'overview';
  document.querySelectorAll('[data-page-view]').forEach(view => {
    const active = view.dataset.pageView === name;
    view.hidden = !active;
    view.classList.toggle('active', active);
  });
  document.querySelectorAll('.nav-link').forEach(link => {
    const active = link.dataset.page === name;
    link.classList.toggle('active', active);
    if (active) link.setAttribute('aria-current','page'); else link.removeAttribute('aria-current');
  });
  $('page-title').textContent = pageMeta[name].title;
  $('page-kicker').textContent = pageMeta[name].kicker;
  $('page-description').textContent = pageMeta[name].description;
  if (updateHash && location.hash !== `#${name}`) history.pushState({page:name},'',`#${name}`);
  window.scrollTo({top:0,behavior:'smooth'});
}
document.querySelectorAll('.nav-link').forEach(link => link.addEventListener('click', event => {
  event.preventDefault(); showPage(link.dataset.page);
}));
window.addEventListener('popstate', () => showPage(location.hash.slice(1) || 'overview', false));
showPage(location.hash.slice(1) || 'overview', false);

function addMessage(text, who) {
  const el = document.createElement('div'); el.className = `bubble ${who}`; el.textContent = text;
  $('messages').appendChild(el); $('messages').scrollTop = $('messages').scrollHeight;
}
function renderDecision(d) {
  $('decision').replaceChildren();
  const items = [
    ['Conversation', `#${d.conversation_id}`], ['Outcome', d.outcome], ['Category', d.category],
    ['Priority', d.priority], ['Knowledge article', d.article_id || 'None'],
    ['Ticket', d.ticket_id || (d.outcome === 'TICKET_PENDING' ? 'Pending reconciliation' : 'Not required')],
    ['Confidence', `${Math.round((d.confidence || 0)*100)}%`], ['Reason', d.why],
    ['LLM / answer mode', d.trace?.answer_mode || d.trace?.classifier || 'Deterministic fallback'],
  ];
  items.forEach(([key,value]) => {
    const item = document.createElement('div'); item.className = 'decision-item';
    const label = document.createElement('b'); label.textContent = key;
    const content = document.createElement('strong'); content.textContent = value ?? '—';
    item.append(label,content); $('decision').append(item);
  });
}
function makeCell(row, value, className='') {
  const td = document.createElement('td'); td.textContent = value ?? '—';
  if (className) td.className = className; row.append(td); return td;
}
function makePill(value) {
  const pill = document.createElement('span'); pill.className = `pill ${String(value||'').replace(/[^A-Za-z0-9_-]/g,'_')}`;
  pill.textContent = value || '—'; return pill;
}
function displayTime(value) {
  if (!value) return '—';
  const date = new Date(`${value.replace(' ','T')}Z`);
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString();
}
function renderConversations(rows) {
  const target=$('conversations-history'); target.replaceChildren();
  if (!rows.length) {
    const tr=document.createElement('tr'); makeCell(tr,'No conversations have been recorded yet.','empty').colSpan=9; target.append(tr);
    return;
  }
  rows.forEach(item => {
    const tr=document.createElement('tr');
    [item.id,displayTime(item.created_at),item.user_id,item.message,item.category,item.priority].forEach(v=>makeCell(tr,v));
    const outcomeCell=document.createElement('td'); outcomeCell.append(makePill(item.outcome)); tr.append(outcomeCell);
    makeCell(tr,item.article_id || '—');
    makeCell(tr,item.ticket_id || (item.outcome==='TICKET_PENDING'?'Pending':'—'));
    target.append(tr);
  });
}
function renderTickets(tickets) {
  const body=$('tickets-history'); body.replaceChildren();
  if (!tickets.length) {
    const tr=document.createElement('tr'); makeCell(tr,'No tickets have been created yet.','empty').colSpan=6; body.append(tr);
  } else tickets.forEach(ticket=>{
    const tr=document.createElement('tr');
    makeCell(tr,ticket.ticket_id); makeCell(tr,ticket.user_id); makeCell(tr,ticket.category); 
    const priority=makeCell(tr,''); priority.append(makePill(ticket.priority));
    makeCell(tr,ticket.summary); const status=makeCell(tr,''); status.append(makePill(ticket.status)); body.append(tr);
  });
  $('ticket-count').textContent=tickets.length;
  $('ticket-open').textContent=tickets.filter(t=>String(t.status).toLowerCase()==='open').length;
  $('ticket-urgent').textContent=tickets.filter(t=>['high','critical'].includes(String(t.priority).toLowerCase())).length;
  $('ticket-employees').textContent=new Set(tickets.map(t=>t.user_id).filter(Boolean)).size;
}
function renderOutbox(items) {
  const body=$('outbox-history'); body.replaceChildren();
  if (!items.length) {
    const tr=document.createElement('tr'); makeCell(tr,'No outbox records.','empty').colSpan=7; body.append(tr);
  } else items.forEach(item=>{
    const tr=document.createElement('tr');
    [displayTime(item.created_at),item.user_id,item.category,item.priority].forEach(v=>makeCell(tr,v));
    const status=makeCell(tr,''); status.append(makePill(item.status));
    makeCell(tr,item.ticket_id || '—'); makeCell(tr,item.attempts ?? 0); body.append(tr);
  });
  const pending=items.filter(item=>item.status==='PENDING').length;
  if (!$('outbox-action-status').textContent.trim()) {
    $('outbox-action-status').textContent=pending ? `${pending} ticket request(s) awaiting retry.` : 'No pending ticket requests. Recent completed requests are shown below.';
  }
  $('retry-outbox').disabled=pending===0;
}

$('chat-form').addEventListener('submit', async event => {
  event.preventDefault(); const message=$('message').value.trim(); if (!message) return;
  const button=$('send-button'); button.disabled=true; button.textContent='Processing…';
  addMessage(message,'user'); $('message').value='';
  try {
    const response=await fetch('/api/chat',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({user_id:$('user').value,message})});
    const data=await response.json(); if(!response.ok) throw new Error(data.detail||'Request failed');
    addMessage(data.answer,'bot'); renderDecision(data); await refresh();
  } catch(error) { addMessage(`Unable to process request: ${error.message}`,'error'); }
  finally { button.disabled=false; button.textContent='Send ↗'; $('message').focus(); }
});

async function refresh() {
  try {
    const response=await fetch('/api/dashboard'); if(!response.ok) throw new Error('Dashboard request failed');
    const data=await response.json(); const metrics=data.metrics||{}; const l4=data.l4_metrics||{};
    $('deflection-rate').textContent=`${Math.round((l4.deflection_rate||0)*100)}%`;
    $('avg-latency').textContent=`${Math.round(l4.avg_latency_ms||0)} ms`;
    $('estimated-tokens').textContent=(l4.estimated_tokens||0).toLocaleString();
    $('estimated-cost').textContent=`$${Number(l4.estimated_cost||0).toFixed(4)}`;
    const sentiment=l4.sentiment||{};
    $('sentiment-trend').textContent=`Positive ${sentiment.positive||0} · Neutral ${sentiment.neutral||0} · Negative ${sentiment.negative||0}`;
    $('usage-by-user').replaceChildren();
    (l4.usage_by_user||[]).forEach(user=>{const el=document.createElement('div');el.className='alert-item';el.textContent=`${user.user_id}: ${user.tokens} tokens · $${Number(user.estimated_cost||0).toFixed(4)}`;$('usage-by-user').append(el);});
    if(!(l4.usage_by_user||[]).length)$('usage-by-user').textContent='No usage recorded.';
    $('total').textContent=metrics.total||0; $('answered').textContent=metrics.answered||0; $('tickets').textContent=metrics.tickets||0;
    $('refusals').textContent=metrics.refusals||0; $('secrets').textContent=metrics.secrets_masked||0; $('injections').textContent=metrics.injection_attempts||0;
    $('cache-hits').textContent=metrics.cache_hits||0; $('flagged-count').textContent=(data.flagged_articles||[]).length;
    const alerts=[...(data.security_events||[]).map(e=>({title:e.event_type.replaceAll('_',' '),detail:e.detail,time:e.created_at})),...(data.flagged_articles||[]).map(a=>({title:`${a.id} flagged: ${a.title}`,detail:`${a.quarantined_sentences.length} unsafe sentence(s) quarantined`,time:'KB scan'}))];
    $('security-alerts').replaceChildren(); if(!alerts.length)$('security-alerts').textContent='No security alerts.';
    alerts.slice(0,12).forEach(alert=>{const item=document.createElement('div');item.className='alert-item';const title=document.createElement('b');title.textContent=alert.title;const detail=document.createElement('span');detail.textContent=alert.detail;const time=document.createElement('small');time.textContent=alert.time;item.append(title,detail,time);$('security-alerts').append(item);});
    const conversations=data.conversations||[]; renderConversations(conversations); renderTickets(data.tickets||[]); renderOutbox(data.outbox||[]);
    $('conversation-count').textContent=conversations.length;
    $('conversation-answered').textContent=conversations.filter(c=>['ANSWERED','PARTIAL'].includes(c.outcome)).length;
    $('conversation-escalated').textContent=conversations.filter(c=>['TICKET_RAISED','DUPLICATE_LINKED','TICKET_PENDING'].includes(c.outcome)).length;
    $('conversation-refused').textContent=conversations.filter(c=>c.outcome==='REFUSED').length;
    return data;
  } catch(error) { $('dashboard-status').textContent=error.message; throw error; }
}

async function refreshAudit() {
  try {
    const response=await fetch('/api/audit'); if(!response.ok)throw new Error('Audit request failed');
    const data=await response.json(); $('audit-history').replaceChildren();
    if(!data.audit_log.length){const tr=document.createElement('tr');makeCell(tr,'No overrides recorded.').colSpan=7;$('audit-history').append(tr);return;}
    data.audit_log.forEach(item=>{const tr=document.createElement('tr');[displayTime(item.created_at),item.actor,item.conversation_id,item.field,item.old_value,item.new_value,item.reason].forEach((v,i)=>makeCell(tr,v,i===6?'audit-reason':''));$('audit-history').append(tr);});
  } catch(error){$('override-status').textContent=error.message;}
}
$('refresh').addEventListener('click',()=>refresh().catch(()=>{}));
$('conversations-refresh').addEventListener('click',()=>refresh().catch(()=>{}));
$('tickets-refresh').addEventListener('click',()=>refresh().catch(()=>{}));
$('override-form').addEventListener('submit',async event=>{
  event.preventDefault(); const payload={actor:$('override-actor').value,field:$('override-field').value,value:$('override-value').value,reason:$('override-reason').value};
  try{const response=await fetch(`/api/conversations/${$('override-conversation').value}/override`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});const data=await response.json();if(!response.ok)throw new Error(data.detail||'Override failed');$('override-status').textContent=`Override recorded in audit entry #${data.audit_id}. Original decision was not changed.`;$('override-reason').value='';await refreshAudit();}
  catch(error){$('override-status').textContent=error.message;}
});
$('audit-refresh').addEventListener('click',refreshAudit);
$('retry-outbox').addEventListener('click',async()=>{
  const button=$('retry-outbox');button.disabled=true;$('outbox-action-status').textContent='Retrying pending requests…';
  try{
    const response=await fetch('/api/outbox/retry',{method:'POST'});const data=await response.json();if(!response.ok)throw new Error(data.detail||'Retry failed');
    const completed=data.completed_ticket_ids||[];
    await refresh();
    $('outbox-action-status').textContent=completed.length?`Successfully reconciled ${completed.length} request(s). Ticket ID(s): ${completed.join(', ')}. Completed records remain listed below.`:'Retry finished. No pending requests were completed; check the outbox status below.';
  }catch(error){$('outbox-action-status').textContent=`Retry failed: ${error.message}`;}
  finally{const pending=Array.from(document.querySelectorAll('#outbox-history tr')).some(row=>row.textContent.includes('PENDING'));button.disabled=!pending;}
});

refresh().catch(()=>{}); refreshAudit();
