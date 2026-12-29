document.querySelector('#back')?.addEventListener('click',()=>history.back());
document.querySelectorAll('form').forEach(f=>f.addEventListener('submit',()=>f.setAttribute('aria-busy','true')));
window.addEventListener('pageshow',()=>document.querySelectorAll('form').forEach(f=>f.removeAttribute('aria-busy')));
const chart=document.getElementById('chart'),metric=document.getElementById('metric');
if(chart){
 const rows=JSON.parse(chart.dataset.series),refs=JSON.parse(chart.dataset.reference);
 function draw(){
  let [key,attr]=metric.value.split('-'),ref=refs[key];
  const pts=rows.map(r=>{
   let a=!attr?null:key==='WHZ'?(r.indicators.WFL||r.indicators.WFH):r.indicators[key];
   return [r.days,attr?a?.[attr]:r[key],r.day];
  });
  if(!ref)ref=refs.kg.map(([d])=>attr==='z'?[d,-2,0,2]:[d,2.28,50,97.72]);
  const values=ref.flatMap(r=>r.slice(1)).concat(pts.map(p=>p[1]).filter(Number.isFinite));
  const low=Math.min(...values),high=Math.max(...values),start=ref[0][0],end=ref.at(-1)[0];
  const X=d=>56+564*(d-start)/(end-start),Y=v=>234-206*(v-low)/(high-low);
  let s='<svg viewBox="0 0 660 290" role="img" aria-label="Growth by age in days">';
  for(let i=0;i<=4;i++){
   let v=low+(high-low)*i/4,d=start+(end-start)*i/4;
   s+='<path stroke="#dfe7e7" d="M56 '+Y(v)+'H620"/><text x="46" y="'+(Y(v)+5)+'" text-anchor="end">'+v.toFixed(1)+'</text><text x="'+X(d)+'" y="262" text-anchor="middle">'+Math.round(d)+'</text>';
  }
  s+='<text x="336" y="286" text-anchor="middle">Age (days)</text>';
  for(let i=1;i<=3;i++) s+='<polyline fill="none" stroke="'+(i===2?'#80adb0':'#c8a876')+'" stroke-dasharray="6 4" stroke-width="2" points="'+ref.map(r=>X(r[0])+','+Y(r[i])).join(' ')+'"/>';
  let readable=[];
  pts.forEach(([d,v,date],i)=>{
   if(!Number.isFinite(v))return;
   const prev=pts[i-1];
   if(prev&&Number.isFinite(prev[1]))s+='<path stroke="#007467" stroke-width="3.5" d="M'+X(prev[0])+' '+Y(prev[1])+'L'+X(d)+' '+Y(v)+'"/>';
   let desc=date+' · Day '+d+' · '+v;
   readable.push(desc);
   s+='<circle tabindex="0" cx="'+X(d)+'" cy="'+Y(v)+'" r="6" fill="#007467" stroke="white" stroke-width="2"><title>'+desc+'</title></circle>';
  });
  chart.innerHTML=s+'</svg>';
  document.querySelector('#legend').textContent='● Recorded visits    /    Dashed WHO references at −2, median and +2 SD';
  const out=document.querySelector('#readout');
  out.textContent=readable.at(-1)||'No applicable measurements';
  chart.querySelectorAll('circle').forEach(c=>['focus','pointerenter','click'].forEach(ev=>c.addEventListener(ev,()=>out.textContent=c.textContent)));
 }
 metric.addEventListener('change',draw);draw();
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
