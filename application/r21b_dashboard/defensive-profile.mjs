const ACTUAL = [
  ['attacker', 'Attacker proximity', 'm', -1,
    'Average distance to the identified attacking player. Smaller distances rank higher.'],
  ['lane', 'Passing-lane proximity', 'm', -1,
    'Average distance to the nearest verified restricted passing lane. Smaller distances rank higher.'],
  ['closing', 'Closing movement', 'm', 1,
    'Average change in attacker separation over one second. Positive values mean the gap narrowed. Greater closing ranks higher.'],
  ['reachability', 'Interception reachability', '%', 1,
    'Average share of constructed interception trajectories reachable under the viewer’s experimental assumptions. Larger shares rank higher.'],
  ['coverage', 'Defensive coverage', '%', 1,
    'Average share of the team’s robustly restricted scenarios involving this player. Several defenders can be involved in the same scenario.'],
];
const EXPECTED = [
  ['team', 'Collective expectation', 'PP', 1,
    'Average team expected Pressing Points over the player’s eligible defending intervals.'],
  ['share', 'Individual expected share', '%', 1,
    'Average of the player’s share of their team’s expected Pressing Points over intervals with a positive team expectation.'],
  ['expected', 'Individual expected PP', 'PP', 1,
    'Average of the player’s allocated expected Pressing Points over their eligible defending intervals.'],
];
const COHORTS = {
  team: 'Teammates in the same match appearances',
  position: 'Other players in the same position',
  group: 'Other players in the same position group',
  all: 'All other eligible defenders',
};

function element(tag, value, className) {
  const node = document.createElement(tag);
  if (value != null) node.textContent = value;
  if (className) node.className = className;
  return node;
}

async function load() {
  const response = await fetch(new URL('data/dashboard_defensive_profile.json.gz', location.href));
  if (!response.ok) throw new Error('Defensive profile data unavailable');
  return new Response(response.body.pipeThrough(new DecompressionStream('gzip'))).json();
}

function aggregate(data, appearances, support) {
  const totals = data.fields.map(() => ({total: 0, ticks: 0}));
  for (const row of appearances) {
    const key = [support, row.framework, row.phase, row.player_id].join('|');
    const values = data.matches[row.match]?.[key];
    if (!values) continue;
    values.forEach(([total, ticks], i) => {
      totals[i].total += total;
      totals[i].ticks += ticks;
    });
  }
  return Object.fromEntries(totals.map(({total, ticks}, i) =>
    [data.fields[i], {value: ticks ? total / ticks : null, ticks}]));
}

function percentile(value, reference, direction) {
  if (!reference.length || value == null) return null;
  let score = 0;
  for (const other of reference) {
    const difference = direction * (value - other);
    if (Math.abs(difference) < 1e-9) score += .5;
    else if (difference > 0) score += 1;
  }
  return 100 * score / reference.length;
}

function valueLabel(value, unit, signed = false) {
  if (value == null) return '—';
  const suffix = unit === '%' ? '%' : ' ' + unit;
  const raw = unit === '%' ? value * 100 : value;
  const rounded = Number(raw.toFixed(2));
  return (signed && rounded > 0 ? '+' : '') + rounded.toFixed(2) + suffix;
}

function metricCard(metric, result, peers, open) {
  const [id, label, unit, direction, description] = metric;
  const {value, ticks} = result;
  const reference = peers.map(peer => peer[id].value).filter(v => v != null);
  const rank = percentile(value, reference, direction);
  const card = element('details', null, 'defensive-card');
  card.dataset.metric = id;
  card.dataset.ticks = ticks;
  card.open = open;
  const heading = element('summary');
  const title = element('span', label, 'defensive-title');
  const row = element('span', null, 'defensive-metric-values');
  const measurement = element('span');
  const ranking = element('span');
  measurement.append(element('strong', valueLabel(value, unit, id === 'closing')),
    element('small', value == null ? 'Unavailable' : 'Time-weighted average'));
  ranking.append(element('strong', rank == null ? '—' : String(Math.round(rank))),
    element('small', 'Percentile'));
  row.append(measurement, ranking);
  heading.append(title, row);
  if (rank != null) {
    const track = element('span', null, 'defensive-percentile');
    track.setAttribute('aria-hidden', 'true');
    const marker = element('span');
    marker.style.left = rank + '%';
    track.append(marker);
    heading.append(track);
  }
  const sample = ticks
    ? `${(ticks / 10).toFixed(1)} s of evidence · ${reference.length} ${reference.length === 1 ? 'peer' : 'peers'} with evidence`
    : 'No qualified sample in this scope';
  heading.append(element('span', sample, 'defensive-sample'));
  card.append(heading, element('p', description, 'note'));
  return card;
}

