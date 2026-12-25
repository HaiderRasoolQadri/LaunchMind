'use strict';
const $ = (s) => document.querySelector(s);
const icons = {
  grid: '<rect x="3" y="3" width="7" height="7" rx="1.4"/><rect x="14" y="3" width="7" height="7" rx="1.4"/><rect x="3" y="14" width="7" height="7" rx="1.4"/><rect x="14" y="14" width="7" height="7" rx="1.4"/>',
  history: '<path d="M3 11a9 9 0 1 1 2.6 7M3 4v7h6M12 7v5l3 2"/>',
  plug: '<path d="m14 5 3 3m2 2 2 2M16 3l-3 3m8 2-3 3M10 5l9 9m-7-7-5 5a4.2 4.2 0 0 0 6 6l5-5M8 17l-5 5"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  down: '<path d="m6 9 6 6 6-6"/>',
  next: '<path d="m9 6 6 6-6 6"/>',
  arrow: '<path d="M4 12h16m-6-6 6 6-6 6"/>',
  play: '<path d="m6 4 13 8-13 8z"/>',
  pause: '<path d="M8 4v16M16 4v16"/>',
  replay: '<path d="M3 11a9 9 0 1 1 2.6 7M3 4v7h6"/><path d="m11 9 4 3-4 3z" fill="currentColor"/>',
  check: '<path d="m5 12 4 4L19 6"/>',
  circle: '<circle cx="12" cy="12" r="9"/><path d="m8 12 3 3 5-6"/>',
  flow: '<rect x="3" y="3" width="7" height="7" rx="2"/><rect x="14" y="14" width="7" height="7" rx="2"/><path d="M6.5 10v4a3.5 3.5 0 0 0 3.5 3.5h4M14 6.5h3.5v3.6"/>',
  timer: '<circle cx="12" cy="14" r="8"/><path d="M10 2h4m-2 0v4m6.1 2.5L20 6M12 14V9"/>',
  stack: '<path d="m12 3 10 5-10 5L2 8zM2 12l10 5 10-5M2 16l10 5 10-5"/>',
  activity: '<path d="M2 12h5l3-9 4 18 3-9h5"/>',
  page: '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M3 9h18M6 6.5h.2M9 6.5h.2"/>',
  file: '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8zm0 0v6h6M8 12h8M8 16h6"/>',
  speaker: '<path d="M3 10v5h6l11 4V5L9 9zm6-1v6m-4 0 2 6h3l-2-6"/>',
  shield: '<path d="M12 2 4 5v7q0 6 8 10 8-4 8-10V5zM8 12l3 3 5-6"/>',
  expand: '<path d="M9 4H4v5M15 4h5v5M4 15v5h5m6 0h5v-5"/>',
  download: '<path d="M12 3v12m-5-5 5 5 5-5m-16 6v4h20v-4"/>',
  close: '<path d="M5 5l14 14M19 5 5 19"/>',
  edit: '<path d="m4 16 12-12q1.5-2 4 0t0 4L8 20l-5 1zm10-10 4 4"/>',
  send: '<path d="m3 10 18-7-7 18-3-8zm8 3L21 3"/>',
  search: '<circle cx="10" cy="10" r="7"/><path d="m15 15 6 6"/>',
  code: '<path d="m8 6-6 6 6 6M16 6l6 6-6 6M14 3l-4 18"/>',
  mail: '<rect x="2" y="4" width="20" height="16" rx="3"/><path d="m3 6 9 7 9-7"/>',
  hash: '<path d="M4 9h17M3 15h17M10 3 6 21M18 3l-4 18"/>',
  cpu: '<rect x="5" y="5" width="14" height="14" rx="2"/><path d="M9 2v3m6-3v3m-6 14v3m6-3v3M2 9h3m-3 6h3m14-6h3m-3 6h3M9 9h6v6H9z"/>',
  more: '<circle cx="12" cy="12" r="9"/><path d="M12 11v5m0-9v.4"/>',
};
const icon = (key, size = 18) =>
  `<svg aria-hidden="true" width="${size}" height="${size}" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" viewBox="0 0 24 24">${icons[key]}</svg>`;
