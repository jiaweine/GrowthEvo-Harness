/* PostgreSQL-backed growth operations workspace; never silently uses UI fixtures. */

const growthPost = (path, payload) => api('/api/growth/'+path,{method:'POST',body:JSON.stringify(payload)});
const growthKey = value => encodeURIComponent(value);
const growthId = prefix => prefix+'_'+crypto.randomUUID().replace(/-/g,'');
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
const growthForm = (id,title,description,fields,button='保存') => '<form class="card surface-card" data-growth-form="'+id+'"><div class="surface-title"><div><h2>'+esc(title)+'</h2><p>'+esc(description)+'</p></div></div>'+fields+'<button type="submit" class="primary">'+esc(button)+'</button><p role="status" data-growth-result style="white-space:pre-wrap;overflow-wrap:anywhere"></p></form>';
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
function growthEditors(customers,segments,creatives,offers,experiments){
  const customersOptions=growthChoices(customers,'customer_id',x=>x.customer_id,'请选择客户');
  const businessCreatives=creatives.filter(x=>!x.synthetic);
  const businessOffers=offers.filter(x=>!x.synthetic);
  const segmentOptions=growthChoices(segments,'segment_id',x=>x.name,'不限人群');
  const expOptions=growthChoices(experiments,'experiment_id',x=>x.name,'请选择实验');
  const consent='<select name="consent"><option value="false">未授权 / 撤回</option><option value="true">已有明确授权</option></select>';
  return '<section class="card surface-card" aria-label="业务操作"><div class="surface-title"><div><h2>增长业务工作台</h2><p>创建客户 → 定义人群 → 配置素材与优惠 → 编排旅程 → 实验与反馈。所有保存均由后端验证；不会直接发送消息。</p></div></div>'+
    '<div class="section-nav" aria-label="业务模块">'+[['customer','客户与人群'],['assets','素材与优惠'],['journey','旅程编排'],['experiment','实验设计'],['feedback','事件与证据']].map(([id,label],i)=>'<button type="button" data-growth-tab="'+id+'" aria-pressed="'+(i===0)+'" class="'+(i===0?'active':'')+'">'+label+'</button>').join('')+'</div>'+
    '<div data-growth-panel="customer" class="page-grid">'+
      growthForm('customer','创建客户','默认未授权，只有取得明确营销授权才可选择已授权。',growthIdField('customer_id')+growthJsonField('attributes','客户属性 JSON')+growthField('营销授权',consent),'创建客户')+
      growthForm('customer-update','更新客户与授权','属性为合并更新；留空保持原属性。',growthField('客户',growthSelect('customer_id',customersOptions,'required'))+growthJsonField('attributes','要更新的属性 JSON')+growthField('授权状态','<select name="consent"><option value="">保持不变</option><option value="false">撤回授权</option><option value="true">已有明确授权</option></select>'),'更新客户')+
      growthForm('profile','查询完整画像','查看当前客户的事件、人群、实验和投递记录。',growthField('客户',growthSelect('customer_id',customersOptions,'required')),'查询画像')+
      growthForm('segment','创建动态人群','所有属性条件同时匹配；不限制营销授权，执行时仍需后端检查。',growthIdField('segment_id')+growthNameField('name','人群名称',120)+growthJsonField('equals','匹配规则 JSON（至少一项）'),'创建人群')+
      growthForm('segment-preview','预览人群','查询后端实时计算的匹配人数与客户编号。',growthField('人群',growthSelect('segment_id',growthChoices(segments,'segment_id',x=>x.name,'请选择人群'),'required')),'预览人群')+'</div>'+
    '<div data-growth-panel="assets" class="page-grid" hidden>'+
      growthForm('creative','创建营销素材','素材须与旅程步骤渠道一致。',growthIdField('creative_id')+growthField('渠道',growthSelect('channel',growthChannels))+growthNameField('title','标题')+growthField('正文','<textarea name="body" required minlength="2" maxlength="2000" rows="4"></textarea>'),'保存素材')+
      growthForm('offer','创建优惠','配置金额和最多核销次数；创建不代表核销。',growthIdField('offer_id')+growthNameField()+growthField('金额',growthInput('amount','type="number" min="0" max="1000000" step="any" required'))+growthField('最多核销次数',growthInput('max_redemptions','type="number" min="1" max="10000000" step="1" required')),'保存优惠')+'</div>'+
    '<div data-growth-panel="journey" class="page-grid" hidden>'+
      growthForm('journey','编排事件旅程','支持 1–8 步。新旅程默认为未激活；下一步由真实回执推动。仅可选非演示素材和优惠。',growthIdField('journey_id')+growthNameField()+growthEventField('trigger_event','触发事件名')+growthField('目标人群',growthSelect('segment_id',segmentOptions))+'<div data-growth-steps>'+growthStep(businessCreatives,businessOffers)+'</div><button type="button" class="secondary" data-growth-add-step>＋ 添加步骤</button>','创建旅程草案')+'</div>'+
    '<div data-growth-panel="experiment" class="page-grid" hidden>'+
      growthForm('experiment','创建 A/B 实验','创建后启用稳定分组，不会自动触达用户。保留对照组；观察窗口成熟后才比较结果。',growthIdField('experiment_id')+growthNameField()+growthEventField('metric_event','转化事件名')+growthField('对照组比例 %',growthInput('control_weight','type="number" min="1" max="99" step="1" value="50" required'))+growthField('观察窗口（天）',growthInput('window_days','type="number" min="1" max="90" step="1" value="7" required')),'创建实验')+
      growthForm('report','查看实验报告','包含分组、样本成熟度与 SRM，不声明因果效果。',growthField('实验',growthSelect('experiment_id',expOptions,'required')),'读取报告')+'</div>'+
    '<div data-growth-panel="feedback" class="page-grid" hidden>'+
      growthForm('event','记录业务事件','仅记录实际发生的业务事件。事件 ID 由操作员提供，可用于安全重试。',growthIdField('event_id')+growthField('客户',growthSelect('customer_id',customersOptions,'required'))+growthEventField('name','事件名称')+growthJsonField('properties','事件属性 JSON'),'记录事件')+
      growthForm('evidence','离线策略证据','仅查询非模拟证据；证据不足时不允许推广。',growthField('目标动作',growthSelect('target_action_id',['NO_TREATMENT','free_shipping','coupon_10','push_reminder','email_guide'].map(x=>'<option>'+x+'</option>').join(''))),'查看证据')+'</div></section>';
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
    case 'segment':return ['segments',{segment_id:val('segment_id'),name:val('name'),equals:growthJson(val('equals'),12,1)}];
    case 'creative':return ['creatives',{creative_id:val('creative_id'),channel:val('channel'),title:val('title'),body:val('body')}];
    case 'offer':return ['offers',{offer_id:val('offer_id'),name:val('name'),amount:num('amount'),max_redemptions:num('max_redemptions')}];
    case 'journey':return ['journeys',{journey_id:val('journey_id'),name:val('name'),trigger_event:val('trigger_event'),segment_id:val('segment_id')||null,steps:[...form.querySelectorAll('[data-growth-step]')].map(step=>{
      const id=step.querySelector('[name=creative_id]').value;
      const creative=creatives.find(x=>x.creative_id===id&&!x.synthetic);if(!creative)throw Error('请选择业务素材');
      return {creative_id:id,channel:creative.channel,offer_id:step.querySelector('[name=offer_id]').value||null,delay_seconds:Number(step.querySelector('[name=delay_seconds]').value)};
    })}];
    case 'experiment':return ['experiments',{experiment_id:val('experiment_id'),name:val('name'),metric_event:val('metric_event'),control:'holdout',variants:[{key:'holdout',weight:num('control_weight')},{key:'treatment',weight:100-num('control_weight')}],window_days:num('window_days')}];
    case 'event':return ['events',{event_id:val('event_id'),customer_id:val('customer_id'),name:val('name'),properties:growthJson(val('properties'),32)}];
    case 'profile':return ['customers/'+growthKey(val('customer_id'))];
    case 'segment-preview':return ['segments/'+growthKey(val('segment_id'))+'/preview'];
    case 'report':return ['experiments/'+growthKey(val('experiment_id'))+'/report'];
    case 'evidence':return ['personalization/offline-evidence?target_action_id='+growthKey(val('target_action_id'))];
    default:throw Error('未知业务操作');
  }
}
let growthSelectedTab='customer';
function bindGrowthEditors(creatives,offers,refresh){
  const view=$('#view');
  const showTab=id=>{
    growthSelectedTab=id;
    $('[data-growth-tab]',view).forEach(b=>{const active=b.dataset.growthTab===id;b.classList.toggle('active',active);b.setAttribute('aria-pressed',String(active))});
    $('[data-growth-panel]',view).forEach(p=>{p.hidden=p.dataset.growthPanel!==id;p.style.display=p.hidden?'none':''});
  };
  $('[data-growth-tab]',view).forEach(b=>b.onclick=()=>showTab(b.dataset.growthTab));
  showTab(growthSelectedTab);
  const steps=$('[data-growth-steps]',view);
  const add=$('[data-growth-add-step]',view);
  const syncSteps=()=>{
    const rows=$('[data-growth-step]',steps);add.disabled=rows.length>=8;
    rows.forEach(row=>{const remove=$('[data-growth-remove-step]',row);remove.disabled=rows.length===1;remove.onclick=()=>{row.remove();syncSteps()}});
  };
  add.onclick=()=>{if(steps.children.length<8){steps.insertAdjacentHTML('beforeend',growthStep(creatives.filter(x=>!x.synthetic),offers.filter(x=>!x.synthetic)));syncSteps()}};
  syncSteps();
  $('[data-growth-form]',view).forEach(form=>form.onsubmit=async event=>{
    event.preventDefault();
    const button=$('button[type=submit]',form),status=$('[data-growth-result]',form);
    if(button.disabled)return;button.disabled=true;
    try{
      const [path,body]=growthPayload(form.dataset.growthForm,form,creatives);
      const result=body===undefined?await api('/api/growth/'+path):await growthPost(path,body);
      if(!form.isConnected||state.route!=='growthOps')return;
      status.textContent=JSON.stringify(result,null,2);
      if(body!==undefined){toast('后端已确认保存');await refresh('已保存：'+path);}
    }catch(error){if(form.isConnected)status.textContent='操作失败：'+(error?.message||String(error))}
    finally{button.disabled=false}
  });
}

