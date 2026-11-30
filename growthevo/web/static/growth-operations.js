/* PostgreSQL-backed growth operations workspace; never silently uses UI fixtures. */

const growthPost = (path, payload) => api('/api/growth/'+path,{method:'POST',body:JSON.stringify(payload)});
const growthKey = value => encodeURIComponent(value);
const growthId = prefix => prefix+'_'+Array.from(crypto.getRandomValues(new Uint8Array(16)),n=>n.toString(16).padStart(2,'0')).join('');
const growthChoices = (rows,key,label,empty) => (empty===undefined?'':'<option value="">'+esc(empty)+'</option>')+
  rows.map(row=>'<option value="'+esc(row[key])+'">'+esc(label(row))+'</option>').join('');
const growthField = (label,control) => '<label class="field"><span>'+esc(label)+'</span>'+control+'</label>';
const growthInput = (name,extra='') => '<input name="'+name+'" '+extra+'>';
const growthSelect = (name,options,extra='') => '<select name="'+name+'" '+extra+'>'+options+'</select>';
const growthJson = (value, max, minimum=0) => {
  const obj=JSON.parse(value||'{}');
  if(!obj||Array.isArray(obj)||typeof obj!=='object'||Object.keys(obj).length>max||Object.keys(obj).length<minimum||
    Object.values(obj).some(v=>!['string','number','boolean'].includes(typeof v)||typeof v==='number'&&!Number.isFinite(v)))
    throw Error('请输入符合要求的 JSON 对象（仅字符串、有限数字、布尔值）');
  return obj;
};
const growthForm = (id,title,description,fields,button='保存') => '<form class="card surface-card span-6" data-growth-form="'+id+'"><div class="surface-title"><div><h2>'+esc(title)+'</h2><p>'+esc(description)+'</p></div></div>'+fields+'<button type="submit" class="primary">'+esc(button)+'</button><div role="status" data-growth-result style="white-space:pre-wrap;overflow-wrap:anywhere"></div></form>';
const growthIdField = name => growthField('唯一标识',growthInput(name,'required pattern="[a-zA-Z0-9][a-zA-Z0-9_\\-]{1,79}" maxlength="80"'));
const growthNameField = (name='name',label='名称',max=150) => growthField(label,growthInput(name,'required minlength="2" maxlength="'+max+'"'));
const growthEventField = (name,label) => growthField(label,growthInput(name,'required pattern="[a-zA-Z][a-zA-Z0-9_]*" minlength="2" maxlength="80"'));
const growthJsonField = (name,label) => growthField(label,'<textarea name="'+name+'" rows="3" placeholder="例如 {&quot;lifecycle&quot;:&quot;new&quot;}"></textarea>');
const growthChannels = ['email','push','sms','in_app'].map(x=>'<option>'+x+'</option>').join('');
function growthStep(creatives,offers){
  return '<fieldset data-growth-step style="min-width:0;border:1px solid currentColor;border-radius:8px;padding:10px;margin:8px 0"><legend>旅程步骤</legend>'+
    growthField('素材（渠道随素材确定）',growthSelect('creative_id',growthChoices(creatives,'creative_id',x=>x.title+' · '+x.channel,'请选择素材'),'required'))+
    growthField('优惠',growthSelect('offer_id',growthChoices(offers,'offer_id',x=>x.name,'无优惠')))+
    growthField('等待秒数',growthInput('delay_seconds','type="number" min="0" max="2592000" step="1" value="0" required'))+
    '<button type="button" class="secondary" data-growth-remove-step>移除步骤</button></fieldset>';
}
function growthSegmentRule(segment){
 const rules=Object.entries(segment.equals||{}).map(([key,value])=>key+' = '+JSON.stringify(value));
 const b=segment.behavior;if(b)rules.push('近 '+b.window_days+' 天 '+b.event_name+' '+(b.operator==='at_least'?'至少':'至多')+' '+b.count+' 次');
 const v=segment.value_rule;if(v)rules.push(({recency_days:'最近购买距今天数',purchase_events_90d:'近 90 天购买事件',recorded_amount_90d:'近 90 天记录金额'})[v.metric]+' '+(v.operator==='at_least'?'至少':'至多')+' '+v.threshold+(v.currency?' '+v.currency:''));
 return rules.join(' · ');
}
function growthEditors(customers,segments,creatives,offers,experiments){
  const customersOptions=growthChoices(customers,'customer_id',x=>x.customer_id,'请选择客户');
  const businessCreatives=creatives.filter(x=>!x.synthetic);
  const businessOffers=offers.filter(x=>!x.synthetic);
  const segmentOptions=growthChoices(segments,'segment_id',x=>x.name,'不限人群');
  const expOptions=growthChoices(experiments,'experiment_id',x=>x.name,'请选择实验');
  const consent='<select name="consent"><option value="false">未授权 / 撤回</option><option value="true">已有明确授权</option></select>';
  return '<section class="card surface-card" aria-label="业务操作"><div class="surface-title"><div><h2>增长业务工作台</h2><p>创建客户 → 定义人群 → 配置素材与优惠 → 编排旅程 → 实验与反馈。所有保存均由后端验证；不会直接发送消息。</p></div></div>'+
    '<div class="section-nav" aria-label="业务模块">'+[['customer','客户与人群'],['assets','素材与优惠'],['journey','旅程编排'],['experiment','实验设计'],['feedback','事件与证据']].map(([id,label],i)=>'<button type="button" data-growth-tab="'+id+'" aria-pressed="'+(i===0)+'" class="'+(i===0?'active':'')+'">'+label+'</button>').join('')+'</div>'+
    '<div data-growth-panel="customer" class="growth-editor-grid">'+
      growthForm('customer','创建客户','默认未授权，只有取得明确营销授权才可选择已授权。',growthIdField('customer_id')+growthJsonField('attributes','客户属性 JSON')+growthField('营销授权',consent),'创建客户')+
      growthForm('customer-update','更新客户与授权','属性为合并更新；留空保持原属性。',growthField('客户',growthSelect('customer_id',customersOptions,'required'))+growthJsonField('attributes','要更新的属性 JSON')+growthField('授权状态','<select name="consent"><option value="">保持不变</option><option value="false">撤回授权</option><option value="true">已有明确授权</option></select>'),'更新客户')+
      growthForm('profile','查询完整画像','查看当前客户的事件、人群、实验和投递记录。',growthField('客户',growthSelect('customer_id',customersOptions,'required')),'查询画像')+
      growthForm('segment','创建动态人群','属性、行为与价值规则同时满足；至少填写一种规则。执行时仍需后端检查授权。',growthIdField('segment_id')+growthNameField('name','人群名称',120)+growthJsonField('equals','属性等值规则 JSON（可选）')+growthField('行为事件（可选）',growthInput('behavior_event','pattern="[a-zA-Z][a-zA-Z0-9_]*" minlength="2" maxlength="80" placeholder="例如 purchase"'))+growthField('过去天数',growthInput('behavior_window','type="number" min="1" max="90" step="1" value="30"'))+growthField('次数条件',growthSelect('behavior_operator','<option value="at_least">至少</option><option value="at_most">至多</option>'))+growthField('事件次数',growthInput('behavior_count','type="number" min="0" max="2000" step="1" value="1"'))+growthField('价值条件（可选）',growthSelect('value_metric','<option value="">不限</option><option value="recency_days">最近购买距今天数</option><option value="purchase_events_90d">近 90 天购买事件</option><option value="recorded_amount_90d">近 90 天记录金额</option>'))+growthField('价值比较',growthSelect('value_operator','<option value="at_least">至少</option><option value="at_most">至多</option>'))+growthField('阈值',growthInput('value_threshold','type="number" min="0" max="1000000000000000" step="any" value="0"'))+growthField('币种（仅金额规则）',growthInput('value_currency','pattern="[A-Z]{3}" maxlength="3" placeholder="例如 TWD"')),'创建人群')+
      growthForm('segment-preview','预览人群','查询后端实时计算的匹配人数与客户编号。',growthField('人群',growthSelect('segment_id',growthChoices(segments,'segment_id',x=>x.name,'请选择人群'),'required')),'预览人群')+'</div>'+
    '<div data-growth-panel="assets" class="growth-editor-grid" hidden>'+
      growthForm('creative','创建营销素材','素材须与旅程步骤渠道一致。',growthIdField('creative_id')+growthField('渠道',growthSelect('channel',growthChannels))+growthNameField('title','标题')+growthField('正文','<textarea name="body" required minlength="2" maxlength="2000" rows="4"></textarea>'),'保存素材')+
      growthForm('offer','创建优惠','配置金额和最多核销次数；创建不代表核销。',growthIdField('offer_id')+growthNameField()+growthField('金额',growthInput('amount','type="number" min="0" max="1000000" step="any" required'))+growthField('最多核销次数',growthInput('max_redemptions','type="number" min="1" max="10000000" step="1" required')),'保存优惠')+'</div>'+
    '<div data-growth-panel="journey" class="growth-editor-grid" hidden>'+
      growthForm('journey','编排事件旅程','支持 1–8 步。新旅程默认为未激活；下一步由真实回执推动。仅可选非演示素材和优惠。',growthIdField('journey_id')+growthNameField()+growthEventField('trigger_event','触发事件名')+growthField('目标人群',growthSelect('segment_id',segmentOptions))+'<div data-growth-steps>'+growthStep(businessCreatives,businessOffers)+'</div><button type="button" class="secondary" data-growth-add-step>＋ 添加步骤</button>','创建旅程草案')+'</div>'+
    '<div data-growth-panel="experiment" class="growth-editor-grid" hidden>'+
      growthForm('experiment','创建 A/B 实验','创建后启用稳定分组，不会自动触达用户。保留对照组；观察窗口成熟后才比较结果。',growthIdField('experiment_id')+growthNameField()+growthEventField('metric_event','转化事件名')+growthField('对照组比例 %',growthInput('control_weight','type="number" min="1" max="99" step="1" value="50" required'))+growthField('观察窗口（天）',growthInput('window_days','type="number" min="1" max="90" step="1" value="7" required')),'创建实验')+
      growthForm('report','查看实验报告','包含分组、样本成熟度与 SRM，不声明因果效果。',growthField('实验',growthSelect('experiment_id',expOptions,'required')),'读取报告')+'</div>'+
    '<div data-growth-panel="feedback" class="growth-editor-grid" hidden>'+
      growthForm('event','记录业务事件','仅记录实际发生的业务事件。事件 ID 由操作员提供，可用于安全重试。',growthIdField('event_id')+growthField('客户',growthSelect('customer_id',customersOptions,'required'))+growthEventField('name','事件名称')+growthJsonField('properties','事件属性 JSON'),'记录事件')+
      growthForm('identity-event','按外部身份记录事件','仅对已绑定且有效的身份记录实际事件；不自动关联历史。',growthIdField('event_id')+growthField('身份来源命名空间',growthInput('namespace','required pattern="[a-z][a-z0-9_\\-]{1,39}" maxlength="40" placeholder="例如 web_device"'))+growthField('外部不透明 ID',growthInput('external_id','required minlength="8" maxlength="128" autocomplete="off"'))+growthEventField('name','事件名称')+growthJsonField('properties','事件属性 JSON'),'记录关联事件')+
      growthForm('evidence','离线策略证据','仅查询非模拟证据；证据不足时不允许推广。',growthField('目标动作',growthSelect('target_action_id',['NO_TREATMENT','free_shipping','coupon_10','push_reminder','email_guide'].map(x=>'<option>'+x+'</option>').join(''))),'查看证据')+
      growthForm('contrast','增量效果诊断','同一展示位置、已确认曝光的 IPS 对照比较；不表示已验证因果效果。',growthField('治疗动作',growthSelect('target_action_id',['free_shipping','coupon_10','push_reminder','email_guide'].map(x=>'<option>'+x+'</option>').join('')))+growthField('展示位置',growthInput('placement','required maxlength="100" minlength="2" value="growth_workspace"'))+growthField('决策时购买分层',growthSelect('stratum','<option value="all">全部</option><option value="no_purchase_90d">近90天无购买</option><option value="single_purchase_90d">近90天单次购买</option><option value="repeat_purchase_90d">近90天重复购买</option>')),'比较不干预组')+
      growthForm('shadow-uplift','Uplift 影子策略验证','复用交叉拟合 DR Learner；仅评估成熟的二元决策日志，按时间独立留出。不会改变在线策略。',growthField('治疗动作',growthSelect('target_action_id',['free_shipping','coupon_10','push_reminder','email_guide'].map(x=>'<option>'+x+'</option>').join('')))+growthField('展示位置',growthInput('placement','required maxlength="100" minlength="2" value="growth_workspace"')),'运行离线验证')+
      growthForm('shadow-register','登记影子评估版本','服务端重新计算并冻结报告；版本 ID 重试幂等，不发布模型。',growthIdField('version_id')+growthField('治疗动作',growthSelect('target_action_id',['free_shipping','coupon_10','push_reminder','email_guide'].map(x=>'<option>'+x+'</option>').join('')))+growthField('展示位置',growthInput('placement','required maxlength="100" minlength="2" value="growth_workspace"')),'登记版本')+
      growthForm('shadow-versions','影子评估版本目录','查询已保存报告与审核状态。',growthField('列表偏移',growthInput('offset','type="number" min="0" max="2000" step="20" value="0" required')),'读取版本列表')+
      growthForm('shadow-version','版本详情与审核','读取不可变报告、当前审核版本和历史。',growthIdField('version_id'),'读取版本')+
      growthForm('shadow-review','记录人工审核','只记录诊断查阅、驳回或撤回，不允许发布。先读取版本确认当前修订号。',growthIdField('version_id')+growthField('当前修订号',growthInput('expected_revision','type="number" min="0" max="2" step="1" required'))+growthField('审核操作',growthSelect('action','<option value="acknowledge">确认诊断已查阅</option><option value="reject">驳回</option><option value="withdraw">撤回版本（不可恢复）</option>'))+growthField('审核理由','<textarea name="reason" required minlength="5" maxlength="1000" rows="3"></textarea>')+'<label><input type="checkbox" name="confirmed" required> 我确认此操作只记录审核，不发布策略</label>','记录审核')+
      growthForm('shadow-comparison-create','登记前瞻策略比较','选择两份已查阅且同一动作、位置、来源的不同影子策略；登记后收集30天新决策，再等待7天观察窗。',growthIdField('comparison_id')+growthIdField('champion_version')+growthIdField('challenger_version')+'<label><input name="confirmed" type="checkbox" required> 我确认冻结比较协议，不发布或替换线上策略</label>','登记比较')+
      growthForm('shadow-comparisons','策略比较目录','查询已登记的前瞻比较及最终状态。',growthField('列表偏移',growthInput('offset','type="number" min="0" max="2000" step="20" value="0" required')),'读取比较列表')+
      growthForm('shadow-comparison','比较详情','查看双方冻结规则、观察时间及成熟后报告。',growthIdField('comparison_id'),'读取比较')+
      growthForm('shadow-comparison-finalize','冻结最终比较报告','仅在全部观察窗成熟后执行一次；报告不足也会冻结，不会自动晋级。',growthIdField('comparison_id')+'<label><input name="confirmed" type="checkbox" required> 我确认生成不可变诊断报告</label>','生成最终报告')+'</div></section>';
}
function growthPayload(kind,form,creatives){
  const d=new FormData(form), val=k=>String(d.get(k)||'').trim(), num=k=>Number(val(k));
  switch(kind){
    case 'customer':return ['customers',{customer_id:val('customer_id'),attributes:growthJson(val('attributes'),32),consent:val('consent')==='true'}];
    case 'customer-update':{
      const body={};if(val('attributes'))body.attributes=growthJson(val('attributes'),32);
      if(val('consent'))body.consent=val('consent')==='true';
      if(!Object.keys(body).length)throw Error('请选择至少一个更新项');
      return ['customers/'+growthKey(val('customer_id'))+'/update',body];}
    case 'segment':{
      const equals=growthJson(val('equals'),12),event=val('behavior_event');
      const metric=val('value_metric');if(!event&&!metric&&!Object.keys(equals).length)throw Error('请至少设置一个属性、行为或价值条件');
      if(event&&(!val('behavior_window')||!val('behavior_count')))throw Error('请输入行为时间窗和事件次数');
      const behavior=event?{event_name:event,window_days:num('behavior_window'),operator:val('behavior_operator'),count:num('behavior_count')}:null;
      if(metric&&!val('value_threshold'))throw Error('请输入价值阈值');
      const currency=val('value_currency');
      if(metric==='recorded_amount_90d'&&!currency)throw Error('金额条件必须指定币种');
      if(metric&&metric!=='recorded_amount_90d'&&!Number.isInteger(num('value_threshold')))throw Error('频次和天数必须为整数');
      const value_rule=metric?{metric,operator:val('value_operator'),threshold:num('value_threshold'),currency:metric==='recorded_amount_90d'?currency:null}:null;
      return ['segments',{segment_id:val('segment_id'),name:val('name'),equals,behavior,value_rule}];}
    case 'creative':return ['creatives',{creative_id:val('creative_id'),channel:val('channel'),title:val('title'),body:val('body')}];
    case 'offer':return ['offers',{offer_id:val('offer_id'),name:val('name'),amount:num('amount'),max_redemptions:num('max_redemptions')}];
    case 'journey':return ['journeys',{journey_id:val('journey_id'),name:val('name'),trigger_event:val('trigger_event'),segment_id:val('segment_id')||null,steps:[...form.querySelectorAll('[data-growth-step]')].map(step=>{
      const id=step.querySelector('[name=creative_id]').value;
      const creative=creatives.find(x=>x.creative_id===id&&!x.synthetic);if(!creative)throw Error('请选择业务素材');
      return {creative_id:id,channel:creative.channel,offer_id:step.querySelector('[name=offer_id]').value||null,delay_seconds:Number(step.querySelector('[name=delay_seconds]').value)};
    })}];
    case 'experiment':return ['experiments',{experiment_id:val('experiment_id'),name:val('name'),metric_event:val('metric_event'),control:'holdout',variants:[{key:'holdout',weight:num('control_weight')},{key:'treatment',weight:100-num('control_weight')}],window_days:num('window_days')}];
    case 'event':return ['events',{event_id:val('event_id'),customer_id:val('customer_id'),name:val('name'),properties:growthJson(val('properties'),32)}];
    case 'identity-event':return ['events/by-identity',{namespace:val('namespace'),external_id:val('external_id'),event_id:val('event_id'),name:val('name'),properties:growthJson(val('properties'),32)}];
    case 'profile':return ['customers/'+growthKey(val('customer_id'))];
    case 'segment-preview':return ['segments/'+growthKey(val('segment_id'))+'/preview'];
    case 'report':return ['experiments/'+growthKey(val('experiment_id'))+'/report'];
    case 'shadow-comparison-create':{
      if(!d.get('confirmed'))throw Error('请确认冻结比较协议');
      return ['personalization/shadow-comparisons',{comparison_id:val('comparison_id'),champion_version:val('champion_version'),challenger_version:val('challenger_version')}];}
    case 'shadow-comparisons':return ['personalization/shadow-comparisons?offset='+num('offset')+'&limit=20'];
    case 'shadow-comparison':return ['personalization/shadow-comparisons/'+growthKey(val('comparison_id'))];
    case 'shadow-comparison-finalize':{
      if(!d.get('confirmed'))throw Error('请确认冻结最终报告');
      return ['personalization/shadow-comparisons/'+growthKey(val('comparison_id'))+'/finalize',{}];}
    case 'shadow-register':return ['personalization/shadow-versions',{version_id:val('version_id'),target_action_id:val('target_action_id'),placement:val('placement')}];
    case 'shadow-versions':return ['personalization/shadow-versions?offset='+num('offset')+'&limit=20'];
    case 'shadow-version':return ['personalization/shadow-versions/'+growthKey(val('version_id'))];
    case 'shadow-review':{
      if(!d.get('confirmed'))throw Error('请确认审核操作');
      return ['personalization/shadow-versions/'+growthKey(val('version_id'))+'/review',{expected_revision:num('expected_revision'),action:val('action'),reason:val('reason')}];}
    case 'shadow-uplift':return ['personalization/shadow-uplift?'+new URLSearchParams({target_action_id:val('target_action_id'),placement:val('placement')}).toString()];
    case 'contrast':return ['personalization/contrast-evidence?'+new URLSearchParams({target_action_id:val('target_action_id'),placement:val('placement'),stratum:val('stratum')}).toString()];
    case 'evidence':return ['personalization/offline-evidence?target_action_id='+growthKey(val('target_action_id'))];
    default:throw Error('未知业务操作');
  }
}
let growthSelectedTab='customer';
let growthSelectedCustomer='';
function growthComparisonMarkup(result){
  const status=x=>({collecting:'观察中 / 待最终评估',finalized:'报告已冻结'})[x]||x;
  const labels={no_purchase_90d:'近90天无购买',single_purchase_90d:'近90天单次购买',repeat_purchase_90d:'近90天重复购买'};
  const n=v=>typeof v==='number'&&Number.isFinite(v)?v.toFixed(2):'—';
  if(Array.isArray(result.items))return '<p>已登记 '+esc(result.total)+' 个比较</p>'+peopleTable(result.items,[['比较 ID',x=>x.comparison_id],['基准版本',x=>x.plan.champion_version],['候选版本',x=>x.plan.challenger_version],['状态',x=>status(x.status)],['最早评估',x=>peopleDate(x.plan.evaluation_not_before)]]);
  const p=result.plan,r=result.report,e=r?.estimate;
  const kv=rows=>'<dl class="people-kv">'+rows.map(([k,v])=>'<dt>'+esc(k)+'</dt><dd>'+esc(peopleText(v))+'</dd>').join('')+'</dl>';
  return '<h3>'+esc(result.comparison_id)+'</h3><div class="people-actions">'+peopleStatus(status(result.status))+' '+peopleStatus('禁止发布')+'</div>'+
    kv([['基准版本',p.champion_version],['候选版本',p.challenger_version],['治疗动作',p.target_action_id],['展示位置',p.placement],['数据来源',p.synthetic?'模拟':'业务'],['观察开始',peopleDate(p.enrollment_start)],['入组结束',peopleDate(p.enrollment_end)],['最早评估',peopleDate(p.evaluation_not_before)],['协议摘要',result.plan_digest]])+
    '<h3>冻结分层规则</h3>'+peopleTable(Object.keys(p.champion_actions).map(s=>({s,a:p.champion_actions[s],b:p.challenger_actions[s]})),[['分层',x=>labels[x.s]||x.s],['基准',x=>x.a],['候选',x=>x.b]])+
    (r?'<h3>共同观察集诊断</h3>'+kv([['结果',({diagnostic_only:'仅诊断',insufficient_evidence:'证据不足',insufficient_integrity_or_overlap:'完整性或重叠不足'})[r.status]||r.status],['有效观察单位',r.eligible_units],['动作不一致样本',r.disagreement_units],['双方有效样本量',n(r.champion_ess)+' / '+n(r.challenger_ess)],['报告摘要',result.report_digest]])+
    (e?kv([['基准 IPS',n(e.champion_ips_rate*100)+'%'],['候选 IPS',n(e.challenger_ips_rate*100)+'%'],['候选减基准（百分点）',n(e.difference_pp)],['近似95%区间',e.approximate_95_interval_pp.map(n).join(' ~ ')],['每次分配名义成本差（注册表单位）',n(e.nominal_cost_difference_per_assignment)]]):'<p>没有满足证据门槛的估计。</p>'):'<p>尚未生成最终报告；不提供中途效果排名。</p>')+
    '<p>基准与候选仅为影子策略角色。成本为动作注册表名义值，不是实际支出、利润或净收益；结果不构成因果证明、自动晋级或上线许可。</p>';
}
const shadowReviewLabels={pending_review:'待人工审核',reviewed_diagnostic:'诊断已查阅',rejected:'已驳回',withdrawn:'已撤回'};
function growthShadowRegistryMarkup(result){
  if(Array.isArray(result.items)){
    return '<p>已登记 '+esc(result.total)+' 个版本 · 当前偏移 '+esc(result.offset)+'</p>'+peopleTable(result.items,[['版本 ID',x=>x.version_id],['审核状态',x=>shadowReviewLabels[x.status]||x.status],['修订号',x=>x.revision],['动作',x=>x.target_action_id],['证据状态',x=>x.evidence_status],['来源',x=>x.source==='synthetic'?'模拟':'业务'],['登记时间',x=>peopleDate(x.registered_at)]])+'<p>所有版本均禁止发布；使用版本 ID 查询完整报告。</p>';
  }
  return '<h3>'+esc(result.version_id)+'</h3><div class="people-actions">'+peopleStatus(shadowReviewLabels[result.status]||result.status)+' '+peopleStatus('未发布 / 无模型制品')+'</div>'+
    '<dl class="people-kv">'+[['当前修订号',result.revision],['登记时间',peopleDate(result.registered_at)],['报告摘要',result.report_digest]].map(([k,v])=>'<dt>'+esc(k)+'</dt><dd>'+esc(peopleText(v))+'</dd>').join('')+'</dl>'+
    growthShadowMarkup(result.report)+'<h3>审核历史</h3>'+peopleTable(result.history||[],[['修订号',x=>x.revision],['操作',x=>({registered:'登记',acknowledge:'确认查阅',reject:'驳回',withdraw:'撤回'})[x.action]||x.action],['时间',x=>peopleDate(x.at)],['理由',x=>x.reason||'—']])+'<p>审核仅为当前工作空间的人工记录，不代表独立审批或上线许可。</p>';
}
function growthShadowMarkup(result){
  const labels={shadow_diagnostic_only:'影子评估 · 禁止自动推广',insufficient_evidence:'成熟训练或留出证据不足',insufficient_overlap:'分配概率支持不足',insufficient_feature_support:'特征支持不足',insufficient_holdout_support:'留出集有效样本不足',missing_outcome_provenance:'购买事件缺少入库时间'};
  const n=v=>typeof v==='number'&&Number.isFinite(v)?v.toFixed(2):'—';
  const e=result.estimate, strata={no_purchase_90d:'近90天无购买',single_purchase_90d:'近90天单次购买',repeat_purchase_90d:'近90天重复购买'};
  return '<div class="people-actions">'+peopleStatus(labels[result.status]||'无法评估',e?'':'warning')+'</div>'+
    '<dl class="people-kv">'+[['模型协议版本',result.model_version],['符合条件的决策',result.eligible_units],['训练 / 留出 / 隔离样本',result.training_units+' / '+result.holdout_units+' / '+result.embargo_units],['留出开始时间',peopleDate(result.holdout_start)],['排除非二元策略',result.excluded?.not_exact_binary_policy||0],['缺少历史特征',result.excluded?.missing_feature_context||0],['弱重叠 / 未成熟',String(result.excluded?.weak_overlap||0)+' / '+String(result.excluded?.immature||0)],['迟到 / 缺少入库时间',String(result.excluded?.late_outcome_events||0)+' / '+String(result.excluded?.missing_outcome_ingestion_time||0)]].map(([k,v])=>'<dt>'+esc(k)+'</dt><dd>'+esc(peopleText(v))+'</dd>').join('')+'</dl>'+
    '<h3>分层影子动作</h3>'+peopleTable(result.strata||[],[['决策时分层',x=>strata[x.stratum]||x.stratum],['训练动作 / 对照',x=>x.training_treatment_units+' / '+x.training_control_units],['预测差（百分点）',x=>n(x.predicted_difference_pp)],['支持',x=>x.support_eligible?'满足':'不足'],['影子动作',x=>x.shadow_action_id]])+
    (e?'<dl class="people-kv">'+[['留出策略 IPS',n(e.policy_ips_rate*100)+'%'],['留出不干预 IPS',n(e.control_ips_rate*100)+'%'],['诊断差（百分点）',n(e.difference_pp)],['近似 95% 区间',e.approximate_95_interval_pp.map(n).join(' ~ ')],['有效样本量（策略 / 对照）',n(result.policy_ess)+' / '+n(result.control_ess)],['评估指纹',result.evaluation_fingerprint]].map(([k,v])=>'<dt>'+esc(k)+'</dt><dd>'+esc(v)+'</dd>').join('')+'</dl>':'<p>没有满足验证门槛的策略估计。</p>')+
    '<p>以首次决策及 7 天购买为观察单位，不要求确认曝光。仅限指定动作与不干预的二元分配；诊断差不是已验证因果增量、利润或自动上线依据。</p>';
}
function growthContrastMarkup(result){
  const labels={diagnostic_only:'仅诊断 · 禁止自动推广',insufficient_evidence:'成熟证据不足',insufficient_overlap:'分配概率支持不足'};
  const number=v=>typeof v==='number'&&Number.isFinite(v)?v.toFixed(2):'—';
  const e=result.estimate;
  return '<div class="people-actions">'+peopleStatus(labels[result.status]||'无法评估',e?'':'warning')+'</div>'+
    '<dl class="people-kv">'+[['成熟支持样本',result.matured_supported_units],['动作 / 对照样本',result.target_units+' / '+result.control_units],['动作 / 对照有效样本量',number(result.target_ess)+' / '+number(result.control_ess)],['无支持 / 弱重叠',result.unsupported_units+' / '+result.weak_overlap_units],['未成熟 / 缺少历史特征',result.immature_units+' / '+result.missing_feature_context_units]].map(([k,v])=>'<dt>'+esc(k)+'</dt><dd>'+esc(v)+'</dd>').join('')+'</dl>'+
    (e?'<dl class="people-kv">'+[['IPS 动作值',number(e.target_ips_rate*100)+'%'],['IPS 对照值',number(e.control_ips_rate*100)+'%'],['观测诊断差（百分点）',number(e.difference_pp)],['近似 95% 区间（百分点）',e.approximate_95_interval_pp.map(number).join(' ~ ')]].map(([k,v])=>'<dt>'+esc(k)+'</dt><dd>'+esc(v)+'</dd>').join('')+'</dl>':'<p>当前没有满足证据门槛的估计。</p>')+
    '<p>仅基于首次确认曝光及 7 天购买观察窗。曝光选择、交叉干预和真实随机分配仍需独立验证；非 CATE、非已验证因果增量，不允许自动推广。</p>';
}
function bindGrowthEditors(creatives,offers,refresh){
  const view=$('#view');
  const showTab=id=>{
    growthSelectedTab=id;
    $$('[data-growth-tab]',view).forEach(b=>{const active=b.dataset.growthTab===id;b.classList.toggle('active',active);b.setAttribute('aria-pressed',String(active))});
    $$('[data-growth-panel]',view).forEach(p=>{p.hidden=p.dataset.growthPanel!==id;p.style.display=p.hidden?'none':''});
  };
  $$('[data-growth-tab]',view).forEach(b=>b.onclick=()=>showTab(b.dataset.growthTab));
  showTab(growthSelectedTab);
  const steps=$('[data-growth-steps]',view);
  const add=$('[data-growth-add-step]',view);
  const syncSteps=()=>{
    const rows=$$('[data-growth-step]',steps);add.disabled=rows.length>=8;
    rows.forEach(row=>{const remove=$('[data-growth-remove-step]',row);remove.disabled=rows.length===1;remove.onclick=()=>{row.remove();syncSteps()}});
  };
  add.onclick=()=>{if(steps.children.length<8){steps.insertAdjacentHTML('beforeend',growthStep(creatives.filter(x=>!x.synthetic),offers.filter(x=>!x.synthetic)));syncSteps()}};
  syncSteps();
  $$('[data-growth-form]',view).forEach(form=>form.onsubmit=async event=>{
    event.preventDefault();
    const button=$('button[type=submit]',form),status=$('[data-growth-result]',form);
    if(button.disabled)return;button.disabled=true;
    try{
      const [path,body]=growthPayload(form.dataset.growthForm,form,creatives);
      const result=body===undefined?await api('/api/growth/'+path):await growthPost(path,body);
      if(!form.isConnected||state.route!=='growthOps')return;
      if(form.dataset.growthForm==='contrast')status.innerHTML=growthContrastMarkup(result);else if(form.dataset.growthForm==='shadow-uplift')status.innerHTML=growthShadowMarkup(result);else if(['shadow-register','shadow-versions','shadow-version','shadow-review'].includes(form.dataset.growthForm))status.innerHTML=growthShadowRegistryMarkup(result);else if(form.dataset.growthForm.startsWith('shadow-comparison'))status.innerHTML=growthComparisonMarkup(result);else status.textContent=JSON.stringify(result,null,2);
      if(body!==undefined){toast('后端已确认保存');await refresh('已保存：'+path+' · '+JSON.stringify(result).slice(0,400));}
    }catch(error){if(form.isConnected)status.textContent='操作失败：'+(error?.message||String(error))}
    finally{button.disabled=false}
  });
}

