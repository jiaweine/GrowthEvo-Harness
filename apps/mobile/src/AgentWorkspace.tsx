import React, {useEffect, useRef, useState} from "react";
import {ActivityIndicator, Alert, KeyboardAvoidingView, Platform, Pressable, RefreshControl, ScrollView, StyleSheet, Text, TextInput, View} from "react-native";
import {AgentDirectory, AgentEvent, AgentPlan, AgentProgress, AgentRun, AgentStep, cancelAgent, getAgentDirectory, getAgentEvents, getAgentProgress, getAgentRequestId, getAgentRun, getAgentTools, planAgent, resumeAgent, runAgent} from "./api";

const C={bg:"#090e18",panel:"#111a29",raised:"#162235",line:"#29364a",ink:"#eef5ff",muted:"#a3b5ca",accent:"#68e4e0",amber:"#f5bd70",danger:"#ff7b95",green:"#68dfb1"};
const statuses:Record<string,string>={running:"正在执行",interrupted:"已中断，可继续",cancelled:"已停止",completed:"操作已结束",needs_approval:"等待人工审批",needs_consent:"需要授权",blocked:"安全规则已阻止",provider_failure:"模型服务不可用",tool_failure:"工具失败",step_limit:"达到操作步数上限",model_unavailable:"尚未连接可用模型",unverified:"未核验",awaiting_ui_confirmation:"等待网页回执",ui_confirmed:"已收到网页回执",ui_failed:"网页操作未确认"};
const tools:Record<string,string>={"workspace.read":"读取工作区","growth.feature_catalog":"读取用户特征定义","growth.audience_insights":"分析人群汇总","page.navigate":"打开站内页面","campaign.draft":"创建活动草案","approval.review":"申请人工审核","ui.control":"操作网页控件"};
const sections:Record<string,string>={dashboard:"增长驾驶舱",campaigns:"活动",opportunities:"增长机会",approvals:"审批",experiments:"实验",evidence:"证据",actions:"动作",decisions:"决策",harness:"执行轨迹",evolution:"自进化",customers:"客户"};
const outcomes:Record<string,string>={ok:"成功",needs_consent:"等待授权",needs_approval:"等待审批",ui_pending:"待网页确认",blocked:"已阻止",error:"失败",tool_failure:"失败"};
const status=(value:string)=>statuses[value]||"未知状态";
const errorText=(e:unknown)=>e instanceof Error?e.message:"请求未完成";
const stamp=(n:number|null)=>n===null?"—":new Date(n*1000).toLocaleString();
const stoppable=new Set(["running","interrupted","provider_failure","tool_failure","awaiting_ui_confirmation","needs_consent","ui_confirmed","ui_failed"]);
const needsBrowser=(run:AgentRun)=>run.status==="awaiting_ui_confirmation"||Boolean(run.ui_actions?.some(a=>a.status==="pending"||!a.status));
type Page="home"|"customers"|"campaigns"|"approvals";
type Props={onNavigate:(page:Page)=>void;onChanged:()=>void};
function Button({label,onPress,primary=false,disabled=false}:{label:string;onPress:()=>void;primary?:boolean;disabled?:boolean}){
  return <Pressable accessibilityRole="button" accessibilityState={{disabled}} disabled={disabled} onPress={onPress} style={[s.button,primary&&s.primary,disabled&&s.disabled]}><Text style={[s.buttonText,primary&&s.primaryText]}>{label}</Text></Pressable>;
}
function Step({step,index}:{step:AgentStep;index:number}){
  const detail=[step.section?sections[step.section]||step.section:null,step.draft?.id?"草案 "+step.draft.id:null,step.navigation?"页面 "+(sections[step.navigation]||step.navigation):null,step.ui_command?step.ui_command:null].filter(Boolean).join(" · ");
  return <View style={s.step}><View style={s.index}><Text style={s.indexText}>{index+1}</Text></View><View style={{flex:1}}><Text style={s.text}>{tools[step.tool]||"受控操作"}</Text>{detail?<Text style={s.small}>{detail}</Text>:null}</View><Text style={s.small}>{step.ui_confirmation==="confirmed"?"网页已回执":step.ui_confirmation==="failed"?"回执失败":outcomes[step.outcome]||"已记录"}</Text></View>;
}
export default function AgentWorkspace({onNavigate,onChanged}:Props){
  const [mode,setMode]=useState<"execute"|"plan">("execute");
  const [goal,setGoal]=useState("");const [budget,setBudget]=useState("");const [metric,setMetric]=useState("incremental_profit");const [guardrails,setGuardrails]=useState("");
  const [authorizedGoal,setAuthorizedGoal]=useState<string|null>(null);const consent=authorizedGoal!==null&&authorizedGoal===goal.trim();const [directory,setDirectory]=useState<AgentDirectory|null>(null);
  const [composerOpen,setComposerOpen]=useState(true);
  const [panel,setPanel]=useState<"task"|"history"|"tools">("task");const [filter,setFilter]=useState<"all"|"recoverable">("all");
  const [registered,setRegistered]=useState<{name:string;effect:string}[]>([]);
  const [run,setRun]=useState<AgentRun|null>(null);const [plan,setPlan]=useState<AgentPlan|null>(null);const [events,setEvents]=useState<AgentEvent[]>([]);
  const [progress,setProgress]=useState<AgentProgress|null>(null);const [busy,setBusy]=useState(false);const [stopping,setStopping]=useState(false);
  const [error,setError]=useState<string|null>(null);const [refreshing,setRefreshing]=useState(false);const [detailBusy,setDetailBusy]=useState(false);const [audit,setAudit]=useState(false);
  const mounted=useRef(true),op=useRef<AbortController|null>(null),read=useRef<AbortController|null>(null),history=useRef<AbortController|null>(null),stopRequest=useRef<AbortController|null>(null);
  const activeId=useRef<string|null>(null),selected=useRef<string|null>(null),pollTimer=useRef<ReturnType<typeof setTimeout>|null>(null);
  const canUpdate=(signal:AbortSignal)=>mounted.current&&!signal.aborted;
  const refresh=async()=>{
    history.current?.abort();const c=new AbortController();history.current=c;
    try{const next=await getAgentDirectory(c.signal);if(canUpdate(c.signal))setDirectory(next);}
    catch(e){if(canUpdate(c.signal))setError(errorText(e));}
  };
  useEffect(()=>{mounted.current=true;void refresh();const c=new AbortController();void getAgentTools(c.signal).then(v=>{if(canUpdate(c.signal))setRegistered(v);}).catch(()=>{});
    return()=>{mounted.current=false;op.current?.abort();read.current?.abort();history.current?.abort();stopRequest.current?.abort();c.abort();if(pollTimer.current)clearTimeout(pollTimer.current);};
  },[]);
  const inspect=async(id:string)=>{
    if(op.current||stopRequest.current)return;
    setAuthorizedGoal(null);setAudit(false);setComposerOpen(false);
    read.current?.abort();const c=new AbortController();read.current=c;selected.current=id;setPanel("task");setDetailBusy(true);setError(null);setPlan(null);setRun(null);setEvents([]);setProgress(null);
    try{
      const [detail,log]=await Promise.all([getAgentRun(id,c.signal),getAgentEvents(id,c.signal)]);
      if(canUpdate(c.signal)&&selected.current===id){setRun(detail);setEvents(log);}
    }catch(e){if(canUpdate(c.signal))setError(errorText(e));}
    finally{if(canUpdate(c.signal))setDetailBusy(false);}
  };
  const poll=(id:string,signal:AbortSignal)=>{
    const c=new AbortController();
    const halt=()=>{c.abort();if(pollTimer.current)clearTimeout(pollTimer.current);};
    signal.addEventListener("abort",halt,{once:true});
    let misses=0;
    const readProgress=async()=>{
      if(!canUpdate(c.signal))return;
      try{const next=await getAgentProgress(id,c.signal);if(canUpdate(c.signal)&&next.run_id===id){setProgress(next);misses=0;}}
      catch{if(++misses>=3&&canUpdate(c.signal))setProgress(null);}
      if(canUpdate(c.signal))pollTimer.current=setTimeout(readProgress,1200);
    };
    pollTimer.current=setTimeout(readProgress,250);
    return()=>{signal.removeEventListener("abort",halt);halt();};
  };
  const execute=async(existing?:string,allow=false)=>{
    if(op.current||stopRequest.current||detailBusy)return;
    const text=goal.trim();
    if(!existing&&(text.length<3||text.length>4000)){setError("请输入 3–4000 字符的明确任务指令");return;}
    if(!existing&&directory?.mode==="demo"&&mode==="execute"){setError("演示环境不执行真实任务，请连接 API 模式。");return;}
    const cap=budget.trim()===""?null:Number(budget);
    const rules=guardrails.split(/\r?\n/).map(v=>v.trim()).filter(Boolean);
    if(!existing&&mode==="plan"&&((cap!==null&&(!Number.isFinite(cap)||cap<0))||rules.length>64||rules.some(v=>v.length>128))){setError("请核对预算与风险约束");return;}
    read.current?.abort();const c=new AbortController();op.current=c;activeId.current=existing||null;setBusy(true);setAuthorizedGoal(null);setError(null);setProgress(null);setEvents([]);setPanel("task");setPlan(null);
    if(!existing){setRun(null);selected.current=null;}
    let stopPoll=()=>{};
    try{
      if(!existing&&mode==="plan"){
        const result=await planAgent({goal:text,primary_metric:metric,budget_limit:cap,guardrails:rules},c.signal);
        if(canUpdate(c.signal)){setPlan(result);setGoal("");setComposerOpen(false);}
        return;
      }
      let result:AgentRun;
      if(existing){
        // Re-read server state before continuation. Never replay pending web actions.
        const latest=await getAgentRun(existing,c.signal);
        if(needsBrowser(latest)||!latest.resumable||(latest.status==="needs_consent"&&!allow)){if(canUpdate(c.signal))setRun(latest);return;}
        if(!canUpdate(c.signal))return;
        stopPoll=poll(existing,c.signal);result=await resumeAgent(existing,allow,c.signal);
      }else{
        const {request_id}=await getAgentRequestId(c.signal);
        if(!canUpdate(c.signal))return;
        if(!/^[a-f0-9]{32}$/.test(request_id))throw Error("无效任务关联编号");
        activeId.current="op_"+request_id;stopPoll=poll(activeId.current,c.signal);
        result=await runAgent(text,request_id,allow,c.signal);
      }
      if(!canUpdate(c.signal))return;
      setRun(result);selected.current=result.run_id||null;setComposerOpen(false);if(!existing)setGoal("");
      if(result.has_draft_write)onChanged();
      if(result.run_id){
        try{const log=await getAgentEvents(result.run_id,c.signal);if(canUpdate(c.signal))setEvents(log);}catch{}
      }
    }catch(e){if(canUpdate(c.signal))setError(errorText(e)+"。请先从历史记录核对服务端状态，避免重复写入。");}
    finally{stopPoll();if(op.current===c){op.current=null;activeId.current=null;if(mounted.current){setBusy(false);setProgress(null);void refresh();}}}
  };
  const stop=async(id?:string)=>{
    if(stopRequest.current)return;
    const target=id||activeId.current;const c=new AbortController();stopRequest.current=c;setStopping(true);
    op.current?.abort();read.current?.abort();
    try{
      if(target){const result=await cancelAgent(target,c.signal);if(canUpdate(c.signal)){setRun(result);selected.current=target;if(result.has_draft_write)onChanged();try{const log=await getAgentEvents(target,c.signal);if(canUpdate(c.signal))setEvents(log);}catch{}}}
      else if(canUpdate(c.signal))setError("已停止等待；未取得服务端任务编号，请核对历史。");
    }catch(e){if(canUpdate(c.signal))setError("停止未获服务端确认："+errorText(e)+"。请刷新历史。");}
    finally{if(stopRequest.current===c){stopRequest.current=null;if(mounted.current){setStopping(false);void refresh();}}}
  };
  const confirmStop=(id?:string)=>Alert.alert("停止任务","已经完成的草案写入不会撤销。",[{text:"返回",style:"cancel"},{text:"确认停止",style:"destructive",onPress:()=>void stop(id)}]);
  const confirmResume=(id:string,needsConsent:boolean)=>{
    if(!needsConsent){void execute(id,false);return;}
    Alert.alert("本次草案授权","仅允许此次继续执行时创建活动草案，不含发布、发送或审批。",[{text:"返回",style:"cancel"},{text:"授权并继续",onPress:()=>void execute(id,true)}]);
  };
  // Observe a selected server task even when another device is executing it.
  // Use a separate read-only controller; never restart tools from a refresh.
  const observedId=run?.run_id,observedStatus=run?.status;
  useEffect(()=>{
    if(!observedId||!observedStatus||!stoppable.has(observedStatus)||busy||stopping||detailBusy||panel!=="task")return;
    const c=new AbortController();let timer:ReturnType<typeof setTimeout>;
    const tick=async()=>{
      if(!canUpdate(c.signal)||selected.current!==observedId||op.current||stopRequest.current)return;
      try{
        const [detail,log]=await Promise.all([getAgentRun(observedId,c.signal),getAgentEvents(observedId,c.signal)]);
        if(canUpdate(c.signal)&&selected.current===observedId&&!op.current&&!stopRequest.current){
          setRun(detail);setEvents(log);
          if(detail.status!==observedStatus){void refresh();if(detail.has_draft_write)onChanged();}
        }
      }catch{/* Keep the last confirmed snapshot; manual refresh remains available. */}
      if(canUpdate(c.signal))timer=setTimeout(tick,3000);
    };
    timer=setTimeout(tick,3000);
    return()=>{c.abort();clearTimeout(timer);};
  },[observedId,observedStatus,busy,stopping,detailBusy,panel]);
  const blocked=busy||stopping||detailBusy;
  const planTitle=plan?.artifacts?.find(a=>a.type==="StrategyProposal")?.title;
  const list=(directory?.items||[]).filter(item=>filter==="all"||item.resumable);
  const showBrowser=run&&needsBrowser(run);
  return <KeyboardAvoidingView style={s.root} behavior={Platform.OS==="ios"?"padding":undefined}>
    <View style={s.header}><View style={{flex:1}}><Text style={s.kicker}>AGENT OS</Text><Text style={s.title}>智能体工作台</Text><Text style={s.small}>{directory?.durability==="postgresql"?"跨端持久化任务":directory?"进程内任务记录":"正在连接任务服务"}</Text></View><Button label="刷新" onPress={()=>void refresh()} disabled={stopping}/></View>
    <View style={s.segment}>{(["task","history","tools"] as const).map(key=><Pressable accessibilityRole="button" accessibilityState={{selected:panel===key}} key={key} onPress={()=>{setPanel(key);if(key==="history")void refresh();}} style={[s.segmentItem,panel===key&&s.segmentActive]}><Text style={[s.small,panel===key&&{color:C.accent,fontWeight:"700"}]}>{key==="task"?"任务":key==="history"?"历史":"能力"}</Text></Pressable>)}</View>
    <ScrollView style={{flex:1}} contentContainerStyle={s.content} keyboardShouldPersistTaps="handled" refreshControl={<RefreshControl refreshing={refreshing} onRefresh={async()=>{setRefreshing(true);try{await refresh();if(selected.current&&!blocked)await inspect(selected.current);}finally{if(mounted.current)setRefreshing(false);}}} tintColor={C.accent}/>}>
      {error?<View accessibilityRole="alert" style={s.error}><Text style={{color:C.danger,lineHeight:19,fontSize:12}}>{error}</Text></View>:null}
      {panel==="history"?<><View style={s.row}><Text style={s.heading}>服务端任务</Text><Button label={filter==="all"?"全部任务":"仅可恢复"} onPress={()=>setFilter(v=>v==="all"?"recoverable":"all")}/></View><Text style={s.small}>最近 30 条 · 同一身份可在 Web 与 App 查看。不自动重放工具。</Text>{!directory?<ActivityIndicator color={C.accent}/>:list.length===0?<View style={s.card}><Text style={s.small}>{directory.mode==="demo"?"演示不生成真实执行记录。":"暂无匹配任务"}</Text></View>:list.map(item=><Pressable accessibilityRole="button" key={item.run_id} disabled={blocked} onPress={()=>void inspect(item.run_id)} style={s.card}><View style={s.row}><Text style={s.heading}>{status(item.status)}</Text><Text style={s.small}>{item.tool_calls} 步</Text></View><Text style={s.small}>{stamp(item.updated_at)} {item.resumable?"· 可继续":""}</Text><Text style={s.mono}>{item.run_id}</Text></Pressable>)}</>:null}
      {panel==="tools"?<><Text style={s.heading}>当前服务端工具</Text><Text style={s.small}>能力清单来自 API；网页操作必须由网页实际回执，App 不代签。</Text>{registered.length===0?<Text style={s.small}>暂无可读取的工具注册表</Text>:registered.map(item=><View key={item.name} style={s.card}><Text style={s.text}>{tools[item.name]||item.name}</Text><Text style={s.small}>{({read:"只读",navigation:"网页导航",draft:"须明确授权",approval:"人工处理",ui_intent:"网页回执"} as Record<string,string>)[item.effect]||item.effect}</Text></View>)}</>:null}
      {panel==="task"?<>
        {!composerOpen&&!busy?<Button label="展开任务输入" onPress={()=>{setComposerOpen(true);setAuthorizedGoal(null);}} disabled={blocked}/>:null}
        {composerOpen?<View style={s.card}><View style={s.row}><Text style={s.heading}>设定任务目标</Text><Text style={s.small}>{directory?.mode==="demo"?"演示":mode==="execute"?"受控执行":"策略建议"}</Text></View>
          <View style={s.segment}>{(["execute","plan"] as const).map(value=><Pressable key={value} accessibilityRole="button" accessibilityState={{selected:mode===value,disabled:blocked}} disabled={blocked} onPress={()=>{setMode(value);setAuthorizedGoal(null);}} style={[s.segmentItem,mode===value&&s.segmentActive]}><Text style={[s.small,mode===value&&{color:C.accent}]}>{value==="execute"?"执行模式":"策略模式"}</Text></Pressable>)}</View>
          <TextInput accessibilityLabel="任务指令" editable={!blocked} multiline maxLength={4000} value={goal} onChangeText={value=>{setAuthorizedGoal(null);setGoal(value);}} style={[s.input,{minHeight:85,textAlignVertical:"top"}]} placeholder="描述目标、范围与期望结果…" placeholderTextColor={C.muted}/>
          {mode==="plan"?<><Text style={s.small}>主要指标</Text><View style={s.rowWrap}>{[["incremental_profit","增量利润"],["incremental_conversion","增量转化"],["incremental_revenue","增量收入"],["retention","留存"]].map(([id,label])=><Pressable key={id} disabled={blocked} accessibilityRole="button" accessibilityState={{selected:metric===id}} onPress={()=>setMetric(id)} style={[s.chip,metric===id&&s.segmentActive]}><Text style={[s.small,metric===id&&{color:C.accent}]}>{label}</Text></Pressable>)}</View><TextInput editable={!blocked} accessibilityLabel="预算上限" keyboardType="decimal-pad" value={budget} onChangeText={setBudget} style={s.input} placeholder="预算上限（可选）" placeholderTextColor={C.muted}/><TextInput editable={!blocked} accessibilityLabel="风险约束" multiline value={guardrails} onChangeText={setGuardrails} style={s.input} placeholder="风险约束，每行一项" placeholderTextColor={C.muted}/></>:<Pressable disabled={blocked||directory?.mode==="demo"||goal.trim().length<3} accessibilityRole="checkbox" accessibilityState={{checked:consent,disabled:blocked||directory?.mode==="demo"||goal.trim().length<3}} onPress={()=>setAuthorizedGoal(consent?null:goal.trim())} style={s.check}><View style={[s.checkbox,consent&&{backgroundColor:C.accent}]}><Text style={{color:C.bg,fontWeight:"800"}}>{consent?"✓":""}</Text></View><Text style={[s.small,{flex:1}]}>仅本次任务授权创建活动草案，不含发布或审批</Text></Pressable>}
          <Button primary label={busy?"执行中…":mode==="plan"?"生成策略":"开始任务"} disabled={blocked||!goal.trim()} onPress={()=>void execute(undefined,mode==="execute"&&consent)}/>
        </View>:null}
        {busy?<View style={s.card} accessibilityLiveRegion="polite"><ActivityIndicator color={C.accent}/><Text style={s.heading}>{progress?status(progress.status):"等待服务端响应"}</Text><Text style={s.small}>{progress?progress.tool_calls+" 个已记录步骤 · "+progress.event_count+" 个审计事件":"尚无已确认步骤"}</Text>{progress?.steps.map((step,index)=><Step key={index} step={step} index={index}/>)}<Button label={stopping?"停止确认中…":"停止任务"} disabled={stopping} onPress={()=>confirmStop()}/></View>:null}
        {detailBusy?<ActivityIndicator color={C.accent}/>:null}
        {plan?<View style={s.card}><Text style={s.kicker}>{plan.planner_audit?.accepted?"方案与审核已通过":"规则安全规划"}</Text><Text style={s.heading}>{planTitle||"受控增长策略"}</Text>{plan.claims?.filter(x=>x.text).map((claim,index)=><Text key={index} style={s.text}>{claim.type} · {claim.text}</Text>)}{plan.artifacts?.filter(x=>x.title).map((item,index)=><Text key={index} style={s.small}>{item.title}</Text>)}<Text style={s.small}>下一步 · {plan.next_gate||"人工核对"}</Text></View>:null}
        {run?<View style={s.card}><Text style={s.kicker}>服务端运行结果</Text><Text style={[s.heading,{color:run.status==="needs_consent"?C.amber:run.status==="completed"?C.green:C.ink}]}>{status(run.status)}</Text><Text style={s.text}>{run.message}</Text>{run.run_id?<Text selectable style={s.mono}>{run.run_id}</Text>:null}<View style={s.row}><Text style={s.small}>工具步骤 {run.steps?.length||0}</Text><Text style={s.small}>草案写入 {run.has_draft_write?"有记录":"无记录"}</Text></View>{run.steps?.map((step,index)=><Step key={index} step={step} index={index}/>)}
          {showBrowser?<View style={s.notice}><Text style={s.text}>需要网页继续</Text><Text style={s.small}>本任务包含站内网页导航或控件操作。请在同一身份的 Web Agent 历史中打开任务并确认；App 不伪造浏览器回执。</Text></View>:null}
          {run.run_id&&run.resumable&&!showBrowser?<Button primary label={run.status==="needs_consent"?"授权并继续":"从检查点继续"} disabled={blocked} onPress={()=>confirmResume(run.run_id!,run.status==="needs_consent")}/>:null}
          {run.run_id&&stoppable.has(run.status)?<Button label="停止此任务" disabled={blocked} onPress={()=>confirmStop(run.run_id)}/>:null}
          {run.status==="needs_approval"?<Button label="查看人工审批" onPress={()=>onNavigate("approvals")}/>:null}
          {run.has_draft_write?<Button label="查看活动" onPress={()=>onNavigate("campaigns")}/>:null}
          {run.run_id?<Button label="刷新任务状态" disabled={blocked} onPress={()=>void inspect(run.run_id!)}/>:null}
          <Button label={audit?"收起审计事件":"审计事件（"+events.length+"）"} onPress={()=>setAudit(v=>!v)}/>{audit?events.slice(-30).map(event=><View key={event.sequence} style={s.step}><Text style={s.small}>{event.sequence+1} · {event.type}</Text><Text style={s.small}>{stamp(event.at)}</Text></View>):null}
        </View>:null}
        <Text style={s.small}>每次指令独立执行。页面关闭后可通过历史核对已保存任务；停止等待不等于服务端已取消。发送、发布与审批不会由智能体自动完成。</Text>
      </>:null}
    </ScrollView>
  </KeyboardAvoidingView>;
}
const s=StyleSheet.create({
  root:{flex:1,backgroundColor:C.bg},header:{paddingHorizontal:16,paddingTop:14,paddingBottom:10,flexDirection:"row",alignItems:"center",gap:12},title:{fontSize:25,color:C.ink,fontWeight:"800",letterSpacing:-.6,marginVertical:4},kicker:{fontSize:10,color:C.accent,fontWeight:"700",letterSpacing:1},heading:{fontSize:16,color:C.ink,fontWeight:"700",flexShrink:1},small:{fontSize:12,color:C.muted,lineHeight:18},text:{fontSize:14,lineHeight:21,color:C.ink},mono:{fontSize:11,color:C.muted,lineHeight:17},content:{padding:14,paddingBottom:26,gap:12},segment:{flexDirection:"row",gap:4,borderWidth:1,borderColor:C.line,borderRadius:10,backgroundColor:C.panel,padding:4,marginHorizontal:14},segmentItem:{flex:1,paddingVertical:10,alignItems:"center",borderRadius:7,borderWidth:1,borderColor:"transparent"},segmentActive:{borderColor:C.accent,backgroundColor:C.raised},card:{padding:14,borderWidth:1,borderColor:C.line,borderRadius:13,backgroundColor:C.panel,gap:10},row:{flexDirection:"row",alignItems:"center",justifyContent:"space-between",gap:8},rowWrap:{flexDirection:"row",flexWrap:"wrap",gap:6},chip:{paddingHorizontal:11,paddingVertical:9,borderRadius:8,borderWidth:1,borderColor:C.line},input:{padding:11,color:C.ink,backgroundColor:C.bg,borderWidth:1,borderColor:C.line,borderRadius:9,fontSize:15,minHeight:44},button:{minHeight:42,borderWidth:1,borderColor:C.line,borderRadius:9,paddingHorizontal:12,paddingVertical:10,justifyContent:"center",alignItems:"center",backgroundColor:C.raised},buttonText:{fontSize:13,fontWeight:"700",color:C.ink},primary:{backgroundColor:C.accent,borderColor:C.accent},primaryText:{color:C.bg},disabled:{opacity:.45},check:{flexDirection:"row",gap:9,alignItems:"center",minHeight:44},checkbox:{height:21,width:21,borderWidth:1,borderColor:C.accent,borderRadius:5,alignItems:"center",justifyContent:"center"},step:{flexDirection:"row",alignItems:"flex-start",gap:9,borderTopWidth:1,borderTopColor:C.line,paddingTop:9},index:{height:23,width:23,borderRadius:7,backgroundColor:C.raised,alignItems:"center",justifyContent:"center"},indexText:{fontSize:11,color:C.accent,fontWeight:"700"},notice:{borderWidth:1,borderColor:"#665234",backgroundColor:"#29251d",padding:10,borderRadius:9,gap:5},error:{borderWidth:1,borderColor:"#683244",backgroundColor:"#30202d",padding:12,borderRadius:9},
});