let growthRenderEpoch=0;

const growthOptions = items => items.map(x=>'<option value="'+esc(x.customer_id)+'">'+esc(x.customer_id)+'</option>').join('');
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
  const exposureChoices=experiments.map(x=>'<option value="'+esc(x.experiment_id)+'">'+esc(x.name)+'</option>').join('');
  $('#view').innerHTML=head('数据驱动增长运营','用户画像、动态人群、事件旅程、素材优惠、实验曝光与业务反馈来自同一 PostgreSQL 工作空间。')
    +'<div class="card surface-card"><strong>'+esc(origin)+'</strong><p>数据库：PostgreSQL。此页面不提交外部渠道发送；任务仅创建待投递记录，不能证明已发送。实验展示观测差异，不声称已验证因果提升。</p></div>'
    +'<p id="growth-save-status" role="status">'+esc(message)+'</p>'
    +growthEditors(customers,segments,creatives,offers,experiments)
    +'<div class="stat-strip">'
    +growthMetric('用户',count.customers)+growthMetric('事件',count.events)+growthMetric('曝光',count.exposures)
    +growthMetric('旅程',count.journeys)+growthMetric('投递记录',count.deliveries)+'</div>'
    +'<div class="page-grid">'
    +'<div class="card surface-card span-8 table-scroll"><div class="surface-title"><div><h2>客户画像与授权</h2><p>客户属性、营销授权和动态人群使用数据库记录。</p></div></div>'
    +growthRows(customers.slice(0,40),[['customer_id','客户编号'],['attributes','属性',x=>JSON.stringify(x.attributes)],['consent','已授权',x=>x.consent?'是':'否'],['synthetic','数据来源',x=>x.synthetic?'演示':'业务']])+'</div>'
    +'<div class="card surface-card span-4"><div class="surface-title"><div><h2>动态人群</h2></div></div>'
    +segments.map(s=>'<div class="evidence-row"><span>'+esc(s.name)+'</span><strong>'+esc(JSON.stringify(s.equals))+'</strong></div>').join('')+'</div>'
    +'<div class="card surface-card span-8"><div class="surface-title"><div><h2>事件驱动旅程</h2><p>用户事件触发持久化待办；处理队列不等于发送到外部渠道。</p></div></div>'
    +growthRows(journeys,[['name','名称'],['trigger_event','触发事件'],['active','启用',x=>x.active?'是':'否'],['steps','步骤',x=>x.steps.length]])+'</div>'
    +'<div class="card surface-card span-12"><div class="surface-title"><div><h2>旅程运行控制</h2><p>停止后禁止向渠道提交尚未发送的记录；此操作不撤回已由外部渠道接收的消息。</p></div></div>'
    +journeys.filter(j=>j.active).map(j=>'<button type="button" class="secondary" data-stop-journey="'+esc(j.journey_id)+'">停止 '+esc(j.name)+'</button>').join('')
    +journeys.filter(j=>!j.active).map(j=>'<button type="button" class="primary" data-activate-journey="'+esc(j.journey_id)+'">激活 '+esc(j.name)+'</button>').join('')
    +(!journeys.some(j=>j.active)?'<p>目前没有运行中的旅程。</p>':'')+'</div>'
    +'<div class="card surface-card span-4"><div class="surface-title"><div><h2>受控操作与反馈</h2></div></div>'
    +'<div class="field"><label for="growth-customer">客户</label><select id="growth-customer">'+customerChoices+'</select></div>'
    +'<div class="field"><label for="growth-event-name">事件名</label><input id="growth-event-name" value="signup" maxlength="80" /></div>'
    +'<button class="secondary" id="growth-record-event" type="button">记录事件并触发旅程</button>'
    +'<button class="secondary" id="growth-process" type="button">处理到期任务（不发送）</button>'
    +'<div class="field"><label for="growth-experiment">实验</label><select id="growth-experiment">'+exposureChoices+'</select></div>'
    +'<button class="secondary" id="growth-expose" type="button">记录一次显式曝光</button>'
    +'<div class="field"><label for="growth-budget">可用预算</label><input id="growth-budget" type="number" min="0" max="1000000" value="0"></div>'
    +'<div class="field"><label for="growth-frequency">剩余触达次数</label><input id="growth-frequency" type="number" min="0" max="100" step="1" value="0"></div>'
    +'<label><input type="checkbox" id="growth-confirm-experiment"> 我确认所选客户已实际看到实验分组</label>'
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
  bindGrowthEditors(creatives,offers,growthOperationsPage);
  const runAction=async (button,request)=>{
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
  $('[data-activate-journey]').forEach(button=>button.onclick=e=>{
    if(window.confirm('激活旅程？后续匹配事件可生成任务，但此页面不会向外部渠道提交。'))runAction(button,()=>growthPost('journeys/'+growthKey(button.dataset.activateJourney)+'/activate',{}));
  });
  $('[data-stop-journey]').forEach(button=>button.onclick=e=>runAction(e.currentTarget,()=>
    api('/api/growth/journeys/'+encodeURIComponent(e.currentTarget.dataset.stopJourney)+'/stop',{
      method:'POST',body:JSON.stringify({})
    })));
  $('#growth-record-event').onclick=e=>runAction(e.currentTarget,()=>{
    const name=$('#growth-event-name').value.trim();
    if(!$('#growth-customer').value)throw Error('请选择客户');
    return api('/api/growth/events',{method:'POST',body:JSON.stringify({
      event_id:growthId('ui_event'),
      customer_id:$('#growth-customer').value,name
    })});
  });
  $('#growth-process').onclick=e=>runAction(e.currentTarget,()=>
    api('/api/growth/journeys/process',{method:'POST',body:JSON.stringify({limit:50})}));
  $('#growth-personalize').onclick=e=>runAction(e.currentTarget,async()=>{
    const request_id=growthId('ui_personalization');
    const customer=customers.find(x=>x.customer_id===$('#growth-customer').value);
    if(!customer)throw Error('请选择客户');
    const budget=$('#growth-budget'),frequency=$('#growth-frequency');
    if(!budget.checkValidity()||!frequency.checkValidity()||budget.value===''||frequency.value==='')throw Error('请填写有效预算与触达次数');
    const result=await api('/api/growth/personalization/decide',{
      method:'POST',body:JSON.stringify({
        customer_id:$('#growth-customer').value,request_id,
        placement:'growth_workspace',candidate_action_ids:['NO_TREATMENT','free_shipping','coupon_10'],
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
