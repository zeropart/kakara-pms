/* Kakara VHP PMS — client. Same screens and behaviour as the mockup, backed by the API. */
(function(){
'use strict';
const TKEY='pdms-theme';
const $=(s,r)=>(r||document).querySelector(s);
const esc=s=>String(s==null?'':s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const pad2=n=>String(n).padStart(2,'0');
const MON=['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
const DOW=['Sun','Mon','Tue','Wed','Thu','Fri','Sat'];
const fmt=s=>{if(!s)return '';const [y,m,d]=s.split('-');return `${+d} ${MON[+m-1]} ${y}`};
const fmtLong=s=>{const [y,m,d]=s.split('-');const dt=new Date(+y,+m-1,+d);return `${DOW[dt.getDay()]}, ${+d} ${MON[+m-1]} ${y}`};
const STATUS={waiting:'Waiting',with_doctor:'With doctor',prescribed:'Ready to print',printed:'Printed'};
const SEX={M:'Male',F:'Female',O:'Other'};
const INV=['CBC','RBS','FBS','HbA1c','Lipid profile','Serum creatinine','SGPT','TSH','Urine R/E','ECG','Chest X-ray PA','USG whole abdomen'];
const FREQ=['1+0+0','1+0+1','1+1+1','0+0+1','0+1+0','1+1+1+1','SOS'];
const TIMING=['After meal','Before meal','With meal','At bedtime'];
const DAYS=['5','7','14','30','60','90','Continue'];
const daysBn=d=>d==='Continue'?'চলবে':(d?bnNum(d)+' দিন':'');
const FOLLOW=['7 days','14 days','1 month','3 months','If needed','None'];
const GRADE=['Absent','Mild','Moderate','Severe'];
const LOGO='/static/logo.png';
const formAbbr=f=>{const x=(f||'').toLowerCase();
  if(/tablet/.test(x))return 'Tab.';if(/capsule/.test(x)&&!/inhal/.test(x))return 'Cap.';if(/^syrup/.test(x))return 'Syp.';
  if(/powder for suspension|suspension/.test(x)&&!/ophthalmic|nasal/.test(x))return 'Susp.';if(/inhaler|inhalation/.test(x))return 'Inhaler';
  if(/ophthalmic solution|eye drops/.test(x))return 'Eye drops';if(/ophthalmic ointment/.test(x))return 'Eye oint.';if(/ophthalmic/.test(x))return 'Eye';
  if(/drops/.test(x))return 'Drops';if(/injection|infusion/.test(x))return 'Inj.';if(/ointment/.test(x))return 'Oint.';if(/cream/.test(x))return 'Cream';
  if(/oral solution|solution/.test(x))return 'Soln.';if(/powder/.test(x))return 'Powder';if(/suppository/.test(x))return 'Supp.';if(/nasal/.test(x))return 'Nasal';
  if(/gel/.test(x))return 'Gel';if(/lotion/.test(x))return 'Lotion';if(/sachet/.test(x))return 'Sachet';return f||''};
const bnNum=s=>String(s).replace(/\d/g,d=>'০১২৩৪৫৬৭৮৯'[d]);
const TIMING_BN={'After meal':'খাবারের পরে','Before meal':'খাবারের আগে','With meal':'খাবারের সাথে','At bedtime':'ঘুমানোর আগে'};
const FOLLOW_BN={'7 days':'৭ দিন পর','14 days':'১৪ দিন পর','1 month':'১ মাস পর','3 months':'৩ মাস পর','If needed':'প্রয়োজনে','None':'প্রয়োজন নেই'};
const bnFreq=f=>f==='SOS'?'প্রয়োজনে':(/^[\d+\s]+$/.test(f)?bnNum(f):f);
const bnFollow=f=>FOLLOW_BN[f]||f;
const CHECKS=[['anaemia','Anaemia','Absent',GRADE],['jaundice','Jaundice','Absent',GRADE],['dehydration','Dehydration','None',['None','Some','Severe']],['gland','Gland','Not palpable',['Not palpable','Palpable','Enlarged','Tender']],['oedema','Oedema','Absent',GRADE],['rr','Respiratory rate','16'],['lung','Lung','Clear'],['others','Others','']];
const YESNO=[['dm','DM'],['htn','HTN'],['arthritic','Arthritic complaints'],['skin','Skin problem']];
const blankChecks=()=>{const c={};CHECKS.forEach(([k,,d])=>c[k]=d);YESNO.forEach(([k])=>c[k]='No');return c};
const ROLE_VIEWS={assistant:['desk','records'],doctor:['doctor','records']};
const ROLE_TITLE={assistant:'Medical assistant',doctor:'Physician'};
const TITLES={desk:['Front desk','Check in patients, forward serials to the doctor, print prescriptions'],doctor:['Consultation','Patients forwarded by the front desk, in serial order'],records:['Visit records','Search every visit by date, name, phone or diagnosis']};
const ICONS={
  desk:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4" width="18" height="16" rx="3"/><path d="M3 10h18M8 15h4"/></svg>',
  doctor:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M6 4v6a6 6 0 0 0 12 0V4"/><path d="M12 16v2a3 3 0 0 0 6 0v-1"/><circle cx="18" cy="15" r="2"/></svg>',
  records:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>',
  sun:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg>',
  moon:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/></svg>'
};
const {EN,BN,HELP,HELP_BN}=window.I18N;

/* ---------- state ---------- */
let ME=null,session=null,view='desk',TODAY_DATE='',TODAY=[],todaySig='';
let ADVICE=[],ADVICE_MAP={},DRUG_TOTAL=0;
let deskCtx=null,docSel=null,docData=null,draft=null,padData=null,pollTimer=null;
const drugCache={};

/* ---------- i18n ---------- */
const hp=k=>`<button type="button" class="help" data-help="${k}" aria-expanded="false">?</button>`;
let lang='en';try{lang=localStorage.getItem('pdms-lang')==='bn'?'bn':'en'}catch(e){}
const _t=k=>lang==='bn'&&BN[k]!=null?BN[k]:(EN[k]!=null?EN[k]:k);
const _tf=(k,o)=>_t(k).replace(/\{(\w+)\}/g,(m,n)=>o[n]!=null?o[n]:m);
const st=s=>_t(STATUS[s]);
function applyLang(){
  document.documentElement.lang=lang;
  document.querySelectorAll('[data-i]').forEach(el=>el.textContent=_t(el.dataset.i));
  document.querySelectorAll('[data-ip]').forEach(el=>el.placeholder=_t(el.dataset.ip));
  document.querySelectorAll('[data-ih]').forEach(el=>el.innerHTML=_t(el.dataset.ih));
  document.querySelectorAll('[data-act="lang"]').forEach(b=>b.textContent=lang==='bn'?'English':'বাংলা');
  try{localStorage.setItem('pdms-lang',lang)}catch(e){}
}
function toggleLang(){lang=lang==='bn'?'en':'bn';applyLang();applyTheme(document.documentElement.getAttribute('data-theme')||'light');if(session){syncDraftFromDom();enterApp(view,true)}}
function applyTheme(t){
  document.documentElement.setAttribute('data-theme',t);
  try{localStorage.setItem(TKEY,t)}catch(e){}
  const html=t==='dark'?ICONS.sun+'<span>'+_t('Light mode')+'</span>':ICONS.moon+'<span>'+_t('Dark mode')+'</span>';
  document.querySelectorAll('[data-act="theme"]').forEach(b=>b.innerHTML=html);
}
function toggleTheme(){applyTheme(document.documentElement.getAttribute('data-theme')==='dark'?'light':'dark')}

/* ---------- API ---------- */
class ApiError extends Error{constructor(msg,status){super(msg);this.status=status}}
async function api(method,path,body){
  let r;
  try{r=await fetch(path,{method,credentials:'same-origin',headers:body!==undefined?{'Content-Type':'application/json'}:{},body:body!==undefined?JSON.stringify(body):undefined})}
  catch(e){throw new ApiError(_t('Could not reach the server. Check the connection and try again.'),0)}
  let j=null;try{j=await r.json()}catch(e){}
  if(r.status===401&&path!=='/api/login'&&path!=='/api/me'){if(session){toast(_t('Your session has ended. Sign in again.'));logout(true)}throw new ApiError(_t('Your session has ended. Sign in again.'),401)}
  if(!r.ok){
    let d=j&&j.detail;
    if(Array.isArray(d))d=d.map(x=>String(x.msg||'').replace(/^Value error, /,'')).join('; ');
    throw new ApiError(_t(d||('Error '+r.status)),r.status);
  }
  return j;
}
const today=()=>TODAY_DATE;
const rbsHigh=r=>r!==''&&r!=null&&!isNaN(+r)&&+r>=11.1;
const todayVisits=()=>TODAY.slice().sort((a,b)=>a.serial-b.serial);
const nextSerial=()=>todayVisits().reduce((m,v)=>Math.max(m,v.serial),0)+1;
const tv=id=>TODAY.find(v=>v.id===id);

function toast(msg){const t=document.createElement('div');t.className='toast';t.textContent=msg;$('#toasts').appendChild(t);setTimeout(()=>t.remove(),2800)}
function showErr(sel,msg){const el=$(sel);if(!el)return;el.textContent=msg;el.hidden=false}

async function refreshToday(force){
  try{
    const j=await api('GET','/api/today');
    const sig=JSON.stringify(j);
    if(!force&&sig===todaySig)return false;
    todaySig=sig;TODAY_DATE=j.today;TODAY=j.visits;return true;
  }catch(e){return false}
}
function startPolling(){stopPolling();pollTimer=setInterval(async()=>{if(document.hidden||!session)return;if(await refreshToday()){renderBoard();renderDesk();if(view==='doctor')renderDocQueue(true);if(view==='records')renderRecords()}},10000)}
function stopPolling(){if(pollTimer)clearInterval(pollTimer);pollTimer=null}

/* ---------- Auth ---------- */
async function login(u,p){
  $('#loginErr').hidden=true;
  try{
    const j=await api('POST','/api/login',{username:u.trim().toLowerCase(),password:p});
    if(j.user.role==='admin'){location.href='/admin';return}
    $('#l-user').value='';$('#l-pass').value='';
    await startSession(j,location.hash.slice(1));
    toast(_tf('Signed in as {name}',{name:j.user.display_name}));
  }catch(e){showErr('#loginErr',e.message)}
}
async function startSession(j,want){
  ME=j;session={username:j.user.username,role:j.user.role,name:j.user.display_name,title:ROLE_TITLE[j.user.role]||''};
  ADVICE=j.advice;ADVICE_MAP={};ADVICE.forEach(a=>ADVICE_MAP[a.k]=a);DRUG_TOTAL=j.drugs_total||0;TODAY_DATE=j.today;
  $('#vhpSide').textContent=j.settings.vhp_name;
  await refreshToday(true);
  enterApp(want);startPolling();
}
async function logout(silent){
  stopPolling();
  if(!silent){try{await api('POST','/api/logout')}catch(e){}}
  session=null;ME=null;deskCtx=null;docSel=null;docData=null;draft=null;closePad();closeDrawer();
  $('#app').hidden=true;$('#login').hidden=false;$('#l-user').focus();
}
function enterApp(want,keep){
  $('#login').hidden=true;$('#app').hidden=false;
  const views=ROLE_VIEWS[session.role];
  $('#roleTag').innerHTML=`${_t('Signed in as')}<b>${esc(_t(session.title))}</b>`;
  $('#avatar').textContent=session.name.replace(/^Dr\.\s*/,'').split(' ').filter(Boolean).map(w=>w[0]).slice(0,2).join('').toUpperCase();
  $('#userName').textContent=session.name;$('#userTitle').textContent=_t(session.title);
  $('#nav').innerHTML=views.map(v=>`<button type="button" data-view="${v}">${ICONS[v]}<span>${_t(TITLES[v][0])}</span></button>`).join('');
  renderLookup(true);renderDesk();
  setView(views.includes(want)?want:views[0],false,keep);
}
function setView(v,fromHash,keep){
  const views=ROLE_VIEWS[session.role];
  if(!views.includes(v))v=views[0];
  view=v;unpinTip();acHide();
  ['desk','doctor','records'].forEach(x=>{$('#view-'+x).hidden=x!==v});
  $('#nav').querySelectorAll('button').forEach(b=>{if(b.dataset.view===v)b.setAttribute('aria-current','page');else b.removeAttribute('aria-current')});
  $('#pageTitle').textContent=_t(TITLES[v][0]);$('#pageSub').textContent=_t(TITLES[v][1]);
  if(!fromHash&&location.hash!=='#'+v){try{history.replaceState(null,'','#'+v)}catch(e){location.hash=v}}
  renderBoard();
  if(v==='doctor'){if(keep&&docData)renderDocQueue(false,true);else renderDocQueue()}
  if(v==='records')renderRecords();
}

/* ---------- Board ---------- */
function renderBoard(){
  const b=$('#board');
  if(!session||view==='records'){b.hidden=true;return}
  b.hidden=false;
  const q=todayVisits();
  const now=q.find(v=>v.status==='with_doctor');
  const c={waiting:0,with_doctor:0,prescribed:0,printed:0};q.forEach(v=>c[v.status]++);
  let nxt,nxtLab;
  if(view==='desk'){nxt=q.find(v=>v.status==='waiting');nxtLab=_t('Next to call')}
  else{nxt=q.filter(v=>v.status==='with_doctor')[1];nxtLab=_t('Up next')}
  const serving=`<div class="serving">
    <div class="big"><div><div class="lab">${view==='desk'?_t('With doctor now'):_t('Now seeing')}${hp('board')}</div><div class="n">${now?pad2(now.serial):'--'}</div></div><div class="who">${now?esc(now.name):'<span class="lab">'+_t('No one yet')+'</span>'}</div></div>
    <div class="next"><div class="lab">${nxtLab}</div><div class="n2">${nxt?pad2(nxt.serial):'--'}</div><div class="lab">${nxt?esc(nxt.name):(view==='desk'?_t('Queue is clear'):_t('Nobody forwarded'))}</div></div>
  </div>`;
  const stat=(v,k)=>`<div class="stat"><div class="v">${v}</div><div class="k">${k}</div></div>`;
  const stats=view==='desk'
    ?`<div class="stats">${stat(c.waiting,_t('Waiting'))}${stat(c.with_doctor,_t('With doctor'))}${stat(c.prescribed,_t('Ready to print'))}${stat(c.printed,_t('Printed'))}${stat(pad2(nextSerial()),_t('Next serial'))}</div>`
    :`<div class="stats">${stat(c.with_doctor,_t('In your queue'))}${stat(c.prescribed+c.printed,_t('Completed today'))}${stat(c.waiting,_t('Waiting at desk'))}${stat(q.length,_t('Checked in today'))}</div>`;
  b.innerHTML=serving+stats;
}

/* ---------- Front desk ---------- */
function renderDesk(){
  if(!session||session.role!=='assistant')return;
  $('#deskDate').textContent=fmtLong(today());
  const q=todayVisits();
  const next=q.find(v=>v.status==='waiting');
  if(!q.length){$('#deskQueue').innerHTML='<li class="empty">'+_t('No patients yet today. Search a phone number to check in the first patient.')+'</li>';return}
  $('#deskQueue').innerHTML=q.map(v=>{
    const isNext=next&&next.id===v.id;let act='';
    if(v.status==='waiting')act=`<button class="btn sm${isNext?' primary':''}" type="button" data-act="forward" data-id="${v.id}">${_t('Forward to doctor')}</button>`;
    else if(v.status==='with_doctor')act=`<span class="meta">${_t('In consultation')}</span>`;
    else if(v.status==='prescribed')act=`<button class="btn sm primary" type="button" data-act="pad" data-id="${v.id}">${_t('Print preview')}</button>`;
    else act=`<button class="btn sm" type="button" data-act="pad" data-id="${v.id}">${_t('View')}</button>`;
    const edit=v.status==='waiting'?`<button class="btn sm ghost" type="button" data-act="editVisit" data-id="${v.id}">${_t('Edit')}</button>`:'';
    return `<li class="qrow ${v.status}${isNext?' next':''}"><span class="serial" aria-label="Serial ${v.serial}">${pad2(v.serial)}</span><div class="min0"><div class="nm">${esc(v.name)}</div><div class="meta row"><span class="num">${esc(v.phone)}</span><span>${esc(v.complaint)}</span></div></div><div class="qact"><span class="chip ${v.status}">${st(v.status)}</span><div class="frow">${edit}${act}</div></div></li>`;
  }).join('');
}
function renderLookup(keepValues){
  const box=$('#lookupResult');
  if(!deskCtx){box.innerHTML='';return}
  const plist=r=>`<ul class="plist" id="plist">${r.map(p=>`<li tabindex="0" role="button" data-pid="${p.id}"><div class="min0"><div class="nm">${esc(p.name)}</div><div class="meta">${esc(p.age)} / ${_t(SEX[p.sex])||esc(p.sex)} · <span class="num">${esc(p.code)}</span>${p.inQueue?` · <span class="chip ${p.inQueue.status}">${_t('Serial')} ${pad2(p.inQueue.serial)}</span>`:''}</div></div><div class="r"><div class="num">${p.phone?esc(p.phone):_t('No phone')}</div><div class="meta">${_t('Last visit')}: ${p.last_visit?fmt(p.last_visit):_t('Never')}</div></div></li>`).join('')}</ul>`;
  if(deskCtx.mode==='name'){
    const r=deskCtx.results;
    box.innerHTML=(r.length?`<div class="note info">${r.length===1?_tf('1 patient matches “{q}”. Pick to check in.',{q:esc(deskCtx.q)}):_tf('{n} patients match “{q}”. Pick one to check in.',{n:r.length,q:esc(deskCtx.q)})}</div>${plist(r)}`
      :`<div class="note warn">${_tf('No patient named “{q}”. Search by phone number to register a new patient, or register without a phone.',{q:esc(deskCtx.q)})}</div>`)
      +`<div class="actions"><button class="btn" type="button" data-act="newNoPhone">${_t('+ New patient without phone number')}</button></div>`;
    return;
  }
  if(deskCtx.mode==='family'){
    const r=deskCtx.patients;
    box.innerHTML=`<div class="note info">${_tf('{n} registered on {phone}. Pick the patient, or add another family member on this number.',{n:r.length===1?_t('1 patient'):_tf('{n} patients',{n:r.length}),phone:esc(deskCtx.phone)})}</div>${plist(r)}<div class="actions"><button class="btn" type="button" data-act="newOnPhone">${_t('+ New patient on this number')}</button></div>`;
    return;
  }
  const saved=keepValues?collectForm():null;
  const {phone,patient,inQueue}=deskCtx;const ev=deskCtx.editVisit||null;
  if(inQueue&&!ev){box.innerHTML=`<div class="note warn">${_tf("{name} is already in today's queue as serial {n} ({status}).",{name:esc(patient.name),n:pad2(inQueue.serial),status:st(inQueue.status)})}${inQueue.status==='waiting'?` <button class="btn sm" type="button" data-act="editVisit" data-id="${inQueue.id}">${_t('Edit')}</button>`:''}</div>`;return}
  const prev=deskCtx.prev||[];
  const note=ev?`<div class="note info">${_tf('Editing serial {n}. Changes are allowed until the patient is forwarded to the doctor.',{n:pad2(ev.serial)})}</div>`:patient
    ?`<div class="note ok">${_tf('Record found. {n} previous {v}{last}. Details are filled in; update anything that changed.',{n:prev.length,v:prev.length===1?_t('visit'):_t('visits'),last:prev.length?_tf(', last seen {date}',{date:fmt(prev[0].date)}):''})}</div>`
    :deskCtx.noPhone?`<div class="note info">${_t('Registering without a phone number. Type one in if the patient has one; it can be left blank.')}</div>`
    :`<div class="note info">${_tf(deskCtx.fam?'New family member on {phone}. Register the patient below.':'No record for {phone}. Register the patient below.',{phone:esc(phone)})}</div>`;
  const p=patient||{name:'',age:'',sex:'F',height_cm:'',weight_kg:'',history:'',guardian:''};
  const lastRbs=prev.find(v=>v.rbs);
  const val=(k,d)=>saved&&saved[k]!=null?saved[k]:d;
  box.innerHTML=note+`<form id="checkinForm" novalidate>
    <div class="sec first">${_t('Patient')}</div>
    <div class="grid g2" style="margin-top:0">
      <div class="field"><label for="f-name">${_t('Full name')}</label><input id="f-name" value="${esc(val('name',p.name||deskCtx.prefillName||''))}" autocomplete="off" maxlength="120"></div>
      <div class="field"><label for="f-phone">${_t('Phone')}</label><input id="f-phone" value="${esc(val('phone',phone))}" inputmode="tel" maxlength="20"${phone?' readonly':` placeholder="${_t('No phone')}"`}></div>
    </div>
    <div class="grid g4">
      <div class="field"><label for="f-age">${_t('Age (years)')}</label><input id="f-age" inputmode="numeric" value="${esc(val('age',p.age))}"></div>
      <div class="field"><label for="f-sex">${_t('Sex')}</label><select id="f-sex">${['F','M','O'].map(s=>`<option value="${s}"${val('sex',p.sex)===s?' selected':''}>${_t(SEX[s])}</option>`).join('')}</select></div>
      <div class="field"><label for="f-height">${_t('Height (cm)')}</label><input id="f-height" inputmode="decimal" value="${esc(val('height',p.height_cm==null?'':p.height_cm))}"></div>
      <div class="field"><label for="f-weight">${_t('Weight (kg)')}</label><input id="f-weight" inputmode="decimal" value="${esc(val('weight',p.weight_kg==null?'':p.weight_kg))}"></div>
    </div>
    <div class="field mt"><label for="f-guardian">${_t('Guardian (for a child)')}</label><input id="f-guardian" value="${esc(val('guardian',p.guardian||''))}" placeholder="${_t('e.g. Mother: Rahima Begum')}" autocomplete="off" maxlength="120"></div>
    <div class="field mt"><label for="f-history">${_t('Medical history')}${hp('history')}</label><textarea id="f-history" placeholder="${_t('Chronic illness, current medicines, allergies')}" maxlength="2000">${esc(val('history',p.history))}</textarea></div>
    <div class="sec">${_t("Today's visit")}</div>
    <div class="field"><label for="f-complaint">${_t('Chief complaint')}${hp('complaint')}</label><textarea id="f-complaint" placeholder="${_t('What brings the patient in today')}" maxlength="2000">${esc(val('complaint',ev?ev.complaint:''))}</textarea></div>
    <div class="grid g5">
      <div class="field"><label for="f-bp">${_t('BP (mmHg)')}</label><input id="f-bp" placeholder="120/80" value="${esc(val('bp',ev?ev.bp:''))}"></div>
      <div class="field"><label for="f-temp">${_t('Temp (°F)')}</label><input id="f-temp" inputmode="decimal" placeholder="98.4" value="${esc(val('temp',ev?ev.temp:''))}"></div>
      <div class="field"><label for="f-pulse">${_t('Pulse (/min)')}</label><input id="f-pulse" inputmode="numeric" placeholder="76" value="${esc(val('pulse',ev?ev.pulse:''))}"></div>
      <div class="field"><label for="f-rbs">${_t('RBS (mmol/L)')}${hp('rbs')}</label><input id="f-rbs" inputmode="decimal" placeholder="${lastRbs?_t('last ')+esc(lastRbs.rbs):'6.5'}" value="${esc(val('rbs',ev?ev.rbs:''))}"></div>
      <div class="field"><label for="f-muac">${_t('MUAC (cm)')}</label><input id="f-muac" inputmode="decimal" placeholder="13.5" value="${esc(val('muac',ev?ev.muac:''))}"></div>
    </div>
    <div class="err" id="checkinErr" hidden></div>
    <div class="actions"><button class="btn primary" type="submit">${ev?_t('Save changes'):patient?_t('Assign serial and add to queue'):_t('Register and assign serial')}</button><button class="btn" type="button" data-act="cancel">${_t('Cancel')}</button></div>
  </form>`;
  if(!keepValues)$('#f-name').focus();
}
function collectForm(){
  if(!$('#checkinForm'))return null;
  const g=id=>$('#'+id).value;
  return {name:g('f-name'),age:g('f-age'),sex:$('#f-sex').value,height:g('f-height'),weight:g('f-weight'),phone:g('f-phone'),history:g('f-history'),guardian:g('f-guardian'),complaint:g('f-complaint'),bp:g('f-bp'),temp:g('f-temp'),pulse:g('f-pulse'),rbs:g('f-rbs'),muac:g('f-muac')};
}
async function lookup(qOverride){
  const q=(qOverride!=null?qOverride:$('#phoneIn').value).trim();
  const digits=q.replace(/\D/g,'');const isPhone=digits&&!/[^\d\s+\-()]/.test(q);
  if(isPhone&&digits.length<6){deskCtx=null;renderLookup();$('#lookupResult').innerHTML='<div class="note warn">'+_t("Enter the patient's phone number (at least 6 digits).")+'</div>';return}
  if(!isPhone&&q.length<2){deskCtx=null;renderLookup();$('#lookupResult').innerHTML='<div class="note warn">'+_t('Enter a phone number or at least 2 letters of a name.')+'</div>';return}
  try{
    const j=await api('GET','/api/lookup?q='+encodeURIComponent(q));
    if(j.mode==='phone'){$('#phoneIn').value=j.phone;deskCtx=j.patients.length?{mode:'family',phone:j.phone,patients:j.patients}:newOnPhone(j.phone)}
    else deskCtx={mode:'name',q:j.q,results:j.results};
    renderLookup();
  }catch(e){deskCtx=null;renderLookup();$('#lookupResult').innerHTML='<div class="note warn">'+esc(e.message)+'</div>'}
}
const newOnPhone=(phone,fam)=>({mode:'phone',phone,patient:null,prev:[],inQueue:null,fam:!!fam});
async function pickPatient(pid){
  try{
    const j=await api('GET','/api/patients/'+pid);
    deskCtx={mode:'phone',phone:j.phone,patient:j.patient,prev:j.prev,inQueue:j.inQueue};$('#phoneIn').value=j.phone;renderLookup();
  }catch(e){toast(e.message)}
}
async function checkin(){
  const f=collectForm();const t={};Object.keys(f).forEach(k=>t[k]=f[k].trim());
  const miss=[];if(!t.name)miss.push(_t('name'));if(!t.age)miss.push(_t('age'));if(!t.complaint)miss.push(_t('chief complaint'));
  if(miss.length){showErr('#checkinErr',_t('Missing: ')+miss.join(', ')+'.');return}
  const pd=t.phone.replace(/\D/g,'');if(pd&&(pd.length<6||pd.length>15)){showErr('#checkinErr',_t('Phone number needs 6 to 15 digits, or leave it blank.'));return}
  const body={name:t.name,age:+t.age,sex:t.sex,height_cm:t.height?+t.height:null,weight_kg:t.weight?+t.weight:null,history:t.history,guardian:t.guardian,complaint:t.complaint,bp:t.bp,temp_f:t.temp,pulse:t.pulse,rbs:t.rbs,muac:t.muac};
  if(isNaN(body.age)||(body.height_cm!=null&&isNaN(body.height_cm))||(body.weight_kg!=null&&isNaN(body.weight_kg))){showErr('#checkinErr',_t('Age, height and weight must be numbers.'));return}
  const ev=deskCtx.editVisit;const form=$('#checkinForm');form.classList.add('busy');
  try{
    if(ev){
      await api('PUT',`/api/visits/${ev.id}/desk`,body);
      toast(_tf('Serial {n} updated',{n:pad2(ev.serial)}));
    }else{
      const v=await api('POST','/api/checkin',Object.assign({phone:pd,patient_id:deskCtx.patient?deskCtx.patient.id:null},body));
      toast(_tf('Serial {n} assigned to {name}',{n:pad2(v.serial),name:v.name}));
    }
    deskCtx=null;$('#phoneIn').value='';renderLookup();
    await refreshToday(true);renderDesk();renderBoard();
  }catch(e){showErr('#checkinErr',e.status===409?_t(e.message):e.message)}
  finally{if(form)form.classList.remove('busy')}
}
async function startEdit(id){
  try{
    const j=await api('GET','/api/visits/'+id);const v=j.visit;
    if(v.status!=='waiting'){toast(_t('This patient has been forwarded to the doctor; the front desk can no longer edit the visit.'));await refreshToday(true);renderDesk();return}
    deskCtx={mode:'phone',phone:j.patient.phone,patient:j.patient,inQueue:null,editVisit:v,prev:j.others.map(x=>({id:x.id,date:x.date,rbs:x.rbs}))};
    $('#phoneIn').value=j.patient.phone;renderLookup();
    const box=$('#lookupResult');if(box.scrollIntoView)box.scrollIntoView({behavior:'smooth',block:'start'});
  }catch(e){toast(e.message)}
}
async function forward(id){
  try{const v=await api('POST',`/api/visits/${id}/forward`);toast(_tf('Serial {n} {name} forwarded to doctor',{n:pad2(v.serial),name:v.name}))}
  catch(e){toast(e.message)}
  await refreshToday(true);renderDesk();renderBoard();
}

/* ---------- Doctor ---------- */
const inFreq=f=>FREQ.includes(f);
const inDays=d=>DAYS.includes(d);
const blankMed=()=>({name:'',dose:'',freq:'1+0+1',freqText:'',timing:'After meal',days:'',daysText:'',drug_id:null,sugg:null});
const setDays=(m,d)=>{d=String(d||'').trim();if(!d||inDays(d)){m.days=d;m.daysText=''}else{m.days='Custom';m.daysText=d}};
const toDraftMed=m=>{const d={name:m.name,dose:m.dose,freq:inFreq(m.freq)?m.freq:'Custom',freqText:inFreq(m.freq)?'':m.freq,timing:m.timing,days:'',daysText:'',drug_id:m.drug_id||null,sugg:null};setDays(d,m.days);return d};
function makeDraft(v){
  const r=v.rx;
  if(r){const fu=FOLLOW.includes(r.followUp);return {diagnosis:r.diagnosis,meds:r.meds.length?r.meds.map(toDraftMed):[blankMed()],investigations:[...r.investigations],adviceKeys:[...(r.adviceKeys||[])],advice:r.advice||'',followUp:fu?r.followUp:'Custom',followUpText:fu?'':(r.followUp||''),checks:Object.assign(blankChecks(),r.checks||{})}}
  return {diagnosis:'',meds:[blankMed()],investigations:[],adviceKeys:[],advice:'',followUp:'7 days',followUpText:'',checks:blankChecks()};
}
async function selectVisit(id){
  docSel=id;docData=null;draft=null;renderDocQueue(false,true);
  $('#docBody').innerHTML='<div class="empty">'+_t('Loading…')+'</div>';
  try{
    const j=await api('GET','/api/visits/'+id);
    if(docSel!==id)return;
    docData=j;draft=makeDraft(j.visit);renderConsult();
  }catch(e){$('#docBody').innerHTML='<div class="empty">'+esc(e.message)+'</div>'}
}
function renderDocQueue(fromPoll,noAuto){
  if(!session||session.role!=='doctor')return;
  const list=todayVisits().filter(v=>v.status==='with_doctor');
  const done=todayVisits().filter(v=>v.status==='prescribed'||v.status==='printed').length;
  $('#docSub').textContent=_tf('{n} in queue, {m} completed today',{n:list.length,m:done});
  const sent=todayVisits().filter(v=>v.status==='prescribed');
  const row=(v,chip)=>`<li class="qrow${v.id===docSel?' sel':''}" data-id="${v.id}" tabindex="0" role="button"><span class="serial" aria-label="Serial ${v.serial}">${pad2(v.serial)}</span><div class="min0"><div class="nm">${esc(v.name)}</div><div class="meta row"><span>${esc(v.age)} / ${esc(v.sex)}</span><span>${esc(v.complaint)}</span></div></div><div class="qact">${chip}</div></li>`;
  $('#docQueue').innerHTML=(list.length?list.map((v,i)=>row(v,`<span class="chip with_doctor">${i===0?_t('Now'):_t('Waiting')}</span>`)).join(''):'<li class="empty">'+_t('No patient forwarded yet. The front desk forwards a patient when their serial is called.')+'</li>')
    +(sent.length?`<li class="qsep">${_t('Sent to front desk, editable until printed')}${hp('sent')}</li>`+sent.map(v=>row(v,`<span class="chip prescribed">${st('prescribed')}</span>`)).join(''):'');
  if(noAuto)return;
  const inList=[...list,...sent].some(v=>v.id===docSel);
  if(!inList){
    if(docSel&&fromPoll)toast(_t('This visit has been printed and can no longer be edited.'));
    docSel=null;docData=null;draft=null;
    if(list.length){selectVisit(list[0].id);return}
    renderConsult();
  }else if(!fromPoll){
    if(docData&&docData.visit.id===docSel)renderConsult();else selectVisit(docSel);
  }else if(docData){
    // status may have changed (e.g. printed by the desk): keep the doctor's typing, just refresh the action buttons
    const v=tv(docSel);if(v&&v.status!==docData.visit.status){docData.visit.status=v.status;syncDraftFromDom();renderConsult()}
  }
}
function vit(k,v,hi){return `<div class="vit${hi?' hi':''}"><div class="k">${k}</div><div class="v">${esc(v)}</div></div>`}
function prevVisits(){return docData.others.filter(x=>x.rx&&(x.status==='prescribed'||x.status==='printed'))}
function renderConsult(){
  const body=$('#docBody'),sub=$('#docPtSub');
  if(!docSel||!docData){sub.textContent='';body.innerHTML='<div class="empty">'+_t('Select a forwarded patient to start the consultation.')+'</div>';return}
  const v=docData.visit,p=docData.patient;
  sub.textContent=_tf('Serial {n}, checked in today',{n:pad2(v.serial)});
  const sentNote=v.status==='prescribed'?`<div class="note info">${_t('Already sent to the front desk. You can still edit it until it is printed.')}</div>`:'';
  const bmi=p.height_cm&&p.weight_kg?(p.weight_kg/Math.pow(p.height_cm/100,2)).toFixed(1):'–';
  const prev=prevVisits();
  body.innerHTML=sentNote+`
    <div class="phead"><span class="nm">${esc(p.name)}</span>${p.guardian?`<span class="meta">${_t('Guardian')}: ${esc(p.guardian)}</span>`:''}<span class="meta">${_tf('{age} y, {sex}',{age:esc(p.age),sex:_t(SEX[p.sex])||esc(p.sex)})}</span><span class="meta num">${esc(p.phone)}</span><span class="meta num">${esc(p.code)}</span></div>
    <div class="vitals">${vit(_t('Height'),p.height_cm?p.height_cm+_t(' cm'):'–')}${vit(_t('Weight'),p.weight_kg?p.weight_kg+_t(' kg'):'–')}${vit('BMI'+hp('vitals'),bmi)}${vit(_t('BP'),v.bp||'–')}${vit(_t('Temp'),v.temp?v.temp+' °F':'–')}${vit(_t('Pulse'),v.pulse||'–')}${vit('RBS',v.rbs?v.rbs+' mmol/L':'–',rbsHigh(v.rbs))}${vit('MUAC',v.muac?v.muac+_t(' cm'):'–')}</div>
    <div class="sec">${_t('Chief complaint')}${hp('complaint')}</div><div class="field"><textarea id="rx-complaint" data-v="complaint" placeholder="${_t('Chief complaint')}" maxlength="2000">${esc(v.complaint)}</textarea></div>
    <div class="sec">${_t('History')}${hp('history')}</div><div class="field"><textarea id="rx-history" data-p="history" placeholder="${_t('Chronic illness, current medicines, allergies')}" maxlength="2000">${esc(p.history)}</textarea></div>
    <div class="sec">${_tf('Previous visits ({n})',{n:prev.length})}${hp('prev')}</div>
    ${prev.length?prev.map(x=>`<details class="prev"><summary><span class="d">${fmt(x.date)}</span>${esc(x.rx.diagnosis)}</summary><div class="prev-b"><div><b>${_t('Complaint:')}</b> ${esc(x.complaint)}</div><div><b>${_t('Vitals:')}</b> BP ${esc(x.bp||'–')}, RBS ${x.rbs?esc(x.rbs)+' mmol/L':'–'}</div><div><b>Rx:</b> ${x.rx.meds.map(m=>esc(m.name+' '+m.dose)).join(', ')||'–'}</div><div><b>${_t('Investigations:')}</b> ${x.rx.investigations.map(esc).join(', ')||'–'}</div><button class="btn sm" type="button" data-act="pad" data-id="${x.id}">${_t('Open prescription')}</button></div></details>`).join(''):'<p class="meta" style="margin:0">'+_t('First visit.')+'</p>'}
    <div class="sec">${_t('General checks')}${hp('checks')}</div>
    <div class="grid g4" style="margin-top:0">${CHECKS.map(([k,l,,opts])=>`<div class="field"><label for="ck-${k}">${_t(l)}</label>${opts?`<select id="ck-${k}" data-c="${k}">${(opts.includes(draft.checks[k])?opts:[draft.checks[k],...opts]).map(o=>`<option value="${esc(o)}"${o===draft.checks[k]?' selected':''}>${_t(o)}</option>`).join('')}</select>`:`<input id="ck-${k}" data-c="${k}" value="${esc(draft.checks[k])}" autocomplete="off">`}</div>`).join('')}${YESNO.map(([k,l])=>`<div class="field"><label for="ck-${k}">${_t(l)}</label><select id="ck-${k}" data-c="${k}"><option value="No"${draft.checks[k]==='No'?' selected':''}>${_t('No')}</option><option value="Yes"${draft.checks[k]==='Yes'?' selected':''}>${_t('Yes')}</option></select></div>`).join('')}</div>
    <div class="sec">${_t('Prescription')}</div>
    <div class="field"><label for="rx-diag">${_t('Diagnosis')}${hp('diagnosis')}</label><input id="rx-diag" data-f="diagnosis" value="${esc(draft.diagnosis)}" autocomplete="off"></div>
    <span class="lbl mt">${_t('Medicines')}${hp('medicines')} <span class="meta" id="drugSrc">${DRUG_TOTAL?_tf('Medex list: {n} brands',{n:DRUG_TOTAL.toLocaleString()}):''}</span></span>
    <div class="tbl-wrap meds-wrap"><table class="meds"><thead><tr><th>${_t('Medicine')}</th><th>${_t('Dose')}</th><th>${_t('Frequency')}</th><th>${_t('Timing')}</th><th>${_t('Days')}</th><th></th></tr></thead><tbody id="medsBody"></tbody></table></div>
    <div class="actions" style="margin-top:8px"><button class="btn sm" type="button" data-act="addMed">${_t('Add medicine')}</button><button class="btn sm" type="button" data-act="prevMeds"${prev.some(x=>x.rx.meds.length)?'':' disabled'}>${_t('Continue previous medications')}</button></div>
    <span class="lbl mt">${_t('Investigations')}${hp('investigations')}</span>
    <div class="inv" id="invWrap"></div>
    <div class="addinv"><input id="rx-inv-custom" placeholder="${_t('Other investigation')}" autocomplete="off" maxlength="120"><button class="btn sm" type="button" data-act="addInv">${_t('Add')}</button></div>
    <span class="lbl mt">${_t('Advice')}${hp('advice')}</span>
    <div class="meta" style="margin-top:2px">${_t('Common advice (prints in Bangla)')}</div>
    <div class="inv" id="advWrap"></div>
    <div class="field mt"><label for="rx-advice">${_t('Additional advice (prints as written)')}</label><textarea id="rx-advice" data-f="advice" maxlength="2000">${esc(draft.advice)}</textarea></div>
    <div class="field mt"><label for="rx-follow">${_t('Follow-up')}${hp('followup')}</label><div class="frow"><select id="rx-follow" data-f="followUp">${[...FOLLOW,'Custom'].map(o=>`<option value="${o}"${o===draft.followUp?' selected':''}>${o==='Custom'?_t('Custom'):_t(o)}</option>`).join('')}</select><input id="rx-follow-text" data-f="followUpText" value="${esc(draft.followUpText)}" placeholder="${_t('Type follow-up')}"${draft.followUp==='Custom'?'':' hidden'} maxlength="120"></div></div>
    <div class="err" id="rxErr" hidden></div>
    <div class="actions">${v.status==='prescribed'?`<button class="btn primary" type="button" data-act="complete">${_t('Update prescription')}</button>`:`<button class="btn primary" type="button" data-act="complete">${_t('Send to front desk for print')}</button><button class="btn" type="button" data-act="saveDraft">${_t('Save draft')}</button>`}${hp('finish')}</div>`;
  renderMeds();renderInv();renderAdvice();
}
function renderAdvice(){
  const shown=ADVICE.filter(a=>a.active||draft.adviceKeys.includes(a.k));
  $('#advWrap').innerHTML=shown.map(a=>`<button type="button" data-act="adv" data-k="${esc(a.k)}" aria-pressed="${draft.adviceKeys.includes(a.k)?'true':'false'}">${esc(lang==='bn'?a.bn:a.en)}</button>`).join('');
}
function suggTitle(m){return m.sugg&&m.sugg.source==='clinic'?_tf('Suggested from clinic history ({n} prescriptions)',{n:m.sugg.n}):_t('Suggested from the Medex dosage text')}
function renderMeds(){
  acHide();
  $('#medsBody').innerHTML=draft.meds.map((m,i)=>`<tr>
    <td data-l="${_tf('Medicine {n}',{n:i+1})}"><div class="medname"><input data-mi="${i}" data-mf="name" value="${esc(m.name)}" placeholder="Napa, Seclo, Comet…" autocomplete="off" aria-label="Medicine ${i+1}" maxlength="200">${m.drug_id?`<button type="button" class="info-btn" data-act="drugInfo" data-id="${m.drug_id}" aria-label="${_t('Medicine information')}" title="${_t('Medicine information')}">i</button>`:''}</div>${m.sugg?`<span class="sugg" data-sugg="${i}" title="${esc(suggTitle(m))}">${_t('suggested')}</span>`:''}</td>
    <td data-l="${_t('Dose')}"><input data-mi="${i}" data-mf="dose" value="${esc(m.dose)}" placeholder="500 mg" aria-label="Dose" maxlength="120"></td>
    <td data-l="${_t('Frequency')}"><div class="stack"><select data-mi="${i}" data-mf="freq" aria-label="Frequency">${[...FREQ,'Custom'].map(f=>`<option value="${f}"${f===m.freq?' selected':''}>${f==='Custom'?_t('Custom'):f}</option>`).join('')}</select><input data-mi="${i}" data-mf="freqText" value="${esc(m.freqText||'')}" placeholder="${_t('Type frequency')}" aria-label="Custom frequency"${m.freq==='Custom'?'':' hidden'} maxlength="60"></div></td>
    <td data-l="${_t('Timing')}"><select data-mi="${i}" data-mf="timing" aria-label="Timing">${['',...TIMING].map(f=>`<option value="${f}"${f===m.timing?' selected':''}>${f?_t(f):'–'}</option>`).join('')}</select></td>
    <td data-l="${_t('Days')}"><div class="stack"><select data-mi="${i}" data-mf="days" aria-label="Days">${['',...DAYS,'Custom'].map(d=>`<option value="${d}"${d===m.days?' selected':''}>${d===''?'–':d==='Continue'?_t('Continue'):d==='Custom'?_t('Custom'):d}</option>`).join('')}</select><input data-mi="${i}" data-mf="daysText" value="${esc(m.daysText||'')}" placeholder="${_t('Type days')}" aria-label="Custom days"${m.days==='Custom'?'':' hidden'} maxlength="20"></div></td>
    <td><button class="btn sm" type="button" data-act="delMed" data-i="${i}" aria-label="Remove medicine">×</button></td>
  </tr>`).join('');
}
function renderInv(){
  const all=[...INV,...draft.investigations.filter(x=>!INV.includes(x))];
  $('#invWrap').innerHTML=all.map(x=>`<button type="button" data-act="inv" data-inv="${esc(x)}" aria-pressed="${draft.investigations.includes(x)?'true':'false'}">${esc(x)}</button>`).join('');
}
function syncDraftFromDom(){
  if(!draft||!$('#docBody'))return;
  $('#docBody').querySelectorAll('[data-f],[data-c],[data-mi][data-mf]').forEach(t=>{
    if(t.dataset.f)draft[t.dataset.f]=t.value;else if(t.dataset.c)draft.checks[t.dataset.c]=t.value;
    else if(draft.meds[+t.dataset.mi])draft.meds[+t.dataset.mi][t.dataset.mf]=t.value});
}
function cleanRx(send){
  const checks={};Object.keys(draft.checks).forEach(k=>checks[k]=String(draft.checks[k]).trim());
  return {checks,diagnosis:draft.diagnosis.trim(),meds:draft.meds.filter(m=>m.name.trim()).map(m=>({name:m.name.trim(),dose:m.dose.trim(),freq:m.freq==='Custom'?String(m.freqText||'').trim():m.freq,timing:m.timing,days:m.days==='Custom'?String(m.daysText||'').trim():m.days,drug_id:m.drug_id||null})),
    investigations:[...draft.investigations],advice_keys:[...draft.adviceKeys],advice_text:draft.advice.trim(),follow_up:draft.followUp==='Custom'?String(draft.followUpText||'').trim():draft.followUp,send:!!send};
}
async function complete(){
  if(!docData)return;const v=docData.visit;
  if(!draft.diagnosis.trim()){showErr('#rxErr',_t('Enter a diagnosis before sending to the front desk.'));$('#rx-diag').focus();return}
  const wasSent=v.status==='prescribed';
  try{
    const nv=await api('PUT',`/api/visits/${v.id}/rx`,cleanRx(true));
    await refreshToday(true);renderBoard();
    if(wasSent){toast(_tf('Prescription for serial {n} updated',{n:pad2(v.serial)}));docData.visit=nv;draft=makeDraft(nv);renderDocQueue(false,true);renderConsult();return}
    toast(_tf('Prescription for serial {n} {name} sent to front desk',{n:pad2(v.serial),name:docData.patient.name}));
    docSel=null;docData=null;draft=null;renderDocQueue();
  }catch(e){showErr('#rxErr',e.message)}
}
async function saveDraft(){
  if(!docData)return;
  try{const nv=await api('PUT',`/api/visits/${docData.visit.id}/rx`,cleanRx(false));docData.visit.rx=nv.rx;toast(_t('Draft saved'))}
  catch(e){showErr('#rxErr',e.message)}
}
async function saveNote(field,value){
  if(!docData)return;const body={};body[field]=value;
  try{
    await api('PATCH',`/api/visits/${docData.visit.id}/notes`,body);
    if(field==='complaint'){docData.visit.complaint=value;const v=tv(docData.visit.id);if(v){v.complaint=value;renderDocQueue(false,true)}}
    else docData.patient.history=value;
  }catch(e){toast(_tf('Could not save: {e}',{e:e.message}))}
}
async function continuePrev(){
  try{
    const j=await api('GET',`/api/visits/${docData.visit.id}/previous-meds`);
    if(!j.meds.length){toast(_t('No previous prescription to copy.'));return}
    syncDraftFromDom();let n=0;
    j.meds.forEach(m=>{if(!draft.meds.some(d=>d.name.trim().toLowerCase()===m.name.trim().toLowerCase())){draft.meds.push(toDraftMed(m));n++}});
    const filled=draft.meds.filter(d=>d.name.trim());draft.meds=filled.length?filled:[blankMed()];
    renderMeds();toast(_tf('{n} medicines copied from {date}',{n,date:fmt(j.date)}));
  }catch(e){toast(e.message)}
}

/* ---------- Records ---------- */
let recTimer=null,recSeq=0;
function renderRecords(){clearTimeout(recTimer);recTimer=setTimeout(loadRecords,150)}
async function loadRecords(){
  if(!session)return;
  const d=$('#recDate').value,qRaw=$('#recQ').value.trim();const seq=++recSeq;
  $('#recAll').textContent=d?_t('Show all dates'):_t('Back to today');
  let rows;
  try{rows=(await api('GET',`/api/records?${d?'date='+encodeURIComponent(d)+'&':''}q=${encodeURIComponent(qRaw)}`)).visits}catch(e){$('#recSub').textContent=e.message;return}
  if(seq!==recSeq)return;
  const vw=rows.length===1?_t('visit'):_t('visits');$('#recSub').textContent=(d?_tf('{n} {v} on {date}',{n:rows.length,v:vw,date:fmt(d)}):_tf('{n} {v} across all dates',{n:rows.length,v:vw}))+(qRaw?_tf(' matching “{q}”',{q:qRaw}):'');
  $('#recBody').innerHTML=rows.length?rows.map(v=>`<tr data-id="${v.id}" tabindex="0"><td class="num">${fmt(v.date)}</td><td><span class="serial">${pad2(v.serial)}</span></td><td><div class="nm">${esc(v.name)}</div><div class="meta">${esc(v.age)} / ${esc(v.sex)}</div></td><td class="num">${esc(v.phone)}</td><td data-l="${_t('Complaint')}">${esc(v.complaint)}</td><td data-l="${_t('Diagnosis')}">${v.has_rx?esc(v.diagnosis):'<span class="meta">'+_t('Not yet seen')+'</span>'}</td><td><span class="chip ${v.status}">${st(v.status)}</span></td></tr>`).join('')
    :'<tr><td colspan="7" class="empty">'+_t('No visits match this date or search.')+'</td></tr>';
}

/* ---------- Prescription print form ---------- */
async function openPad(id){
  let j;try{j=await api('GET','/api/visits/'+id)}catch(e){toast(e.message);return}
  padData=j;const v=j.visit,p=j.patient,r=v.rx;const S=ME.settings;
  const c=Object.assign(blankChecks(),r&&r.checks||{});
  const earlier=j.others.filter(x=>x.date<v.date||(x.date===v.date&&x.serial<v.serial));
  const isNew=earlier.length===0;
  const prevInv=earlier.filter(x=>x.rx&&x.rx.investigations.length).map(x=>`${fmt(x.date)}: ${x.rx.investigations.map(esc).join(', ')}`);
  const [sys,dia]=(v.bp||'').split('/');
  const box=on=>`<span class="box">${on?'✓':''}</span>`;
  const line=(k,val)=>`<div>${k}:<span class="v">${esc(val||'')}</span></div>`;
  const medLine=m=>`<li><b>${esc(m.name)}</b>${m.dose?' '+esc(m.dose):''} &mdash; <span class="bn">${[bnFreq(m.freq),TIMING_BN[m.timing]||m.timing,daysBn(m.days)].filter(Boolean).map(esc).join(', ')}</span></li>`;
  const advLines=r?[...(r.adviceKeys||[]).map(k=>ADVICE_MAP[k]?ADVICE_MAP[k].bn:'').filter(Boolean),...(r.advice?[r.advice]:[])]:[];
  // signature box: the prescribing doctor's e-signature, name and qualification (fallback: Admin > Prescription settings)
  const pr=v.prescriber,done=v.status==='prescribed'||v.status==='printed';
  const dName=pr&&pr.name?pr.name:S.doctor_name,dQual=pr&&pr.qualification?pr.qualification:S.doctor_qualification;
  const doc=done?`${pr&&pr.has_signature?`<img class="f-sig" src="/api/users/${pr.id}/signature?v=${esc(pr.sig_v)}" alt="Signature">`:''}<div>${esc(dName)}${dQual?'<br>'+esc(dQual):''}</div>`:'';
  $('#pad').innerHTML=`<div class="f">
    <div class="f-head"><div class="f-title">PRESCRIPTION</div><img class="f-logo" src="${LOGO}" alt="icddr,b"></div>
    <table><tr><th>VHP Name</th><td>${esc(S.vhp_name)}</td><th>Mobile Number</th><td>${esc(p.phone)}</td><th>Date</th><td>${fmt(v.date)}</td></tr></table>
    <div class="band">Patient Information</div>
    <table><colgroup><col><col style="width:44%"><col></colgroup>
      <tr><th>ID</th><td>${esc(p.code)} &nbsp; <span class="sm">Serial ${pad2(v.serial)}</span></td><td style="text-align:right;white-space:nowrap"><b>Sex</b>${box(p.sex==='M')}M ${box(p.sex==='F')}F &nbsp;&nbsp; <b>Visit Type</b>${box(isNew)}N ${box(!isNew)}F</td></tr>
    </table>
    <table><colgroup><col><col><col><col style="width:14%"></colgroup>
      <tr><th>Name</th><td>${esc(p.name)}${p.guardian?` <span class="gd">(Guardian: ${esc(p.guardian)})</span>`:''}</td><th>Age (in years)</th><td>${esc(p.age)}</td></tr>
    </table>
    <div class="band">Clinical Information</div>
    <div class="f-clin">
      <div class="left">
        <div class="cpl"><span class="lab">Complaint:</span><div>${esc(v.complaint)}</div></div>
        <div class="his"><span class="lab">History:</span><div>${esc(p.history||'')}</div></div>
      </div>
      <div class="gch">General Checks:</div>
      <div class="gc">
        ${line('Height',p.height_cm?p.height_cm+' cm':'')}${line('Weight',p.weight_kg?p.weight_kg+' kg':'')}${line('Temperature',v.temp?v.temp+' °F':'')}${line('Pulse',v.pulse?v.pulse+' /min':'')}
        <div>BP:<span class="v">${esc(sys||'')}</span>(S)<span class="v">${esc(dia||'')}</span>(D)</div>
        ${line('RBS',v.rbs?v.rbs+' mmol/L':'')}${line('Anaemia',c.anaemia)}${line('Jaundice',c.jaundice)}${line('Respiratory Rate',c.rr?c.rr+' /min':'')}
        <div>DM: <b>${esc(c.dm)}</b></div><div>HTN: <b>${esc(c.htn)}</b></div>
      </div>
      <div class="gc">
        ${line('MUAC',(v.muac||c.muac)?(v.muac||c.muac)+' cm':'')}${line('Gland',c.gland)}${line('Oedema',c.oedema)}${line('Fauces',c.fauces)}${line('Dehydration',c.dehydration)}${line('Heart',c.heart)}${line('Lung',c.lung)}${line('Others',c.others)}
        <div>Arthritic Complaints: <b>${esc(c.arthritic)}</b></div><div>Skin Problem: <b>${esc(c.skin)}</b></div>
      </div>
    </div>
    <div class="f-two">
      <div><span class="lab">Previous Investigation:</span>${prevInv.length?`<div>${prevInv.join('<br>')}</div>`:'<div class="sm">None on record</div>'}</div>
      <div><span class="lab">Diagnosis:</span><div>${r?esc(r.diagnosis):'<span class="sm">Pending</span>'}</div></div>
    </div>
    <div class="f-treat"><span class="rxlab">Rx</span>
      ${r?(r.meds.length?`<ol>${r.meds.map(medLine).join('')}</ol>`:'<div class="sm">No medicines prescribed.</div>'):`<div class="sm">Prescription not written yet. The patient is ${STATUS[v.status].toLowerCase()}.</div>`}
    </div>
    <div class="f-two eq">
      <div><span class="lab">Investigation:</span><div>${r&&r.investigations.length?r.investigations.map(esc).join(', '):''}</div></div>
      <div><span class="lab">Advice:</span><div class="bn">${advLines.map(esc).join('<br>')}</div></div>
    </div>
    <div class="f-foot">
      <div class="k">Further<br>Follow-up</div><div class="bn">${r?esc(bnFollow(r.followUp)):''}</div>
      <div class="k sig">Signature of<br>Treating Physician</div><div class="sm sig-cell">${doc}</div>
    </div>
  </div>`;
  const canPrint=session&&session.role==='assistant'&&v.status==='prescribed';
  const canEdit=session&&session.role==='doctor'&&v.status==='prescribed'&&v.date===today();
  $('#padActions').innerHTML=`<button class="btn" type="button" data-act="print">${_t('Print')}</button>`+(canPrint?'<button class="btn primary" type="button" data-act="printed">'+_t('Mark as printed')+'</button>':'')+(canEdit?`<button class="btn primary" type="button" data-act="edit" data-id="${v.id}">${_t('Edit prescription')}</button>`:'')+'<button class="btn" type="button" data-act="close">'+_t('Close')+'</button>';
  $('#overlay').hidden=false;$('#overlay').scrollTop=0;
  const first=$('#padActions button');if(first)first.focus({preventScroll:true});
}
function closePad(){$('#overlay').hidden=true;padData=null}
const baseTitle=document.title;
function printPad(){
  if(!padData)return;
  document.title=`Prescription ${padData.patient.code} ${padData.visit.date}`;
  window.print();
}
window.addEventListener('afterprint',()=>{document.title=baseTitle});
async function markPrinted(){
  if(!padData||padData.visit.status!=='prescribed'||!session||session.role!=='assistant')return;
  const v=padData.visit;
  try{await api('POST',`/api/visits/${v.id}/printed`);toast(_tf('Prescription for serial {n} printed and handed over',{n:pad2(v.serial)}))}
  catch(e){toast(e.message)}
  closePad();await refreshToday(true);renderDesk();renderBoard();if(view==='records')renderRecords();
}

/* ---------- Medicine info drawer ---------- */
async function drugDetail(id){if(drugCache[id])return drugCache[id];const d=await api('GET','/api/drugs/'+id);drugCache[id]=d;return d}
async function openDrawer(id){
  const dr=$('#drawer'),b=$('#drawerBody');dr.hidden=false;b.innerHTML='<p class="meta">'+_t('Loading…')+'</p>';
  try{
    const d=await drugDetail(id);
    b.innerHTML=`<div class="big">${esc(d.abbr+' '+d.brand)} <span class="meta">${esc(d.strength)}</span></div>
      <div class="meta">${esc(d.form)}</div>
      <h3>${_t('Generic')}</h3><p class="txt">${esc(d.generic)||'–'}</p>
      <h3>${_t('Manufacturer')}</h3><p class="txt">${esc(d.manufacturer)||'–'}${d.unit_price?' · ৳ '+esc(d.unit_price):''}</p>
      <h3>${_t('Dosage')}</h3><p class="txt">${esc(d.dosage_text)||'<span class="meta">'+_t('Not available')+'</span>'}</p>
      <h3>${_t('Indications')}</h3><p class="txt">${esc(d.indications_text)||'<span class="meta">'+_t('Not available')+'</span>'}</p>
      <p class="note warn">${_t('Reference only. Check the dose for this patient.')}</p>`;
  }catch(e){b.innerHTML='<p class="err">'+esc(e.message)+'</p>'}
}
function closeDrawer(){$('#drawer').hidden=true}

/* ---------- Wiring ---------- */
document.addEventListener('click',e=>{if(e.target.closest('[data-act="theme"]'))toggleTheme();else if(e.target.closest('[data-act="lang"]'))toggleLang()});
const tip=$('#tip');let tipPinned=null;
function showTip(btn){
  const k=btn.dataset.help;if(!HELP[k])return;
  tip.textContent=lang==='bn'&&HELP_BN[k]?HELP_BN[k]:HELP[k];tip.hidden=false;
  tip.style.maxWidth=Math.min(300,window.innerWidth-24)+'px';
  const r=btn.getBoundingClientRect();
  let x=r.left+r.width/2-tip.offsetWidth/2;x=Math.max(12,Math.min(x,window.innerWidth-tip.offsetWidth-12));
  let y=r.bottom+8;if(y+tip.offsetHeight>window.innerHeight-12)y=r.top-tip.offsetHeight-8;
  tip.style.left=x+'px';tip.style.top=y+'px';
}
function unpinTip(){if(tipPinned){tipPinned.setAttribute('aria-expanded','false');tipPinned=null}tip.hidden=true}
document.addEventListener('mouseover',e=>{const b=e.target.closest('.help');if(b&&!tipPinned)showTip(b)});
document.addEventListener('mouseout',e=>{const b=e.target.closest('.help');if(b&&!tipPinned)tip.hidden=true});
document.addEventListener('focusin',e=>{const b=e.target.closest('.help');if(b&&!tipPinned)showTip(b)});
document.addEventListener('focusout',e=>{const b=e.target.closest('.help');if(b&&!tipPinned)tip.hidden=true});
document.addEventListener('click',e=>{
  const b=e.target.closest('.help');
  if(b){e.preventDefault();if(tipPinned===b){unpinTip()}else{if(tipPinned)tipPinned.setAttribute('aria-expanded','false');tipPinned=b;b.setAttribute('aria-expanded','true');showTip(b)}return}
  if(tipPinned)unpinTip();
},true);
document.addEventListener('scroll',()=>{if(tipPinned){if(document.contains(tipPinned))showTip(tipPinned);else unpinTip()}else tip.hidden=true},true);
window.addEventListener('resize',()=>{if(tipPinned)showTip(tipPinned)});
document.addEventListener('keydown',e=>{if(e.key==='Escape')unpinTip()});

$('#loginForm').addEventListener('submit',e=>{e.preventDefault();login($('#l-user').value,$('#l-pass').value)});
$('#logoutBtn').addEventListener('click',()=>logout());
$('#nav').addEventListener('click',e=>{const b=e.target.closest('[data-view]');if(b)setView(b.dataset.view)});
window.addEventListener('hashchange',()=>{if(session)setView(location.hash.slice(1),true)});
$('#lookupForm').addEventListener('submit',e=>{e.preventDefault();lookup()});
$('#lookupResult').addEventListener('submit',e=>{e.preventDefault();if(e.target.id==='checkinForm')checkin()});
$('#lookupResult').addEventListener('click',e=>{
  const li=e.target.closest('#plist li[data-pid]');if(li){pickPatient(+li.dataset.pid);return}
  const b=e.target.closest('[data-act]');if(!b)return;if(b.dataset.act==='cancel'){deskCtx=null;renderLookup();$('#phoneIn').focus()}else if(b.dataset.act==='newNoPhone'){deskCtx=Object.assign(newOnPhone(''),{noPhone:true,prefillName:deskCtx.q});renderLookup()}else if(b.dataset.act==='newOnPhone'){deskCtx=newOnPhone(deskCtx.phone,true);renderLookup()}else if(b.dataset.act==='editVisit')startEdit(+b.dataset.id)});
$('#lookupResult').addEventListener('keydown',e=>{if(e.key==='Enter'||e.key===' '){const li=e.target.closest('#plist li[data-pid]');if(li){e.preventDefault();pickPatient(+li.dataset.pid)}}});
$('#deskQueue').addEventListener('click',e=>{const b=e.target.closest('[data-act]');if(!b)return;const id=+b.dataset.id;if(b.dataset.act==='forward')forward(id);else if(b.dataset.act==='pad')openPad(id);else if(b.dataset.act==='editVisit')startEdit(id)});
$('#docQueue').addEventListener('click',e=>{const li=e.target.closest('li[data-id]');if(!li)return;selectVisit(+li.dataset.id)});
$('#docQueue').addEventListener('keydown',e=>{if(e.key==='Enter'||e.key===' '){const li=e.target.closest('li[data-id]');if(li){e.preventDefault();selectVisit(+li.dataset.id)}}});
function clearSugg(mi){const m=draft&&draft.meds[mi];if(m&&m.sugg){m.sugg=null;const tag=$(`#medsBody [data-sugg="${mi}"]`);if(tag)tag.remove()}}
const draftInput=e=>{const t=e.target;if(!draft)return;
  if(t.dataset.f)draft[t.dataset.f]=t.value;else if(t.dataset.c)draft.checks[t.dataset.c]=t.value;
  else if(t.dataset.mi!=null&&draft.meds[+t.dataset.mi]){const m=draft.meds[+t.dataset.mi];m[t.dataset.mf]=t.value;clearSugg(+t.dataset.mi);if(t.dataset.mf==='name'&&m.drug_id&&e.type==='input'){m.drug_id=null;const ib=t.parentElement.querySelector('.info-btn');if(ib)ib.remove()}}
  else if(t.dataset.v&&e.type==='change')saveNote('complaint',t.value);
  else if(t.dataset.p&&e.type==='change')saveNote('history',t.value)};
$('#docBody').addEventListener('input',draftInput);
$('#docBody').addEventListener('change',draftInput);
$('#docBody').addEventListener('click',e=>{
  const b=e.target.closest('[data-act]');if(!b||!draft)return;const a=b.dataset.act;
  if(a==='addMed'){syncDraftFromDom();draft.meds.push(blankMed());renderMeds();const rows=$('#medsBody').querySelectorAll('input[data-mf="name"]');rows[rows.length-1].focus()}
  else if(a==='delMed'){syncDraftFromDom();draft.meds.splice(+b.dataset.i,1);if(!draft.meds.length)draft.meds.push(blankMed());renderMeds()}
  else if(a==='inv'){const x=b.dataset.inv;const i=draft.investigations.indexOf(x);if(i>=0)draft.investigations.splice(i,1);else draft.investigations.push(x);renderInv()}
  else if(a==='addInv'){const inp=$('#rx-inv-custom');const x=inp.value.trim();if(!x)return;if(!draft.investigations.includes(x))draft.investigations.push(x);inp.value='';renderInv()}
  else if(a==='adv'){const k=b.dataset.k;const i=draft.adviceKeys.indexOf(k);if(i>=0)draft.adviceKeys.splice(i,1);else draft.adviceKeys.push(k);renderAdvice()}
  else if(a==='prevMeds')continuePrev();
  else if(a==='complete')complete();
  else if(a==='saveDraft')saveDraft();
  else if(a==='pad')openPad(+b.dataset.id);
  else if(a==='drugInfo')openDrawer(+b.dataset.id);
});
$('#docBody').addEventListener('change',e=>{const t=e.target;if(t.dataset.mf==='freq'||t.dataset.mf==='days'){const inp=t.parentElement.querySelector(`[data-mf="${t.dataset.mf==='freq'?'freqText':'daysText'}"]`);if(inp){inp.hidden=t.value!=='Custom';if(!inp.hidden)inp.focus()}}else if(t.id==='rx-follow'){const inp=$('#rx-follow-text');if(inp){inp.hidden=t.value!=='Custom';if(!inp.hidden)inp.focus()}}});

/* ---------- Medicine autocomplete (server-side Medex search) ---------- */
const ac=document.createElement('div');ac.className='ac';ac.hidden=true;ac.setAttribute('role','listbox');document.body.appendChild(ac);
let acInput=null,acItems=[],acIdx=-1,acTimer=null,acSeq=0;
const normQ=q=>q.toLowerCase().replace(/^(tab|cap|syp|susp|inj|soln)\.?\s+/,'').trim();
function acShow(inp){
  acInput=inp;clearTimeout(acTimer);
  const q=inp.value;if(normQ(q).length<2){acRender([]);return}
  acTimer=setTimeout(async()=>{const seq=++acSeq;try{const j=await api('GET','/api/drugs?q='+encodeURIComponent(q));if(seq!==acSeq||acInput!==inp)return;if(j.total)DRUG_TOTAL=j.total;acRender(j.items)}catch(e){}},120);
}
function acRender(items){acItems=items;acIdx=-1;if(!acItems.length){ac.hidden=true;return}ac.innerHTML=acItems.map((d,i)=>`<div data-i="${i}" role="option"><b>${esc(d.b)}</b> ${esc(d.s==='-'?'':d.s)} · ${esc(d.f)}<small>${esc(d.g)} · ${esc(d.c)}${d.p?' · ৳ '+esc(d.p):''}</small></div>`).join('');ac.hidden=false;acPos()}
function acPos(){if(!acInput||ac.hidden)return;const r=acInput.getBoundingClientRect();ac.style.minWidth=Math.max(260,Math.min(r.width,420))+'px';ac.style.left=Math.max(12,Math.min(r.left,window.innerWidth-ac.offsetWidth-12))+'px';let y=r.bottom+4;if(y+ac.offsetHeight>window.innerHeight-8)y=Math.max(8,r.top-ac.offsetHeight-4);ac.style.top=y+'px'}
function acHide(){ac.hidden=true;acInput=null;acItems=[];acIdx=-1;clearTimeout(acTimer);acSeq++}
function acMark(){[...ac.children].forEach((c,i)=>{c.classList.toggle('on',i===acIdx);if(i===acIdx)c.scrollIntoView({block:'nearest'})})}
async function acPick(i){
  const d=acItems[i];if(!d||!acInput||!draft)return;const mi=+acInput.dataset.mi;syncDraftFromDom();const m=draft.meds[mi];if(!m)return;
  m.name=`${formAbbr(d.f)} ${d.b}`;m.dose=d.s==='-'?'':d.s;m.drug_id=d.id;m.sugg=null;acHide();renderMeds();
  const sel=$('#medsBody').querySelector(`select[data-mi="${mi}"][data-mf="freq"]`);if(sel)sel.focus();
  // auto-suggest frequency / timing / days; never blocks the doctor
  try{
    const det=await drugDetail(d.id);const s=det.suggest;
    if(!s||!s.source||!draft||draft.meds[mi]!==m||m.drug_id!==d.id)return;
    syncDraftFromDom();
    if(s.freq){if(inFreq(s.freq)){m.freq=s.freq;m.freqText=''}else{m.freq='Custom';m.freqText=s.freq}}
    if(s.timing!=null&&(s.timing||s.source==='clinic'))m.timing=TIMING.includes(s.timing)?s.timing:'';
    if(s.days)setDays(m,s.days);
    m.sugg={source:s.source,n:s.n||0};
    const focused=document.activeElement;const fsel=focused&&focused.dataset?{mi:focused.dataset.mi,mf:focused.dataset.mf}:null;
    renderMeds();
    if(fsel&&fsel.mi!=null){const el=$(`#medsBody [data-mi="${fsel.mi}"][data-mf="${fsel.mf}"]`);if(el)el.focus()}
  }catch(e){}
}
ac.addEventListener('mousedown',e=>{e.preventDefault();const it=e.target.closest('[data-i]');if(it)acPick(+it.dataset.i)});
$('#docBody').addEventListener('input',e=>{if(e.target.dataset.mf==='name')acShow(e.target)});
$('#docBody').addEventListener('focusin',e=>{if(e.target.dataset.mf==='name'&&e.target.value.length>=2)acShow(e.target)});
$('#docBody').addEventListener('focusout',e=>{if(e.target===acInput)setTimeout(()=>{if(document.activeElement!==acInput)acHide()},150)});
$('#docBody').addEventListener('keydown',e=>{if(e.target.dataset.mf!=='name'||ac.hidden)return;if(e.key==='ArrowDown'){e.preventDefault();acIdx=(acIdx+1)%acItems.length;acMark()}else if(e.key==='ArrowUp'){e.preventDefault();acIdx=(acIdx-1+acItems.length)%acItems.length;acMark()}else if(e.key==='Enter'){e.preventDefault();acPick(acIdx>=0?acIdx:0)}else if(e.key==='Escape'){acHide()}});
document.addEventListener('scroll',()=>{if(!ac.hidden)acPos()},true);
$('#docBody').addEventListener('keydown',e=>{if(e.key==='Enter'&&e.target.id==='rx-inv-custom'){e.preventDefault();$('#docBody [data-act="addInv"]').click()}});
$('#recDate').addEventListener('change',renderRecords);
$('#recQ').addEventListener('input',renderRecords);
$('#recAll').addEventListener('click',()=>{$('#recDate').value=$('#recDate').value?'':today();renderRecords()});
$('#recBody').addEventListener('click',e=>{const tr=e.target.closest('tr[data-id]');if(tr)openPad(+tr.dataset.id)});
$('#recBody').addEventListener('keydown',e=>{if(e.key==='Enter'){const tr=e.target.closest('tr[data-id]');if(tr)openPad(+tr.dataset.id)}});
$('#padActions').addEventListener('click',e=>{const b=e.target.closest('[data-act]');if(!b)return;const a=b.dataset.act;
  if(a==='printed')markPrinted();else if(a==='print')printPad();
  else if(a==='edit'){const id=+b.dataset.id;closePad();setView('doctor');selectVisit(id)}else closePad()});
$('#overlay').addEventListener('click',e=>{if(e.target===e.currentTarget)closePad()});
$('#drawerClose').addEventListener('click',closeDrawer);
document.addEventListener('keydown',e=>{if(e.key==='Escape'){if(!$('#drawer').hidden)closeDrawer();else if(!$('#overlay').hidden)closePad()}});
document.addEventListener('visibilitychange',async()=>{if(!document.hidden&&session&&await refreshToday()){renderBoard();renderDesk();if(view==='doctor')renderDocQueue(true)}});

let savedTheme='light';try{savedTheme=localStorage.getItem(TKEY)||'light'}catch(e){}
applyLang();applyTheme(savedTheme==='dark'?'dark':'light');
(async()=>{
  try{const j=await api('GET','/api/me');if(j.user.role==='admin'){location.href='/admin';return}await startSession(j,location.hash.slice(1))}
  catch(e){$('#login').hidden=false;$('#l-user').focus()}
})();
})();
