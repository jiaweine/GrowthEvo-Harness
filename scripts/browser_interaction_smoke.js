(() => {
  if (!new URLSearchParams(window.location.search).has('interaction-smoke')) return;

  const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));
  const failures = [];
  try { Object.defineProperty(navigator, 'clipboard', {configurable: true, value: {writeText: async text => { window.__interactionClipboard = text; }}}); } catch (_) { document.execCommand = command => command === 'copy'; }
  const check = (condition, message) => { if (!condition) failures.push(message); };
  const click = selector => {
    const element = document.querySelector(selector);
    check(Boolean(element), `missing ${selector}`);
    if (element) element.click();
    return element;
  };
  const finish = () => {
    const marker = document.createElement('div');
    marker.id = 'interaction-smoke';
    marker.textContent = failures.length ? `INTERACTION_SMOKE_FAIL: ${failures.join(' | ')}` : 'INTERACTION_SMOKE_PASS';
    document.body.appendChild(marker);
    document.body.dataset.interactionSmoke = failures.length ? 'fail' : 'pass';
  };

  async function run() {
    await sleep(180);

    click('#sidebar-collapse');
    check(document.body.classList.contains('sidebar-collapsed'), 'sidebar did not collapse');
    click('#sidebar-collapse');
    check(!document.body.classList.contains('sidebar-collapsed'), 'sidebar did not expand');

    click('#date-filter');
    check(!document.querySelector('#utility-popover').hidden, 'date menu did not open');
    click('#utility-popover [data-utility-index="0"]');
    check(document.querySelector('#date-filter-label').textContent.includes('7'), 'date filter did not change');

    click('#channel-filter');
    click('#utility-popover [data-utility-index="1"]');
    check(document.querySelector('#channel-filter-label').textContent === '应用推送', 'channel filter did not change');

    click('#notification-open');
    check(document.querySelector('#utility-popover').textContent.includes('待审批'), 'notification menu missing content');
    document.querySelector('#utility-popover').hidden = true;

    click('#command-open');
    const commandInput = document.querySelector('#command-input');
    commandInput.value = '审批';
    commandInput.dispatchEvent(new Event('input', {bubbles: true}));
    check(document.querySelectorAll('[data-command-route]').length >= 1, 'command search did not filter');
    click('[data-command-route="approvals"]');
    await sleep(80);
    check(location.hash === '#approvals', 'command result did not navigate');

    click('[data-route="dashboard"]');
    await sleep(80);
    click('[data-dashboard-metric="roi"]');
    check(document.querySelector('[data-dashboard-metric="roi"]').classList.contains('active'), 'trend metric did not switch');
    click('#trend-granularity');
    check(document.querySelector('#trend-granularity').textContent.includes('周'), 'trend granularity did not switch');

    click('[data-dashboard-filter="Experiment"]');
    check(document.querySelectorAll('#dashboard-strategies tbody tr').length >= 1, 'dashboard list filter returned no rows');
    check([...document.querySelectorAll('#dashboard-strategies tbody tr')].every(row => row.textContent.includes('实验')), 'dashboard filter kept wrong row types');

    click('#dashboard-strategies .action-view');
    await sleep(60);
    check(location.hash === '#experiments', 'row action did not open experiment workspace');

    click('[data-route="dashboard"]');
    await sleep(80);
    click('.quick-card[data-go="opportunities"]');
    await sleep(60);
    check(location.hash === '#opportunities', 'quick action did not navigate');

    click('[data-demo-action="evidence-detail"]');
    check(!document.querySelector('#utility-popover').hidden, 'evidence detail menu closed immediately');
    check(document.querySelector('#utility-popover').textContent.includes('证据详情'), 'evidence detail did not open');
    document.querySelector('#utility-popover').hidden = true;

    click('[data-route="evidence"]');
    await sleep(60);
    click('[data-demo-action="evidence-export"]');
    check(document.body.dataset.lastDownload === 'growthevo-evidence-report.json', 'evidence report did not download');

    go('campaignStudio');
    await sleep(60);
    click('[data-demo-action="save-campaign-draft"]');
    check(document.body.dataset.lastDemoSave === 'CAM-842', 'campaign draft was not saved');
    check(Boolean(sessionStorage.getItem('growthevo.demo.campaign-draft.v1')), 'saved campaign draft missing from sessionStorage');

    go('experiments');
    await sleep(60);
    const experimentCount = DEMO.experiments.length;
    click('[data-demo-action="create-experiment"]');
    await sleep(40);
    check(Boolean(document.body.dataset.lastExperimentDraft), 'experiment draft id was not recorded');
    check(DEMO.experiments.length === experimentCount + 1, 'experiment draft did not mutate demo state');
    check(document.querySelector('#view').textContent.includes('新实验草稿'), 'experiment draft did not render');

    go('execution');
    await sleep(60);
    click('[data-demo-action="preflight"]');
    check(document.body.dataset.lastPreflight === 'pass', 'preflight did not run');
    check(document.querySelector('#demo-preflight-result').textContent.includes('通过'), 'preflight result did not render');

    go('realtime');
    await sleep(60);
    click('[data-demo-action="realtime-copy"]');
    await sleep(20);
    check(document.body.dataset.lastCopy === 'Decision API sample', 'Decision API sample did not copy');

    click('[data-route="harness"]');
    await sleep(60);
    click('[data-demo-action="trace-export"]');
    check(document.body.dataset.lastDownload === 'growthevo-trace-run-9081.json', 'trace bundle did not download');

    go('approvals');
    await sleep(60);
    const approval = click('[data-demo-action="approval"][data-decision="approve_5"]');
    const approvalId = approval && approval.dataset.approvalId;
    await sleep(40);
    check(document.body.dataset.lastApproval === approvalId + ':approve_5', 'approval decision did not mutate demo state');
    check(document.querySelector('#view').textContent.includes('已决定 · approve_5'), 'approval decision did not render');

    go('evolution');
    await sleep(60);
    click('[data-demo-action="failure-miner"]');
    await sleep(40);
    check(document.body.dataset.lastFailureMiner === 'EV-DEMO', 'failure miner did not create a candidate');
    check(document.querySelector('#view').textContent.includes('EV-DEMO'), 'mined candidate did not render');
    click('[data-demo-action="reject-candidate"][data-candidate-id="EV-DEMO"]');
    await sleep(40);
    check(document.body.dataset.lastEvolutionDecision === 'EV-DEMO:rejected', 'evolution reject did not mutate state');
    check(document.querySelector('#view').textContent.includes('已拒绝'), 'rejected candidate status did not render');

    click('[data-route="integrations"]');
    await sleep(60);
    click('[data-demo-action="connector-export"]');
    check(document.body.dataset.lastDownload === 'growthevo-connector-registry.json', 'connector registry did not download');

    go('growthOps');
    await sleep(80);
    check(location.hash === '#growthOps', 'growth operations route did not navigate');
    check(document.querySelector('#view').textContent.includes('此静态演示不模拟数据库读写'),
      'static growth workspace pretended to have PostgreSQL data');
    check(!document.querySelector('#growth-record-event'),
      'static growth workspace unexpectedly enabled database mutations');

    await go('customers');
    for(let i=0;i<40&&!document.querySelector('.people-chart-day');i++)await sleep(100);
    check(document.querySelectorAll('[data-people-id]').length===12,'explicit demo customer directory did not display');
    check(document.querySelectorAll('.people-chart-day').length===14,'demo chart did not display 14 daily buckets');
    check(document.querySelector('#people-detail').textContent.includes('USD'),'demo recorded amount missing');
    check(!document.querySelector('#people-create')&&!document.querySelector('#people-edit'),'demo customer preview enabled mutations');
    check(document.querySelector('#people-message').textContent.includes('模拟记录'),'demo provenance missing');

    click('[data-route="settings"]');
    await sleep(60);
    click('[data-demo-action="deployment-check"]');
    check(document.body.dataset.lastDeploymentCheck === 'pass', 'deployment check did not run');
    check(document.querySelector('#demo-deployment-result').textContent.includes('通过'), 'deployment check result did not render');

    click('[data-route="dashboard"]');
    await sleep(60);
    click('#dashboard-strategies .row-more');
    check(!document.querySelector('#utility-popover').hidden, 'campaign overflow menu closed immediately');
    check(document.querySelector('#utility-popover').textContent.includes('查看证据'), 'campaign overflow menu did not open');
    document.querySelector('#utility-popover').hidden = true;

    click('[data-route="agent"]');
    await sleep(80);
    check(location.hash === '#agent', 'Agent OS did not open the dedicated route');
    check(Boolean(document.querySelector('.aw-shell')), 'three-pane Agent workspace missing: '+JSON.stringify({
      hash:location.hash,route:state.route,renderType:typeof renderAgentWorkspace,
      hasAsset:!!document.querySelector('script[src$="agent-workspace.js"]'),
      hasBody:!!document.getElementById('agent-body'),
      hasForm:!!document.getElementById('agent-form'),
      goName:go.name,renderName:render.name,
      bodyAgentRoute:document.body.classList.contains('agent-workspace-route'),
      view:document.getElementById('view')?.textContent?.slice(0,75)
    }));
    check(Boolean(document.querySelector('#agent-workspace-threads')), 'conversation list missing');
    check(Boolean(document.querySelector('#aw-tool-list')), 'toolkit panel missing');
    check(Boolean(document.querySelector('#aw-chat-mount #agent-body')), 'real chat body not mounted');
    click('#aw-new-session');
    check(document.querySelectorAll('[data-aw-thread]').length >= 2, 'new conversation was not created');
    click('[data-aw-prompt]');
    check(Boolean(document.querySelector('#agent-input').value), 'quick suggestion did not fill composer');

    const agentInput = document.querySelector('#agent-input');
    agentInput.value = '帮我分析增长机会';
    document.querySelector('#agent-form').requestSubmit();
    await sleep(40);
    check(document.querySelector('#agent-body').textContent.includes('帮我分析增长机会'), 'agent did not render user message');
    check(document.querySelector('#agent-body').textContent.includes('人群规模'), 'agent did not render localized demo response');

    const beforeMode = document.querySelector('#agent-mode').textContent;
    click('#aw-mode');
    check(document.querySelector('#agent-mode').textContent !== beforeMode, 'workspace mode did not change');
    await confirmFirstPartyUiControls({ui_actions:[{step_index:0,kind:'control',target:'open_search'}]});
    check(document.body.dataset.agentLastUiConfirmation.includes('浏览器已验证'),
      'first-party UI action was not verified in browser');
    check(!document.querySelector('#command-modal').hidden, 'controlled search command did not open');
    document.querySelector('#command-modal').hidden = true;
    click('[data-route="dashboard"]');
    await sleep(80);
    check(Boolean(document.querySelector('#agent-sidecar #agent-body')), 'Agent chat not returned to sidecar');
    click('#agent-close');
    check(document.body.classList.contains('agent-collapsed'), 'agent sidecar did not close on desktop');
    openAgent();
    check(!document.body.classList.contains('agent-collapsed'), 'agent sidecar did not reopen');

    click('#product-intro');
    check(!document.querySelector('#intro-modal').hidden, 'product intro did not open');
    click('#intro-close');
    check(document.querySelector('#intro-modal').hidden, 'product intro did not close');

    check(document.querySelector('#agent-achievement').textContent.includes('执行与演进观测'), 'agent achievement did not render');
    finish();
  }

  window.addEventListener('DOMContentLoaded', () => {
    setTimeout(() => run().catch(error => {
      failures.push(error && error.message ? error.message : String(error));
      finish();
    }), 0);
  });
})();
