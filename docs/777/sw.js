// 777 שיטתי: network-first — תמיד מנסה לקחת את הגרסה העדכנית, ורק בלי אינטרנט משתמש בעותק שמור
const C='p777-v1';
self.addEventListener('install',e=>self.skipWaiting());
self.addEventListener('activate',e=>e.waitUntil(caches.keys().then(ks=>Promise.all(ks.filter(k=>k!==C).map(k=>caches.delete(k)))).then(()=>self.clients.claim())));
self.addEventListener('fetch',e=>{
  const r=e.request;if(r.method!=='GET'||new URL(r.url).origin!==location.origin)return;
  e.respondWith(fetch(r,{cache:'no-store'}).then(res=>{const c=res.clone();caches.open(C).then(x=>x.put(r.url.split('?')[0],c));return res}).catch(()=>caches.match(r.url.split('?')[0]).then(m=>m||caches.match('index.html'))));
});
