(function(){
'use strict';
const $=s=>document.querySelector(s);
const esc=s=>String(s==null?'':s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
function toast(m){const t=document.createElement('div');t.className='toast';t.textContent=m;$('#toasts').appendChild(t);setTimeout(()=>t.remove(),2800)}
async function api(method,path,body){
  const r=await fetch(path,{method,credentials:'same-origin',headers:body?{'Content-Type':'application/json'}:{},body:body?JSON.stringify(body):undefined});
  let j=null;try{j=await r.json()}catch(e){}
  if(r.status===401){location.href='/';throw new Error('Signed out')}
  if(!r.ok){let d=j&&j.detail;if(Array.isArray(d))d=d.map(x=>(x.loc?x.loc[x.loc.length-1]+': ':'')+String(x.msg).replace(/^Value error, /,'')).join('; ');throw new Error(d||('Error '+r.status))}
  return j;
}
/* e-signature: read an image file as a data URL; the server re-checks type and size */
function readSig(file){return new Promise((ok,no)=>{
  if(!file)return ok(null);
  if(!/^image\/(png|jpeg)$/.test(file.type))return no(new Error('Signature must be a PNG or JPEG image.'));
  if(file.size>300000)return no(new Error('Signature image is too large (max 300 KB). Crop it or save as PNG.'));
  const r=new FileReader();r.onload=()=>ok(String(r.result));r.onerror=()=>no(new Error('Could not read the file.'));r.readAsDataURL(file)})}
const err=(sel,m)=>{const e=$(sel);e.textContent=m;e.hidden=!m};
/* theme (shared key with the main app) */
const MOON='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/></svg>',SUN='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M2 12h2M20 12h2"/></svg>';
function theme(t){document.documentElement.setAttribute('data-theme',t);try{localStorage.setItem('pdms-theme',t)}catch(e){}$('#themeBtn').innerHTML=(t==='dark'?SUN+'<span>Light mode</span>':MOON+'<span>Dark mode</span>')}
let t0='light';try{t0=localStorage.getItem('pdms-theme')||'light'}catch(e){}theme(t0);
$('#themeBtn').onclick=()=>theme(document.documentElement.getAttribute('data-theme')==='dark'?'light':'dark');
$('#logoutBtn').onclick=async()=>{try{await api('POST','/api/logout')}catch(e){}location.href='/'};

async function loadSettings(){const s=await api('GET','/api/admin/settings');$('#s-vhp').value=s.vhp_name;$('#s-dn').value=s.doctor_name;$('#s-dq').value=s.doctor_qualification}
$('#setForm').onsubmit=async e=>{e.preventDefault();try{await api('PUT','/api/admin/settings',{vhp_name:$('#s-vhp').value.trim(),doctor_name:$('#s-dn').value.trim(),doctor_qualification:$('#s-dq').value.trim()});toast('Settings saved');loadAudit()}catch(x){toast(x.message)}};

async function loadUsers(){
  const {users}=await api('GET','/api/admin/users');
  $('#users').innerHTML=users.map(u=>u.role==='admin'?`<tr><td><b>${esc(u.username)}</b></td><td>admin</td><td>${esc(u.display_name)}</td><td></td><td>yes</td><td class="meta">use “Your account”</td><td></td></tr>`:
    `<tr data-id="${u.id}"><td><b>${esc(u.username)}</b></td><td><select data-f="role"><option value="assistant"${u.role==='assistant'?' selected':''}>assistant</option><option value="doctor"${u.role==='doctor'?' selected':''}>doctor</option></select></td>
    <td><input data-f="display_name" value="${esc(u.display_name)}" maxlength="120"></td><td><input data-f="qualification" value="${esc(u.qualification)}" maxlength="200"></td>
    <td>${u.role==='doctor'?`${u.has_signature?`<img class="sig-prev" src="/api/users/${u.id}/signature?v=${esc((u.signature_updated||'').replace(/:/g,''))}" alt="signature">`:'<span class="meta">none</span>'}<input type="file" data-sig accept="image/png,image/jpeg" aria-label="Upload signature" style="margin-top:4px">${u.has_signature?'<label class="meta"><input type="checkbox" data-sigdel style="width:auto"> remove</label>':''}`:'<span class="meta">–</span>'}</td>
    <td><input type="checkbox" data-f="active"${u.active?' checked':''} aria-label="Active" style="width:auto"></td><td><input data-f="password" type="password" placeholder="leave blank" autocomplete="new-password" maxlength="200"></td>
    <td><button class="btn sm primary" type="button" data-save>Save</button></td></tr>`).join('');
}
$('#users').onclick=async e=>{
  const b=e.target.closest('[data-save]');if(!b)return;const tr=b.closest('tr');const g=f=>tr.querySelector(`[data-f="${f}"]`);
  const body={role:g('role').value,display_name:g('display_name').value.trim(),qualification:g('qualification').value.trim(),active:g('active').checked};
  if(g('password').value)body.password=g('password').value;
  try{
    const sf=tr.querySelector('[data-sig]'),sd=tr.querySelector('[data-sigdel]');
    if(sf&&sf.files[0])body.signature=await readSig(sf.files[0]);else if(sd&&sd.checked)body.signature='';
    await api('PUT','/api/admin/users/'+tr.dataset.id,body);toast('User saved');loadUsers();loadAudit()}catch(x){toast(x.message)}
};
$('#newUser').onsubmit=async e=>{e.preventDefault();err('#nuErr','');
  try{const role=$('#n-r').value;const sig=role==='doctor'?await readSig($('#n-sig').files[0]):null;
    await api('POST','/api/admin/users',{username:$('#n-u').value.trim().toLowerCase(),role,display_name:$('#n-d').value.trim(),password:$('#n-p').value,qualification:$('#n-q').value.trim(),signature:sig});
    e.target.reset();$('#n-sig-prev').hidden=true;syncRole();toast('User created');loadUsers();loadAudit()}catch(x){err('#nuErr',x.message)}};

function syncRole(){$('#n-sig-wrap').hidden=$('#n-r').value!=='doctor'}
$('#n-r').onchange=syncRole;syncRole();
$('#n-sig').onchange=async()=>{err('#nuErr','');try{const d=await readSig($('#n-sig').files[0]);$('#n-sig-prev').src=d||'';$('#n-sig-prev').hidden=!d}catch(x){err('#nuErr',x.message);$('#n-sig').value=''}};
let ADV=[];
function renderAdv(){$('#adv').innerHTML=ADV.map((a,i)=>`<tr data-i="${i}"><td><input data-f="key" value="${esc(a.key)}" maxlength="40"${a.saved?' readonly':''} style="max-width:130px"></td><td><input data-f="en" value="${esc(a.en)}" maxlength="300"></td><td><input data-f="bn" value="${esc(a.bn)}" maxlength="300"></td><td><input type="checkbox" data-f="active"${a.active?' checked':''} style="width:auto" aria-label="Active"></td><td><button class="btn sm" type="button" data-up>↑</button> <button class="btn sm" type="button" data-del>×</button></td></tr>`).join('')}
function readAdv(){document.querySelectorAll('#adv tr').forEach(tr=>{const a=ADV[+tr.dataset.i];tr.querySelectorAll('[data-f]').forEach(el=>{a[el.dataset.f]=el.type==='checkbox'?el.checked:el.value.trim()})})}
async function loadAdv(){ADV=(await api('GET','/api/admin/advice')).items.map(a=>Object.assign(a,{saved:true}));renderAdv()}
$('#adv').onclick=e=>{const tr=e.target.closest('tr');if(!tr)return;readAdv();const i=+tr.dataset.i;
  if(e.target.closest('[data-del]')){ADV.splice(i,1);renderAdv()}else if(e.target.closest('[data-up]')&&i>0){[ADV[i-1],ADV[i]]=[ADV[i],ADV[i-1]];renderAdv()}};
$('#advAdd').onclick=()=>{readAdv();ADV.push({key:'',en:'',bn:'',active:true});renderAdv();const ins=document.querySelectorAll('#adv input[data-f="key"]');ins[ins.length-1].focus()};
$('#advSave').onclick=async()=>{readAdv();err('#advErr','');
  try{await api('PUT','/api/admin/advice',{items:ADV.map(a=>({key:a.key,en:a.en,bn:a.bn,active:a.active}))});toast('Advice presets saved');loadAdv();loadAudit()}catch(x){err('#advErr',x.message)}};

let auOff=0;const AU=50;
async function loadAudit(){const j=await api('GET',`/api/admin/audit?limit=${AU}&offset=${auOff}`);
  $('#auditSub').textContent=`${j.total} entries · showing ${j.total?auOff+1:0}–${Math.min(auOff+AU,j.total)}`;
  $('#audit').innerHTML=j.items.map(r=>`<tr><td class="num">${esc(r.ts.replace('T',' ').slice(0,19))}</td><td>${esc(r.user)}</td><td>${esc(r.action)}</td><td>${esc(r.entity)}${r.entity_id?' #'+r.entity_id:''}</td><td><code>${esc(r.details?JSON.stringify(r.details):'')}</code></td></tr>`).join('');
  $('#auPrev').disabled=auOff===0;$('#auNext').disabled=auOff+AU>=j.total}
$('#auPrev').onclick=()=>{auOff=Math.max(0,auOff-AU);loadAudit()};$('#auNext').onclick=()=>{auOff+=AU;loadAudit()};

$('#pwForm').onsubmit=async e=>{e.preventDefault();err('#pwErr','');if($('#pw-n').value!==$('#pw-n2').value){err('#pwErr','The new passwords do not match.');return}
  try{await api('POST','/api/account/password',{current:$('#pw-c').value,new:$('#pw-n').value});e.target.reset();toast('Password changed')}catch(x){err('#pwErr',x.message)}};

(async()=>{
  let me;try{me=await api('GET','/api/me')}catch(e){return}
  if(me.user.role!=='admin'){location.href='/';return}
  $('#who').textContent='Signed in as '+me.user.username;$('#adm').hidden=false;
  await Promise.all([loadSettings(),loadUsers(),loadAdv(),loadAudit()]);
})();
})();
