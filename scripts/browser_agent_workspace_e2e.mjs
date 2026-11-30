// Real Chromium -> API -> PostgreSQL -> browser confirmation loop.
// Only the model is deterministic; no browser API interception.
import assert from "node:assert/strict";
const base="http://127.0.0.1:8767";
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
let target;
for(let i=0;i<120;i++){
  try{target=(await (await fetch("http://127.0.0.1:9223/json/list")).json()).find(t=>t.type==="page"&&t.url.startsWith(base));if(target)break;}catch{}
  await sleep(250);
}
assert.ok(target,"browser target unavailable");
const ws=new WebSocket(target.webSocketDebuggerUrl);
await new Promise((r,j)=>{ws.addEventListener("open",r,{once:true});ws.addEventListener("error",j,{once:true})});
let seq=0;
const call=(method,params={})=>new Promise((resolve,reject)=>{
  const id=++seq;
  const listener=e=>{const m=JSON.parse(e.data);if(m.id!==id)return;ws.removeEventListener("message",listener);m.error?reject(Error(m.error.message)):resolve(m.result)};
  ws.addEventListener("message",listener);
  ws.send(JSON.stringify({id,method,params}));
});
let dialogs=0;
ws.addEventListener("message",e=>{
  const m=JSON.parse(e.data);
  if(m.method==="Page.javascriptDialogOpening"){dialogs++;void call("Page.handleJavaScriptDialog",{accept:true});}
});
async function evaluate(expression){
  const r=await call("Runtime.evaluate",{expression,awaitPromise:true,returnByValue:true});
  if(r.exceptionDetails)throw Error(JSON.stringify(r.exceptionDetails));
  return r.result.value;
}
async function wait(expression,label){
  for(let i=0;i<160;i++){try{if(await evaluate(expression))return;}catch{}await sleep(100);}
  throw Error("Timed out: "+label+"; "+String(await evaluate("document.querySelector('#view')?.innerText.slice(0,1100)")));
}
async function api(path){
  if(path!=="/api/campaigns"&&!/^\/api\/agent\/runs\/op_(?:[a-f0-9]{16}|[a-f0-9]{32})(?:\/events)?$/.test(path))throw Error("Unexpected fixture API path");
  const url=new URL("http://127.0.0.1:8767");
  url.pathname=path;
  const response=await fetch(url,{redirect:"error"});
  assert.ok(response.ok,path+": "+response.status);
  return response.json();
}
const marker="AGENT_BROWSER_"+Date.now();
const draftGoal=marker+"_draft";
try{
  await call("Page.enable");
  await call("Emulation.setDeviceMetricsOverride",{width:1536,height:1024,deviceScaleFactor:1,mobile:false});
  await wait("typeof go==='function' && typeof runtimeAvailability!=='undefined' && runtimeAvailability==='ready'","real runtime");
  await evaluate("go('agent')");
  await wait("!!document.querySelector('#aw-run-list') && !document.querySelector('#aw-run-list').textContent.includes('读取服务端任务')","history directory");
  assert.equal((await api("/api/campaigns")).filter(c=>c.name===draftGoal).length,0);
  // Editing an authorized prompt revokes the grant; even a programmatic replacement
  // without an input event must not authorize a different task at submission.
  await evaluate("document.querySelector('#agent-input').value='原始授权目标';document.querySelector('#agent-draft-consent').click();true");
  assert.equal(await evaluate("document.querySelector('#agent-draft-consent').checked"),true);
  await evaluate("document.querySelector('#agent-input').value='修改后的目标';document.querySelector('#agent-input').dispatchEvent(new Event('input',{bubbles:true}));true");
  assert.equal(await evaluate("document.querySelector('#agent-draft-consent').checked"),false);
  await evaluate("document.querySelector('#agent-draft-consent').click();true");
  assert.equal(await evaluate("document.querySelector('#agent-draft-consent').checked"),true);
  await evaluate("document.querySelector('#agent-input').value="+JSON.stringify(draftGoal)+"; document.querySelector('#agent-form').requestSubmit();true");
  await wait("!!document.querySelector('[data-agent-progress]') && !!agentActiveRunId","live committed checkpoint before first response");
  assert.equal(await evaluate("agentActiveRunId.length"),35);
  await wait("!!document.querySelector('[data-agent-run-status=needs_consent]') && !agentRequestController","real authorization checkpoint");
  const runId=await evaluate("document.querySelector('[data-agent-run-status=needs_consent]').dataset.agentRunId");
  const path="/api/agent/runs/"+runId;
  const paused=await api(path);
  assert.equal(paused.status,"needs_consent");
  assert.equal(paused.durability,"postgresql");
  assert.equal((await api("/api/campaigns")).filter(c=>c.name===draftGoal).length,0);
  await evaluate("document.querySelector('#agent-input').value='保留的未发送草稿';document.querySelector('#aw-new-session').click();true");
  assert.equal(await evaluate("document.querySelector('#agent-input').value"),"");
  await evaluate("document.querySelector('[data-aw-thread=\"1\"]').click();true");
  assert.equal(await evaluate("document.querySelector('#agent-input').value"),"保留的未发送草稿");
  await evaluate("document.querySelector('[data-agent-inspect]').click();true");
  await wait("!!document.querySelector('#aw-resume-run')","restored detail action");
  assert.equal((await api(path)).status,"needs_consent","opening detail must not resume");
  assert.equal((await api("/api/campaigns")).filter(c=>c.name===draftGoal).length,0);
  await call("Page.reload");
  await wait("typeof runtimeAvailability!=='undefined' && runtimeAvailability==='ready' && !!document.querySelector('[data-aw-run=\""+runId+"\"]')","persistent history after reload");
  await evaluate("document.querySelector('[data-aw-run=\""+runId+"\"]').click();true");
  await wait("!!document.querySelector('#aw-resume-run')","recovered inspector");
  assert.equal((await api(path)).status,"needs_consent");
  await evaluate("document.querySelector('#aw-resume-run').click();true");
  await wait("!agentRequestController && document.querySelector('[data-agent-run-id=\""+runId+"\"]')?.dataset.agentRunStatus==='completed'","explicit recovery, actual browser receipt and continuation");
  assert.ok(dialogs>=1,"explicit draft consent dialog did not open");
  const complete=await api(path);
  assert.equal(complete.status,"completed");
  assert.equal(complete.has_draft_write,true);
  assert.equal(complete.steps.find(s=>s.tool==="campaign.draft").ui_confirmation,"confirmed");
  assert.equal((await api("/api/campaigns")).filter(c=>c.name===draftGoal&&c.status==="Draft").length,1);
  assert.ok((await api(path+"/events")).some(e=>e.type==="browser_receipt"));
  await evaluate("go('agent')");
  await wait("!!document.querySelector('[data-aw-run=\""+runId+"\"]')","completed history");
  await evaluate("document.querySelector('[data-aw-run=\""+runId+"\"]').click();true");
  await wait("!!document.querySelector('#aw-refresh-run')","completed inspector");
  assert.equal(await evaluate("!!document.querySelector('#aw-resume-run')"),false);
  assert.equal(await evaluate("document.querySelector('#agent-draft-consent').checked"),false);
  await call("Emulation.setDeviceMetricsOverride",{width:390,height:844,deviceScaleFactor:1,mobile:true});
  await evaluate("document.querySelector('#aw-close-context').click(); if(document.querySelector('.aw-shell').dataset.historyOpen!=='true')document.querySelector('#aw-history-toggle').click();true");
  await wait("getComputedStyle(document.querySelector('#aw-history-panel')).display!=='none'","mobile history");
  await evaluate("document.querySelector('[data-aw-run=\""+runId+"\"]').click();true");
  await wait("getComputedStyle(document.querySelector('#aw-context-panel')).display!=='none' && !!document.querySelector('#aw-refresh-run')","mobile inspector");
  assert.equal(await evaluate("getComputedStyle(document.querySelector('#aw-history-panel')).display"),"none");
  assert.equal(await evaluate("document.documentElement.scrollWidth<=window.innerWidth+1"),true);
  const cancelGoal=marker+"_cancel_draft";
  await evaluate("document.querySelector('#aw-close-context').click();document.querySelector('#agent-input').value="+JSON.stringify(cancelGoal)+";document.querySelector('#agent-form').requestSubmit();true");
  await wait("!agentRequestController && !!document.querySelector('[data-agent-run-status=needs_consent]')","second task requires fresh consent");
  const cancelId=await evaluate("document.querySelector('[data-agent-run-status=needs_consent]').dataset.agentRunId");
  await evaluate("document.querySelector('[data-agent-inspect=\""+cancelId+"\"]').click();true");
  await wait("!!document.querySelector('#aw-cancel-run')","cancel recovery action");
  await evaluate("document.querySelector('#aw-cancel-run').click();true");
  await wait("document.querySelector('#aw-run-detail')?.textContent.includes('已取消')","confirmed server cancellation");
  assert.equal((await api("/api/agent/runs/"+cancelId)).status,"cancelled");
  assert.equal((await api("/api/campaigns")).filter(c=>c.name===cancelGoal).length,0);
  // Stop the initial request while the model is still awaiting its first step.
  await evaluate("go('agent')");
  await evaluate("document.querySelector('#agent-input').value="+JSON.stringify(marker+"_stop_draft")+";document.querySelector('#agent-form').requestSubmit();true");
  await wait("!!document.querySelector('[data-agent-progress]') && !!agentActiveRunId","in-flight checkpoint before stop");
  const stoppedId=await evaluate("agentActiveRunId");
  await evaluate("document.querySelector('#agent-form button[type=submit]').click();true");
  await wait("!agentRequestController && !agentCancelPending","stop settled");
  assert.equal((await api("/api/agent/runs/"+stoppedId)).status,"cancelled");
  assert.equal((await api("/api/campaigns")).filter(c=>c.name===marker+"_stop_draft").length,0);
  // The native transport uses the same task journal. Start on mobile, inspect
  // and explicitly authorize on desktop, then read the completed record on mobile.
  globalThis.__DEV__=true;
  process.env.EXPO_PUBLIC_GROWTHEVO_API="http://127.0.0.1:8767";
  const mobile=await import("../apps/mobile/src/api.ts");
  const mobileGoal=marker+"_mobile_draft";
  const {request_id}=await mobile.getAgentRequestId();
  const mobileId="op_"+request_id;
  const pendingMobile=mobile.runAgent(mobileGoal,request_id,false);
  let live=null;
  for(let attempt=0;attempt<30;attempt++){
    try{live=await mobile.getAgentProgress(mobileId);if(live.status==="running")break;}catch{}
    await sleep(100);
  }
  assert.equal(live?.status,"running");
  assert.equal((await pendingMobile).status,"needs_consent");
  assert.ok((await mobile.getAgentDirectory()).items.some(item=>item.run_id===mobileId));
  await call("Emulation.setDeviceMetricsOverride",{width:1536,height:1024,deviceScaleFactor:1,mobile:false});
  await evaluate("go('agent')");
  await evaluate("refreshAgentWorkspaceHistory()");
  const selector=JSON.stringify('[data-aw-run="'+mobileId+'"]');
  await wait("!!document.querySelector("+selector+")","native-created task in desktop history");
  await evaluate("document.querySelector("+selector+").click();true");
  await wait("!!document.querySelector('#aw-resume-run')","native task inspector");
  await evaluate("document.querySelector('#aw-resume-run').click();true");
  const cardSelector=JSON.stringify('[data-agent-run-id="'+mobileId+'"]');
  await wait("!agentRequestController && document.querySelector("+cardSelector+")?.dataset.agentRunStatus==='completed'","desktop completes native-started task");
  assert.equal((await mobile.getAgentRun(mobileId)).status,"completed");
  assert.ok((await mobile.getAgentEvents(mobileId)).some(event=>event.type==="browser_receipt"));
  assert.equal((await api("/api/campaigns")).filter(c=>c.name===mobileGoal&&c.status==="Draft").length,1);
  // A change initiated from a second device must update the open Web
  // inspector without a manual refresh or a replay of the operation.
  const syncGoal=marker+"_cross_device_cancel_draft";
  const syncRequest=(await mobile.getAgentRequestId()).request_id;
  const syncId="op_"+syncRequest;
  assert.equal((await mobile.runAgent(syncGoal,syncRequest,false)).status,"needs_consent");
  await evaluate("go('agent')");
  await evaluate("inspectAgentWorkspaceRun("+JSON.stringify(syncId)+")");
  await wait("!!document.querySelector('#aw-resume-run')","cross-device paused task inspector");
  assert.equal((await mobile.cancelAgent(syncId)).status,"cancelled");
  await wait("document.querySelector('.aw-inspector-head strong')?.textContent==='已取消' && !document.querySelector('#aw-resume-run')","automatic cross-device cancellation update");
  assert.equal((await api("/api/campaigns")).filter(c=>c.name===syncGoal).length,0);
  console.log("AGENT_WORKSPACE_POSTGRES_BROWSER_PASS",runId,cancelId,mobileId,syncId);
}finally{ws.close()}
