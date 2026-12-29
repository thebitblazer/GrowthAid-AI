const version='growthaid-public-v3';
const assets=['/static/style.css','/static/ui.js','/static/offline.html','/static/icon-192.png','/static/icon-512.png'];
self.addEventListener('install',event=>event.waitUntil(
  caches.open(version).then(cache=>cache.addAll(assets)).then(()=>self.skipWaiting())
));
self.addEventListener('activate',event=>event.waitUntil((async()=>{
  for(const name of await caches.keys()){
    if(name.startsWith('growthaid-public-') && name!==version) await caches.delete(name);
  }
  await self.clients.claim();
})()));
self.addEventListener('fetch',event=>{
  const req=event.request, url=new URL(req.url);
  if(req.method!=='GET'||url.origin!==self.location.origin) return;
  if(assets.includes(url.pathname)&&!url.search){
    event.respondWith(fetch(req).catch(()=>caches.match(url.pathname,{cacheName:version})));
  } else if(req.mode==='navigate'){
    event.respondWith(fetch(req,{cache:'no-store'}).catch(()=>caches.match('/static/offline.html',{cacheName:version})));
  }
});
self.addEventListener('push',event=>event.waitUntil(self.registration.showNotification(
  'GrowthAid',{body:'Open your inbox to review an update.',tag:'growthaid',icon:'/static/icon-192.png'}
)));
self.addEventListener('notificationclick',event=>{
  event.notification.close();
  event.waitUntil(self.clients.openWindow('/inbox'));
});