export function createDefensiveProfile($, resolve) {
  const panel = $('defensive-profile'), link = $('defensive-profile-link');
  const framework = $('defensive-framework'), cohort = $('defensive-cohort');
  const cards = $('defensive-cards'), status = $('defensive-status'), kpis = $('defensive-kpis');
  const views = [...$('defensive-view').querySelectorAll('button')];
  let active, lastBasis, support, request, renderedPlayer;
  let view = 'actual', revision = 0;
  const expanded = new Set();

  async function render() {
    const current = ++revision;
    panel.hidden = !active;
    link.hidden = !active;
    if (!active) return;
    if (active.player_id !== renderedPlayer) {
      expanded.clear();
      cards.replaceChildren();
      renderedPlayer = active.player_id;
    } else {
      for (const card of cards.querySelectorAll('details')) {
        if (card.open) expanded.add(card.dataset.metric);
        else expanded.delete(card.dataset.metric);
      }
    }
    $('defensive-player').textContent = [active.player, active.position].filter(Boolean).join(' · ');
    if (!panel.open) return;

    const {scope, player, peers, cohortNote} = resolve(active.player_id, framework.value, cohort.value);
    $('defensive-scope').textContent = scope;
    kpis.replaceChildren(...[
      ['Expected PP', player?.avg_epp, 'expected'],
      ['Actual PP', player?.avg_app, 'actual'],
      ['SAE', player?.avg_sae, 'sae'],
    ].map(([label, value, key]) => {
      const tile = element('div', null, 'tile');
      tile.dataset.kpi = key;
      const metric = element('strong', valueLabel(value, 'PP', key === 'sae'));
      if (key === 'sae' && value) metric.className = value < 0 ? 'defensive-negative' : 'defensive-positive';
      tile.append(element('small', 'Average ' + label), metric);
      return tile;
    }));
    cards.replaceChildren();
    if (!player) {
      status.textContent = 'No qualified exposure meets these filters for this player and framework.';
      cards.append(...(view === 'actual' ? ACTUAL : EXPECTED).map(metric =>
        metricCard(metric, {value: null, ticks: 0}, [], expanded.has(metric[0]))));
      return;
    }
    if (!request) {
      status.textContent = 'Loading match averages…';
      request = load().catch(() => null);
    }
    const data = await request;
    if (current !== revision) return;
    if (!data) {
      request = null;
      status.textContent = 'The match averages could not be loaded. Reopen the profile to retry.';
      return;
    }
    const selected = aggregate(data, player.appearances, support);
    const comparisons = peers.map(appearances => aggregate(data, appearances, support));
    const note = cohortNote || (view === 'expected'
      ? COHORTS[cohort.value] + ' · percentiles indicate larger expectations.'
      : COHORTS[cohort.value] + ' · percentiles compare individual averages in each category.');
    status.textContent = `${player.exposure_seconds.toFixed(1)} certified defending s · ${note}`;
    cards.append(...(view === 'actual' ? ACTUAL : EXPECTED).map(metric =>
      metricCard(metric, selected[metric[0]], comparisons, expanded.has(metric[0]))));
    const calculation = element('details', null, 'defensive-calculation');
    calculation.dataset.metric = 'sae';
    calculation.open = expanded.has('sae');
    calculation.append(element('summary', 'Suppression Above Expected · calculation'),
      element('p', `Average Actual PP − Average Expected PP = Average SAE. ${valueLabel(player.avg_app, 'PP')} − ${valueLabel(player.avg_epp, 'PP')} ≈ ${valueLabel(player.avg_sae, 'PP', true)}.`, 'note'));
    cards.append(calculation);
  }

  link.addEventListener('click', event => {
    event.preventDefault();
    panel.open = true;
    panel.querySelector('summary').focus({preventScroll: true});
    panel.scrollIntoView({block: 'start'});
  });
  panel.addEventListener('toggle', render);
  framework.addEventListener('change', render);
  cohort.addEventListener('change', render);
  for (const button of views) {
    button.addEventListener('click', () => {
      view = button.value;
      for (const candidate of views) candidate.setAttribute('aria-pressed', String(candidate === button));
      render();
    });
  }
  return (player, basis, currentSupport) => {
    active = player;
    support = currentSupport;
    if (lastBasis !== basis) framework.value = basis;
    lastBasis = basis;
    render();
  };
}
