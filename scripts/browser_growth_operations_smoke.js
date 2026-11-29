(() => {
  if (!new URLSearchParams(location.search).has('growth-smoke')) return;
  const wait = async (condition, message) => {
    const start = performance.now();
    while (performance.now() - start < 10000) {
      if (condition()) return;
      await new Promise(resolve => setTimeout(resolve, 40));
    }
    throw Error(message);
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
    finish('GROWTH_BROWSER_SMOKE_PASS');
  })().catch(error=>finish('GROWTH_BROWSER_SMOKE_FAIL: '+error.message)),0));
})();
