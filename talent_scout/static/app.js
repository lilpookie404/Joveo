'use strict';
const $ = id => document.getElementById(id);
let token;
let viewingExample = false;

function add(parent, tag, text) {
  const node = document.createElement(tag);
  node.textContent = text;
  parent.append(node);
  return node;
}

function show(page) {
  for (const id of ['intro', 'follow', 'working', 'result', 'failed']) {
    $(id).hidden = id !== page;
  }
  $('tag').hidden = $('about').hidden = page !== 'intro';
  $('request').hidden = page === 'intro';
  $('reset').hidden = page === 'intro' || page === 'working';
  window.scrollTo(0, 0);
}

function edit() {
  for (const id of ['md', 'json']) {
    if ($(id).href) URL.revokeObjectURL($(id).href);
    $(id).removeAttribute('href');
  }
  token = null;
  viewingExample = false;
  $('examples').open = false;
  $('request-label').textContent = 'Your request';
  $('reset').textContent = 'New search';
  for (const id of ['questions', 'answers', 'steps', 'report']) $(id).replaceChildren();
  show('intro');
  $('query').focus();
}

$('edit').onclick = $('retry').onclick = edit;
$('reset').onclick = () => {
  if (!viewingExample) $('query').value = '';
  edit();
};

for (const button of document.querySelectorAll('[data-example]')) {
  button.onclick = async () => {
    const error = $('example-error');
    error.hidden = true;
    const controls = document.querySelectorAll('#intro button');
    for (const control of controls) control.disabled = true;
    try {
      const response = await fetch('/examples/' + button.dataset.example);
      if (!response.ok) throw new Error();
      const data = await response.json();
      render(data);
      viewingExample = true;
      $('request-label').textContent = 'Saved example';
      $('original').textContent = button.textContent;
      $('reset').textContent = 'Back to search';
    } catch {
      $('report').replaceChildren();
      error.textContent = 'Could not load this saved report. Please try again.';
      error.hidden = false;
    } finally {
      for (const control of controls) control.disabled = false;
    }
  };
}

function ask(event) {
  token = event.token;
  const fields = $('questions');
  fields.replaceChildren();
  event.questions.forEach((question, i) => {
    const label = add(fields, 'label', question);
    const field = add(fields, 'input', '');
    field.id = label.htmlFor = 'answer' + i;
    field.required = true;
    field.maxLength = 2000;
    field.pattern = '.*\\S.*';
  });
  show('follow');
  fields.querySelector('input').focus();
}

