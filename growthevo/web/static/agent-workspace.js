/* Agent OS: one task canvas, local conversations and a scoped server task directory. */
const WORKSPACE_TOOL_LABELS={
  'workspace.read':'读取工作区','growth.feature_catalog':'读取用户特征定义',
  'growth.audience_insights':'分析人群汇总','page.navigate':'打开站内页面',
  'campaign.draft':'创建活动草案','approval.review':'申请人工审核','ui.control':'操作界面控件'
};
const WORKSPACE_EFFECT_LABELS={read:'只读',navigation:'站内导航',draft:'需用户授权',approval:'需要人工处理',ui_intent:'待浏览器确认'};
const agentWorkspaceSessions=[{id:1,title:'当前会话',nodes:null,draft:''}];
let agentWorkspaceActive=1,agentWorkspaceCounter=1,awHistoryEpoch=0,awDetailEpoch=0;
let awRunFilter='all',awRunId=null;
const preWorkspaceRender=render,preWorkspaceGo=go;

function activeWorkspaceSession(){return agentWorkspaceSessions.find(item=>item.id===agentWorkspaceActive);}
function restoreAgentPortal(){
  const sidecar=$('#agent-sidecar'),body=$('#agent-body'),form=$('#agent-form'),achievement=$('#agent-achievement');
  if(!sidecar||!form||!body||!achievement)return;
  document.body.classList.remove('agent-workspace-route');
  if(sidecar.contains(body)&&sidecar.contains(form))return;
  awHistoryEpoch++;awDetailEpoch++;
  sidecar.insertBefore(body,achievement);sidecar.insertBefore(form,achievement);
}
function storeWorkspaceSession(){
  const current=activeWorkspaceSession(),body=$('#agent-body'),input=$('#agent-input');
  if(!current||!body)return;
  // Detach real DOM nodes, not HTML copies: event handlers remain attached.
  current.nodes=document.createDocumentFragment();
  while(body.firstChild)current.nodes.appendChild(body.firstChild);
  current.draft=input?.value||'';
  current.mode=agentModeIndex;
  current.plan={metric:$('#agent-plan-metric')?.value||'incremental_profit',budget:$('#agent-plan-budget')?.value||'',guardrails:$('#agent-plan-guardrails')?.value||''};
}
function restoreWorkspaceSession(next){
  agentWorkspaceActive=next.id;
  const body=$('#agent-body'),input=$('#agent-input');
  if(next.nodes){body.replaceChildren(next.nodes);next.nodes=null;}else renderAgent();
  if(input)input.value=next.draft||'';
  agentModeIndex=next.mode===1?1:0;
  $('#agent-mode').textContent=AGENT_MODES[agentModeIndex]+'⌄';
  $('#agent-plan-metric').value=next.plan?.metric||'incremental_profit';
  $('#agent-plan-budget').value=next.plan?.budget||'';
  $('#agent-plan-guardrails').value=next.plan?.guardrails||'';
  clearAgentDraftConsent();
  body.scrollTop=body.scrollHeight;
  agentWorkspaceThreads();updateAgentWorkspaceMode();
}
function agentWorkspaceThreads(){
  const container=$('#agent-workspace-threads');if(!container)return;
  container.innerHTML=agentWorkspaceSessions.slice().reverse().map(item=>
    '<button type="button" class="aw-thread '+(item.id===agentWorkspaceActive?'active':'')+'" data-aw-thread="'+item.id+'" aria-pressed="'+(item.id===agentWorkspaceActive)+'"><span aria-hidden="true">◈</span><span>'+esc(item.title)+'</span></button>').join('');
  container.querySelectorAll('[data-aw-thread]').forEach(button=>button.onclick=()=>{
    if(agentRequestController||agentCancelPending){toast('请先停止当前任务');return;}
    const next=agentWorkspaceSessions.find(item=>item.id===Number(button.dataset.awThread));
    if(!next||next.id===agentWorkspaceActive)return;
    storeWorkspaceSession();restoreWorkspaceSession(next);setAwPanel('history',false);
  });
}
function newAgentWorkspaceSession(){
  if(agentRequestController||agentCancelPending){toast('请先停止当前任务');return;}
  if(agentWorkspaceSessions.length>=30){toast('本页会话已达 30 个；重新打开页面可查看服务端任务记录。');return;}
  storeWorkspaceSession();
  const next={id:++agentWorkspaceCounter,title:'新会话 '+agentWorkspaceCounter,nodes:null,draft:''};
  agentWorkspaceSessions.push(next);restoreWorkspaceSession(next);setAwPanel('history',false);$('#agent-input')?.focus();
}
function recordAgentWorkspacePrompt(goal){
  const session=activeWorkspaceSession();
  if(session&&goal&&(session.title==='当前会话'||session.title.startsWith('新会话')))session.title=goal.slice(0,28);
  agentWorkspaceThreads();
}
function clearAgentWorkspaceSession(){
  awHistoryEpoch++;awDetailEpoch++;awRunId=null;awRunFilter='all';
  agentWorkspaceSessions.splice(0,agentWorkspaceSessions.length,{id:1,title:'当前会话',nodes:null,draft:''});
  agentWorkspaceActive=agentWorkspaceCounter=1;
  const body=$('#agent-body'),input=$('#agent-input');
  if(body)renderAgent();if(input)input.value='';clearAgentDraftConsent();
  for(const id of ['aw-run-list','aw-run-detail','aw-tool-list','aw-telemetry']){const el=document.getElementById(id);if(el)el.textContent='工作区身份已清除，请重新连接。';}
  agentWorkspaceThreads();
}
function updateAgentWorkspaceMode(){
  const mode=$('#aw-mode'),hint=$('#aw-mode-hint'),consent=$('#agent-draft-consent'),label=consent?.closest('label');
  const strategy=agentModeIndex===1;
  const options=$('#agent-plan-options');if(options){options.hidden=!strategy;options.querySelectorAll('input,select,textarea').forEach(control=>control.disabled=!strategy||Boolean(agentRequestController)||agentCancelPending);}
  if(mode){mode.textContent=strategy?'策略模式 ▾':'执行模式 ▾';mode.setAttribute('aria-label',strategy?'当前策略模式，切换执行模式':'当前执行模式，切换策略模式');mode.disabled=Boolean(agentRequestController)||agentCancelPending;}
  if(hint)hint.textContent=useDemo?'演示模式 · 不调用真实模型':strategy?'生成建议与实验方案，不执行工具':'读取工作区、调用受控工具，写入草案需单次授权';
  if(label)label.hidden=strategy||useDemo;
  if(consent){if(strategy||useDemo)clearAgentDraftConsent();consent.disabled=strategy||useDemo||Boolean(agentRequestController)||agentCancelPending;}
  const runtime=$('#aw-runtime');if(runtime){runtime.textContent=$('.online-text')?.textContent||'连接待确认';runtime.title=$('.online-text')?.title||'';}
}
function setAwPanel(name,show){
  const shell=$('.aw-shell');if(!shell)return;
  const key=name==='history'?'historyOpen':'contextOpen';
  shell.dataset[key]=String(show);
  const button=$('#aw-'+name+'-toggle');if(button)button.setAttribute('aria-expanded',String(show));
}
function awTime(seconds){return Number.isFinite(seconds)?new Date(seconds*1000).toLocaleString('zh-CN',{month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit'}):'—';}
function awStatus(status){return AGENT_STATUS_LABELS[status]||'未知状态';}
function awRunTone(status){return ['completed','ui_confirmed'].includes(status)?'good':['cancelled','blocked','tool_failure','provider_failure','ui_failed'].includes(status)?'bad':'pending';}
async function refreshAgentWorkspaceHistory(){
  const target=$('#aw-run-list');if(!target)return;
  const epoch=++awHistoryEpoch;
  if(useDemo){target.innerHTML='<p class="aw-empty">演示不生成真实执行记录。连接 API 与模型后，已保存任务会在这里出现。</p>';return;}
  target.innerHTML='<p class="aw-muted" role="status">读取服务端任务…</p>';
  try{
    const directory=await api('/api/agent/runs?limit=30');
    if(epoch!==awHistoryEpoch||!target.isConnected)return;
    const rows=directory.items||[];
    const filtered=rows.filter(row=>awRunFilter==='all'||(awRunFilter==='recoverable'?row.resumable:row.status===awRunFilter));
    target.innerHTML='<p class="aw-muted">'+esc(directory.durability==='postgresql'?'PostgreSQL 持久化':'进程内记录')+' · 最近 '+rows.length+' 条</p>'+
      (filtered.length?filtered.map(row=>'<button class="aw-run-item" type="button" data-aw-run="'+esc(row.run_id)+'" aria-pressed="'+(awRunId===row.run_id)+'"><span class="aw-run-top"><strong>'+esc(awStatus(row.status))+'</strong><i class="aw-dot '+awRunTone(row.status)+'"></i></span><small>'+esc(awTime(row.updated_at))+' · '+esc(String(row.tool_calls))+' 步'+(row.resumable?' · 可继续':'')+'</small><span class="aw-run-id">'+esc(row.run_id)+'</span></button>').join(''):'<p class="aw-empty">'+(rows.length?'没有匹配任务':'尚无已保存的执行任务')+'</p>');
    target.querySelectorAll('[data-aw-run]').forEach(button=>button.onclick=()=>void inspectAgentWorkspaceRun(button.dataset.awRun));
  }catch(error){
    if(epoch!==awHistoryEpoch||!target.isConnected)return;
    target.innerHTML='<p class="aw-empty" role="alert">'+(error?.status===401?'需要登录后读取执行记录。':'暂时无法读取任务目录。')+'</p><button class="aw-quick" type="button" id="aw-history-retry">重试</button>';
    $('#aw-history-retry').onclick=()=>void refreshAgentWorkspaceHistory();
  }
}
async function inspectAgentWorkspaceRun(id){
  const target=$('#aw-run-detail');if(!target||useDemo)return;
  const epoch=++awDetailEpoch;awRunId=id;
  const isCurrent=()=>epoch===awDetailEpoch&&target.isConnected&&awRunId===id;
  const isVisible=()=>isCurrent()&&$('.aw-shell')?.dataset.contextOpen==='true';
  document.querySelectorAll('[data-aw-run]').forEach(button=>button.setAttribute('aria-pressed',String(button.dataset.awRun===id)));
  setAwPanel('context',true);
  // At narrow widths the inspector and history are mutually exclusive overlays.
  if(matchMedia('(max-width:1100px)').matches)setAwPanel('history',false);
  target.innerHTML='<p class="aw-muted" role="status">读取任务详情与审计记录…</p>';
  try{
    const path='/api/agent/runs/'+encodeURIComponent(id);
    const [run,events]=await Promise.all([api(path),api(path+'/events')]);
    if(epoch!==awDetailEpoch||!target.isConnected)return;
    const steps=Array.isArray(run.steps)?run.steps:[];
    const logs=Array.isArray(events)?events:[];
    const canStop=['running','interrupted','provider_failure','tool_failure','awaiting_ui_confirmation','needs_consent','ui_confirmed','ui_failed'].includes(run.status);
    const pending=Boolean(run.ui_confirmation_token&&run.ui_actions?.some(action=>action.status==='pending'||!action.status));
    target.innerHTML='<div class="aw-inspector-head"><span class="aw-kicker">服务端运行记录</span><strong>'+esc(awStatus(run.status))+'</strong><small>'+esc(id)+'</small></div>'+
      '<p class="aw-result-message">'+esc(agentOperationMessage(run.status,run.message||''))+'</p>'+
      '<div class="aw-run-stats"><div><small>工具步骤</small><strong>'+steps.length+'</strong></div><div><small>草案写入</small><strong>'+(run.has_draft_write?'有记录':'无记录')+'</strong></div></div>'+
      '<h3>操作步骤</h3>'+(steps.length?'<ol class="aw-step-list">'+steps.map(step=>'<li><div><strong>'+esc(AGENT_TOOL_LABELS[step.tool]||'受控操作')+'</strong>'+(agentStepContext(step)?'<small class="agent-step-context">'+esc(agentStepContext(step))+'</small>':'')+'</div><small>'+esc(agentStepOutcomeLabel(step))+'</small></li>').join('')+'</ol>':'<p class="aw-empty">尚无已记录工具步骤</p>')+
      '<details class="aw-audit"><summary>审计事件（'+logs.length+'）</summary>'+logs.slice(-30).map(event=>'<div><span>'+esc(event.type)+'</span><small>'+esc(awTime(event.at))+' · '+esc(awStatus(event.status))+'</small></div>').join('')+'</details>'+
      '<p class="aw-muted">查看历史不会重放工具或自动授权。已完成写入不能通过停止撤销。</p>'+
      (pending?'<button type="button" class="aw-quick" id="aw-confirm-run">执行待确认的界面操作</button>':'')+
      (run.resumable&&!pending?'<button type="button" class="aw-quick" id="aw-resume-run">从检查点继续</button>':'')+
      (canStop?'<button type="button" class="aw-quick" id="aw-cancel-run">停止此任务</button>':'')+
      (run.status==='needs_approval'?'<button type="button" class="aw-quick" id="aw-review-run">前往人工审批</button>':'')+
      '<button type="button" class="aw-quick" id="aw-refresh-run">刷新状态</button>';
    // Observe changes initiated by another device, using a read-only progress
    // snapshot. Don't rebuild the inspector unless confirmed state changes.
    if(canStop||run.status==='needs_approval'){
      const baseline=[run.status,run.resumable,logs.length];
      const observe=async()=>{
        if(!isVisible())return;
        if(!document.hidden){
          try{
            const p=await api(path+'/progress');
            if(!isVisible())return;
            if(p.status!==baseline[0]||p.resumable!==baseline[1]||p.event_count!==baseline[2]){
              await inspectAgentWorkspaceRun(id);void refreshAgentWorkspaceHistory();return;
            }
          }catch{/* Keep last confirmed detail; refresh remains available. */}
        }
        if(isVisible())setTimeout(observe,3000);
      };
      setTimeout(observe,3000);
    }
    const refresh=$('#aw-refresh-run');if(refresh)refresh.onclick=()=>void inspectAgentWorkspaceRun(id);
    const review=$('#aw-review-run');if(review)review.onclick=()=>go('approvals');
    const resume=$('#aw-resume-run');if(resume)resume.onclick=async()=>{
      const allow=run.status==='needs_consent'&&window.confirm('仅授权本次继续执行时创建活动草案，不包含发送、发布或审批。确认授权？');
      if(run.status==='needs_consent'&&!allow)return;
      await resumeAgentRun(id,{allowDrafts:allow});if(isCurrent())await inspectAgentWorkspaceRun(id);
    };
    const confirm=$('#aw-confirm-run');if(confirm)confirm.onclick=async()=>{
      if(!window.confirm('执行服务端记录中待确认的站内界面操作？'))return;
      await resumeAgentRun(id,{confirmPending:true,allowDrafts:false});if(isCurrent())await inspectAgentWorkspaceRun(id);
    };
    const cancel=$('#aw-cancel-run');if(cancel)cancel.onclick=async()=>{
      if(!window.confirm('停止此任务？已完成的草案写入仍会保留。'))return;
      cancel.disabled=true;
      try{await api(path+'/cancel',{method:'POST'});if(isCurrent())await inspectAgentWorkspaceRun(id);if(target.isConnected)void refreshAgentWorkspaceHistory();}
      catch(error){if(isCurrent()){cancel.disabled=false;toast('停止未确认，请刷新后核对状态');}}
    };
  }catch(error){
    if(epoch!==awDetailEpoch||!target.isConnected)return;
    target.innerHTML='<p class="aw-empty" role="alert">无法读取任务详情：'+esc(error?.status===404?'记录不存在或不属于当前工作区':'请检查连接')+'</p><button class="aw-quick" type="button" id="aw-detail-retry">重试</button>';
    $('#aw-detail-retry').onclick=()=>void inspectAgentWorkspaceRun(id);
  }
}
async function agentWorkspaceTelemetry(){
  const target=$('#aw-telemetry'),list=$('#aw-tool-list');if(!target||!list)return;
  if(useDemo){target.textContent='演示模式 · 不产生真实轨迹';list.textContent='实际工具需要连接 API';return;}
  const identity=agentIdentityEpoch;
  const [tools,readiness]=await Promise.allSettled([api('/api/agent/tools'),api('/api/evolution/readiness')]);
  if(identity!==agentIdentityEpoch||!target.isConnected||!list.isConnected)return;
  if(tools.status==='fulfilled'){
    const rows=Array.isArray(tools.value)?tools.value:[];
    list.innerHTML=rows.length?rows.map(tool=>'<div class="aw-capability"><span aria-hidden="true">◇</span><div><strong>'+esc(WORKSPACE_TOOL_LABELS[tool.name]||tool.name)+'</strong><small>'+esc(WORKSPACE_EFFECT_LABELS[tool.effect]||'权限由服务端决定')+'</small></div></div>').join(''):'<p class="aw-empty">暂无已注册工具</p>';
  }else list.textContent='无法读取工具注册表';
  if(readiness.status==='fulfilled'){
    const r=readiness.value;
    target.innerHTML='<span>实际执行轨迹 / 进化准备度</span><strong>'+esc(String(r.trace_count||0))+' / '+esc(String(r.required_trace_count||8))+'</strong><small>候选 '+esc(String(r.candidate_count||0))+' · '+(r.durability==='postgresql'?'持久化记录':'进程内记录')+'</small>';
  }else target.textContent='无法读取进化准备度';
}
async function renderAgentWorkspace(){
  const view=$('#view'),body=$('#agent-body'),form=$('#agent-form');
  if(!view||!body||!form)return;
  const prior=$('.aw-shell'),historyOpen=prior?.dataset.historyOpen??String(matchMedia('(min-width:1101px)').matches),contextOpen=prior?.dataset.contextOpen??'false';
  awHistoryEpoch++;awDetailEpoch++;
  document.body.classList.add('agent-workspace-route');document.body.classList.remove('agent-collapsed');
  view.innerHTML='<section class="aw-shell" data-history-open="'+historyOpen+'" data-context-open="'+contextOpen+'" aria-label="智能体工作台">'+
    '<aside class="aw-conversations" id="aw-history-panel" aria-label="会话与执行历史"><div class="aw-panel-title"><strong>工作记录</strong><button id="aw-new-session" type="button" aria-label="新建会话" title="新建会话">＋</button></div>'+
    '<div class="aw-section-head"><span>当前浏览器会话</span><button class="aw-text-button" id="aw-local-help" type="button" title="会话说明" aria-label="会话说明">?</button></div><div id="agent-workspace-threads"></div>'+
    '<div class="aw-section-head"><span>服务端执行历史</span><button class="aw-text-button" id="aw-refresh-history" type="button" aria-label="刷新历史">↻</button></div>'+
    '<select id="aw-run-filter" aria-label="筛选执行历史"><option value="all">全部状态</option><option value="recoverable">可继续</option><option value="completed">已结束</option><option value="cancelled">已停止</option></select><div id="aw-run-list" aria-live="polite"></div>'+
    '<p class="aw-conversation-footer">会话仅保留在当前页面；执行检查点由服务端保存，任务不会自动继承其他会话的内容。</p></aside>'+
    '<section class="aw-chat"><header class="aw-chat-head"><div class="aw-identity"><span class="aw-agent-icon">✦</span><div><strong>Agent OS</strong><small id="aw-runtime" role="status">连接待确认</small></div></div>'+
    '<div class="aw-head-actions"><button type="button" id="aw-history-toggle" aria-controls="aw-history-panel" aria-expanded="'+historyOpen+'">历史</button><button id="aw-mode" type="button">执行模式 ▾</button><button type="button" id="aw-context-toggle" aria-controls="aw-context-panel" aria-expanded="'+contextOpen+'">详情</button></div></header>'+
    '<div class="aw-mode-strip"><span id="aw-mode-hint"></span><button id="aw-evolution" type="button">自进化 ↗</button></div>'+
    '<div class="aw-messages" id="aw-chat-mount"></div><div class="aw-composer-mount" id="aw-form-mount"></div>'+
    '<p class="aw-chat-disclaimer">任务独立执行 · 仅限授权工具 · 发送、发布与审批由人确认</p></section>'+
    '<aside class="aw-participants" id="aw-context-panel" aria-label="任务详情与能力"><div class="aw-panel-title"><strong>任务详情</strong><button type="button" id="aw-close-context" aria-label="关闭详情">×</button></div><div id="aw-run-detail"><p class="aw-empty">选择历史任务查看步骤、审计事件与恢复操作。</p></div>'+
    '<details class="aw-group" open><summary>第一方工具能力</summary><div id="aw-tool-list" class="aw-tool-list">正在读取…</div></details>'+
    '<details class="aw-group"><summary>进化准备度</summary><div id="aw-telemetry" class="aw-telemetry">正在读取…</div><button id="aw-open-evolution" type="button" class="aw-quick">查看进化诊断 ↗</button></details>'+
    '<details class="aw-group"><summary>快捷任务</summary><button class="aw-quick" data-aw-prompt="读取当前增长机会，并导航到实验中心">检查增长机会</button><button class="aw-quick" data-aw-prompt="读取审批工作区，并带我打开审批页面">检查待审批事项</button></details></aside></section>';
  $('#aw-chat-mount').appendChild(body);$('#aw-form-mount').appendChild(form);
  agentWorkspaceThreads();updateAgentWorkspaceMode();
  $('#aw-new-session').onclick=newAgentWorkspaceSession;
  $('#aw-local-help').onclick=()=>toast('浏览器会话不等于服务端任务；每次指令独立执行。');
  $('#aw-mode').onclick=()=>$('#agent-mode').click();
  $('#aw-evolution').onclick=$('#aw-open-evolution').onclick=()=>go('evolution');
  $('#aw-history-toggle').onclick=()=>{const shell=$('.aw-shell'),show=shell.dataset.historyOpen!=='true';if(show&&matchMedia('(max-width:1100px)').matches)setAwPanel('context',false);setAwPanel('history',show);};
  $('#aw-context-toggle').onclick=()=>{const shell=$('.aw-shell'),show=shell.dataset.contextOpen!=='true';if(show&&matchMedia('(max-width:1100px)').matches)setAwPanel('history',false);setAwPanel('context',show);if(show&&awRunId)void inspectAgentWorkspaceRun(awRunId);};
  $('#aw-close-context').onclick=()=>setAwPanel('context',false);
  $('#aw-refresh-history').onclick=()=>void refreshAgentWorkspaceHistory();
  $('#aw-run-filter').value=awRunFilter;
  $('#aw-run-filter').onchange=event=>{awRunFilter=event.target.value;void refreshAgentWorkspaceHistory();};
  view.querySelectorAll('[data-aw-prompt]').forEach(button=>button.onclick=()=>{const field=$('#agent-input');if(field&&!agentRequestController){clearAgentDraftConsent();field.value=button.dataset.awPrompt;field.focus();}});
  view.dataset.renderedRoute='agent';void agentWorkspaceTelemetry();void refreshAgentWorkspaceHistory();
  if(awRunId&&contextOpen==='true')void inspectAgentWorkspaceRun(awRunId);
}
render=async function renderWithAgentWorkspace(){
  if(state.route==='agent'){
    if(!useDemo&&(runtimeAvailability==='auth_required'||runtimeAvailability==='unavailable')){restoreAgentPortal();return preWorkspaceRender();}
    ++routeRenderEpoch;return renderAgentWorkspace();
  }
  restoreAgentPortal();return preWorkspaceRender();
};
go=function routeWithAgentWorkspace(route){
  if(route!=='agent')return preWorkspaceGo(route);
  state.route='agent';location.hash='agent';active();
  const result=render();$('#sidebar').classList.remove('open');syncBackdrop();window.scrollTo({top:0,behavior:'instant'});
  return result;
};
