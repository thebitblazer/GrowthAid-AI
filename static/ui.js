document.querySelector('#back')?.addEventListener('click',()=>history.back());
document.querySelectorAll('form').forEach(f=>f.addEventListener('submit',()=>f.setAttribute('aria-busy','true')));
window.addEventListener('pageshow',()=>document.querySelectorAll('form').forEach(f=>f.removeAttribute('aria-busy')));
// Each opening rechecks authorization, consent and record revision on the server.
document.querySelectorAll('details.survey').forEach(panel=>{
 const form=panel.querySelector('form'), target=panel.querySelector('.research-results');
 const pending=new Map();
 function clear(){
  pending.forEach(c=>c.abort());
  pending.clear();
  target.replaceChildren();
 }
 panel.addEventListener('toggle',async event=>{
  const section=event.target;
  if(section!==panel&&!section.dataset.outcome)return;
  if(section===panel)clear();
  else pending.get(section)?.abort();
  const content=section===panel?target:section.querySelector('div');
  content.replaceChildren();
  if(!section.open||!panel.open)return;
  const controller=new AbortController();
  pending.set(section,controller);
  content.textContent='Loading…';
  const body=new FormData(form);
  if(section.dataset.outcome)body.set('outcome',section.dataset.outcome);
  try{
   const response=await fetch(form.action,{method:'POST',body,
     cache:'no-store',redirect:'error',signal:controller.signal});
   if(!response.ok)throw Error();
   const html=await response.text();
   if(!controller.signal.aborted)content.innerHTML=html;
  }catch{
   if(!controller.signal.aborted){
    clear();
    target.textContent='Estimates unavailable. Refresh the record and check consent.';
   }
  }finally{
   if(pending.get(section)===controller)pending.delete(section);
  }
 },true);
 window.addEventListener('pagehide',()=>{clear();panel.open=false;});
});
const chart=document.getElementById('chart'),metric=document.getElementById('metric');
if(chart){
 const rows=JSON.parse(chart.dataset.series),refs=JSON.parse(chart.dataset.reference);
 const projections=JSON.parse(chart.dataset.projections);
 const panel=document.querySelector('#projection-panel');
 const out=document.querySelector('#readout');
 function draw(){
  const width=Math.max(260,chart.clientWidth),right=width-22;
  const [key,attr]=metric.value.split('-');
  const unit={kg:' kg',size:' cm',bmi:' kg/m²'}[key] || (attr==='pct'?'%':' SD');
  const pts=rows.map(r=>{
   const indicator=!attr?null:key==='WHZ'?(r.indicators.WFL||r.indicators.WFH):r.indicators[key];
   return [r.days,attr?indicator?.[attr]:r[key],r.day];
  });
  const last=pts.at(-1);
  const future=['kg','size'].includes(key)
    ? projections.map(p=>[last[0]+p.days,p[key],p.day]) : [];
  const projected=future.length>0;
  document.querySelector('.projection-key').hidden=!projected;
  if(panel){
   panel.hidden=!projected;
   panel.querySelectorAll('[data-unit]').forEach(el=>el.hidden=el.dataset.unit!==key);
  }
  const ref=refs[key]||refs.kg.map(([d])=>attr==='z'?[d,-2,0,2]:[d,2.28,50,97.72]);
  const values=ref.flatMap(r=>r.slice(1)).concat([...pts,...future].map(p=>p[1]).filter(Number.isFinite));
  const low=Math.min(...values),high=Math.max(...values),start=ref[0][0],end=ref.at(-1)[0];
  const X=d=>48+(right-48)*(d-start)/(end-start),Y=v=>222-192*(v-low)/(high-low);
  const coords=points=>points.map(([d,v])=>X(d)+','+Y(v)).join(' ');
  let s='<svg viewBox="0 0 '+width+' 276" role="group" aria-label="Growth by age in days">';
  if(projected){
   s+='<rect x="'+X(last[0])+'" y="22" width="'+(right-X(last[0]))+'" height="208" fill="#eff6ff"/>';
  }
  for(let i=0;i<=4;i++){
   const v=low+(high-low)*i/4,d=start+(end-start)*i/4;
   s+='<path stroke="#dfe7e7" d="M48 '+Y(v)+'H'+right+'"/><text x="41" y="'+(Y(v)+5)+'" text-anchor="end">'+v.toFixed(1)+'</text><text x="'+X(d)+'" y="248" text-anchor="middle">'+Math.round(d)+'</text>';
  }
  s+='<text x="'+width/2+'" y="270" text-anchor="middle">Age (days)</text>';
  for(let i=1;i<=3;i++) s+='<polyline fill="none" stroke="'+(i===2?'#80adb0':'#c8a876')+'" stroke-dasharray="2 4" stroke-width="2" points="'+coords(ref.map(r=>[r[0],r[i]]))+'"/>';
  if(projected){
   s+='<path class="history-end" stroke="#526479" stroke-dasharray="4 3" d="M'+X(last[0])+' 20V230"/>';
   s+='<polyline class="projection-line" fill="none" stroke="#175ec4" stroke-width="3" stroke-dasharray="7 4" points="'+coords([last,...future])+'"/>';
  }
  let latest='No applicable measurements';
  pts.forEach(([d,v,date],i)=>{
   if(!Number.isFinite(v))return;
   const prev=pts[i-1];
   if(prev&&Number.isFinite(prev[1]))s+='<path stroke="#007467" stroke-width="3.5" d="M'+X(prev[0])+' '+Y(prev[1])+'L'+X(d)+' '+Y(v)+'"/>';
   latest='Recorded · '+date+' · Day '+d+' · '+v+unit;
   s+='<circle tabindex="0" cx="'+X(d)+'" cy="'+Y(v)+'" r="6" fill="#007467" stroke="white" stroke-width="2"><title>'+latest+'</title></circle>';
  });
  future.forEach(([d,v,date])=>{
   const desc='Illustrative projection · '+date+' · +'+(d-last[0])+' days · '+v+unit;
   s+='<rect class="projection-point" tabindex="0" transform="translate('+X(d)+' '+Y(v)+') rotate(45)" x="-6" y="-6" width="12" height="12" fill="#175ec4" stroke="white" stroke-width="2"><title>'+desc+'</title></rect>';
  });
  chart.innerHTML=s+'</svg>';
  out.textContent=latest;
 }
 for(const event of ['focusin','pointerover','click']){
  chart.addEventListener(event,e=>{
   const point=e.target.closest('[tabindex]');
   if(point)out.textContent=point.textContent;
  });
 }
 metric.addEventListener('change',draw);
 draw();
 let previousWidth=chart.clientWidth;
 new ResizeObserver(()=>{
  if(chart.clientWidth!==previousWidth){
   previousWidth=chart.clientWidth;
   draw();
  }
 }).observe(chart);
}

