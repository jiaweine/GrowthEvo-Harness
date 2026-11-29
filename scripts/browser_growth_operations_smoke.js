(() => {
  if (!new URLSearchParams(location.search).has('growth-smoke')) return;
  const wait = async (condition, message) => {
    const start = performance.now();
    while (performance.now() - start < 10000) {
      if (condition()) return;
      await new Promise(resolve => setTimeout(resolve, 40));
    }
    throw Error(message+' | view: '+(document.querySelector('#view')?.textContent||'').slice(0,600));
  };
  const assert = (condition,message) => { if (!condition) throw Error(message); };
  const finish = message => {
    const result=document.createElement('div');
    result.id='growth-smoke-result';
    result.textContent=message;
    document.body.append(result);
  };
  const form = kind => document.querySelector('[data-growth-form="'+kind+'"]');
  const tab = id => document.querySelector('[data-growth-tab="'+id+'"]').click();
  const fill = (kind,values) => {
    const target=form(kind);
    assert(target,'missing form '+kind);
    for(const [name,value] of Object.entries(values)){
      const field=target.querySelector('[name="'+name+'"]');
      assert(field,'missing field '+kind+'/'+name);
      field.value=value;
      assert(field.value===String(value),'invalid selection '+name);
    }
    return target;
  };
  const save = async (kind,values,path) => {
    const target=fill(kind,values);
    assert(target.checkValidity(),'invalid form '+kind);
    target.requestSubmit();
    await wait(()=>!target.isConnected &&
      document.querySelector('#growth-save-status')?.textContent.includes('已保存：'+path),'save failed: '+kind+' '+target.textContent);
  };
  window.addEventListener('DOMContentLoaded',()=>setTimeout(()=>void (async()=>{
    await wait(()=>runtimeAvailability==='ready','API not ready');
    go('growthOps');
    await wait(()=>form('customer')&&document.querySelector('#view').dataset.renderedRoute==='growthOps','growth workspace did not render');
    const suffix=Date.now().toString(36);
    const id=name=>'browser_'+name+'_'+suffix;
    const customer=id('customer'),segment=id('segment'),creative=id('creative'),offer=id('offer'),journey=id('journey'),experiment=id('exp'),event=id('event');
    await save('customer',{customer_id:customer,attributes:JSON.stringify({browser_cohort:suffix}),consent:'true'},'customers');
    await save('segment',{segment_id:segment,name:'Browser cohort',equals:JSON.stringify({browser_cohort:suffix})},'segments');
    const preview=fill('segment-preview',{segment_id:segment});
    preview.requestSubmit();
    await wait(()=>preview.querySelector('[data-growth-result]').textContent.includes(customer),'segment preview missing customer');
    tab('assets');
    await save('creative',{creative_id:creative,channel:'email',title:'Browser welcome',body:'Welcome to our workspace'},'creatives');
    await save('offer',{offer_id:offer,name:'Browser discount',amount:'10',max_redemptions:'100'},'offers');
    tab('journey');
    await save('journey',{journey_id:journey,name:'Browser journey',trigger_event:'browser_signup',segment_id:segment,creative_id:creative,offer_id:offer,delay_seconds:'0'},'journeys');
    const activate=document.querySelector('[data-activate-journey="'+journey+'"]');
    assert(activate,'activate button missing');
    const oldConfirm=window.confirm;
    window.confirm=()=>true;
    activate.click();
    window.confirm=oldConfirm;
    await wait(()=>document.querySelector('[data-stop-journey="'+journey+'"]'),'journey not activated');
    tab('feedback');
    await save('event',{event_id:event,customer_id:customer,name:'browser_signup',properties:'{}'},'events');
    const process=document.querySelector('#growth-process');
    process.click();
    await wait(()=>!process.isConnected,'queue processing not refreshed');
    const deliveries=await api('/api/growth/deliveries');
    assert(deliveries.some(d=>d.customer_id===customer&&d.journey_id===journey&&d.status==='queued'),'persisted queued delivery missing');
    const stop=document.querySelector('[data-stop-journey="'+journey+'"]');
    stop.click();
    await wait(()=>document.querySelector('[data-activate-journey="'+journey+'"]'),'stop button did not work');
    const stopped=await api('/api/growth/deliveries');
    assert(stopped.some(d=>d.customer_id===customer&&d.journey_id===journey&&d.status==='suppressed'),'queued delivery not suppressed');
    tab('experiment');
    await save('experiment',{experiment_id:experiment,name:'Browser experiment',metric_event:'browser_purchase',control_weight:'30',window_days:'7'},'experiments');
    const experiments=await api('/api/growth/experiments');
    assert(experiments.some(e=>e.experiment_id===experiment&&e.variants[0].weight===30&&e.variants[1].weight===70),'experiment allocation mismatch');
    tab('customer');
    await save('customer-update',{customer_id:customer,attributes:'',consent:'false'},'customers/'+customer+'/update');
    const profile=await api('/api/growth/customers/'+customer);
    assert(profile.customer.consent===false,'consent revocation not persisted');
    go('customers');
    await wait(()=>document.querySelector('#people-search')&&document.querySelector('#view').dataset.renderedRoute==='customers','customer directory missing');
    const search=document.querySelector('#people-search');
    search.value=customer;
    search.dispatchEvent(new Event('input',{bubbles:true}));
    await wait(()=>document.querySelector('[data-people-id="'+customer+'"]'),'server-side customer search failed');
    const row=document.querySelector('[data-people-id="'+customer+'"]');
    assert(row,'customer missing from filtered directory');
    row.click();
    await wait(()=>document.querySelector('#people-edit'),'profile failed to load');
    assert(document.querySelector('#people-detail').textContent.includes(customer),'wrong profile');
    assert(document.querySelector('#people-detail-body').textContent.includes('近期行为特征'),'observed features missing');
    document.querySelector('[data-people-tab="activity"]').click();
    assert(document.querySelector('#people-detail-body').textContent.includes('browser_signup'),'profile missing event timeline');
    document.querySelector('[data-people-tab="delivery"]').click();
    assert(document.querySelector('#people-detail-body').textContent.includes(journey),'profile missing journey');
    assert(document.querySelector('#people-detail-body').textContent.includes('suppressed'),'profile missing suppression');
    document.querySelector('#people-edit').click();
    document.querySelector('[data-people-add]').click();
    const attrs=document.querySelectorAll('.people-attr-row');
    const last=attrs[attrs.length-1];
    last.querySelector('[data-attr-key]').value='browser_verified';
    last.querySelector('[data-attr-type]').value='boolean';
    last.querySelector('[data-attr-value]').value='true';
    document.querySelector('#people-editor').requestSubmit();
    await wait(()=>document.querySelector('#people-message')?.textContent.includes('已保存客户变更')&&document.querySelector('#people-edit'),'profile editor did not refresh');
    const verified=await api('/api/growth/customers/'+customer);
    assert(verified.customer.attributes.browser_verified===true,'typed attribute not persisted');
    assert(verified.customer.consent===false,'consent changed unexpectedly');
    assert(verified.jobs.some(j=>j.journey_id===journey),'profile API missing scoped job');
    assert(verified.behavior_features.events_7d>=1,'recent recorded events missing');
    document.querySelector('#people-open-growth').click();
    await wait(()=>document.querySelector('#growth-customer')?.value===customer,'profile customer was not preselected in operations');
    finish('GROWTH_BROWSER_SMOKE_PASS');
  })().catch(error=>finish('GROWTH_BROWSER_SMOKE_FAIL: '+error.message)),0));
})();