let growthRenderEpoch=0;

const growthOptions = items => growthChoices(items,'customer_id',x=>x.customer_id,'请选择客户');
const growthMetric = (label,value) => '<div class="stat-box"><span>'+esc(label)+'</span><strong>'+esc(value)+'</strong></div>';
const growthRows = (items,fields) => items.length
  ? '<table class="opportunity-table"><thead><tr>'+fields.map(f=>'<th>'+esc(f[1])+'</th>').join('')+'</tr></thead><tbody>'
    + items.map(row=>'<tr>'+fields.map(f=>'<td>'+esc(f[2]?f[2](row):row[f[0]]??'—')+'</td>').join('')+'</tr>').join('')+'</tbody></table>'
  : '<p>暂无记录，等待接入真实数据。</p>';

async function growthOperationsPage(message=''){
  const epoch=++growthRenderEpoch;
  if(useDemo){
    $('#view').innerHTML=head('数据驱动增长运营','此静态演示不模拟数据库读写。请启动 PostgreSQL + API 模式，真实操作才会持久化。')
      +'<div class="card surface-card"><p>用户画像、旅程、素材、优惠、曝光与实验报表的演示数据仅在 API 模式写入 PostgreSQL。</p></div>';
    return;
  }
  const [overview,customers,segments,journeys,experiments,deliveries,offers,creatives,personalization,events,jobs] = await Promise.all([
    api('/api/growth/overview'),api('/api/growth/customers'),
    api('/api/growth/segments'),api('/api/growth/journeys'),
    api('/api/growth/experiments'),api('/api/growth/deliveries'),
    api('/api/growth/offers'),api('/api/growth/creatives'),
    api('/api/growth/personalization/metrics'),api('/api/growth/events'),api('/api/growth/journeys/jobs')
  ]);
  const reports=await Promise.all(experiments.slice(0,8).map(x=>api('/api/growth/experiments/'+encodeURIComponent(x.experiment_id)+'/report')));
  if(epoch!==growthRenderEpoch||state.route!=='growthOps')return;
  const count=overview.counts;
  const origin=overview.data_origin==='synthetic_and_observed'?'包含数据库演示样例 · 非真实客户效果':'已存储业务记录';
  const customerChoices=growthOptions(customers);
  const exposureChoices=growthChoices(experiments,'experiment_id',x=>x.name,'请选择实验');
  $('#view').innerHTML=head('数据驱动增长运营','用户画像、动态人群、事件旅程、素材优惠、实验曝光与业务反馈来自同一 PostgreSQL 工作空间。','<button type="button" class="primary" id="growth-open-people">用户画像 ↗</button>')
    +'<div class="card surface-card"><strong>'+esc(origin)+'</strong><p>数据库：PostgreSQL。此页面不提交外部渠道发送；任务仅创建待投递记录，不能证明已发送。实验展示观测差异，不声称已验证因果提升。</p></div>'
    +'<p id="growth-save-status" role="status">'+esc(message)+'</p>'
    +growthEditors(customers,segments,creatives,offers,experiments)
    +'<div class="stat-strip">'
    +growthMetric('用户',count.customers)+growthMetric('事件',count.events)+growthMetric('曝光',count.exposures)
    +growthMetric('旅程',count.journeys)+growthMetric('投递记录',count.deliveries)+'</div>'
    +'<div class="page-grid">'
    +'<div class="card surface-card span-8 table-scroll"><div class="surface-title"><div><h2>客户画像与授权</h2><p>客户属性、营销授权和动态人群使用数据库记录。</p></div></div>'
    +(customers.length?'<div class="people-scroll"><table class="people-table"><thead><tr><th>客户编号</th><th>授权</th><th>来源</th><th>操作</th></tr></thead><tbody>'+customers.slice(0,40).map(x=>'<tr><td>'+esc(x.customer_id)+'</td><td>'+peopleConsent(x)+'</td><td>'+peopleSource(x)+'</td><td><button type="button" class="secondary" data-growth-open-profile="'+esc(x.customer_id)+'">查看画像</button></td></tr>').join('')+'</tbody></table></div>':peopleEmpty('暂无客户记录'))+'</div>'
    +'<div class="card surface-card span-4"><div class="surface-title"><div><h2>动态人群</h2></div></div>'
    +segments.map(s=>'<div class="evidence-row"><span>'+esc(s.name)+'</span><strong>'+esc(growthSegmentRule(s))+'</strong></div>').join('')+'</div>'
    +'<div class="card surface-card span-8"><div class="surface-title"><div><h2>事件驱动旅程</h2><p>用户事件触发持久化待办；处理队列不等于发送到外部渠道。</p></div></div>'
    +growthRows(journeys,[['name','名称'],['trigger_event','触发事件'],['active','启用',x=>x.active?'是':'否'],['steps','步骤',x=>x.steps.length]])+'</div>'
    +'<div class="card surface-card span-12"><div class="surface-title"><div><h2>旅程运行控制</h2><p>停止后禁止向渠道提交尚未发送的记录；此操作不撤回已由外部渠道接收的消息。</p></div></div>'
    +journeys.filter(j=>j.active).map(j=>'<button type="button" class="secondary" data-stop-journey="'+esc(j.journey_id)+'">停止 '+esc(j.name)+'</button>').join('')
    +journeys.filter(j=>!j.active).map(j=>'<button type="button" class="primary" data-activate-journey="'+esc(j.journey_id)+'">激活 '+esc(j.name)+'</button>').join('')
    +(!journeys.some(j=>j.active)?'<p>目前没有运行中的旅程。</p>':'')+'</div>'
    +'<div class="card surface-card span-4"><div class="surface-title"><div><h2>受控操作与反馈</h2></div></div>'
    +'<div class="field"><label for="growth-customer">客户</label><select id="growth-customer">'+customerChoices+'</select></div>'
    +'<button class="secondary" id="growth-process" type="button">处理到期任务（不发送）</button>'
    +'<div class="field"><label for="growth-experiment">实验</label><select id="growth-experiment">'+exposureChoices+'</select></div>'
    +'<button class="secondary" id="growth-expose" type="button">记录一次显式曝光</button>'
    +'<div class="field"><label for="growth-budget">可用预算</label><input id="growth-budget" type="number" min="0" max="1000000" value="0"></div>'
    +'<div class="field"><label for="growth-frequency">剩余触达次数</label><input id="growth-frequency" type="number" min="0" max="100" step="1" value="0"></div>'
    +'<label><input type="checkbox" id="growth-confirm-experiment"> 我确认所选客户已实际看到实验分组</label>'
    +'<div class="field"><label for="growth-candidate-mode">候选动作</label><select id="growth-candidate-mode"><option value="default">原有多动作策略</option><option value="free_shipping">首单免邮 + 不干预</option><option value="coupon_10">优惠券 + 不干预</option><option value="push_reminder">消息提醒 + 不干预</option><option value="email_guide">产品引导 + 不干预</option></select></div>'
    +'<button class="secondary" id="growth-personalize" type="button">生成个体化决策（不发送）</button>'
    +'<div class="field"><label for="growth-decision-select">待确认决策</label><select id="growth-decision-select">'+growthChoices(personalization.recent_decisions.filter(x=>!x.exposure_confirmed),'request_id',x=>x.customer_id+' · '+x.action_id+' · '+x.request_id,'请选择实际曝光决策')+'</select></div>'
    +'<label><input type="checkbox" id="growth-confirm-actual"> 我确认此决策已在真实界面曝光（不代表发送）</label>'
    +'<button class="secondary" id="growth-personalize-exposure" type="button">确认选中决策曝光</button>'
    +'<p id="growth-action-result" role="status"></p></div>'
    +'<div class="card surface-card span-12 table-scroll"><div class="surface-title"><div><h2>个体化在线决策与反馈</h2><p>根据用户属性进行受控随机分配；仅使用成熟的观察结果调整选择概率，始终保留不触达。评级 D，尚非经过验证的因果模型。</p></div></div>'
    +'<div class="stat-strip">'+growthMetric('决策',personalization.decisions)+growthMetric('已确认曝光',personalization.confirmed_exposures)+'</div>'
    +growthRows(personalization.recent_decisions,[['request_id','决策请求'],['customer_id','客户'],['action_id','动作'],['propensity','实际分配概率',x=>Number(x.propensity).toFixed(4)],['exposure_confirmed','已曝光',x=>x.exposure_confirmed?'是':'否']])+'</div>'
    +'<div class="card surface-card span-8 table-scroll"><div class="surface-title"><div><h2>实验与曝光反馈</h2><p>分组稳定、曝光需显式记录；转化率是观测结果，并非因果提升证明。</p></div></div>'
    +reports.map(report=>'<h3>'+esc(experiments.find(x=>x.experiment_id===report.experiment_id)?.name||report.experiment_id)+'</h3>'
      +'<p>SRM 样本比例检查：'+esc(report.srm?.status==='warning'?'异常，暂停解释结论':report.srm?.status==='pass'?'未检测到异常':'曝光样本不足')
      +' · 已确认曝光 '+esc(report.srm?.exposed_total??0)+'。仅在观察窗口成熟后显示比较。</p>'
      +growthRows(report.results,[['variant','分组'],['exposed_customers','曝光人数'],
        ['pending_customers','观察中'],['matured_customers','已成熟'],
        ['matured_conversion_rate','成熟转化率',x=>x.matured_conversion_rate===null?'—':(100*x.matured_conversion_rate).toFixed(1)+'%'],
        ['matured_wilson_95','成熟转化率95%区间',x=>x.matured_wilson_95?x.matured_wilson_95.map(v=>(v*100).toFixed(1)+'%').join(' ~ '):'—'],
        ['observed_difference_pp','相对对照观测差（百分点）']])).join('')+'</div>'
    +'<div class="card surface-card span-4"><div class="surface-title"><div><h2>素材与优惠</h2></div></div>'
    +creatives.map(c=>'<div class="evidence-row"><span>'+esc(c.title)+'</span><strong>'+esc(c.channel)+'</strong></div>').join('')
    +offers.map(o=>'<div class="evidence-row"><span>'+esc(o.name)+'</span><strong>'+esc(o.amount)+'</strong></div>').join('')+'</div>'
    +'<div class="card surface-card span-12 table-scroll"><h2>事件记录</h2>'+growthRows(events.slice(-40).reverse(),[['event_id','事件 ID'],['customer_id','客户'],['name','事件'],['occurred_at','发生时间'],['synthetic','来源',x=>x.synthetic?'模拟':'业务']])+'</div>'
    +'<div class="card surface-card span-12 table-scroll"><h2>旅程任务队列</h2>'+growthRows(jobs.slice(-40).reverse(),[['job_id','任务'],['journey_id','旅程'],['customer_id','客户'],['due_at','到期时间'],['status','状态']])+'</div>'
    +'<div class="card surface-card span-12 table-scroll"><div class="surface-title"><div><h2>渠道任务与回执</h2><p>simulated 仅表示模拟任务，queued 表示尚未交给外部提供商。只有独立渠道回执可说明实际送达状态。</p></div></div>'
    +growthRows(deliveries.slice(0,40),[['delivery_id','任务编号'],['channel','渠道'],['customer_id','客户'],['status','状态'],
      ['synthetic','数据来源',x=>x.synthetic?'模拟':'业务']])+'</div></div>';
  $('#growth-open-people').onclick=()=>go('customers');
  $$('[data-growth-open-profile]').forEach(button=>button.onclick=()=>{peopleSelected=button.dataset.growthOpenProfile;go('customers')});
  if(growthSelectedCustomer&&customers.some(x=>x.customer_id===growthSelectedCustomer)){
    $('#growth-customer').value=growthSelectedCustomer;
    const eventCustomer=$('[data-growth-form="event"] [name="customer_id"]');if(eventCustomer)eventCustomer.value=growthSelectedCustomer;
  }
  growthSelectedCustomer='';
  bindGrowthEditors(creatives,offers,growthOperationsPage);
  const runAction=async (button,request)=>{
    if(button.disabled)return;
    button.disabled=true;
    const message=$('#growth-action-result');
    try{
      const result=await request();
      if(state.route!=='growthOps'||!button.isConnected)return;
      toast('后端已确认操作');
      await growthOperationsPage('操作结果：'+JSON.stringify(result).slice(0,400));
    }catch(error){if(message)message.textContent='操作失败：'+(error?.message||'未知原因')}
    finally{button.disabled=false}
  };
  $$('[data-activate-journey]').forEach(button=>button.onclick=e=>{
    if(window.confirm('激活旅程？后续匹配事件可生成任务，但此页面不会向外部渠道提交。'))runAction(button,()=>growthPost('journeys/'+growthKey(button.dataset.activateJourney)+'/activate',{}));
  });
  $$('[data-stop-journey]').forEach(button=>button.onclick=e=>runAction(e.currentTarget,()=>
    api('/api/growth/journeys/'+encodeURIComponent(e.currentTarget.dataset.stopJourney)+'/stop',{
      method:'POST',body:JSON.stringify({})
    })));
  $('#growth-process').onclick=e=>runAction(e.currentTarget,()=>
    api('/api/growth/journeys/process',{method:'POST',body:JSON.stringify({limit:50})}));
  $('#growth-personalize').onclick=e=>runAction(e.currentTarget,async()=>{
    const request_id=growthId('ui_personalization');
    const customer=customers.find(x=>x.customer_id===$('#growth-customer').value);
    if(!customer)throw Error('请选择客户');
    const budget=$('#growth-budget'),frequency=$('#growth-frequency');
    if(!budget.checkValidity()||!frequency.checkValidity()||budget.value===''||frequency.value==='')throw Error('请填写有效预算与触达次数');
    const mode=$('#growth-candidate-mode').value;
    const candidates=mode==='default'?['NO_TREATMENT','free_shipping','coupon_10']:['NO_TREATMENT',mode];
    const result=await api('/api/growth/personalization/decide',{
      method:'POST',body:JSON.stringify({
        customer_id:$('#growth-customer').value,request_id,
        placement:'growth_workspace',candidate_action_ids:candidates,
        consent_state:customer.consent===true,frequency_remaining:Number(frequency.value),budget_remaining:Number(budget.value)
      })
    });
    return result;
  });
  const confirmation=$('#growth-personalize-exposure');
  if(confirmation)confirmation.onclick=e=>runAction(e.currentTarget,()=>{
    const id=$('#growth-decision-select').value;
    if(!id||!$('#growth-confirm-actual').checked)throw Error('请选择决策并确认真实曝光');
    return growthPost('personalization/'+growthKey(id)+'/exposure',{surface:'growth_workspace'});
  });
  $('#growth-expose').onclick=e=>runAction(e.currentTarget,()=>{
    if(!$('#growth-customer').value||!$('#growth-experiment').value||!$('#growth-confirm-experiment').checked)throw Error('请选择客户、实验并确认实际曝光');
    return api('/api/growth/experiments/'+encodeURIComponent($('#growth-experiment').value)+'/exposures',{
      method:'POST',body:JSON.stringify({
        customer_id:$('#growth-customer').value,
        request_id:growthId('ui_exposure'),
        surface:'growth_workspace'
      })
    });
  });
}