const install=document.querySelector('#install'), permit=document.querySelector('#permit');
if('serviceWorker' in navigator){
  navigator.serviceWorker.register('/sw.js').catch(()=>{});
}
let deferredInstall;
window.addEventListener('beforeinstallprompt',event=>{
  event.preventDefault();
  deferredInstall=event;
  install.hidden=false;
});
install?.addEventListener('click',async()=>{
  if(!deferredInstall)return;
  await deferredInstall.prompt();
  deferredInstall=null;
  install.hidden=true;
});
permit?.addEventListener('click',async()=>{
  const status=document.querySelector('#permission-status');
  if(document.body.dataset.alerts!=='on'){
    status.textContent='Select browser alerts and save preferences first.';
    return;
  }
  try{
    if(!('Notification' in window)||!('serviceWorker' in navigator))throw Error();
    if(await Notification.requestPermission()!=='granted'){
      status.textContent='Permission declined. In-app reminders remain available.';
      return;
    }
    const reg=await navigator.serviceWorker.ready;
    if(permit.dataset.key){
      const base=permit.dataset.key.replace(/-/g,'+').replace(/_/g,'/');
      const key=Uint8Array.from(atob(base),c=>c.charCodeAt(0));
      const sub=await reg.pushManager.subscribe({userVisibleOnly:true,applicationServerKey:key});
      const response=await fetch('/inbox/device',{method:'POST',body:new URLSearchParams({
        csrf:document.querySelector('#preferences [name=csrf]').value,subscription:JSON.stringify(sub)
      })});
      if(response.status!==204)throw Error();
      status.textContent='Device registered. Signing out removes remote alerts.';
    }else status.textContent='Browser alerts enabled while the app is open.';
  }catch{
    status.textContent='Device alerts unavailable. Check your inbox instead.';
  }
});
const badge=document.querySelector('#unread');
if(badge){
  let previous=Number(badge.textContent);
  const timer=setInterval(async()=>{
    try{
      const response=await fetch('/inbox/count',{cache:'no-store'});
      if(response.redirected||!response.ok){clearInterval(timer);return;}
      const data=await response.json();
      badge.textContent=data.unread;
      const notify=data.unread>previous && data.browser;
      previous=data.unread;
      if(notify && 'Notification' in window && Notification.permission==='granted'){
        const reg=await navigator.serviceWorker.ready;
        await reg.showNotification('GrowthAid',{tag:'growthaid',body:'Open your inbox to review an update.'});
      }
    }catch{ /* The local inbox is authoritative. */ }
  },60000);
}
window.addEventListener('pageshow',e=>{if(e.persisted)location.reload();});
const dob=document.querySelector('[name=dob]'), order=document.querySelector('[name=Birth_Order]');
function applyApplicability(){
  if(!dob?.value)return;
  const [year,month,day]=dob.value.split('-').map(Number);
  const now=new Date();
  const age=(now.getFullYear()-year)*12+now.getMonth()+1-month-(now.getDate()<day);
  for(const [name,disabled] of [['meals',age<6],['prior_months',order?.value==='First']]){
    const input=document.querySelector('[name='+name+']');
    const state=document.querySelector('[name='+name+'_state]');
    if(!input||!state)continue;
    input.disabled=disabled;
    if(disabled)state.value='Not applicable';
    else if(state.dataset.auto && state.value==='Not applicable')state.value='';
    state.dataset.auto=disabled?'yes':'';
  }
}
dob?.addEventListener('change',applyApplicability);
order?.addEventListener('change',applyApplicability);
applyApplicability();