const esc = (value) =>
  String(value ?? '').replace(
    /[&<>"']/g,
    (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c],
  );
const btn = (action, label, image, style = 'secondary', attrs = '') =>
  `<button class="${style}" data-action="${action}" ${attrs}>${image ? icon(image, 17) : ''}${label}</button>`;
const tool = (action, label, image) =>
  btn(action, '', image, 'iconbtn', `title="${label}" aria-label="${label}"`);
const agentNames = ['CEO', 'Product', 'Engineer', 'Marketing', 'QA'];
const jobs = [
  'Strategy & planning',
  'Product specification',
  'Landing page',
  'Marketing copy',
  'Quality assurance',
];
const tabIcons = ['page', 'file', 'speaker', 'shield'];
const stageAgent = {
  plan: 0,
  product: 1,
  product_review: 0,
  engineer: 2,
  marketing: 3,
  marketing_review: 0,
  qa_html: 4,
  qa_copy: 4,
  save: 0,
  review: 0,
  revision: 0,
  resume: 0,
  publish: 0,
};
const stageNames = {
  plan: 'Planned the launch',
  product: 'Created the product spec',
  product_review: 'Reviewed product spec',
  engineer: 'Built the landing page',
  marketing: 'Wrote marketing copy',
  marketing_review: 'Reviewed marketing copy',
  qa_html: 'Checked the landing page',
  qa_copy: 'Reviewed marketing quality',
  save: 'Saved draft',
  review: 'Human review',
  publish: 'Publication',
  resume: 'Resumed workflow',
  revision: 'Revision requested',
};
const tabNames = ['Landing page', 'Product spec', 'Marketing', 'QA report'];
const nav = [
  ['overview', 'Overview', 'grid'],
  ['history', 'Run history', 'history'],
  ['integrations', 'Integrations', 'plug'],
];
const statusNames = {
  ready: 'Ready for review',
  interrupted: 'Interrupted',
  failed: 'Failed',
  published: 'Published',
  publish_failed: 'Publish failed',
  publishing: 'Publishing',
  needs_review: 'Needs attention',
  running: 'Running',
  approved: 'Approved',
  changes_requested: 'Changes requested',
};
const main = $('#main'),
  modal = $('#modal');
let workspace,
  run,
  demo,
  tab = 0,
  replay = null,
  timer = null,
  activePoll = false,
  submitting = false,
  pendingRoute = 0;
const example = () => run?.run_id === 'demo';
const isReplay = () => replay !== null;
const route = () => location.hash.slice(1).split('/')[0] || 'overview';
const duration = (ms) =>
  ms < 1000
    ? ms + ' ms'
    : ms < 60000
      ? (ms / 1000).toFixed(1) + 's'
      : Math.floor(ms / 60000) + 'm ' + Math.round((ms % 60000) / 1000) + 's';
const portrait = (i) => `<span aria-hidden="true" class="portrait p${i}"></span>`;
const clock = (iso) =>
  new Date(iso).toLocaleTimeString([], {
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hour12: false,
  });
function notify(text) {
  $('#toast').textContent = text;
  $('#toast').classList.add('visible');
  clearTimeout(timer);
  timer = setTimeout(() => $('#toast').classList.remove('visible'), 3600);
}
async function request(path, data) {
  const res = await fetch(
    path,
    data
      ? {
          method: 'POST',
          headers: { 'Content-Type': 'application/json', 'X-LaunchMind': 'dashboard' },
          body: JSON.stringify(data),
        }
      : {},
  );
  const body = await res.json();
  if (!res.ok) throw Error(body.error || 'Cannot complete this action.');
  return body;
}
function setOnline(online) {
  $('#status').innerHTML = `<i></i>${online ? 'System online' : 'Disconnected'}`;
  $('#status').classList.toggle('offline', !online);
}
function badge(status) {
  const tone = ['failed', 'publish_failed'].includes(status)
    ? 'red'
    : ['interrupted', 'needs_review', 'changes_requested', 'Check run', 'Check receipts'].includes(
          status,
        )
      ? 'amber'
      : ['running', 'publishing', 'Demo paused', 'Demo running'].includes(status)
        ? 'blue'
        : 'mint';
  return `<span class="badge ${tone}"><i></i>${esc(statusNames[status] || status)}</span>`;
}
function runStatus(row, active) {
  if (row.status === 'running' && !active) return 'Check run';
  if (row.status === 'publishing' && !active) return 'Check receipts';
  return row.status === 'ready' && row.review ? row.review : row.status;
}
function status() {
  if (isReplay()) return replay.paused ? 'Demo paused' : 'Demo running';
  return runStatus(run, run.active);
}
function visibleEvents() {
  if (isReplay()) return run.events.slice(0, replay.index);
  if (example() && run.review)
    return [
      ...run.events,
      { stage: 'review', outcome: run.review, elapsed_ms: 0, detail: run.feedback || '' },
    ];
  return run.events;
}
function agentStatus(i) {
  const events = visibleEvents(),
    stage = isReplay() ? run.events[replay.index]?.stage : run.stage;
  const current = stageAgent[stage] === i;
  const error = run.status === 'needs_review' || run.status === 'failed';
  if (current && (isReplay() || (run.status === 'running' && run.active)))
    return replay?.paused ? 'Paused' : 'Working';
  if (current && (run.status === 'interrupted' || (run.status === 'running' && !run.active)))
    return 'Attention';
  if (
    (current && error) ||
    (run.stage === 'stopped' &&
      ((i === 1 && !run.product_spec) ||
        (i === 2 && run.html_issues?.length) ||
        (i === 3 && run.copy_issues?.length) ||
        i === 4))
  )
    return 'Attention';
  if (!isReplay() && run.parent_run_id) {
    if (i === 0 && run.plan && !events.some((e) => stageAgent[e.stage] === 0 && e.stage !== 'revision'))
      return 'Reused';
    if (i === 1 && run.product_spec && !run.product_attempts) return 'Reused';
    if (
      i === 2 &&
      run.engineer_result &&
      run.target === 'marketing' &&
      !events.some((e) => e.stage === 'engineer')
    )
      return 'Reused';
    if (
      i === 3 &&
      run.marketing_result &&
      run.target === 'engineer' &&
      !events.some((e) => e.stage === 'marketing')
    )
      return 'Reused';
  }
  const has = events.some(
    (e) => stageAgent[e.stage] === i && !['resume', 'revision', 'publish', 'review'].includes(e.stage),
  );
  return has ? 'Completed' : 'Waiting';
}
function workflow() {
  const events = visibleEvents(),
    states = agentNames.map((_, i) => agentStatus(i));
  const total = states.filter((s) => ['Completed', 'Reused'].includes(s)).length;
  const ms = events.reduce((sum, e) => sum + e.elapsed_ms, 0);
  return `<section class="card flow">
    <div class="section-title"><h2>${icon('flow', 21)}Agent workflow</h2>
      <div class="flowstats">${icon('timer', 16)} ${duration(ms)} <span></span><b>${total} of 5 complete</b><progress aria-label="Agents complete" max="5" value="${total}"></progress></div>
    </div>
    <div class="agents">${agentNames
      .map((name, i) => {
        const state = states[i],
          done = ['Completed', 'Reused'].includes(state);
        return `<button data-action="agent" data-i="${i}" class="agent a${i} ${state.toLowerCase()}" aria-label="${name} Agent, ${state}. View details">
        ${i ? `<span class="connector ${states[i - 1] === 'Waiting' ? 'muted' : ''}">${icon('next', 15)}</span>` : ''}
        <span class="bot">${portrait(i)}<span class="mark">${done ? icon('check', 14) : state === 'Working' ? '<span class="spinner"></span>' : state === 'Attention' ? '!' : '·'}</span></span>
        <strong>${name}<span> Agent</span></strong><small>${state === 'Completed' ? jobs[i] : state}</small>
      </button>`;
      })
      .join('')}</div>
  </section>`;
}
function eventTitle(e) {
  if (e.outcome === 'interrupted') return 'Run interrupted';
  if (['failed', 'needs_review', 'publish_failed'].includes(e.outcome)) return 'Review needed';
  if (e.stage === 'qa_copy')
    return e.outcome === 'save' ? 'Passed all quality checks' : 'Requested revisions';
  if (e.stage === 'review')
    return e.outcome === 'approved' ? 'Approved by reviewer' : 'Changes requested';
  if (e.stage === 'publish') return 'Publish · ' + e.outcome.replaceAll('_', ' ');
  if (e.stage === 'product_review' && e.outcome === 'product') return 'Requested a revised brief';
  return stageNames[e.stage] || e.stage;
}
function timeline(all = false, index = null) {
  let elapsed = 0;
  let list = visibleEvents()
    .map((e) => {
      elapsed += e.elapsed_ms;
      return {
        ...e,
        agent: stageAgent[e.stage] ?? 0,
        time: e.at ? clock(e.at) : '00:' + String(Math.floor(elapsed / 1000)).padStart(2, '0'),
      };
    })
    .reverse();
  if (index !== null) list = list.filter((e) => e.agent === index);
  if (!all)
    list = list
      .filter(
        (e) =>
          !['save', 'qa_html', 'marketing_review', 'product_review'].includes(e.stage) ||
          ['failed', 'needs_review', 'interrupted'].includes(e.outcome) ||
          e.outcome === 'product',
      )
      .slice(0, 5);
  return `<div class="timeline ${all ? 'long' : ''}">${list.map((e) => `<div class="event a${e.agent}"><span class="avatar">${portrait(e.agent)}</span><div><strong>${e.stage === 'review' ? 'Reviewer' : agentNames[e.agent] + ' Agent'}</strong><p>${esc(eventTitle(e))}</p>${all && e.detail && e.detail !== eventTitle(e) ? `<small>${esc(e.detail)}</small>` : ''}</div><time>${esc(e.time)}${all && e.elapsed_ms ? `<small>${duration(e.elapsed_ms)}</small>` : ''}</time></div>`).join('') || '<p class="empty">Waiting for the first completed step…</p>'}</div>`;
}
const filenames = ['index.html', 'product_spec.json', 'marketing_result.json', 'qa_result.json'];
const outputUrl = (i) => `/outputs/${run.run_id}/${filenames[i]}`;
function outputData(i) {
  if (
    isReplay() &&
    !visibleEvents().some((e) => e.stage === ['engineer', 'product_review', 'marketing', 'qa_copy'][i])
  )
    return null;
  return [example() || run.engineer_result?.html_preview, run.product_spec, run.marketing_result, run.qa_result][i];
}
function paper(i) {
  const data = outputData(i);
  if (!data && (run.stage === 'stopped' || run.stage === 'publish' || run.error) && !isReplay())
    return `<div class="empty">${icon('more', 26)}<p>${tabNames[i]} is unavailable for this run. See the activity log for details.</p></div>`;
  if (!data)
    return `<div class="empty">${icon('timer', 26)}<p>${tabNames[i]} will appear here when it’s ready.</p></div>`;
  if (i === 0)
    return `<iframe title="Landing page preview" sandbox="" referrerpolicy="no-referrer" src="${outputUrl(0)}"></iframe>`;
  const block = (name, val) => `<h4>${esc(name)}</h4><p>${esc(val)}</p>`;
  if (i === 1)
    return `<h3>${esc(data.product_name)}</h3><p>${esc(data.value_proposition)}</p><h4>Features</h4>${data.features.map((f) => `<p><strong>${esc(f.name)}</strong> · ${esc(f.description)}</p>`).join('')}<h4>Personas</h4>${data.personas.map((p) => `<p><strong>${esc(p.name)}, ${esc(p.role)}</strong> · ${esc(p.pain_point)}</p>`).join('')}<h4>User stories</h4>${data.user_stories.map((x) => `<p>${esc(x)}</p>`).join('')}`;
  if (i === 2)
    return `<h3>${esc(data.tagline)}</h3><p>${esc(data.description)}</p>${block('Email subject', data.email_subject)}${block('Email body', data.email_body)}${Object.entries(
      data.social_posts,
    )
      .map(([k, v]) => block(k, v))
      .join('')}`;
  return `<h3>${data.overall_verdict === 'pass' ? 'Quality checks passed' : 'Revisions needed'}</h3>${block('Landing page', data.html_comment)}${block('Marketing', data.copy_comment)}${[...data.html_issues, ...data.copy_issues].map((x) => block('Issue', x)).join('')}`;
}
function outputs() {
  return `<section class="card outputs" data-run="${run.run_id}" data-version="${run.version}" data-tab="${tab}"><div class="section-title"><h2>${icon('stack', 21)}Launch outputs</h2>
    <div class="row">${outputData(tab) ? tool('download', 'Download ' + tabNames[tab], 'download') + tool('expand', 'Expand ' + tabNames[tab], 'expand') : ''}</div></div>
    <div class="tabs">${tabNames.map((n, i) => btn('tab', n, tabIcons[i], i === tab ? 'selected' : '', `aria-pressed="${i === tab}" data-i="${i}"`)).join('')}</div>
    <div class="paper ${tab === 0 ? 'web' : ''}">${paper(tab)}</div>
  </section>`;
}
function overview() {
  const demo = example(),
    st = status(),
    hasReview = ['ready', 'approved'].includes(st);
  const working = run.active;
  const right = demo
    ? isReplay()
      ? btn('stop', 'End replay', 'close') +
        btn('pause', replay.paused ? 'Resume' : 'Pause', replay.paused ? 'play' : 'pause', 'outline')
      : btn('replay', 'Replay demo', 'play')
    : '';
  let action = '';
  if (hasReview && !working)
    action = btn(
      'review',
      st === 'approved' ? 'View approval' : 'Review launch',
      st === 'approved' ? 'circle' : 'shield',
      'outline',
    );
  else if (!demo && !working)
    action =
      run.stage === 'stopped' || run.stage === 'done'
        ? btn('revise', 'Revise draft', 'edit', 'outline')
        : run.stage !== 'publish'
          ? btn('resume', 'Resume run', 'play', 'outline')
          : btn('log', 'View log', 'history');
  const label = run.product_spec?.product_name || run.idea.slice(0, 45);
  const warning =
    run.error ||
    (st === 'Check run'
      ? 'Check that the original process has stopped before resuming.'
      : st === 'Check receipts'
        ? 'Publication was interrupted. Check service receipts before starting another launch.'
        : '');
  const previousOutput = main.querySelector('.outputs');
  const preserveOutput =
    previousOutput &&
    previousOutput.dataset.run === run.run_id &&
    previousOutput.dataset.tab === String(tab) &&
    previousOutput.dataset.version === String(run.version) &&
    !!outputData(tab) === !!previousOutput.querySelector('[data-action="expand"]');
  const focused = document.activeElement;
  const restoreFocus = main.contains(focused) && focused.dataset.action;
  const heading = `<div class="heading"><div class="intro"><div class="row"><button data-action="pick" class="pick" title="Switch launch"><h1>${esc(label)}</h1>${icon('down', 21)}</button>${badge(st)}</div>
    <p>${esc(run.idea)}</p></div><div class="row hero-actions">${right}${action}</div></div>
    ${warning ? `<div class="warning">${icon('more')}${esc(warning)}</div>` : ''}
    ${workflow()}`;
  const feed = `<section class="card feed"><div class="section-title"><h2>${icon('activity', 21)}Activity feed</h2>${btn('log', 'View log ' + icon('arrow', 15), null, 'link')}</div>${timeline()}</section>`;
  const footer = `<footer><span>${demo ? 'TutorConnect · Example run' : esc(run.model) + ' · Run ' + esc(run.run_id.slice(0, 8))}</span>${!demo && run.parent_run_id ? `<a href="#overview/${esc(run.parent_run_id)}">View parent run</a>` : ''}<span>${demo ? 'No live services used' : 'Saved locally'}</span></footer>`;
  if (preserveOutput) {
    // Do not reset scrolling, keyboard focus or the iframe while the demo advances.
    main.querySelector('.summary').innerHTML = heading;
    main.querySelector('.feed').outerHTML = feed;
  } else {
    main.innerHTML = `<div class="summary">${heading}</div><div class="columns">${outputs()}${feed}</div>${footer}`;
  }
  if (restoreFocus && !focused.isConnected) {
    const index = focused.dataset.i;
    const selector =
      `[data-action="${restoreFocus}"]` + (index === undefined ? '' : `[data-i="${index}"]`);
    main.querySelector(selector)?.focus({ preventScroll: true });
  }
}
function runList() {
  const rows = [
    ...workspace.runs,
    {
      id: 'demo',
      idea: 'TutorConnect · Interactive example',
      updated: null,
      stage: 'done',
      status: demo.review || 'ready',
    },
  ];
  return `<div class="run-list">${rows.map((row) => `<a class="run-row" href="#overview/${esc(row.id)}"><div><strong>${esc(row.idea)}</strong><p>${row.updated ? esc(new Date(row.updated).toLocaleString()) + ' · ' + esc(row.id.slice(0, 8)) : 'Offline demo'}</p></div>${badge(runStatus(row, row.id === workspace.active))}${icon('next')}</a>`).join('')}</div>`;
}
function historyPage() {
  main.innerHTML = `<div class="heading"><div class="intro"><h1>Run history</h1><p>Open a saved launch to inspect its outputs or continue unfinished work.</p></div>
  <label class="search">${icon('search')}<input type="search" placeholder="Search runs" aria-label="Search runs"></label></div>
  <section class="card listcard">${runList()}<p id="nohits" class="empty" hidden>No runs match this search.</p></section>`;
  const search = main.querySelector('input');
  search.oninput = () => {
    const rows = [...main.querySelectorAll('.run-row')];
    rows.forEach(
      (r) =>
        (r.hidden =
          !r.textContent.toLowerCase().includes(search.value.toLowerCase().trim()) &&
          !r.hash.includes(search.value.trim())),
    );
    $('#nohits').hidden = rows.some((r) => !r.hidden);
  };
}
function integrations() {
  const c = workspace.config;
  const services = [
    ['groq', 'cpu', 'Groq', 'Generates and reviews drafts', c.model, 'GROQ_API_KEY · GROQ_MODEL'],
    [
      'github',
      'code',
      'GitHub',
      'Creates a branch, commit, issue and pull request',
      c.repo,
      'GITHUB_TOKEN · GITHUB_REPO',
    ],
    [
      'sendgrid',
      'mail',
      'SendGrid',
      'Submits the reviewed email to your configured inbox',
      'One verified sender and recipient',
      'SENDGRID_API_KEY · SENDGRID_FROM_EMAIL · SENDGRID_TO_EMAIL',
    ],
    [
      'slack',
      'hash',
      'Slack',
      'Posts the launch announcement and summary',
      c.channel,
      'SLACK_BOT_TOKEN · SLACK_CHANNEL',
    ],
  ];
  main.innerHTML = `<div class="heading"><div class="intro"><h1>Integrations</h1><p>Configuration is read from your local environment. Credentials stay on this computer.</p></div>${btn('refresh', 'Refresh', 'replay')}</div>
  <div class="services">${services
    .map(
      ([
        k,
        img,
        name,
        desc,
        target,
        vars,
      ]) => `<section class="card service"><div class="section-title"><h2>${icon(img, 23)}${name}</h2><span class="badge ${c[k] ? 'mint' : 'amber'}"><i></i>${c[k] ? 'Configured' : 'Setup required'}</span></div>
    <p>${desc}</p><strong>${esc(target || 'No destination set')}</strong><code>${vars}</code></section>`,
    )
    .join('')}</div>
    <section class="card help"><h2>${icon('shield', 20)}${workspace.allow_publish ? 'Publishing enabled' : 'Draft mode'}</h2><p>${workspace.allow_publish ? 'Only approved launches can be published. Confirm each submission separately.' : 'Publishing is disabled on this server. You can generate drafts, request revisions and approve locally.'}</p><p>Update .env in the project folder and restart the dashboard to apply changes. Configured means the required settings are present. No credentials are tested or displayed here.</p></section>`;
}
function dialog(title, content, size = '') {
  modal.className = size;
  modal.innerHTML = `<div class="section-title"><h2 id="modal-title">${esc(title)}</h2>${tool('close', 'Close', 'close')}</div><div class="dialog-body">${content}<div role="alert" class="error" hidden></div></div>`;
  if (!modal.open) modal.showModal();
  modal.querySelector('textarea,input')?.focus();
}
function newLaunch() {
  dialog(
    'New launch',
    `<form data-submit="new">
    <p>Give the team a product name, who it’s for, and the problem it solves.</p>
    <label>Startup idea<textarea name="idea" rows="5" required maxlength="2000" placeholder="e.g. Grow, a gardening planner for people with small balconies"></textarea></label>
    <div class="row chips">${['Tutoring', 'Gardening', 'Team planning'].map((s, i) => btn('suggest', s, null, 'secondary', `type="button" data-i="${i}"`)).join('')}</div>
    <div class="note">${icon('cpu')}<span>${esc(workspace.config.model)} · Uses Groq API quota. Generated drafts stay local.</span></div>
    ${workspace.config.groq ? '' : '<p class="warning">Add GROQ_API_KEY to .env and restart the server to create real drafts.</p>'}
    <div class="buttons">${btn('demo', 'Explore demo', 'play', 'secondary', 'type="button"')}<button class="primary" ${workspace.config.groq ? '' : 'disabled'}>${icon('send')}Start launch</button></div>
  </form>`,
  );
}
function revision() {
  const targets = [
    ['product', 'Product brief'],
    ['engineer', 'Landing page'],
    ['marketing', 'Marketing copy'],
  ];
  const defaultTarget = run.product_spec
    ? ['engineer', 'product', 'marketing', 'marketing'][tab]
    : 'product';
  dialog(
    'Request changes',
    `<form data-submit="revise"><p>Create a new version. The current draft stays in history.</p>
    <label>Revise<select name="target">${targets
      .filter(([v]) => v === 'product' || run.product_spec)
      .map(
        ([v, name]) => `<option value="${v}" ${v === defaultTarget ? 'selected' : ''}>${name}</option>`,
      )
      .join('')}</select></label>
    <label>Feedback<textarea name="feedback" required maxlength="2000" rows="4" placeholder="What should the agent change?"></textarea></label>
    <div class="note">${icon('more')}${example() ? 'This demo simulates a revision request locally. No model calls will be made.' : 'This revision uses Groq and runs QA again.'}</div>
    <div class="buttons">${btn('close', 'Cancel', null, 'secondary', 'type="button"')}<button class="primary">Request changes</button></div></form>`,
  );
}
function review() {
  const ok = run.review === 'approved',
    canPublish = workspace.allow_publish && !example();
  const qa = run.qa_result;
  dialog(
    ok ? 'Launch approved' : 'Review launch',
    `<div class="row">${badge(ok ? 'approved' : 'ready')}<b>${esc(run.product_spec.product_name)}</b></div>
    <p>${esc(run.product_spec.value_proposition)}</p>
    <div class="reviewlinks">${tabNames.map((n, i) => btn('inspect', icon(tabIcons[i]) + n + icon('next'), null, 'inspect', `data-i="${i}"`)).join('')}</div>
    <h4>Quality checks passed</h4><p>${esc(qa.html_comment)} ${esc(qa.copy_comment)}</p>
    <div class="note">${icon('shield')}<span>${example() ? 'Offline demo. Approval only changes this example in your browser.' : ok ? (canPublish ? 'Publication requires a separate confirmation.' : 'This server is in draft mode. Your approval is saved locally.') : 'Approval is saved locally. Nothing will be sent or published.'}</span></div>
    <div class="buttons">${btn('revise', 'Request changes', 'edit')}${!ok ? btn('approve', 'Approve draft', 'check', 'primary') : canPublish ? btn('confirm', 'Publish…', 'send', 'primary') : btn('close', 'Done', 'check', 'primary')}</div>`,
  );
}
function confirmPublish() {
  const c = workspace.config;
  dialog(
    'Confirm live publication',
    `<form data-submit="publish"><p>This will create a branch, commit, issue, pull request and comments in <strong>${esc(c.repo)}</strong>, send the reviewed email to the recipient in SENDGRID_TO_EMAIL, and post two messages in <strong>${esc(c.channel)}</strong>.</p>
    <div class="warning">These actions are live and cannot be automatically undone. Verify the recipient in .env before continuing.</div>
    <label>Type PUBLISH to confirm<input name="confirm" required pattern="PUBLISH" autocomplete="off"></label>
    <div class="buttons">${btn('close', 'Cancel', null, 'secondary', 'type="button"')}<button class="primary">Publish now</button></div></form>`,
  );
}
function inspect(i, back = false) {
  dialog(
    tabNames[i],
    `<div class="paper ${i === 0 ? 'web' : ''}">${paper(i)}</div><div class="buttons">
    ${back ? btn('review', 'Back to review') : ''}${btn('download', 'Download', 'download', 'primary', `data-i="${i}"`)}</div>`,
    'large',
  );
}
function download(i) {
  if (!outputData(i)) return;
  const a = document.createElement('a');
  a.href = outputUrl(i);
  a.download = filenames[i];
  a.click();
}
function openAgent(i) {
  const info = [
    run.idea,
    run.plan?.product_focus,
    run.plan?.engineer_focus,
    run.plan?.marketing_focus,
    'Checks the complete page and outreach drafts against the approved brief.',
  ][i];
  const asset = [1, 1, 0, 2, 3][i];
  dialog(
    agentNames[i] + ' Agent',
    `<div class="agentintro a${i}">${portrait(i)}<div><h3>${jobs[i]}</h3><p>${esc(info || agentStatus(i))}</p></div></div>${timeline(true, i)}
  ${outputData(asset) ? `<div class="buttons">${btn('inspect', 'View ' + tabNames[asset].toLowerCase(), 'expand', 'primary', `data-i="${asset}"`)}</div>` : ''}`,
  );
}
function showLog() {
  dialog(
    'Activity log',
    `<p>${example() ? 'Example run · Elapsed time' : 'Run ' + esc(run.run_id.slice(0, 8)) + ' · Local time'}</p>${timeline(true)}
  ${
    Object.keys(run.receipts).length
      ? `<h3>Confirmed actions</h3>${Object.entries(run.receipts)
          .map(([k, v]) => `<p>${esc(k)} · ${esc(v)}</p>`)
          .join('')}`
      : ''
  }`,
  );
}
function stopReplay() {
  if (replay) clearTimeout(replay.timer);
  replay = null;
}
function advanceDemo() {
  if (!replay || replay.paused) return;
  if (replay.index === demo.events.length) {
    stopReplay();
    notify('Demo complete. Your sample draft is ready to review.');
  } else
    replay.timer = setTimeout(() => {
      if (replay) {
        replay.index++;
        advanceDemo();
      }
    }, 1150);
  overview();
}
function exampleAction(action, data) {
  if (action === 'approve') {
    demo.review = 'approved';
    notify('Example draft approved. Nothing was published.');
  } else {
    demo.review = 'changes_requested';
    demo.feedback = data.feedback;
    notify('Example feedback recorded. Replay the demo to reset.');
  }
  modal.close();
  overview();
}
async function submit(action, data = {}) {
  if (submitting) return;
  if (action !== 'new' && example()) return exampleAction(action, data);
  submitting = true;
  try {
    const result = await request(
      '/api/' + action,
      action === 'new' ? data : { ...data, id: run.run_id, version: run.version },
    );
    modal.close();
    if (action === 'approve') notify('Approved locally. No external actions taken.');
    selectRun(result.id);
  } catch (err) {
    if (modal.open) {
      const p = modal.querySelector('.error');
      p.hidden = false;
      p.textContent = err.message;
    } else notify(err.message);
  } finally {
    submitting = false;
  }
}
function selectRun(id) {
  stopReplay();
  const hash = '#overview/' + id;
  if (location.hash === hash) load();
  else location.hash = hash;
}
function navigate() {
  modal.close();
  stopReplay();
  tab = 0;
  load();
}
async function load() {
  const seq = ++pendingRoute;
  const current = route(),
    id = location.hash.split('/')[1];
  try {
    const w = await request('/api/workspace');
    if (seq !== pendingRoute) return;
    workspace = w;
    setOnline(true);
    $('#nav').innerHTML = nav
      .map(
        ([key, label, img]) =>
          `<a href="#${key}" ${current === key ? 'aria-current="page"' : ''}>${icon(img, 17)}${label}</a>`,
      )
      .join('');
    document.title = 'LaunchMind · ' + (nav.find((v) => v[0] === current)?.[1] || 'Overview');
    if (current === 'history') return historyPage();
    if (current === 'integrations') return integrations();
    const selected = id || w.active || w.runs[0]?.id || 'demo';
    if (!/^(demo|[a-f0-9]{32})$/.test(selected)) throw Error('Unknown launch.');
    const d = selected === 'demo' ? demo : await request('/api/runs/' + selected);
    if (seq !== pendingRoute) return;
    run = d;
    overview();
  } catch (err) {
    if (seq !== pendingRoute) return;
    setOnline(false);
    main.innerHTML = `<section class="card help"><h2>Workspace unavailable</h2><p>${esc(err.message)}</p>${btn('refresh', 'Retry', 'replay')} <a href="#history">Run history</a></section>`;
  }
}
async function poll() {
  if (activePoll || isReplay() || modal.open || submitting || document.hidden) return;
  if (route() !== 'overview' || !run || example()) {
    if (
      route() === 'history' &&
      workspace?.active &&
      !main.querySelector('input')?.value &&
      document.activeElement !== main.querySelector('input')
    )
      load();
    return;
  }
  const seq = pendingRoute;
  activePoll = true;
  try {
    const d = await request('/api/runs/' + run.run_id);
    if (seq === pendingRoute && !modal.open) {
      setOnline(true);
      if (d.version !== run.version || d.active !== run.active) {
        run = d;
        overview();
      }
    }
  } catch {
    if (seq === pendingRoute) setOnline(false);
  } finally {
    activePoll = false;
  }
}
document.addEventListener('click', (e) => {
  const anchor = e.target.closest('.run-row');
  if (anchor) {
    modal.close();
    if (location.hash === anchor.hash) {
      e.preventDefault();
      navigate();
    }
    return;
  }
  const b = e.target.closest('[data-action]');
  if (!b) return;
  const act = b.dataset.action,
    i = Number(b.dataset.i ?? tab);
  const handlers = {
    new: newLaunch,
    close: () => modal.close(),
    demo: () => {
      modal.close();
      selectRun('demo');
    },
    suggest: () => {
      modal.querySelector('textarea').value = [
        demo.idea,
        'Grow, a gardening planner for people with small balconies',
        'Orbit, a shared planning board for remote teams',
      ][i];
    },
    pick: async () => {
      try {
        workspace = await request('/api/workspace');
        dialog('Switch launch', runList());
      } catch {
        notify('Cannot load history.');
      }
    },
    agent: () => openAgent(i),
    log: showLog,
    review,
    revise: revision,
    approve: () => submit('approve'),
    confirm: confirmPublish,
    resume: () =>
      dialog(
        'Resume run',
        `<p>Continue from ${esc(run.stage.replaceAll('_', ' '))} using saved work. Remaining generation uses Groq quota. Nothing will be published.</p><div class="buttons">${btn('close', 'Cancel')}${btn('continue', 'Resume', 'play', 'primary')}</div>`,
      ),
    continue: () => submit('resume'),
    download: () => download(i),
    expand: () => inspect(i),
    inspect: () => inspect(i, b.classList.contains('inspect')),
    refresh: load,
    connections: () => {
      location.hash = '#integrations';
    },
    tab: () => {
      tab = i;
      $('.outputs').outerHTML = outputs();
      $('.tabs .selected').focus({ preventScroll: true });
    },
    replay: () => {
      demo.review = null;
      demo.feedback = null;
      tab = 0;
      replay = { index: 0, paused: false };
      advanceDemo();
    },
    pause: () => {
      clearTimeout(replay.timer);
      replay.paused = !replay.paused;
      if (!replay.paused) advanceDemo();
      else overview();
    },
    stop: () => {
      stopReplay();
      overview();
    },
  };
  handlers[act]?.();
});
modal.addEventListener('submit', (e) => {
  e.preventDefault();
  submit(e.target.dataset.submit, Object.fromEntries(new FormData(e.target)));
});
modal.addEventListener('click', (e) => {
  if (e.target === modal && e.clientX !== 0) {
    const b = modal.getBoundingClientRect();
    if (e.clientX < b.left || e.clientX > b.right || e.clientY < b.top || e.clientY > b.bottom)
      modal.close();
  }
});
window.addEventListener('hashchange', navigate);
async function init() {
  $('[data-icon="plus"]').innerHTML = icon('plus', 18);
  demo = await request('/example.json');
  await load();
  setInterval(poll, 1500);
}
init().catch(() => {
  setOnline(false);
  main.innerHTML =
    '<div class="empty">Unable to load the dashboard. Restart the local server and refresh.</div>';
});