/* Customer 360: scoped, real profile detail; shares the Nightfall shell. */
let peopleEpoch=0, peopleDetailEpoch=0, peopleSelected='', peopleTab='overview';
const peopleText=v=>v===null||v===undefined?'—':typeof v==='boolean'?(v?'是':'否'):typeof v==='object'?JSON.stringify(v):String(v);
const peopleDate=v=>{const d=new Date(v);return v&&Number.isFinite(d.getTime())?d.toLocaleString('zh-CN',{hour12:false}):'—'};
const peopleStatus=(label,tone='')=>'<span class="people-pill '+tone+'">'+esc(label)+'</span>';
const peopleSource=x=>peopleStatus(x.synthetic?'模拟数据':'业务数据',x.synthetic?'warning':'');
const peopleConsent=x=>peopleStatus(x.consent?'已授权':'未授权',x.consent?'success':'warning');
const peopleEmpty=text=>'<div class="people-empty">'+esc(text)+'</div>';
const peopleTable=(rows,fields)=>rows.length?'<div class="people-scroll"><table class="people-table"><thead><tr>'+fields.map(f=>'<th scope="col">'+esc(f[0])+'</th>').join('')+'</tr></thead><tbody>'+rows.map(r=>'<tr>'+fields.map(f=>'<td>'+esc(peopleText(f[1](r)))+'</td>').join('')+'</tr>').join('')+'</tbody></table></div>':peopleEmpty('暂无相关记录');
const peopleLatest=rows=>[...rows].sort((a,b)=>(Date.parse(b.occurred_at||b.created_at||b.assigned_at||b.due_at)||0)-(Date.parse(a.occurred_at||a.created_at||a.assigned_at||a.due_at)||0));
function peopleAttrRow(key='',value=''){
 const type=typeof value==='number'?'number':typeof value==='boolean'?'boolean':'string';
 return '<div class="people-attr-row"><input aria-label="属性名" data-attr-key required maxlength="120" placeholder="例如 lifecycle" value="'+esc(key)+'"><select aria-label="属性类型" data-attr-type>'+['string','number','boolean'].map(x=>'<option '+(x===type?'selected':'')+' value="'+x+'">'+({string:'文本',number:'数字',boolean:'布尔'})[x]+'</option>').join('')+'</select><input aria-label="属性值" data-attr-value value="'+esc(String(value))+'" placeholder="属性值"><button class="secondary" type="button" data-attr-remove aria-label="移除未保存属性行">移除</button></div>';
}
function peopleAttributes(container){
 const entries=[];
 for(const row of $$('[data-attr-key]',container)){
   const parent=row.closest('.people-attr-row'),key=row.value.trim(),type=$('[data-attr-type]',parent).value,raw=$('[data-attr-value]',parent).value;
   if(!key||entries.some(x=>x[0]===key))throw Error('属性名不能为空或重复');
   let value=raw;
   if(type==='number'){value=Number(raw);if(!raw.trim()||!Number.isFinite(value))throw Error('请输入有效数字：'+key)}
   if(type==='boolean'){if(!['true','false'].includes(raw))throw Error('布尔值请填写 true 或 false');value=raw==='true'}
   entries.push([key,value]);
 }
 if(entries.length>32)throw Error('最多 32 个属性');
 return Object.fromEntries(entries);
}
function peopleEditor(customer){
 const existing=customer?.attributes||{};
 return '<form id="people-editor" class="people-editor"><h3>'+ (customer?'更新客户属性与授权':'创建客户')+'</h3><p>'+ (customer?'保存为合并更新；移除表单行不会删除已存储属性。':'创建业务客户，默认未授权。')+'</p>'+
 (customer?'<div class="people-meta"><span>客户 ID</span><code>'+esc(customer.customer_id)+'</code></div>':'<label>客户 ID<input name="customer_id" required pattern="[a-zA-Z0-9][a-zA-Z0-9_\\-]{1,79}" maxlength="80" placeholder="customer_123"></label>')+
 '<label>营销授权<select name="consent"><option value="false" '+(!customer?.consent?'selected':'')+'>未授权 / 撤回授权</option><option value="true" '+(customer?.consent?'selected':'')+'>已有明确授权</option></select></label>'+
 '<div class="people-attributes" data-people-attributes>'+Object.entries(existing).map(([k,v])=>peopleAttrRow(k,v)).join('')+'</div><button type="button" class="secondary" data-people-add>＋ 添加属性</button>'+
 '<div class="people-actions"><button class="primary" type="submit">保存'+(customer?'变更':'客户')+'</button><button class="secondary" type="button" data-people-cancel>取消</button></div><p role="status" data-people-form-status></p></form>';
}
function peopleBindEditor(root,customer,onSaved,onCancel,revision=null){
 const form=$('#people-editor',root),attrs=$('[data-people-attributes]',form),add=$('[data-people-add]',form);
 const bind=()=>{add.disabled=attrs.children.length>=32;$$('[data-attr-remove]',attrs).forEach(b=>b.onclick=()=>{b.closest('.people-attr-row').remove();bind()})};
 add.onclick=()=>{if(attrs.children.length<32){attrs.insertAdjacentHTML('beforeend',peopleAttrRow());bind()}};
 bind();$('[data-people-cancel]',form).onclick=onCancel;
 form.onsubmit=async e=>{
   e.preventDefault();const button=$('button[type=submit]',form),msg=$('[data-people-form-status]',form);
   if(button.disabled)return;button.disabled=true;let saved=false;
   try{
     const d=new FormData(form),consent=d.get('consent')==='true',attributes=peopleAttributes(attrs);
     if(consent&&!customer?.consent&&!window.confirm('确认已取得此客户的明确营销授权？'))return;
     const id=customer?customer.customer_id:String(d.get('customer_id')).trim();
     await growthPost(customer?'customers/'+growthKey(id)+'/update':'customers',customer?{attributes,consent,...(revision?{expected_revision:revision}:{})}:{customer_id:id,attributes,consent});
     saved=true;
     if(form.isConnected&&state.route==='customers'){msg.textContent='后端已确认保存';await onSaved(id)}
   }catch(err){if(form.isConnected)msg.textContent=(saved?'已保存，但刷新失败：':'保存失败：')+(err?.message||String(err))}
   finally{button.disabled=false}
 };
}
function peopleActivity(profile){
 const rows=[
 ...profile.events.map(x=>({at:x.occurred_at,kind:x.identity_binding_id?'身份关联事件':'业务事件',title:x.name,detail:x.event_id+(x.identity_binding_id?' · 绑定 '+x.identity_binding_id.slice(0,12)+'…':''),source:x.synthetic})),
 ...profile.deliveries.map(x=>({at:x.updated_at||x.created_at||x.occurred_at,kind:'渠道记录',title:x.channel+' · '+x.status,detail:x.delivery_id,source:x.synthetic})),
 ...(profile.decisions||[]).map(x=>({at:x.created_at,kind:'个体化决策',title:x.action_id,detail:x.request_id,source:x.synthetic})),
 ...(profile.personalization_exposures||[]).map(x=>({at:x.occurred_at,kind:'个体化曝光',title:x.action_id,detail:x.request_id,source:x.synthetic})),
 ...(profile.exposures||[]).map(x=>({at:x.occurred_at,kind:'实验曝光',title:x.experiment_id+' · '+x.variant,detail:x.exposure_id,source:x.synthetic}))
 ];
 return rows.sort((a,b)=>(Date.parse(b.at)||0)-(Date.parse(a.at)||0));
}
function peopleFeatureMarkup(features,tags=[]){
 if(!features)return '';
 return '<section><h3>近期行为特征</h3><p>基于实际记录的滚动时间窗；非预测评分。'+(features.source==='synthetic'?'模拟数据。':'')+'</p>'+
 '<div class="people-actions">'+tags.map(tag=>peopleStatus(({no_recorded_activity:'无已记录活动',active_7d:'近 7 天活跃',inactive_30d:'超过 30 天未记录活动',purchased_30d:'近 30 天有购买事件'})[tag]||tag)).join('')+'</div><dl class="people-kv">'+[['最近事件',peopleDate(features.last_event_at)],['近 7 天事件',features.events_7d],['近 30 天事件',features.events_30d],['近 30 天购买事件',features.purchase_events_30d]].map(([k,v])=>'<dt>'+esc(k)+'</dt><dd>'+esc(peopleText(v))+'</dd>').join('')+'</dl><p>计算时间：'+esc(peopleDate(features.as_of))+'</p></section>';
}
function peopleValueMarkup(value){
 if(!value)return '<section class="people-insight-card">'+peopleEmpty('暂无价值特征')+'</section>';
 const stages={no_recorded_purchase:'无已记录购买',no_purchase_90d:'近90天无购买',single_purchase_90d:'近90天单次购买',repeat_purchase_90d:'近90天重复购买'};
 const status={no_purchase:'无购买记录',complete:'金额字段完整',partial:'金额字段部分缺失',unavailable:'金额不可用'};
 const total=value.purchase_events_90d||0,valid=value.amount_records_90d||0;
 return '<section class="people-insight-card people-value-card"><div class="people-insight-heading"><div><h3>RFM · 购买价值特征</h3><p>近90天记录 · 非预测 LTV</p></div>'+peopleStatus(stages[value.lifecycle]||value.lifecycle)+'</div><div class="people-rfm"><div><span>R / 最近购买</span><strong>'+esc(value.recency_days??'—')+'<small> 天</small></strong></div><div><span>F / 购买次数</span><strong>'+esc(total)+'</strong></div></div><div class="people-money"><span>M / 记录金额</span>'+((value.recorded_amounts_90d||[]).length?value.recorded_amounts_90d.map(x=>'<strong>'+esc(x.currency)+' '+esc(x.amount)+'</strong>').join(''):'<strong>—</strong>')+'</div><div class="people-quality"><span>金额记录完整度</span><strong>'+esc(valid)+' / '+esc(total)+'</strong><div class="people-quality-track"><i style="width:'+(total?Math.min(100,valid/total*100):0)+'%"></i></div></div><p>'+esc(status[value.amount_status]||value.amount_status)+' · 分币种记录，不等于净收入。'+(value.source==='synthetic'?' 模拟数据。':'')+'</p></section>';
}
function peopleIdentityMarkup(profile,readonly=false){
 const rows=profile.identities||[];
 const customer=profile.customer;
 return '<section><h3>关联身份</h3><p>仅绑定已核实的不透明外部标识（例如 CRM 客户号、应用设备号）；不要输入邮箱、手机号或凭据。绑定不代表身份验证或营销授权，不合并历史客户。</p>'+
 (rows.length?'<div class="people-scroll"><table class="people-table"><thead><tr><th>来源命名空间</th><th>绑定标识</th><th>状态</th><th>绑定时间</th><th>撤销时间</th><th>操作</th></tr></thead><tbody>'+rows.map(r=>'<tr><td>'+esc(r.namespace)+'</td><td><code>'+esc(r.binding_id.slice(0,12))+'…</code></td><td>'+peopleStatus(r.status==='active'?'有效':'已撤销',r.status==='active'?'success':'warning')+'</td><td>'+esc(peopleDate(r.bound_at))+'</td><td>'+esc(peopleDate(r.revoked_at))+'</td><td>'+(r.status==='active'?'<button type="button" class="secondary" data-identity-revoke="'+esc(r.binding_id)+'">撤销绑定</button>':'—')+'</td></tr>').join('')+'</tbody></table></div>':peopleEmpty('暂无外部身份绑定'))+
 (readonly||customer.synthetic?'<p>模拟客户不允许绑定业务身份。</p>':'<form id="people-identity-bind" class="people-editor"><label>来源命名空间<input name="namespace" required pattern="[a-z][a-z0-9_\\-]{1,39}" maxlength="40" placeholder="例如 crm_customer"></label><label>外部不透明 ID<input name="external_id" required minlength="8" maxlength="128" autocomplete="off" placeholder="已核实的应用标识"></label><label><input name="confirmed" type="checkbox" required> 我已核实该标识归属此客户</label><button type="submit" class="primary">绑定身份</button></form>')+'<p role="status" id="people-identity-status"></p><p>撤销仅阻止后续身份解析，不迁移或删除既有事件；该标识不能再次绑定。</p></section>';
}
function peopleDetailMarkup(profile,segments,readonly=false){
 const c=profile.customer,activity=peopleActivity(profile),attrs=Object.entries(c.attributes||{}),segmentNames=profile.segments.map(id=>{const segment=segments.find(s=>s.segment_id===id);return {id,name:segment?.name||id,rule:segment?growthSegmentRule(segment):'—'}});
 const tabs=[['overview','概览'],['attributes','属性与授权'],['activity','活动时间线'],['segments','人群'],['experiments','实验'],['decisions','智能决策'],['delivery','旅程与触达']];
 const panels={
 overview:'<div class="people-insight-grid"><section class="people-insight-card people-activity-card"><div class="people-insight-heading"><div><h3>行为活跃度</h3><p>近 14 个自然日 · 已记录事件</p></div><strong>'+esc(profile.behavior_features?.events_7d??'—')+'<small>近 7 天</small></strong></div>'+peopleActivityChart(profile.activity_series)+'<div class="people-chart-metrics">'+[['近30天事件',profile.behavior_features?.events_30d],['近30天购买',profile.behavior_features?.purchase_events_30d],['最近活动',peopleDate(profile.behavior_features?.last_event_at)]].map(([k,v])=>'<div><span>'+esc(k)+'</span><strong>'+esc(peopleText(v))+'</strong></div>').join('')+'</div><div class="people-actions">'+(profile.behavior_tags||[]).map(t=>peopleStatus(({no_recorded_activity:'无已记录活动',active_7d:'近 7 天活跃',inactive_30d:'超过 30 天未记录活动',purchased_30d:'近 30 天有购买事件'})[t]||t)).join('')+'</div></section>'+peopleValueMarkup(profile.value_features)+'<section class="people-insight-card people-summary-card"><h3>客户属性</h3>'+ (attrs.length?'<dl class="people-kv">'+attrs.filter(([k])=>k!=='display_name').slice(0,8).map(([k,v])=>'<dt>'+esc(k)+'</dt><dd>'+esc(peopleText(v))+'</dd>').join('')+'</dl>':peopleEmpty('暂无客户属性'))+'</section><section class="people-insight-card people-summary-card"><h3>人群与授权</h3><div class="people-actions">'+(segmentNames.length?segmentNames.map(s=>peopleStatus(s.name)).join(' '):peopleStatus('未匹配人群'))+'</div><p>'+peopleSource(c)+' '+peopleConsent(c)+'</p><p>创建于 '+esc(peopleDate(c.created_at))+'</p></section></div><p class="people-notice">特征版本：'+esc(profile.feature_version||'—')+' · 计算时间：'+esc(peopleDate(profile.as_of))+' · 描述性记录，非预测分数</p><div class="people-insight-heading"><h3>最近活动</h3><button class="secondary" type="button" data-people-tab="activity">查看全部</button></div>'+peopleTimeline(activity.slice(0,6)),
 attributes:'<h3>当前属性与授权</h3><p>属性为当前快照，不是历史变更日志。营销授权为全局布尔状态，并非各渠道订阅偏好。</p>'+peopleTable(attrs.map(([key,value])=>({key,value})),[['属性',x=>x.key],['值',x=>x.value],['类型',x=>typeof x.value]])+'<p>'+peopleConsent(c)+'</p>'+peopleIdentityMarkup(profile,readonly),
 activity:peopleTimeline(activity),
 segments:peopleTable(segmentNames,[['人群名称',x=>x.name],['人群 ID',x=>x.id],['当前匹配规则',x=>x.rule]])+'<p>按当前属性、行为时间窗与价值规则计算，并非历史入群记录；匹配不等于授权。</p>',
 experiments:'<h3>分组记录</h3>'+peopleTable(profile.experiments,[['实验',x=>x.experiment_id],['分组',x=>x.variant],['分配时间',x=>peopleDate(x.assigned_at)]])+'<h3>实际记录的曝光</h3>'+peopleTable(peopleLatest(profile.exposures||[]),[['实验',x=>x.experiment_id],['分组',x=>x.variant],['位置',x=>x.surface],['时间',x=>peopleDate(x.occurred_at)]])+'<p>分组和曝光不等于增量收益。</p>',
 decisions:'<h3>个体化决策历史</h3>'+peopleTable(peopleLatest(profile.decisions||[]),[['动作',x=>x.action_id],['分配概率',x=>Number.isFinite(x.propensity)?(x.propensity*100).toFixed(1)+'%':'—'],['展示位置',x=>x.placement],['决策时特征分层',x=>({no_purchase_90d:'近90天无购买',single_purchase_90d:'近90天单次购买',repeat_purchase_90d:'近90天重复购买'})[x.feature_context?.purchase_stratum]||'未记录'],['已确认曝光',x=>x.exposure_confirmed],['时间',x=>peopleDate(x.created_at)],['请求 ID',x=>x.request_id]])+'<p>观察性个体化策略；不是已验证的个人因果增量。</p>',
 delivery:'<h3>旅程任务</h3>'+peopleTable(peopleLatest(profile.jobs||[]),[['旅程',x=>x.journey_id],['任务',x=>x.job_id],['到期时间',x=>peopleDate(x.due_at)],['状态',x=>x.status]])+'<h3>投递记录</h3>'+peopleTable(peopleLatest(profile.deliveries),[['渠道',x=>x.channel],['状态',x=>x.status],['任务 ID',x=>x.delivery_id],['来源',x=>x.synthetic?'模拟':'业务']])+'<p>queued 不等于实际送达；仅独立渠道回执可验证送达。</p>'
 };
 return '<button type="button" class="secondary people-mobile-back" id="people-back">‹ 返回客户目录</button><div class="people-profile-head"><div class="people-identity"><div class="people-avatar" aria-hidden="true">'+esc(c.customer_id.slice(0,2).toUpperCase())+'</div><div><p class="people-eyebrow">客户档案 / CUSTOMER 360</p><h2>'+esc(peopleDisplayName(c))+'</h2>'+(peopleDisplayName(c)!==c.customer_id?'<p class="people-id-caption">'+esc(c.customer_id)+'</p>':'')+'<div class="people-actions">'+peopleConsent(c)+peopleSource(c)+'</div></div></div>'+(readonly?'': '<div class="people-profile-actions"><button type="button" class="secondary" id="people-edit">编辑画像</button><button type="button" class="secondary" id="people-open-growth">进入运营工作台 ↗</button></div>')+'</div>'+
 (readonly?'<p class="people-detail-demo-note">演示档案 · 只读模拟数据</p>':'')+'<div class="people-metrics people-profile-metrics">'+[['行为事件',profile.events.length],['匹配人群',profile.segments.length],['实验分组',profile.experiments.length],['个体化决策',(profile.decisions||[]).length]].map(([label,n])=>'<div><span>'+esc(label)+'</span><strong>'+n+'</strong></div>').join('')+'</div>'+
 '<div class="people-tabs" role="group" aria-label="画像详情">'+tabs.map(([id,label])=>'<button type="button" data-people-tab="'+id+'" aria-pressed="'+(id===peopleTab)+'" class="'+(id===peopleTab?'active':'')+'">'+label+'</button>').join('')+'</div><div class="people-detail-body" id="people-detail-body">'+panels[peopleTab]+'</div>';
}
function peopleTimeline(rows){
 return rows.length?'<ol class="people-timeline">'+rows.map(x=>'<li><span class="people-timeline-dot" aria-hidden="true"></span><div><span class="people-eyebrow">'+esc(x.kind)+'</span><strong>'+esc(x.title)+'</strong><small>'+esc(x.detail)+' · '+(x.source?'模拟':'业务')+'</small></div><time>'+esc(peopleDate(x.at))+'</time></li>').join('')+'</ol>':peopleEmpty('尚无活动记录');
}
// Explicit demo uses the same domain-generated snapshot; API failures never switch data source.
let peopleDemoSnapshot=null;
async function peopleRead(path){
 if(!useDemo)return api(path);
 if(!peopleDemoSnapshot){
   const endpoint=config.CUSTOMER_DEMO_ASSET?'./assets/customer-demo.json':'/api/growth/demo-snapshot';
   peopleDemoSnapshot=fetch(endpoint,{headers:{Accept:'application/json'}}).then(async response=>{
     if(!response.ok)throw Error('演示数据读取失败 ('+response.status+')');
     const data=await response.json();
     if(data.mode!=='demo'||!data.read_only||!data.profiles.every(p=>p.customer.synthetic))throw Error('无效演示数据');
     return data;
   }).catch(error=>{peopleDemoSnapshot=null;throw error});
 }
 const snapshot=await peopleDemoSnapshot;
 const url=new URL(path,location.origin);
 if(url.pathname==='/api/growth/segments')return snapshot.segments;
 if(url.pathname==='/api/growth/customer-directory'){
   const q=url.searchParams.get('q')?.trim().toLowerCase()||'',origin=url.searchParams.get('origin')||'all',consent=url.searchParams.get('consent');
   const offset=Number(url.searchParams.get('offset')||0),limit=Number(url.searchParams.get('limit')||12);
   const rows=snapshot.directory.items.filter(x=>origin!=='observed'&&(consent===null||String(x.consent)===consent)&&(!q||x.customer_id.toLowerCase().includes(q)||JSON.stringify(x.attributes).toLowerCase().includes(q)));
   return {...snapshot.directory,items:rows.slice(offset,offset+limit),offset,limit,matched:rows.length,read_only:true};
 }
 const prefix='/api/growth/customers/';
 if(url.pathname.startsWith(prefix)){
   const id=decodeURIComponent(url.pathname.slice(prefix.length));
   const profile=snapshot.profiles.find(p=>p.customer.customer_id===id);
   if(profile)return profile;
 }
 throw Error('演示模式仅支持已记录的客户画像查询');
}
function peopleDisplayName(customer){return typeof customer.attributes?.display_name==='string'&&customer.attributes.display_name.trim()?customer.attributes.display_name:customer.customer_id;}
function peopleActivityChart(series){
 if(!Array.isArray(series)||!series.length)return peopleEmpty('当前版本暂无每日活动数据');
 const max=Math.max(1,...series.map(x=>Number.isFinite(x.events)?Math.max(0,x.events):0));
 const bars=series.map((x,i)=>{
   const total=Number.isFinite(x.events)?Math.max(0,x.events):0,purchases=Math.min(total,Math.max(0,Number(x.purchases)||0));
   return '<div class="people-chart-day" aria-label="'+esc(x.date+' · '+total+' 个事件，'+purchases+' 个购买')+'" title="'+esc(x.date+' · '+total+' 个事件 / '+purchases+' 个购买')+'"><div class="people-chart-track"><span class="people-chart-bar" style="height:'+Math.min(100,total/max*100)+'%"><i style="height:'+(total?Math.min(100,purchases/total*100):0)+'%"></i></span></div><small>'+((i%3===0||i===series.length-1)?esc(x.date.slice(5)):'&nbsp;')+'</small></div>';
 }).join('');
 return '<div class="people-chart" role="img" aria-label="近14个UTC自然日每日已记录事件；含当天未完整数据">'+bars+'</div><div class="people-chart-legend"><span><i></i>全部事件</span><span><i class="purchase"></i>其中购买</span><small>峰值 '+max+' / 日 · UTC</small></div>';
}
async function peoplePage(message=''){
 const epoch=++peopleEpoch;peopleDetailEpoch++;
 const view=$('#view');const preserveDetail=Boolean(message)||view.querySelector('.people-workspace')?.dataset.mobileView==='detail';
 view.innerHTML=head('用户画像','从客户属性、授权到事件、实验、决策与触达，统一查看真实客户数据。')+'<section class="card surface-card people-empty" id="people-loading" role="status">正在读取客户目录…</section>';
 let directory,segments;
 try{[directory,segments]=await Promise.all([peopleRead('/api/growth/customer-directory?limit=12'),peopleRead('/api/growth/segments')])}
 catch(err){if(epoch!==peopleEpoch||state.route!=='customers')return;if(typeof isAuthRequiredError==='function'&&isAuthRequiredError(err)){renderAuthRequired(err);return}$('#people-loading').textContent='无法读取客户数据：'+(err?.message||String(err));const retry=document.createElement('button');retry.textContent='重试';retry.className='secondary';retry.onclick=()=>peoplePage();$('#people-loading').append(retry);return}
 if(epoch!==peopleEpoch||state.route!=='customers')return;
 let page=0, searchEpoch=0, searchTimer=null, rows=directory.items, matched=directory.matched;const readonly=useDemo||directory.read_only===true;
 view.dataset.peopleMobileView='directory';
 view.innerHTML='<div class="people-directory-header">'+head('用户画像','Customer 360 / 从客户数据到可追溯的增长行动')+
 '<div class="people-topline"><span class="people-eyebrow">数据中心 / 用户画像</span><div class="people-actions"><button class="secondary" type="button" id="people-refresh">刷新</button>'+(readonly?'':'<button class="primary" type="button" id="people-create">＋ 新建客户</button>')+'</div></div>'+
 '<div class="people-metrics people-directory-metrics">'+[['客户记录',directory.counts.total],['已授权',directory.counts.authorized],['业务客户',directory.counts.observed],['模拟客户',directory.counts.synthetic]].map(([k,v])=>'<div><span>'+k+'</span><strong>'+v+'</strong></div>').join('')+'</div>'+
 '<p class="people-notice" role="status" id="people-message">'+esc(message||(readonly?'演示工作区 · 仅供体验，全部为模拟记录；不会保存或发送业务数据。':'当前工作区数据 · 服务器实时读取；授权不代表实际触达。'))+'</p></div>'+
 '<div class="people-workspace" data-mobile-view="directory"><section class="card surface-card people-directory"><h2>客户目录</h2><label class="people-search-label">搜索客户<input id="people-search" type="search" maxlength="160" placeholder="客户 ID / 属性"></label><div class="people-filters"><label>数据来源<select id="people-origin"><option value="">全部</option><option value="observed">业务</option><option value="synthetic">模拟</option></select></label><label>授权状态<select id="people-consent"><option value="">全部</option><option value="true">已授权</option><option value="false">未授权</option></select></label></div><div id="people-list"></div><div class="people-pagination"><button type="button" class="secondary" id="people-prev">上一页</button><span id="people-count" aria-live="polite"></span><button type="button" class="secondary" id="people-next">下一页</button></div></section>'+
 '<section class="card surface-card people-detail" id="people-detail" aria-label="客户档案">'+peopleEmpty('选择一位客户以查看完整画像，或创建新客户。')+'</section></div>';
 const detail=$('#people-detail',view),list=$('#people-list',view);
 const valid=()=>epoch===peopleEpoch&&state.route==='customers'&&detail.isConnected;
 const setMobileView=mode=>{detail.closest('.people-workspace').dataset.mobileView=mode;view.dataset.peopleMobileView=mode;};
 const backToDirectory=()=>{setMobileView('directory');window.scrollTo({top:0,behavior:'instant'});};
 const backMarkup='<button type="button" class="secondary people-mobile-back" id="people-back">‹ 返回客户目录</button>';
 const bindBack=()=>{const back=$('#people-back',detail);if(back)back.onclick=backToDirectory;};
 const renderList=()=>{
   if(!valid())return;
   list.innerHTML=rows.length?rows.map(x=>'<button class="people-row '+(x.customer_id===peopleSelected?'selected':'')+'" aria-pressed="'+(x.customer_id===peopleSelected)+'" type="button" data-people-id="'+esc(x.customer_id)+'"><span class="people-avatar" aria-hidden="true">'+esc(x.customer_id.slice(0,2).toUpperCase())+'</span><span class="people-row-copy"><strong>'+esc(peopleDisplayName(x))+'</strong><small>'+esc(peopleDisplayName(x)!==x.customer_id?x.customer_id:peopleText(x.attributes?.lifecycle||x.attributes?.plan||'未记录生命周期'))+'</small></span><span class="people-row-tags">'+peopleConsent(x)+peopleSource(x)+'</span></button>').join(''):peopleEmpty('没有匹配客户');
   $('#people-count').textContent=rows.length?((page*12+1)+'–'+(page*12+rows.length)+' / '+matched):'0 条';
   $('#people-prev').disabled=page===0;$('#people-next').disabled=(page+1)*12>=matched;
   $$('[data-people-id]',list).forEach(b=>b.onclick=()=>select(b.dataset.peopleId));
 };
 const loadDirectory=async()=>{
   if(!valid())return;
   const request=++searchEpoch;
   const query=new URLSearchParams({q:$('#people-search').value.trim(),origin:$('#people-origin').value||'all',offset:String(page*12),limit:'12'});
   const consent=$('#people-consent').value;if(consent)query.set('consent',consent);
   list.innerHTML='<p class="people-empty" role="status">正在查询客户…</p>';
   $('#people-prev').disabled=true;$('#people-next').disabled=true;
   try{
     const result=await peopleRead('/api/growth/customer-directory?'+query.toString());
     if(!valid()||request!==searchEpoch)return;
     if(page>0&&!result.items.length){page=Math.max(0,Math.ceil(result.matched/12)-1);await loadDirectory();return}
     rows=result.items;matched=result.matched;renderList();
   }catch(err){
     if(!valid()||request!==searchEpoch)return;
     if(typeof isAuthRequiredError==='function'&&isAuthRequiredError(err)){renderAuthRequired(err);return}
     list.innerHTML=peopleEmpty('客户查询失败：'+(err?.message||String(err)));
     const retry=document.createElement('button');retry.type='button';retry.className='secondary';retry.textContent='重试';retry.onclick=loadDirectory;list.append(retry);
     $('#people-count').textContent='查询失败';
   }
 };
 const select=async(id,initialTab='overview',showDetail=true)=>{
   if(!valid())return;
   peopleSelected=id;peopleTab=initialTab;const request=++peopleDetailEpoch;if(showDetail){setMobileView('detail');if(matchMedia('(max-width:760px)').matches)window.scrollTo({top:0,behavior:'instant'});}
   if(!$('#people-prev').disabled||rows.some(x=>x.customer_id===id))renderList();detail.innerHTML=backMarkup+'<p role="status">正在读取客户档案…</p>';bindBack();
   try{
     const profile=await peopleRead('/api/growth/customers/'+growthKey(id));
     if(!valid()||request!==peopleDetailEpoch)return;
     const draw=()=>{detail.innerHTML=peopleDetailMarkup(profile,segments,readonly);bindBack();const openGrowth=$('#people-open-growth',detail);if(openGrowth)openGrowth.onclick=()=>{growthSelectedCustomer=profile.customer.customer_id;growthSelectedTab='feedback';go('growthOps')};$$('[data-people-tab]',detail).forEach(b=>b.onclick=()=>{peopleTab=b.dataset.peopleTab;draw();$('[data-people-tab="'+peopleTab+'"]',detail).focus()});const edit=$('#people-edit',detail);if(edit)edit.onclick=()=>{detail.innerHTML=peopleEditor(profile.customer);peopleBindEditor(detail,profile.customer,async id=>{peopleSelected=id;await peoplePage('已保存客户变更')},draw,profile.revision)};
       const status=$('#people-identity-status',detail),bind=$('#people-identity-bind',detail);
       const mutate=async(button,path,payload)=>{
         if(button.disabled)return;button.disabled=true;
         try{await growthPost(path,payload);if(valid()&&request===peopleDetailEpoch&&button.isConnected)await select(id,'attributes')}
         catch(err){if(status?.isConnected)status.textContent='操作失败：'+(err?.message||String(err))}
         finally{button.disabled=false}
       };
       if(bind)bind.onsubmit=e=>{e.preventDefault();if(!bind.reportValidity())return;const data=new FormData(bind);if(!data.get('confirmed'))return;void mutate($('button[type=submit]',bind),'customers/'+growthKey(id)+'/identities',{namespace:String(data.get('namespace')).trim(),external_id:String(data.get('external_id')).trim()})};
       $$('[data-identity-revoke]',detail).forEach(b=>b.onclick=()=>{if(window.confirm('撤销该身份绑定？以后不能通过此标识记录事件，既有事件不会迁移或删除。'))void mutate(b,'customers/'+growthKey(id)+'/identities/'+growthKey(b.dataset.identityRevoke)+'/revoke',{})});
     };
     draw();
   }catch(err){if(valid()&&request===peopleDetailEpoch){if(typeof isAuthRequiredError==='function'&&isAuthRequiredError(err)){renderAuthRequired(err);return}detail.innerHTML=backMarkup+peopleEmpty('读取画像失败：'+(err?.message||String(err)));bindBack();const retry=document.createElement('button');retry.className='secondary';retry.textContent='重试';retry.onclick=()=>select(id);detail.append(retry)}}
 };
 ['people-search','people-origin','people-consent'].forEach(id=>{const input=$('#'+id);input.addEventListener(id==='people-search'?'input':'change',()=>{
   page=0;searchEpoch++;clearTimeout(searchTimer);
   $('#people-prev').disabled=true;$('#people-next').disabled=true;
   list.innerHTML='<p class="people-empty" role="status">正在查询客户…</p>';
   searchTimer=setTimeout(loadDirectory,id==='people-search'?250:0);
 })});
 $('#people-prev').onclick=()=>{if(page>0){page--;void loadDirectory()}};$('#people-next').onclick=()=>{if((page+1)*12<matched){page++;void loadDirectory()}};
 $('#people-refresh').onclick=()=>peoplePage();
 const create=$('#people-create');if(create)create.onclick=()=>{setMobileView('detail');peopleDetailEpoch++;peopleSelected='';renderList();detail.innerHTML=peopleEditor(null);peopleBindEditor(detail,null,async id=>{peopleSelected=id;await peoplePage('客户已创建')},()=>{detail.innerHTML=peopleEmpty('选择客户查看档案');backToDirectory()})};
 renderList();if(peopleSelected)await select(peopleSelected,'overview',preserveDetail);else if(rows.length)await select(rows[0].customer_id,'overview',false);
}