function render({brief, markdown}) {
  const {request, narrative, metrics, sources} = brief;
  const report = $('report');
  const byId = new Map(sources.map(s => [s.id, s]));
  $('title').textContent = request.role + ' · ' + request.location;
  $('summary').textContent = narrative.summary;
  $('md').href = URL.createObjectURL(new Blob([markdown], {type:'text/markdown;charset=utf-8'}));
  $('json').href = URL.createObjectURL(new Blob([JSON.stringify(brief, null, 2) + '\n'], {type:'application/json'}));

  function evidence(label, ids, chart = false) {
    const panel = add(report, 'details', '');
    const heading = add(panel, 'summary', label);
    if (chart && metrics.relevant) {
      const bar = add(heading, 'meter', '');
      bar.max = metrics.relevant;
      bar.value = ids.length;
      bar.setAttribute('aria-label', 'Share of relevant postings');
    }
    panel.addEventListener('toggle', () => {
      if (!panel.open || panel.childElementCount > 1) return;
      if (!ids.length) add(panel, 'p', 'No supporting postings.');
      for (const id of ids) {
        const source = byId.get(id);
        if (!source) continue;
        const row = add(panel, 'article', '');
        add(row, 'strong', source.title + ' · ' + source.employer);
        add(row, 'p', source.description || 'No description supplied.');
        const link = add(row, 'a', 'Open posting · ' + id);
        link.href = source.url;
        link.target = '_blank';
        link.rel = 'noopener noreferrer';
      }
    });
  }

  add(report, 'h3', 'Key findings');
  for (const i of narrative.insights) {
    evidence(i.finding + ' · ' + i.confidence + ' confidence', i.evidence_ids);
  }
  for (const [prefix, title] of [['skill:', 'Skills mentioned'], ['employer:', 'Employers hiring']]) {
    const facts = metrics.facts.filter(f => f.key.startsWith(prefix));
    add(report, 'h3', title);
    if (!facts.length) add(report, 'p', 'Insufficient evidence in this sample.');
    for (const f of facts) evidence(f.key.slice(prefix.length) + ' · ' + f.value + ' of ' + metrics.relevant, f.evidence_ids, true);
  }
  add(report, 'h3', 'Advertised pay');
  add(report, 'p', narrative.recommendations.salary_band || 'No comparable salary range available.');
  if (metrics.salary) {
    const s = metrics.salary;
    evidence('Median annual midpoint · ' + s.currency + ' ' + s.median.toLocaleString(), s.evidence_ids);
  }
  for (const [why, ids] of Object.entries(metrics.salary_exclusions)) {
    evidence('Excluded · ' + why.replaceAll('_', ' ') + ' (' + ids.length + ')', ids);
  }
  add(report, 'h3', 'Hiring outlook');
  if (metrics.relevant) add(report, 'strong', narrative.outlook + ' · Low confidence');
  add(report, 'p', narrative.outlook_reason);
  if (narrative.recommendations.skills.length) {
    add(report, 'h3', 'Skills to consider for the role');
    add(report, 'p', narrative.recommendations.skills.join(', '));
  }
  add(report, 'h3', 'Research notes');
  add(report, 'p', metrics.collected + ' collected · ' + metrics.analysed + ' analysed · ' + metrics.relevant + ' relevant');
  for (const plan of brief.search_history) {
    add(report, 'p', plan.title + ' · ' + plan.location + ' · last ' + plan.max_days_old + ' days. ' + plan.rationale);
  }
  const notes = add(report, 'ul', '');
  for (const note of new Set([...request.assumptions, ...brief.warnings, ...metrics.warnings])) add(notes, 'li', note);
  evidence('All collected sources (' + sources.length + ')', sources.map(s => s.id));
  show('result');
  $('title').focus({preventScroll:true});
}

async function run(data) {
  show('working');
  $('status').textContent = 'Connecting to Scout…';
  try {
    const response = await fetch('/research', {
      method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(data)
    });
    if (!response.ok) throw new Error();
    const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
    let buffer = '';
    while (true) {
      const {done, value} = await reader.read();
      if (done) throw new Error();
      const lines = (buffer + value).split('\n');
      buffer = lines.pop();
      for (const line of lines) {
        const event = JSON.parse(line);
        if (event.questions) return ask(event);
        if (event.brief) return render(event);
        if (event.error) {
          $('error').textContent = event.error;
          return show('failed');
        }
        $('status').textContent = event.status;
        const item = document.createElement('li');
        item.textContent = event.status;
        $('steps').prepend(item);
        if ($('steps').children.length > 5) $('steps').lastChild.remove();
      }
    }
  } catch {
    $('error').textContent = 'The brief could not be loaded. Check that Scout is running, then review your request.';
    show('failed');
  }
}

$('query').oninput = () => $('query').setCustomValidity('');
$('compose').onsubmit = event => {
  event.preventDefault();
  const request = $('query').value.trim();
  if (!request) {
    $('query').setCustomValidity('Enter a hiring request.');
    return $('query').reportValidity();
  }
  $('original').textContent = request;
  run({request});
};
$('resume').onsubmit = event => {
  event.preventDefault();
  const answers = [...$('questions').querySelectorAll('input')].map(field => {
    add($('answers'), 'p', field.labels[0].textContent + ' ' + field.value.trim());
    return field.value.trim();
  });
  run({token, answers});
};
