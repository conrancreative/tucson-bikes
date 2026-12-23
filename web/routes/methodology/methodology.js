const el = id => document.getElementById(id);
const presets = ['lowest', 'balanced', 'fastest'];
const publicRelease = 'v1.0 — "Javelina Trot"';

el('back-to-map').addEventListener('click', event => {
  if (!window.opener) return;
  event.preventDefault();
  window.close();
  // Browsers may restrict script-initiated closing for tabs opened by other means.
  setTimeout(() => { window.location.assign('/routes/'); }, 100);
});

function showJSON(element, value) {
  const json = JSON.stringify(value, null, 2);
  const tokens = /"(?:\\.|[^"\\])*"(?:\s*:)?|-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?|\b(?:true|false|null)\b/g;
  const fragment = document.createDocumentFragment();
  let previous = 0;
  for (const match of json.matchAll(tokens)) {
    fragment.append(json.slice(previous, match.index));
    const span = document.createElement('span');
    const token = match[0];
    span.className = token.startsWith('"')
      ? (token.endsWith(':') ? 'json-key' : 'json-string')
      : (/^-?\d/.test(token) ? 'json-number' : 'json-literal');
    span.textContent = token;
    fragment.append(span);
    previous = match.index + token.length;
  }
  fragment.append(json.slice(previous));
  element.replaceChildren(fragment);
  return json;
}

function setupCopy(json) {
  const button = el('copy-model');
  button.disabled = false;
  button.addEventListener('click', async () => {
    try {
      if (navigator.clipboard && window.isSecureContext) {
        await navigator.clipboard.writeText(json);
      } else {
        const area = document.createElement('textarea');
        area.value = json;
        area.style.position = 'fixed';
        area.style.opacity = '0';
        document.body.append(area);
        area.select();
        try {
          if (!document.execCommand('copy')) throw Error('Copy unavailable');
        } finally {
          area.remove();
        }
      }
      el('copy-model-status').textContent = 'Copied model JSON.';
    } catch {
      el('copy-model-status').textContent = 'Copy unavailable. Select and copy the JSON manually.';
    }
  });
}

async function loadMethodology() {
  try {
    const query = new URLSearchParams(location.search);
    const run = query.get('run');
    const response = await fetch('/api/route-methodology' + (run ? '?run=' + encodeURIComponent(run) : ''));
    if (!response.ok) throw Error('Settings unavailable');
    const data = await response.json();
    const model = data.model;
    el('model-status').textContent = ['experimental_uncalibrated', 'in_testing'].includes(model.status)
      ? 'In testing' : (model.status || 'unknown').replaceAll('_', ' ');

    if (['beta.thomaspconran.com', 'swahveh.com', 'www.swahveh.com', 'swah-veh.com', 'www.swah-veh.com'].includes(location.hostname)) {
      const date = data.deployment?.deployed_at;
      el('deployment-date').textContent = date
        ? 'Deployed ' + new Date(date).toLocaleDateString(undefined, {month: 'short', day: 'numeric', year: 'numeric'})
        : 'Deployed · date unavailable';
    }

    // Use the public release label without changing any returned costing values.
    const releaseMetadata = {...data, model: {...model, version: publicRelease, release_date: '2026-12-22'}};
    setupCopy(showJSON(el('model-json'), releaseMetadata));
    for (const preset of presets) {
      const options = data.rider_presets?.[preset];
      if (model.engine === 'valhalla' && options && Number.isInteger(data.policy?.alternates)) {
        showJSON(el('preset-' + preset), {
          costing: 'bicycle',
          costing_options: {bicycle: options},
          alternates: data.policy.alternates
        });
      } else {
        el('preset-' + preset).textContent = 'Valhalla preset unavailable for this model.';
      }
    }
    if (Number.isInteger(data.policy?.alternates)) {
      el('alternates-count').textContent = String(data.policy.alternates);
      el('route-count').textContent = String(data.policy.alternates + 1);
    }
  } catch {
    el('model-status').textContent = 'Settings unavailable';
    for (const preset of presets) el('preset-' + preset).textContent = 'Settings unavailable.';
    el('model-json').textContent = 'Settings unavailable.';
  }
}

loadMethodology();
