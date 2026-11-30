const SCOPE=new URL(self.registration.scope);
const CACHE='growthevo-shell:'+SCOPE.href;
const asset=path=>new URL(path,SCOPE).toString();
const ASSETS=['./','./assets/styles.css','./assets/layout.css','./assets/dashboard.css','./assets/agent.css','./assets/product-pages.css','./assets/responsive.css','./assets/fidelity.css','./assets/cyber-surface.css','./assets/agent-workspace.css','./assets/data.js','./assets/auth.js','./assets/runtime-ui.js','./assets/product-data.js','./assets/product-advanced-data.js','./assets/views.js','./assets/dashboard-page.js','./assets/pages.js','./assets/live-pages.js','./assets/growth-operations.js','./assets/app.js','./assets/agent-workspace.js','./assets/config.js','./assets/icon.svg','./manifest.webmanifest'].map(asset);
const SHELL=new Set(ASSETS);
const ROOT=asset('./');
function isApi(url){
  if(url.origin!==SCOPE.origin)return false;
  const base=SCOPE.pathname.endsWith('/')?SCOPE.pathname:SCOPE.pathname+'/';
  const apiRoot=`${base}api`;
  return url.pathname===apiRoot||url.pathname.startsWith(`${apiRoot}/`);
}
async function networkFirst(request){
  try{
    const response=await fetch(request);
    if(response.ok){
      const cache=await caches.open(CACHE);
      await cache.put(request,response.clone());
    }
    return response;
  }catch(error){
    const hit=await (await caches.open(CACHE)).match(request);
    return hit||Response.error();
  }
}
self.addEventListener('install',event=>event.waitUntil(caches.open(CACHE).then(cache=>cache.addAll(ASSETS)).then(()=>self.skipWaiting())));
async function cleanShellCache(){
  const cache=await caches.open(CACHE);
  for(const request of await cache.keys()){
    if(!SHELL.has(request.url))await cache.delete(request);
  }
  // Only retire the known old unscoped cache if all entries belong to this
  // shell. Other applications on the same origin must keep their caches.
  const legacy='growthevo-shell-nightfall-evidence';
  if((await caches.keys()).includes(legacy)){
    const old=await caches.open(legacy);
    if((await old.keys()).every(request=>SHELL.has(request.url)))await caches.delete(legacy);
  }
}
self.addEventListener('activate',event=>event.waitUntil(cleanShellCache().then(()=>self.clients.claim())));
self.addEventListener('fetch',event=>{
  const request=event.request;
  if(request.method!=='GET')return;
  const url=new URL(request.url);
  // API traffic must retain true network/error semantics. Never cache it or replace it with HTML.
  if(url.origin!==SCOPE.origin||isApi(url))return;
  if(request.mode==='navigate'){
    event.respondWith(fetch(request).catch(()=>caches.open(CACHE).then(cache=>cache.match(ROOT)).then(hit=>hit||Response.error())));
    return;
  }
  if(!SHELL.has(url.toString()))return;
  // Asset names are intentionally stable, so prefer network while online and use precache only offline.
  event.respondWith(networkFirst(request));
});
