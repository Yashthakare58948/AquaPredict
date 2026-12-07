const $ = (selector, root = document) => root.querySelector(selector);
const $$ = (selector, root = document) => Array.from(root.querySelectorAll(selector));

const ICONS = {
  overview: '<rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/>',
  map: '<path d="m3 6 6-3 6 3 6-3v15l-6 3-6-3-6 3V6Z"/><path d="M9 3v15M15 6v15"/>',
  rain: '<path d="M7 15a4 4 0 1 1 .8-7.9A5 5 0 0 1 17.6 8 3.5 3.5 0 0 1 17 15H7Z"/><path d="M8 18v1M12 18v2M16 18v1"/>',
  reservoir: '<path d="M4 8c2-2 4-2 6 0s4 2 6 0 3-1 4 0"/><path d="M4 13c2-2 4-2 6 0s4 2 6 0 3-1 4 0"/><path d="M4 18c2-2 4-2 6 0s4 2 6 0 3-1 4 0"/>',
  groundwater: '<path d="M12 2.5c3.8 4.6 6.6 8 6.6 11.6a6.6 6.6 0 1 1-13.2 0C5.4 10.5 8.2 7.1 12 2.5Z"/><path d="M8.6 14.3c.3 2 1.7 3.2 3.6 3.5"/>',
  risk: '<path d="M10.3 3.6 2.5 17.3A2 2 0 0 0 4.2 20h15.6a2 2 0 0 0 1.7-2.7L13.7 3.6a2 2 0 0 0-3.4 0Z"/><path d="M12 9v4M12 17h.01"/>',
  forecast: '<path d="M3 17 9 11l4 4 8-9"/><path d="M15 6h6v6"/>',
  reports: '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8Z"/><path d="M14 2v6h6M8 13h8M8 17h8M8 9h2"/>',
  sources: '<path d="M10 13a5 5 0 0 0 7.1.1l2-2a5 5 0 0 0-7.1-7.1l-1.1 1.1"/><path d="M14 11a5 5 0 0 0-7.1-.1l-2 2A5 5 0 0 0 12 20l1.1-1.1"/>',
  droplet: '<path d="M12 2.5c3.8 4.6 6.6 8 6.6 11.6a6.6 6.6 0 1 1-13.2 0C5.4 10.5 8.2 7.1 12 2.5Z"/>',
  database: '<ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v14c0 1.7 3.6 3 8 3s8-1.3 8-3V5"/><path d="M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3"/>',
  alert: '<path d="M10.3 3.6 2.5 17.3A2 2 0 0 0 4.2 20h15.6a2 2 0 0 0 1.7-2.7L13.7 3.6a2 2 0 0 0-3.4 0Z"/><path d="M12 9v4M12 17h.01"/>',
  info: '<circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 8h.01"/>',
  download: '<path d="M12 3v12M7 10l5 5 5-5"/><path d="M5 21h14"/>',
  search: '<circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/>',
  arrow: '<path d="M5 12h14M13 6l6 6-6 6"/>'
};

function icon(name) {
  return `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICONS[name] || ICONS.info}</svg>`;
}

const store = {
  overview: null,
  risk: null,
  districts: [],
  rainfallDistricts: null,
  reservoirs: null,
  reservoirSummary: null,
  gwDistricts: null,
  gwSummary: null,
  sources: null,
  charts: {},
  map: null,
  mapData: null,
  mapLayers: {},
  mapMode: 'india',
  rainfallSubdivision: 'Madhya Maharashtra',
  selectedReservoir: null,
  selectedGwDistrict: null,
  selectedDistrictId: '',
  loading: 0
};

Chart.defaults.color = '#8fa9bd';
Chart.defaults.font.family = 'Inter, "Segoe UI", system-ui, sans-serif';
Chart.defaults.font.size = 10;
Chart.defaults.borderColor = 'rgba(125, 211, 252, 0.09)';
Chart.defaults.plugins.legend.labels.usePointStyle = true;
Chart.defaults.plugins.legend.labels.boxWidth = 7;
Chart.defaults.plugins.legend.labels.padding = 16;
Chart.defaults.plugins.tooltip.backgroundColor = '#0b2134';
Chart.defaults.plugins.tooltip.borderColor = 'rgba(125, 211, 252, 0.25)';
Chart.defaults.plugins.tooltip.borderWidth = 1;
Chart.defaults.plugins.tooltip.titleColor = '#e8f4fb';
Chart.defaults.plugins.tooltip.bodyColor = '#b7ccda';
Chart.defaults.plugins.tooltip.padding = 10;
Chart.defaults.plugins.tooltip.cornerRadius = 8;

function esc(value) {
  return String(value ?? '').replace(/[&<>"']/g, (char) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[char]));
}

function fmt(value, digits = 1) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return '—';
  return Number(value).toLocaleString('en-IN', { maximumFractionDigits: digits, minimumFractionDigits: digits });
}

function fmtInt(value) {
  if (value === null || value === undefined) return '—';
  return Number(value).toLocaleString('en-IN', { maximumFractionDigits: 0 });
}

function fmtDate(value, withTime = false) {
  if (!value) return '—';
  const date = new Date(value.length <= 10 ? `${value}T00:00:00` : value);
  if (Number.isNaN(date.getTime())) return esc(value);
  return date.toLocaleDateString('en-IN', { day: '2-digit', month: 'short', year: 'numeric', ...(withTime ? { hour: '2-digit', minute: '2-digit' } : {}) });
}

function monthLabel(value) {
  const date = new Date(`${value.slice(0, 7)}-01T00:00:00`);
  return date.toLocaleDateString('en-IN', { month: 'short', year: '2-digit' });
}

function riskCategory(score) {
  if (score === null || score === undefined) return 'Insufficient data';
  if (score < 25) return 'Low';
  if (score < 50) return 'Moderate';
  if (score < 75) return 'High';
  return 'Severe';
}

function riskColor(score) {
  if (score === null || score === undefined) return '#64748b';
  if (score < 25) return '#34d399';
  if (score < 50) return '#fbbf24';
  if (score < 75) return '#fb923c';
  return '#f87171';
}

function storageColor(pct) {
  if (pct === null || pct === undefined) return '#64748b';
  if (pct >= 75) return '#34d399';
  if (pct >= 50) return '#22d3ee';
  if (pct >= 25) return '#fbbf24';
  return '#f87171';
}

function badge(category) {
  const cls = String(category || 'insufficient').toLowerCase().replace(/\s+/g, '-');
  return `<span class="badge ${cls}">${esc(category || 'Insufficient data')}</span>`;
}

function progress(value, max = 100, tone = '') {
  const width = Math.max(0, Math.min(100, (Number(value) / max) * 100));
  return `<div class="bar ${tone}"><span style="width:${width}%"></span></div>`;
}

function setLoading(active) {
  store.loading += active ? 1 : -1;
  if (store.loading < 0) store.loading = 0;
  $('#loadingBar').classList.toggle('active', store.loading > 0);
}

async function api(path, options = {}) {
  setLoading(true);
  try {
    const response = await fetch(path, { headers: { Accept: 'application/json', ...(options.headers || {}) }, ...options });
    if (!response.ok) {
      let detail = `Request failed (${response.status})`;
      try {
        const body = await response.json();
        detail = body.detail || detail;
      } catch (_error) {}
      throw new Error(detail);
    }
    return await response.json();
  } finally {
    setLoading(false);
  }
}

function toast(message, type = 'info') {
  const node = $('#toast');
  node.textContent = message;
  node.className = `toast show ${type === 'error' ? 'error' : ''}`;
  clearTimeout(toast.timer);
  toast.timer = setTimeout(() => { node.className = 'toast'; }, 4200);
}

function destroyCharts() {
  Object.values(store.charts).forEach((chart) => { try { chart.destroy(); } catch (_error) {} });
  store.charts = {};
}

function makeChart(id, config) {
  const canvas = document.getElementById(id);
  if (!canvas) return null;
  if (store.charts[id]) store.charts[id].destroy();
  store.charts[id] = new Chart(canvas, config);
  return store.charts[id];
}

function cleanupMap() {
  if (store.map) {
    try { store.map.remove(); } catch (_error) {}
    store.map = null;
    store.mapData = null;
    store.mapLayers = {};
  }
}

function emptyState(title, detail) {
  return `<div class="empty-state">${icon('info')}<strong>${esc(title)}</strong><span>${esc(detail)}</span></div>`;
}

function stat(label, value, suffix = '') {
  return `<div class="stat"><div class="stat-label">${esc(label)}</div><div class="stat-value">${value}${suffix ? `<small>${suffix}</small>` : ''}</div></div>`;
}

const ROUTES = {
  overview: { title: 'Water security overview', eyebrow: 'Command centre', render: renderOverview },
  map: { title: 'India & Maharashtra map', eyebrow: 'Geospatial intelligence', render: renderMap },
  rainfall: { title: 'Rainfall intelligence', eyebrow: 'Monsoon performance', render: renderRainfall },
  reservoirs: { title: 'Reservoir monitoring', eyebrow: 'Surface water storage', render: renderReservoirs },
  groundwater: { title: 'Groundwater monitoring', eyebrow: 'Aquifer stress', render: renderGroundwater },
  risk: { title: 'Water scarcity risk', eyebrow: 'Composite screening index', render: renderRisk },
  forecast: { title: 'Forecasts & scenarios', eyebrow: 'Forward outlook', render: renderForecast },
  reports: { title: 'Reports & exports', eyebrow: 'Decision support', render: renderReports },
  sources: { title: 'Data sources & methodology', eyebrow: 'Transparency', render: renderSources }
};

async function navigate(route, push = true) {
  const target = ROUTES[route] ? route : 'overview';
  if (push && location.hash !== `#${target}`) location.hash = target;
  $$('#nav .nav-item').forEach((item) => item.classList.toggle('active', item.dataset.route === target));
  $('#pageTitle').textContent = ROUTES[target].title;
  $('#pageEyebrow').textContent = ROUTES[target].eyebrow;
  cleanupMap();
  destroyCharts();
  $('#view').innerHTML = `<div class="panel"><div class="empty-state">${icon('droplet')}<strong>Loading ${esc(ROUTES[target].title.toLowerCase())}</strong><span>Connecting to the local AquaPredict data service.</span></div></div>`;
  try {
    await ROUTES[target].render();
  } catch (error) {
    console.error(error);
    $('#view').innerHTML = `<div class="panel">${emptyState('Could not load this view', error.message)}</div>`;
    toast(error.message, 'error');
  }
}

function setFreshness(data) {
  const asOf = data?.as_of || data?.storage?.as_of || data?.latest_date;
  $('#freshness').textContent = asOf ? `Data as of ${fmtDate(asOf)}` : 'Data service connected';
  $('#asOfNote').textContent = asOf ? 'Government observations are shown with source and date context.' : '';
}

async function renderOverview() {
  const query = store.selectedDistrictId ? `?district_id=${store.selectedDistrictId}` : '';
  const [overview, risk] = await Promise.all([api(`/api/dashboard${query}`), api('/api/risk/districts')]);
  store.overview = overview;
  store.risk = risk;
  setFreshness(overview);
  const storage = overview.storage || {};
  const rainfall = overview.rainfall || {};
  const groundwater = overview.groundwater || {};
  const districtRisk = overview.risk_district;
  const avgRisk = districtRisk?.risk_score ?? risk.districts?.reduce((sum, item) => sum + (item.risk_score || 0), 0) / Math.max(1, risk.districts?.length || 1);
  const category = districtRisk?.risk_category || riskCategory(avgRisk);
  const color = riskColor(avgRisk);
  const severe = risk.districts?.filter((item) => item.risk_category === 'Severe').length || 0;
  const high = risk.districts?.filter((item) => item.risk_category === 'High').length || 0;
  const critical = severe + high;
  const districtLabel = overview.district?.name ? `${overview.district.name} district` : 'Maharashtra';

  $('#view').innerHTML = `
    <section class="hero">
      <div>
        <div class="eyebrow">${esc(districtLabel)} · live intelligence</div>
        <h2>${overview.district ? esc(overview.district.name) : 'Water security'} is under <span style="color:${color}">${esc(category.toLowerCase())}</span> stress.</h2>
        <p>Rainfall departures, reservoir storage and groundwater observations are combined into a transparent district screening index. Every value carries a source, date and data type — observations stay separate from model estimates.</p>
        <div class="hero-tags">
          ${badge(category)}
          <span class="badge source">${icon('database')} Government sources</span>
          <span class="badge model">${icon('forecast')} Scenario-ready</span>
        </div>
      </div>
      <div class="hero-score">
        <div class="score-ring" style="--score:${Number(avgRisk || 0).toFixed(1)};--ring:${color}">
          <div class="score-ring-inner">
            <div class="score-value">${fmt(avgRisk, 1)}</div>
            <div class="score-label">Risk index</div>
          </div>
        </div>
        <div class="hero-score-note">${overview.district ? 'Selected district' : `${risk.districts?.length || 0} districts scored`} · method v${esc(risk.method_version || '1.0')}<br>${critical} districts at high or severe risk</div>
      </div>
    </section>

    <section class="kpi-grid">
      <article class="kpi">
        <div class="kpi-top"><div><div class="kpi-label">Live reservoir storage</div><div class="kpi-value">${fmt(storage.storage_pct, 1)}<small>%</small></div></div><div class="kpi-icon">${icon('reservoir')}</div></div>
        <div class="kpi-foot">${fmt(storage.live_storage_mcm, 0)} MCM live · ${fmt(storage.designed_live_mcm, 0)} MCM designed · ${fmtInt(storage.reservoirs)} reservoirs</div>
      </article>
      <article class="kpi rain">
        <div class="kpi-top"><div><div class="kpi-label">90-day rainfall departure</div><div class="kpi-value" style="color:${Number(rainfall.departure_pct) < -30 ? '#f87171' : '#e8f4fb'}">${fmt(rainfall.departure_pct, 1)}<small>%</small></div></div><div class="kpi-icon">${icon('rain')}</div></div>
        <div class="kpi-foot">${fmt(rainfall.actual_mm, 0)} mm actual vs ${fmt(rainfall.normal_mm, 0)} mm normal · ${esc(rainfall.as_of ? fmtDate(rainfall.as_of) : 'date unavailable')}</div>
      </article>
      <article class="kpi gw">
        <div class="kpi-top"><div><div class="kpi-label">Groundwater depth</div><div class="kpi-value">${fmt(groundwater.latest_median_level_m, 1)}<small>m</small></div></div><div class="kpi-icon">${icon('groundwater')}</div></div>
        <div class="kpi-foot">${fmtInt(groundwater.latest_stations ?? groundwater.stations)} stations${overview.district ? '' : ` across ${fmtInt(groundwater.districts)} districts`} · latest ${esc(groundwater.latest_date ? fmtDate(groundwater.latest_date) : 'unavailable')}</div>
      </article>
      <article class="kpi risk">
        <div class="kpi-top"><div><div class="kpi-label">Districts at high + severe</div><div class="kpi-value" style="color:${critical ? '#f87171' : '#34d399'}">${critical}</div></div><div class="kpi-icon">${icon('alert')}</div></div>
        <div class="kpi-foot">${severe} severe · ${high} high · ${risk.districts?.length || 0} total scored</div>
      </article>
    </section>

    <section class="grid-2">
      <article class="panel">
        <div class="panel-head"><div><h3 class="panel-title">Reservoir storage trajectory</h3><p class="panel-sub">Latest report per reservoir · all Maharashtra WRD monitored projects</p></div><span class="badge source">WRD</span></div>
        <div class="chart-box"><canvas id="overviewStorageChart"></canvas></div>
      </article>
      <article class="panel">
        <div class="panel-head"><div><h3 class="panel-title">Risk distribution</h3><p class="panel-sub">District screening index, ${esc(risk.as_of ? fmtDate(risk.as_of) : 'latest')}</p></div></div>
        <div class="chart-box"><canvas id="overviewRiskChart"></canvas></div>
      </article>
    </section>

    <section class="grid-2">
      <article class="panel">
        <div class="panel-head"><div><h3 class="panel-title">Storage by region</h3><p class="panel-sub">Live storage as a share of designed live storage</p></div></div>
        <div class="region-list">
          ${(storage.regions || []).map((region) => `
            <div class="region-row">
              <div class="name">${esc(region.region)}</div>
              ${progress(region.storage_pct, 100, region.storage_pct < 35 ? 'danger' : region.storage_pct < 55 ? 'warn' : '')}
              <div class="val">${fmt(region.storage_pct, 1)}%</div>
            </div>`).join('') || '<div class="table-empty">No regional storage data.</div>'}
        </div>
        <div class="divider"></div>
        <div class="insight">${icon('info')}<p><strong>How to read this:</strong> low storage is a stress signal, but a single snapshot does not prove scarcity. Use the risk table, rainfall and groundwater together, and treat model outputs as estimates.</p></div>
      </article>
      <article class="panel">
        <div class="panel-head"><div><h3 class="panel-title">Highest-risk districts</h3><p class="panel-sub">Composite of rainfall, reservoir and groundwater indicators</p></div><a class="btn ghost sm" href="#risk">View all ${icon('arrow')}</a></div>
        <div class="table-wrap">
          <table>
            <thead><tr><th>District</th><th>Risk</th><th>Category</th><th class="num">Rain</th><th class="num">Storage</th></tr></thead>
            <tbody>
              ${(risk.districts || []).slice(0, 9).map((item) => `
                <tr>
                  <td><strong>${esc(item.district)}</strong></td>
                  <td><div style="display:flex;align-items:center;gap:8px"><span class="mono" style="width:34px;color:${riskColor(item.risk_score)}">${fmt(item.risk_score, 1)}</span>${progress(item.risk_score, 100, item.risk_score >= 50 ? 'danger' : item.risk_score >= 25 ? 'warn' : '')}</div></td>
                  <td>${badge(item.risk_category)}</td>
                  <td class="num">${fmt(item.rainfall_score, 0)}</td>
                  <td class="num">${fmt(item.reservoir_score, 0)}</td>
                </tr>`).join('') || '<tr><td colspan="5" class="table-empty">No risk scores available.</td></tr>'}
            </tbody>
          </table>
        </div>
      </article>
    </section>

    <section class="panel">
      <div class="panel-head"><div><h3 class="panel-title">Rainfall: observed vs normal</h3><p class="panel-sub">IMD state series · last 24 months · mm per month</p></div><span class="badge source">IMD</span></div>
      <div class="chart-box short"><canvas id="overviewRainChart"></canvas></div>
    </section>
  `;

  makeChart('overviewStorageChart', {
    type: 'line',
    data: {
      labels: (overview.storage_trend || []).map((item) => monthLabel(item.date)),
      datasets: [{
        label: 'Storage %',
        data: (overview.storage_trend || []).map((item) => item.storage_pct),
        borderColor: '#22d3ee',
        backgroundColor: 'rgba(34, 211, 238, 0.12)',
        fill: true,
        tension: 0.35,
        pointRadius: 0,
        borderWidth: 2
      }]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      interaction: { intersect: false, mode: 'index' },
      scales: {
        y: { min: 0, max: 100, ticks: { callback: (value) => `${value}%` }, grid: { color: 'rgba(125,211,252,.07)' } },
        x: { grid: { display: false }, ticks: { maxTicksLimit: 10 } }
      },
      plugins: { legend: { display: false } }
    }
  });

  const counts = risk.categories || (risk.districts || []).reduce((acc, item) => { acc[item.risk_category] = (acc[item.risk_category] || 0) + 1; return acc; }, {});
  const labels = ['Low', 'Moderate', 'High', 'Severe'];
  makeChart('overviewRiskChart', {
    type: 'doughnut',
    data: {
      labels,
      datasets: [{ data: labels.map((label) => counts[label] || 0), backgroundColor: ['#34d399', '#fbbf24', '#fb923c', '#f87171'], borderColor: '#0c1e30', borderWidth: 3, hoverOffset: 5 }]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      cutout: '68%',
      plugins: { legend: { position: 'bottom' } }
    }
  });

  makeChart('overviewRainChart', {
    type: 'bar',
    data: {
      labels: (overview.monthly_rainfall || []).map((item) => monthLabel(item.month)),
      datasets: [
        { label: 'Actual', data: (overview.monthly_rainfall || []).map((item) => item.actual_mm), backgroundColor: 'rgba(34, 211, 238, 0.65)', borderRadius: 3 },
        { label: 'Normal', data: (overview.monthly_rainfall || []).map((item) => item.normal_mm), backgroundColor: 'rgba(148, 163, 184, 0.28)', borderRadius: 3 }
      ]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      scales: { y: { beginAtZero: true, grid: { color: 'rgba(125,211,252,.07)' } }, x: { grid: { display: false }, ticks: { maxTicksLimit: 12 } } }
    }
  });
}

async function renderMap() {
  const [statesGeo, rainfallStates, districtsGeo, risk, reservoirs] = await Promise.all([
    api('/api/geodata/states'),
    api('/api/rainfall/states'),
    api('/api/geodata/districts'),
    api('/api/risk/districts'),
    api('/api/reservoirs?limit=500')
  ]);
  store.mapData = { statesGeo, rainfallStates, districtsGeo, risk, reservoirs };
  $('#view').innerHTML = `
    <section class="panel map-panel">
      <div class="map-toolbar">
        <div class="toolbar">
          <div class="segmented" id="mapMode">
            <button class="active" data-mode="india">India rainfall stress</button>
            <button data-mode="maharashtra">Maharashtra risk</button>
            <button data-mode="reservoirs">Reservoirs</button>
          </div>
          <span class="badge source">${icon('map')} LGD boundaries</span>
        </div>
        <div class="panel-sub" id="mapStatus">Loading map…</div>
      </div>
      <div id="map"></div>
    </section>
    <section class="grid-3">
      <article class="panel"><div class="panel-head"><div><h3 class="panel-title">What the colours mean</h3><p class="panel-sub">District and state colours use the same 0–100 stress direction.</p></div></div><div class="map-legend" id="mapLegend"></div></article>
      <article class="panel"><div class="panel-head"><div><h3 class="panel-title">Map statistics</h3><p class="panel-sub">Current layer summary</p></div></div><div class="stat-strip" id="mapStats"></div></article>
      <article class="panel"><div class="panel-head"><div><h3 class="panel-title">Reading the map</h3><p class="panel-sub">A screening view, not a drought declaration.</p></div></div><div class="insight">${icon('info')}<p>All-India shading uses <strong>90-day IMD rainfall departure</strong>. Maharashtra district shading uses the <strong>composite risk index</strong>. Reservoir markers use live storage percentage.</p></div></article>
    </section>
  `;
  initMap();
}

function initMap() {
  const data = store.mapData;
  if (!data) return;
  const map = L.map('map', { zoomControl: true, attributionControl: true, minZoom: 3, maxZoom: 10 }).setView([22.5, 79.5], 4);
  store.map = map;
  L.tileLayer('https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png', {
    attribution: '&copy; OpenStreetMap &copy; CARTO',
    subdomains: 'abcd',
    maxZoom: 19
  }).addTo(map);
  store.mapLayers.india = L.geoJSON(data.statesGeo, {
    style: (feature) => {
      const item = data.rainfallStates.states.find((state) => Number(state.state_lgd) === Number(feature.properties.lgd_code));
      const score = item?.rainfall_stress_score;
      return { fillColor: riskColor(score), fillOpacity: score === null || score === undefined ? 0.18 : 0.72, color: 'rgba(224, 242, 254, 0.4)', weight: 0.7 };
    },
    onEachFeature: (feature, layer) => {
      const item = data.rainfallStates.states.find((state) => Number(state.state_lgd) === Number(feature.properties.lgd_code));
      layer.bindPopup(`<div class="map-popup-title">${esc(feature.properties.name)}</div>${item ? `90-day departure: <strong style="color:${riskColor(item.rainfall_stress_score)}">${fmt(item.departure_pct, 1)}%</strong><br>Actual ${fmt(item.actual_mm, 0)} mm · normal ${fmt(item.normal_mm, 0)} mm<br><span style="color:#8fa9bd">IMD daily rainfall</span>` : '<span style="color:#8fa9bd">No current IMD state series</span>'}`);
      layer.on('mouseover', () => layer.setStyle({ weight: 1.6, color: '#a5f3fc' }));
      layer.on('mouseout', () => layer.setStyle({ weight: 0.7, color: 'rgba(224, 242, 254, 0.4)' }));
    }
  }).addTo(map);
  store.mapLayers.maharashtra = L.geoJSON(data.districtsGeo, {
    style: (feature) => {
      const item = data.risk.districts.find((district) => Number(district.district_lgd) === Number(feature.properties.lgd_code));
      return { fillColor: riskColor(item?.risk_score), fillOpacity: item ? 0.78 : 0.2, color: 'rgba(224, 242, 254, 0.45)', weight: 0.8 };
    },
    onEachFeature: (feature, layer) => {
      const item = data.risk.districts.find((district) => Number(district.district_lgd) === Number(feature.properties.lgd_code));
      layer.bindPopup(`<div class="map-popup-title">${esc(feature.properties.name)}</div>${item ? `Composite risk: <strong style="color:${riskColor(item.risk_score)}">${fmt(item.risk_score, 1)} · ${esc(item.risk_category)}</strong><br>Rainfall ${fmt(item.rainfall_score, 0)} · storage ${fmt(item.reservoir_score, 0)} · groundwater ${fmt(item.groundwater_score, 0)}<br><span style="color:#8fa9bd">AquaPredict screening index v${esc(data.risk.method_version)}</span>` : '<span style="color:#8fa9bd">No risk score</span>'}`);
      layer.on('mouseover', () => layer.setStyle({ weight: 1.8, color: '#a5f3fc' }));
      layer.on('mouseout', () => layer.setStyle({ weight: 0.8, color: 'rgba(224, 242, 254, 0.45)' }));
    }
  });
  store.mapLayers.reservoirs = L.layerGroup(data.reservoirs.reservoirs.map((reservoir) => {
    const radius = Math.max(3, Math.min(12, Math.sqrt(reservoir.live_capacity_mcm || 10) / 1.7));
    return L.circleMarker([reservoir.latitude, reservoir.longitude], {
      radius,
      color: storageColor(reservoir.storage_pct),
      weight: 1,
      fillColor: storageColor(reservoir.storage_pct),
      fillOpacity: 0.72
    }).bindPopup(`<div class="map-popup-title">${esc(reservoir.name)}</div>${esc(reservoir.district)} district · ${esc(reservoir.region)}<br>Storage: <strong style="color:${storageColor(reservoir.storage_pct)}">${fmt(reservoir.storage_pct, 1)}%</strong> · ${fmt(reservoir.live_storage_mcm, 1)} MCM<br><span style="color:#8fa9bd">WRD report ${fmtDate(reservoir.report_date)}</span>`);
  }));
  store.mapLayers.maharashtra.remove();
  store.mapLayers.reservoirs.remove();
  updateMapMode('india');
  $$('#mapMode button').forEach((button) => button.addEventListener('click', () => {
    $$('#mapMode button').forEach((item) => item.classList.toggle('active', item === button));
    updateMapMode(button.dataset.mode);
  }));
  setTimeout(() => { if (store.map) store.map.invalidateSize(); }, 80);
}

function updateMapMode(mode) {
  const data = store.mapData;
  if (!data || !store.map) return;
  store.mapMode = mode;
  ['india', 'maharashtra', 'reservoirs'].forEach((key) => {
    const layer = store.mapLayers[key];
    if (layer) { try { store.map.removeLayer(layer); } catch (_error) {} }
  });
  const status = $('#mapStatus');
  if (mode === 'india') {
    store.mapLayers.india.addTo(store.map);
    store.map.fitBounds(store.mapLayers.india.getBounds(), { padding: [18, 18] });
    status.textContent = '90-day rainfall departure · IMD state series';
    const states = data.rainfallStates.states;
    const avg = states.reduce((sum, item) => sum + (item.departure_pct || 0), 0) / Math.max(1, states.length);
    const deficient = states.filter((item) => item.departure_pct !== null && item.departure_pct < -30).length;
    $('#mapStats').innerHTML = `${stat('States with series', fmtInt(states.length))}${stat('Mean departure', `${fmt(avg, 1)}%`)}${stat('Deficient (< -30%)', fmtInt(deficient))}`;
    $('#mapLegend').innerHTML = legendHtml('Rainfall stress score', ['Low', 'Moderate', 'High', 'Severe']);
  } else if (mode === 'maharashtra') {
    store.mapLayers.maharashtra.addTo(store.map);
    store.map.fitBounds(store.mapLayers.maharashtra.getBounds(), { padding: [18, 18] });
    status.textContent = 'Composite district risk · AquaPredict screening index';
    const districts = data.risk.districts;
    const severe = districts.filter((item) => item.risk_category === 'Severe').length;
    const high = districts.filter((item) => item.risk_category === 'High').length;
    const avg = districts.reduce((sum, item) => sum + (item.risk_score || 0), 0) / Math.max(1, districts.length);
    $('#mapStats').innerHTML = `${stat('Districts scored', fmtInt(districts.length))}${stat('Mean risk', fmt(avg, 1))}${stat('High + severe', fmtInt(high + severe))}`;
    $('#mapLegend').innerHTML = legendHtml('Composite risk index', ['Low', 'Moderate', 'High', 'Severe']);
  } else {
    store.mapLayers.reservoirs.addTo(store.map);
    store.map.setView([19.5, 76.5], 6);
    status.textContent = 'WRD reservoir markers · colour = live storage percentage';
    const items = data.reservoirs.reservoirs;
    const low = items.filter((item) => item.storage_pct !== null && item.storage_pct < 35).length;
    const avg = items.reduce((sum, item) => sum + (item.storage_pct || 0), 0) / Math.max(1, items.length);
    $('#mapStats').innerHTML = `${stat('Reservoirs', fmtInt(items.length))}${stat('Mean storage', `${fmt(avg, 1)}%`)}${stat('Below 35%', fmtInt(low))}`;
    $('#mapLegend').innerHTML = `<div class="legend-title">Live storage</div>${['<35%', '35–50%', '50–75%', '≥75%'].map((label, index) => `<div class="legend-row"><span class="legend-swatch" style="background:${['#f87171', '#fbbf24', '#22d3ee', '#34d399'][index]}"></span>${label}</div>`).join('')}`;
  }
}

function legendHtml(title, labels) {
  const colors = ['#34d399', '#fbbf24', '#fb923c', '#f87171'];
  return `<div class="legend-title">${esc(title)}</div>${labels.map((label, index) => `<div class="legend-row"><span class="legend-swatch" style="background:${colors[index]}"></span>${esc(label)}</div>`).join('')}`;
}

async function renderRainfall() {
  const [overview, districts] = await Promise.all([
    api(`/api/rainfall/overview?subdivision=${encodeURIComponent(store.rainfallSubdivision)}`),
    api('/api/rainfall/districts')
  ]);
  store.rainfallDistricts = districts;
  setFreshness(overview);
  const current = overview.current || {};
  const monthly = (overview.monthly || []).filter((item) => item.year >= 2016);
  const annual = (overview.annual || []).filter((item) => item.year >= 2000);
  $('#view').innerHTML = `
    <section class="panel">
      <div class="panel-head">
        <div><h3 class="panel-title">Monsoon performance by subdivision</h3><p class="panel-sub">IMD Pune historical monthly rainfall · actual vs normal · 1980–present</p></div>
        <div class="toolbar">
          <label class="select-wrap"><span>Subdivision</span><select id="subdivisionSelect">${['Vidarbha', 'Marathwada', 'Madhya Maharashtra'].map((name) => `<option ${name === store.rainfallSubdivision ? 'selected' : ''}>${name}</option>`).join('')}</select></label>
          <button class="btn secondary sm" id="rainForecastBtn">${icon('forecast')} Generate forecast</button>
        </div>
      </div>
      <div class="stat-strip">
        ${stat('Current 90-day departure', `${fmt(current.departure_pct, 1)}%`)}
        ${stat('Actual rainfall', `${fmt(current.actual_mm, 0)} mm`)}
        ${stat('Normal rainfall', `${fmt(current.normal_mm, 0)} mm`)}
      </div>
      <div class="divider"></div>
      <div class="grid-2 equal">
        <div><div class="panel-sub" style="margin-bottom:8px">Monthly actual vs normal · last 10 years</div><div class="chart-box"><canvas id="rainMonthlyChart"></canvas></div></div>
        <div><div class="panel-sub" style="margin-bottom:8px">Annual rainfall · since 2000</div><div class="chart-box"><canvas id="rainAnnualChart"></canvas></div></div>
      </div>
    </section>

    <section class="panel" id="rainForecastPanel" style="display:none">
      <div class="panel-head"><div><h3 class="panel-title">Rainfall outlook</h3><p class="panel-sub" id="rainForecastMeta">Statistical forecast, not an official IMD forecast.</p></div><span class="badge model">Model estimate</span></div>
      <div class="chart-box tall"><canvas id="rainForecastChart"></canvas></div>
      <div id="rainForecastMetrics" class="stat-strip" style="margin-top:14px"></div>
    </section>

    <section class="grid-2">
      <article class="panel">
        <div class="panel-head"><div><h3 class="panel-title">District rainfall stress</h3><p class="panel-sub">Last 90 days · IMD daily district series</p></div><span class="badge source">IMD</span></div>
        <div class="table-wrap">
          <table>
            <thead><tr><th>District</th><th class="num">Actual</th><th class="num">Normal</th><th class="num">Departure</th><th>Stress</th></tr></thead>
            <tbody>${(districts.districts || []).map((item) => `
              <tr><td><strong>${esc(item.district)}</strong></td><td class="num">${fmt(item.actual_mm, 0)} mm</td><td class="num">${fmt(item.normal_mm, 0)} mm</td><td class="num" style="color:${Number(item.departure_pct) < -30 ? '#f87171' : '#cfe3ee'}">${fmt(item.departure_pct, 1)}%</td><td>${progress(item.score, 100, item.score >= 50 ? 'danger' : item.score >= 25 ? 'warn' : '')}</td></tr>`).join('') || '<tr><td colspan="5" class="table-empty">No district rainfall data.</td></tr>'}</tbody>
          </table>
        </div>
      </article>
      <article class="panel">
        <div class="panel-head"><div><h3 class="panel-title">Source and caveats</h3><p class="panel-sub">Read before interpreting rainfall departures.</p></div></div>
        <div class="insight">${icon('info')}<p><strong>Current district series:</strong> IMD daily data covers 19 Aug 2026 to 6 Dec 2026. Historical monthly series comes from IMD Pune subdivision tables. District daily data is not a substitute for a gridded meteorological product.</p></div>
        <div class="divider"></div>
        <div class="insight">${icon('alert')}<p><strong>Do not over-read one season:</strong> a negative 90-day departure can reflect normal post-monsoon drying. The composite risk index combines rainfall, storage and groundwater to reduce single-indicator bias.</p></div>
        <div class="divider"></div>
        <div class="source-meta"><span><strong>Publisher:</strong> India Meteorological Department</span><span><strong>Units:</strong> mm</span><span><strong>Type:</strong> government observation</span></div>
      </article>
    </section>
  `;

  makeChart('rainMonthlyChart', {
    type: 'bar',
    data: {
      labels: monthly.map((item) => monthLabel(item.date)),
      datasets: [
        { label: 'Actual', data: monthly.map((item) => item.actual_mm), backgroundColor: 'rgba(34, 211, 238, 0.65)', borderRadius: 2 },
        { label: 'Normal', data: monthly.map((item) => item.normal_mm), backgroundColor: 'rgba(148, 163, 184, 0.3)', borderRadius: 2 }
      ]
    },
    options: { responsive: true, maintainAspectRatio: false, scales: { y: { beginAtZero: true, grid: { color: 'rgba(125,211,252,.07)' } }, x: { grid: { display: false }, ticks: { maxTicksLimit: 12 } } } }
  });

  makeChart('rainAnnualChart', {
    type: 'bar',
    data: {
      labels: annual.map((item) => item.year),
      datasets: [{ label: 'Annual rainfall', data: annual.map((item) => item.actual_mm), backgroundColor: annual.map((item) => item.partial ? 'rgba(251, 191, 36, 0.55)' : 'rgba(56, 189, 248, 0.55)'), borderRadius: 3 }]
    },
    options: { responsive: true, maintainAspectRatio: false, scales: { y: { beginAtZero: true, grid: { color: 'rgba(125,211,252,.07)' } }, x: { grid: { display: false }, ticks: { maxTicksLimit: 14 } } }, plugins: { legend: { display: false } } }
  });

  $('#subdivisionSelect').addEventListener('change', (event) => {
    store.rainfallSubdivision = event.target.value;
    renderRainfall();
  });
  $('#rainForecastBtn').addEventListener('click', () => loadRainfallForecast());
}

async function loadRainfallForecast() {
  const button = $('#rainForecastBtn');
  if (button) { button.disabled = true; button.textContent = 'Fitting model…'; }
  try {
    const result = await api(`/api/rainfall/forecast?subdivision=${encodeURIComponent(store.rainfallSubdivision)}&horizon=12`);
    if (!result.available) throw new Error(result.reason || 'Forecast unavailable');
    $('#rainForecastPanel').style.display = '';
    $('#rainForecastMeta').textContent = `${result.model} · issued ${fmtDate(result.issued_at)} · ${result.cached ? 'cached result' : 'newly fitted'} · ${result.assumptions?.note || ''}`;
    $('#rainForecastMetrics').innerHTML = `
      ${stat('Validation MAE', result.metrics?.mae_mm !== undefined ? `${fmt(result.metrics.mae_mm, 1)} mm` : '—')}
      ${stat('Validation RMSE', result.metrics?.rmse_mm !== undefined ? `${fmt(result.metrics.rmse_mm, 1)} mm` : '—')}
      ${stat('Validation R²', result.metrics?.r2 !== undefined ? fmt(result.metrics.r2, 3) : '—')}
    `;
    makeChart('rainForecastChart', {
      type: 'line',
      data: {
        labels: result.forecast.map((item) => monthLabel(item.date)),
        datasets: [
          { label: 'Forecast rainfall', data: result.forecast.map((item) => item.value_mm), borderColor: '#22d3ee', backgroundColor: 'rgba(34,211,238,.12)', fill: true, tension: 0.35, borderWidth: 2, pointRadius: 2 },
          { label: '80% lower', data: result.forecast.map((item) => item.lower_mm), borderColor: 'rgba(148,163,184,.45)', borderDash: [4, 4], pointRadius: 0, borderWidth: 1 },
          { label: '80% upper', data: result.forecast.map((item) => item.upper_mm), borderColor: 'rgba(148,163,184,.45)', borderDash: [4, 4], pointRadius: 0, borderWidth: 1 }
        ]
      },
      options: { responsive: true, maintainAspectRatio: false, interaction: { intersect: false, mode: 'index' }, scales: { y: { beginAtZero: true, grid: { color: 'rgba(125,211,252,.07)' } }, x: { grid: { display: false } } } }
    });
    toast('Rainfall forecast generated.');
  } catch (error) {
    toast(error.message, 'error');
  } finally {
    if (button) { button.disabled = false; button.innerHTML = `${icon('forecast')} Generate forecast`; }
  }
}

async function renderReservoirs() {
  const [summary, list, districts] = await Promise.all([
    api('/api/reservoirs/summary'),
    api('/api/reservoirs?limit=500'),
    api('/api/districts')
  ]);
  store.reservoirSummary = summary;
  store.reservoirs = list.reservoirs;
  const state = summary.state || {};
  setFreshness({ as_of: state.as_of });
  const ranking = (summary.districts || []).slice(0, 12);
  const trend = (summary.trend || []).slice(-24);
  $('#view').innerHTML = `
    <section class="kpi-grid">
      <article class="kpi"><div class="kpi-top"><div><div class="kpi-label">Live storage</div><div class="kpi-value">${fmt(state.storage_pct, 1)}<small>%</small></div></div><div class="kpi-icon">${icon('reservoir')}</div></div><div class="kpi-foot">${fmt(state.live_storage_mcm, 0)} MCM of ${fmt(state.designed_live_mcm, 0)} MCM designed</div></article>
      <article class="kpi"><div class="kpi-top"><div><div class="kpi-label">Reservoirs reporting</div><div class="kpi-value">${fmtInt(state.reservoirs)}</div></div><div class="kpi-icon">${icon('database')}</div></div><div class="kpi-foot">Latest WRD report ${fmtDate(state.as_of)}</div></article>
      <article class="kpi"><div class="kpi-top"><div><div class="kpi-label">Lowest district storage</div><div class="kpi-value">${fmt(ranking[0]?.storage_pct, 1)}<small>%</small></div></div><div class="kpi-icon">${icon('alert')}</div></div><div class="kpi-foot">${esc(ranking[0]?.district || '—')} · ${fmtInt(ranking[0]?.reservoirs)} reservoirs</div></article>
      <article class="kpi"><div class="kpi-top"><div><div class="kpi-label">Below 35% storage</div><div class="kpi-value">${store.reservoirs.filter((item) => item.storage_pct !== null && item.storage_pct < 35).length}</div></div><div class="kpi-icon">${icon('risk')}</div></div><div class="kpi-foot">Of ${fmtInt(store.reservoirs.length)} matched reservoir projects</div></article>
    </section>

    <section class="grid-2">
      <article class="panel"><div class="panel-head"><div><h3 class="panel-title">State storage trajectory</h3><p class="panel-sub">Aggregate live storage percentage across reporting reservoirs</p></div><span class="badge source">WRD</span></div><div class="chart-box"><canvas id="reservoirTrendChart"></canvas></div></article>
      <article class="panel"><div class="panel-head"><div><h3 class="panel-title">Lowest-storage districts</h3><p class="panel-sub">Latest snapshot · designed live storage basis</p></div></div><div class="region-list">${ranking.map((item) => `<div class="region-row"><div class="name">${esc(item.district)}</div>${progress(item.storage_pct, 100, item.storage_pct < 35 ? 'danger' : item.storage_pct < 55 ? 'warn' : '')}<div class="val">${fmt(item.storage_pct, 1)}%</div></div>`).join('') || '<div class="table-empty">No district storage data.</div>'}</div></article>
    </section>

    <section class="panel">
      <div class="panel-head"><div><h3 class="panel-title">Reservoir explorer</h3><p class="panel-sub">Click a row for observations and 90-day scenarios.</p></div><div class="toolbar"><input class="search" id="reservoirSearch" placeholder="Search reservoir or district" /><select class="search" id="regionFilter" style="min-width:170px"><option value="">All regions</option>${[...new Set(store.reservoirs.map((item) => item.region).filter(Boolean))].sort().map((region) => `<option>${esc(region)}</option>`).join('')}</select></div></div>
      <div class="table-wrap"><table><thead><tr><th>Reservoir</th><th>District</th><th>Region</th><th class="num">Live MCM</th><th class="num">Storage</th><th class="num">Last year</th><th>Status</th></tr></thead><tbody id="reservoirRows"></tbody></table></div>
      <div id="reservoirDetail" style="display:none;margin-top:16px"></div>
    </section>
  `;
  makeChart('reservoirTrendChart', {
    type: 'line',
    data: {
      labels: trend.map((item) => monthLabel(item.date)),
      datasets: [{ label: 'Storage %', data: trend.map((item) => item.storage_pct), borderColor: '#22d3ee', backgroundColor: 'rgba(34,211,238,.12)', fill: true, tension: 0.35, pointRadius: 0, borderWidth: 2 }]
    },
    options: { responsive: true, maintainAspectRatio: false, scales: { y: { min: 0, max: 100, ticks: { callback: (value) => `${value}%` }, grid: { color: 'rgba(125,211,252,.07)' } }, x: { grid: { display: false }, ticks: { maxTicksLimit: 10 } } }, plugins: { legend: { display: false } } }
  });
  const rows = $('#reservoirRows');
  function paintRows() {
    const query = ($('#reservoirSearch').value || '').toLowerCase();
    const region = $('#regionFilter').value;
    const filtered = store.reservoirs.filter((item) => (!query || `${item.name} ${item.district}`.toLowerCase().includes(query)) && (!region || item.region === region));
    rows.innerHTML = filtered.slice(0, 300).map((item) => `
      <tr data-reservoir="${item.id}" style="cursor:pointer">
        <td><strong>${esc(item.name)}</strong></td><td>${esc(item.district)}</td><td>${esc(item.region || '—')}</td>
        <td class="num">${fmt(item.live_storage_mcm, 1)}</td>
        <td class="num" style="color:${storageColor(item.storage_pct)}">${fmt(item.storage_pct, 1)}%</td>
        <td class="num">${fmt(item.last_year_pct, 1)}%</td>
        <td>${progress(item.storage_pct, 100, item.storage_pct < 35 ? 'danger' : item.storage_pct < 55 ? 'warn' : '')}</td>
      </tr>`).join('') || '<tr><td colspan="7" class="table-empty">No reservoirs match this filter.</td></tr>';
    $$('#reservoirRows tr[data-reservoir]').forEach((row) => row.addEventListener('click', () => openReservoir(row.dataset.reservoir)));
  }
  $('#reservoirSearch').addEventListener('input', paintRows);
  $('#regionFilter').addEventListener('change', paintRows);
  paintRows();
}

async function openReservoir(id) {
  const detailNode = $('#reservoirDetail');
  detailNode.style.display = '';
  detailNode.innerHTML = `<div class="panel"><div class="table-empty">Loading reservoir detail…</div></div>`;
  try {
    const [detail, scenarios] = await Promise.all([
      api(`/api/reservoirs/${id}`),
      api(`/api/reservoirs/${id}/scenarios?days=90&normal_rainfall_mm=250`)
    ]);
    const observations = detail.observations || [];
    const latest = observations[observations.length - 1] || {};
    detailNode.innerHTML = `
      <div class="panel">
        <div class="panel-head"><div><h3 class="panel-title">${esc(detail.name)}</h3><p class="panel-sub">${esc(detail.district)} district · ${esc(detail.region)} · capacity ${fmt(detail.live_capacity_mcm, 1)} MCM · ${esc(detail.location_precision || 'location precision unavailable')}</p></div><div class="toolbar">${badge(latest.storage_pct >= 50 ? 'Moderate' : 'High')}<button class="btn ghost sm" id="closeReservoir">Close</button></div></div>
        <div class="stat-strip">${stat('Latest storage', `${fmt(latest.storage_pct, 1)}%`)}${stat('Live storage', `${fmt(latest.live_storage_mcm, 1)} MCM`)}${stat('Last year', `${fmt(latest.last_year_pct, 1)}%`)}</div>
        <div class="divider"></div>
        <div class="grid-2 equal">
          <div><div class="panel-sub" style="margin-bottom:8px">Observed storage percentage</div><div class="chart-box"><canvas id="reservoirDetailChart"></canvas></div></div>
          <div><div class="panel-sub" style="margin-bottom:8px">90-day rainfall scenarios</div><div class="chart-box"><canvas id="reservoirScenarioChart"></canvas></div></div>
        </div>
        <div class="scenario-grid" style="margin-top:14px">${(scenarios.scenarios || []).map((scenario) => `<div class="scenario-card"><h4>${esc(scenario.scenario === 'below_normal' ? 'Below normal rainfall' : scenario.scenario === 'above_normal' ? 'Above normal rainfall' : 'Normal rainfall')}</h4><div class="scenario-pct" style="color:${storageColor(scenario.end_storage_pct)}">${fmt(scenario.end_storage_pct, 1)}%</div><div class="scenario-note">End storage · ${fmt(scenario.rainfall_mm, 0)} mm over 90 days · ${scenario.days_to_empty ? `empty on day ${scenario.days_to_empty}` : 'does not empty'}</div></div>`).join('')}</div>
        <div class="insight" style="margin-top:14px">${icon('info')}<p>Scenario estimates use reported capacity, a runoff coefficient of 0.25, 5 mm/day evaporation and a default demand assumption. They are not official reservoir operations forecasts.</p></div>
      </div>
    `;
    makeChart('reservoirDetailChart', {
      type: 'line',
      data: { labels: observations.map((item) => fmtDate(item.report_date)), datasets: [{ label: 'Storage %', data: observations.map((item) => item.storage_pct), borderColor: '#22d3ee', backgroundColor: 'rgba(34,211,238,.1)', fill: true, tension: 0.3, pointRadius: 0, borderWidth: 2 }] },
      options: { responsive: true, maintainAspectRatio: false, scales: { y: { min: 0, max: 100, ticks: { callback: (value) => `${value}%` } }, x: { ticks: { maxTicksLimit: 8 } } }, plugins: { legend: { display: false } } }
    });
    makeChart('reservoirScenarioChart', {
      type: 'line',
      data: {
        labels: scenarios.scenarios?.[0]?.series?.map((item) => `Day ${item.day}`) || [],
        datasets: (scenarios.scenarios || []).map((scenario, index) => ({
          label: scenario.scenario === 'below_normal' ? 'Below normal' : scenario.scenario === 'above_normal' ? 'Above normal' : 'Normal',
          data: (scenario.series || []).map((item) => item.storage_pct),
          borderColor: ['#f87171', '#22d3ee', '#34d399'][index],
          backgroundColor: 'transparent',
          tension: 0.3,
          pointRadius: 0,
          borderWidth: 2
        }))
      },
      options: { responsive: true, maintainAspectRatio: false, scales: { y: { min: 0, max: 100, ticks: { callback: (value) => `${value}%` } }, x: { ticks: { maxTicksLimit: 8 } } } }
    });
    $('#closeReservoir').addEventListener('click', () => { detailNode.style.display = 'none'; });
    detailNode.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
  } catch (error) {
    detailNode.innerHTML = `<div class="panel">${emptyState('Could not load reservoir detail', error.message)}</div>`;
  }
}

async function renderGroundwater() {
  const [summary, districts] = await Promise.all([api('/api/groundwater/summary'), api('/api/groundwater/districts')]);
  store.gwSummary = summary;
  store.gwDistricts = districts.districts;
  setFreshness({ as_of: summary.latest_date });
  const latestByDistrict = summary.district_latest_dates || {};
  const districtDates = Object.values(latestByDistrict);
  const throughLatest = districtDates.filter((value) => value === summary.latest_date).length;
  const oldestDate = districtDates.length ? districtDates.reduce((a, b) => (a < b ? a : b)) : null;
  const options = store.gwDistricts.map((item) => `<option value="${item.district_id}">${esc(item.district)}</option>`).join('');
  $('#view').innerHTML = `
    <section class="kpi-grid">
      <article class="kpi gw"><div class="kpi-top"><div><div class="kpi-label">Monitored stations</div><div class="kpi-value">${fmtInt(summary.stations)}</div></div><div class="kpi-icon">${icon('groundwater')}</div></div><div class="kpi-foot">Across ${fmtInt(summary.districts)} Maharashtra districts</div></article>
      <article class="kpi"><div class="kpi-top"><div><div class="kpi-label">Median depth to water</div><div class="kpi-value">${fmt(summary.median_level_m, 1)}<small>m</small></div></div><div class="kpi-icon">${icon('droplet')}</div></div><div class="kpi-foot">Below ground level · latest station observations</div></article>
      <article class="kpi"><div class="kpi-top"><div><div class="kpi-label">Latest observation</div><div class="kpi-value" style="font-size:20px">${fmtDate(summary.latest_date)}</div></div><div class="kpi-icon">${icon('database')}</div></div><div class="kpi-foot">GSDA 6-hourly telemetry, aggregated to daily station medians</div></article>
      <article class="kpi"><div class="kpi-top"><div><div class="kpi-label">Telemetry coverage</div><div class="kpi-value" style="font-size:20px">${fmtInt(throughLatest)}/${fmtInt(summary.districts)}</div></div><div class="kpi-icon">${icon('alert')}</div></div><div class="kpi-foot">Districts reporting on the latest date; the remainder show their latest available observation${oldestDate ? ` (oldest ${fmtDate(oldestDate)})` : ''}.</div></article>
    </section>
    <section class="panel">
      <div class="panel-head"><div><h3 class="panel-title">District groundwater profile</h3><p class="panel-sub">Daily telemetry medians, CGWB history and a statistical projection</p></div><div class="toolbar"><label class="select-wrap"><span>District</span><select id="gwDistrictSelect">${options}</select></label></div></div>
      <div id="gwDetail"><div class="table-empty">Loading district profile…</div></div>
    </section>
    <section class="grid-2">
      <article class="panel"><div class="panel-head"><div><h3 class="panel-title">District snapshot</h3><p class="panel-sub">Latest median depth by district</p></div></div><div class="table-wrap"><table><thead><tr><th>District</th><th class="num">Median depth</th><th class="num">Stations</th><th class="num">Range</th><th>Latest</th></tr></thead><tbody>${store.gwDistricts.map((item) => `<tr><td><strong>${esc(item.district)}</strong></td><td class="num">${fmt(item.median_level_m, 1)} m</td><td class="num">${fmtInt(item.stations)}</td><td class="num">${fmt(item.min_level_m, 1)}–${fmt(item.max_level_m, 1)} m</td><td>${fmtDate(item.latest_date)}</td></tr>`).join('')}</tbody></table></div></article>
      <article class="panel"><div class="panel-head"><div><h3 class="panel-title">Method and limitations</h3><p class="panel-sub">Telemetry is denser than the quarterly manual network but coverage still varies.</p></div></div><div class="insight">${icon('info')}<p>Depth to water below ground level (m bgl) is <strong>higher when the aquifer is more stressed</strong>. Telemetry is cleaned to 0–200 m, converted to daily station medians, and supplemented by CGWB manual history. The forecast is a linear trend with quarterly seasonal adjustment and is labelled a model estimate.</p></div><div class="divider"></div><div class="insight">${icon('alert')}<p>Station coverage changes over time and the latest observation date varies by district. Do not compare districts as if they had identical monitoring density. CGWB manual observations still end in August 2023 and are used only for historical context.</p></div></article>
    </section>
  `;
  const select = $('#gwDistrictSelect');
  const preferred = store.selectedGwDistrict || store.gwDistricts.find((item) => item.district === 'Ahmednagar')?.district_id || store.gwDistricts[0]?.district_id;
  if (preferred) select.value = String(preferred);
  select.addEventListener('change', () => loadGroundwaterDetail(select.value));
  loadGroundwaterDetail(select.value);
}

async function loadGroundwaterDetail(districtId) {
  if (!districtId) return;
  store.selectedGwDistrict = Number(districtId);
  const node = $('#gwDetail');
  node.innerHTML = `<div class="table-empty">Loading district observations…</div>`;
  try {
    const detail = await api(`/api/groundwater/district/${districtId}`);
    const summary = detail.summary || {};
    const forecast = detail.forecast || {};
    node.innerHTML = `
      <div class="stat-strip">${stat('Latest median depth', `${fmt(summary.latest_median_level_m, 1)} m`)}${stat('5-year mean', `${fmt(summary.five_year_mean_m, 1)} m`)}${stat('Monsoon recharge', `${fmt(summary.monsoon_recharge_m, 1)} m`)}</div>
      <div class="grid-2 equal" style="margin-top:14px">
        <div><div class="panel-sub" style="margin-bottom:8px">Observed quarterly median depth · ${esc(detail.district.name)}</div><div class="chart-box"><canvas id="gwSeriesChart"></canvas></div></div>
        <div><div class="panel-sub" style="margin-bottom:8px">Projected depth · ${forecast.available ? esc(forecast.method) : 'insufficient data'}</div><div class="chart-box"><canvas id="gwForecastChart"></canvas></div></div>
      </div>
      <div class="divider"></div>
      <div class="table-wrap"><table><thead><tr><th>Station</th><th class="num">Depth</th><th>Observation date</th><th class="num">Coordinates</th></tr></thead><tbody>${(detail.stations || []).slice(0, 40).map((station) => `<tr><td>${esc(station.station)}</td><td class="num">${fmt(station.level_m_bgl, 2)} m</td><td>${fmtDate(station.observation_date)}</td><td class="num">${fmt(station.latitude, 4)}, ${fmt(station.longitude, 4)}</td></tr>`).join('') || '<tr><td colspan="4" class="table-empty">No stations.</td></tr>'}</tbody></table></div>
    `;
    makeChart('gwSeriesChart', {
      type: 'line',
      data: { labels: (summary.series || []).map((item) => fmtDate(item.date)), datasets: [{ label: 'Median depth (m bgl)', data: (summary.series || []).map((item) => item.median_level_m), borderColor: '#2dd4bf', backgroundColor: 'rgba(45,212,191,.1)', fill: true, tension: 0.25, pointRadius: 0, borderWidth: 2 }] },
      options: { responsive: true, maintainAspectRatio: false, scales: { y: { title: { display: true, text: 'metres below ground level' }, grid: { color: 'rgba(125,211,252,.07)' } }, x: { ticks: { maxTicksLimit: 8 } } }, plugins: { legend: { display: false } } }
    });
    if (forecast.available) {
      makeChart('gwForecastChart', {
        type: 'line',
        data: {
          labels: forecast.forecast.map((item) => `${item.quarter} ${item.year}`),
          datasets: [
            { label: 'Projected depth', data: forecast.forecast.map((item) => item.projected_level_m), borderColor: '#fbbf24', backgroundColor: 'rgba(251,191,36,.1)', fill: true, tension: 0.25, borderWidth: 2, pointRadius: 3 },
            { label: 'Lower bound', data: forecast.forecast.map((item) => item.lower_bound), borderColor: 'rgba(148,163,184,.4)', borderDash: [4, 4], pointRadius: 0, borderWidth: 1 },
            { label: 'Upper bound', data: forecast.forecast.map((item) => item.upper_bound), borderColor: 'rgba(148,163,184,.4)', borderDash: [4, 4], pointRadius: 0, borderWidth: 1 }
          ]
        },
        options: { responsive: true, maintainAspectRatio: false, scales: { y: { title: { display: true, text: 'metres bgl' }, grid: { color: 'rgba(125,211,252,.07)' } }, x: { grid: { display: false } } } }
      });
    }
  } catch (error) {
    node.innerHTML = emptyState('Could not load district profile', error.message);
  }
}

async function renderRisk() {
  const risk = await api('/api/risk/districts');
  store.risk = risk;
  setFreshness({ as_of: risk.as_of });
  const districts = risk.districts || [];
  const avg = districts.reduce((sum, item) => sum + (item.risk_score || 0), 0) / Math.max(1, districts.length);
  const counts = districts.reduce((acc, item) => { acc[item.risk_category] = (acc[item.risk_category] || 0) + 1; return acc; }, {});
  const top = districts.slice(0, 10);
  $('#view').innerHTML = `
    <section class="kpi-grid">
      <article class="kpi risk"><div class="kpi-top"><div><div class="kpi-label">Average composite risk</div><div class="kpi-value">${fmt(avg, 1)}</div></div><div class="kpi-icon">${icon('risk')}</div></div><div class="kpi-foot">Method v${esc(risk.method_version)} · ${districts.length} districts scored</div></article>
      <article class="kpi risk"><div class="kpi-top"><div><div class="kpi-label">Severe</div><div class="kpi-value" style="color:#f87171">${counts.Severe || 0}</div></div><div class="kpi-icon">${icon('alert')}</div></div><div class="kpi-foot">Score 75–100</div></article>
      <article class="kpi"><div class="kpi-top"><div><div class="kpi-label">High</div><div class="kpi-value" style="color:#fb923c">${counts.High || 0}</div></div><div class="kpi-icon">${icon('alert')}</div></div><div class="kpi-foot">Score 50–75</div></article>
      <article class="kpi"><div class="kpi-top"><div><div class="kpi-label">Moderate</div><div class="kpi-value" style="color:#fbbf24">${counts.Moderate || 0}</div></div><div class="kpi-icon">${icon('info')}</div></div><div class="kpi-foot">Score 25–50 · Low ${counts.Low || 0}</div></article>
    </section>
    <section class="grid-2">
      <article class="panel"><div class="panel-head"><div><h3 class="panel-title">Risk distribution</h3><p class="panel-sub">All 36 Maharashtra districts</p></div></div><div class="chart-box"><canvas id="riskDoughnut"></canvas></div></article>
      <article class="panel"><div class="panel-head"><div><h3 class="panel-title">Component scores · highest-risk districts</h3><p class="panel-sub">Rainfall, reservoir and groundwater contributions</p></div></div><div class="chart-box"><canvas id="riskComponents"></canvas></div></article>
    </section>
    <section class="panel">
      <div class="panel-head"><div><h3 class="panel-title">District risk register</h3><p class="panel-sub">Screening index with indicator components and completeness</p></div><div class="toolbar"><span class="badge source">Rain 40%</span><span class="badge source">Storage 35%</span><span class="badge source">Groundwater 25%</span></div></div>
      <div class="table-wrap"><table><thead><tr><th>District</th><th class="num">Risk</th><th>Category</th><th class="num">Rainfall</th><th class="num">Storage</th><th class="num">Groundwater</th><th class="num">Completeness</th></tr></thead><tbody>${districts.map((item) => `<tr><td><strong>${esc(item.district)}</strong></td><td class="num" style="color:${riskColor(item.risk_score)}">${fmt(item.risk_score, 1)}</td><td>${badge(item.risk_category)}</td><td class="num">${fmt(item.rainfall_score, 0)}</td><td class="num">${fmt(item.reservoir_score, 0)}</td><td class="num">${fmt(item.groundwater_score, 0)}</td><td class="num">${fmt(item.data_completeness * 100, 0)}%</td></tr>`).join('')}</tbody></table></div>
    </section>
    <section class="panel">
      <div class="panel-head"><div><h3 class="panel-title">Methodology</h3><p class="panel-sub">Transparent weights, missing-data handling and limitations.</p></div><a class="btn secondary sm" href="/api/risk/methodology" target="_blank">JSON method</a></div>
      <div class="method-grid">
        <div class="method-card"><div class="weight">40% · Rainfall</div><h4>90-day departure</h4><p>District actual rainfall versus normal from IMD daily observations. Score rises as departure becomes more negative.</p></div>
        <div class="method-card"><div class="weight">35% · Reservoir</div><h4>Live storage deficit</h4><p>Latest WRD live storage as a share of designed live storage; score = 100 − storage percentage.</p></div>
        <div class="method-card"><div class="weight">25% · Groundwater</div><h4>Depth and trend</h4><p>Latest recent-station percentile from GSDA telemetry plus CGWB history, with a five-year trend adjustment, clipped to 0–100.</p></div>
      </div>
      <div class="divider"></div>
      <div class="insight">${icon('alert')}<p>This is a <strong>screening index</strong>, not an official drought declaration. A completeness below 50% is reported as “Insufficient data” instead of a misleading score.</p></div>
    </section>
  `;
  makeChart('riskDoughnut', {
    type: 'doughnut',
    data: { labels: ['Low', 'Moderate', 'High', 'Severe'], datasets: [{ data: ['Low', 'Moderate', 'High', 'Severe'].map((label) => counts[label] || 0), backgroundColor: ['#34d399', '#fbbf24', '#fb923c', '#f87171'], borderColor: '#0c1e30', borderWidth: 3 }] },
    options: { responsive: true, maintainAspectRatio: false, cutout: '68%', plugins: { legend: { position: 'bottom' } } }
  });
  makeChart('riskComponents', {
    type: 'bar',
    data: {
      labels: top.map((item) => item.district),
      datasets: [
        { label: 'Rainfall', data: top.map((item) => item.rainfall_score), backgroundColor: 'rgba(56,189,248,.65)', borderRadius: 2 },
        { label: 'Storage', data: top.map((item) => item.reservoir_score), backgroundColor: 'rgba(34,211,238,.65)', borderRadius: 2 },
        { label: 'Groundwater', data: top.map((item) => item.groundwater_score), backgroundColor: 'rgba(45,212,191,.65)', borderRadius: 2 }
      ]
    },
    options: { responsive: true, maintainAspectRatio: false, indexAxis: 'y', scales: { x: { min: 0, max: 100, grid: { color: 'rgba(125,211,252,.07)' } }, y: { grid: { display: false } } } }
  });
}

async function renderForecast() {
  const reservoirs = await api('/api/reservoirs?limit=500');
  const options = reservoirs.reservoirs.filter((item) => item.live_capacity_mcm).map((item) => `<option value="${item.id}">${esc(item.name)} · ${esc(item.district)}</option>`).join('');
  $('#view').innerHTML = `
    <section class="grid-2 equal">
      <article class="panel">
        <div class="panel-head"><div><h3 class="panel-title">Rainfall outlook</h3><p class="panel-sub">SARIMAX on IMD subdivision monthly rainfall · 12-month horizon</p></div><span class="badge model">Model estimate</span></div>
        <div class="form-grid">
          <div class="field"><label>Subdivision</label><select id="forecastSubdivision">${['Madhya Maharashtra', 'Marathwada', 'Vidarbha'].map((name) => `<option>${name}</option>`).join('')}</select></div>
          <div class="field"><label>Horizon</label><select id="forecastHorizon"><option value="6">6 months</option><option value="12" selected>12 months</option><option value="18">18 months</option></select></div>
          <div class="wide"><button class="btn" id="runRainForecast">${icon('forecast')} Generate rainfall forecast</button></div>
        </div>
        <div class="divider"></div>
        <div id="forecastRainChartWrap" class="chart-box tall"><canvas id="forecastRainChart"></canvas></div>
        <div id="forecastRainMeta" class="panel-sub" style="margin-top:10px">Run the model to see a 12-month statistical outlook. It is not an official IMD forecast.</div>
      </article>
      <article class="panel">
        <div class="panel-head"><div><h3 class="panel-title">Reservoir scenario simulator</h3><p class="panel-sub">Change rainfall, demand and evaporation assumptions.</p></div><span class="badge model">Scenario</span></div>
        <div class="form-grid">
          <div class="field wide"><label>Reservoir</label><select id="scenarioReservoir">${options}</select></div>
          <div class="field"><label>Rainfall over period (mm)</label><input id="scenarioRain" type="number" min="0" max="5000" value="250" /></div>
          <div class="field"><label>Period (days)</label><input id="scenarioDays" type="number" min="7" max="365" value="90" /></div>
          <div class="field"><label>Demand (MCM/day)</label><input id="scenarioDemand" type="number" min="0" step="0.01" placeholder="auto" /></div>
          <div class="field"><label>Runoff coefficient</label><input id="scenarioRunoff" type="number" min="0.01" max="0.8" step="0.01" value="0.25" /></div>
          <div class="field"><label>Evaporation (mm/day)</label><input id="scenarioEvap" type="number" min="0" max="20" step="0.5" value="5" /></div>
          <div class="field"><label>Initial storage (%)</label><input id="scenarioInitial" type="number" min="0" max="100" step="1" placeholder="latest observed" /></div>
          <div class="wide"><button class="btn" id="runScenario">${icon('droplet')} Simulate storage</button></div>
        </div>
        <div class="divider"></div>
        <div id="scenarioSummary" class="scenario-grid"></div>
        <div class="chart-box tall" style="margin-top:14px"><canvas id="scenarioChart"></canvas></div>
        <div class="panel-sub" style="margin-top:8px">Scenarios are decision-support estimates, not official reservoir operations forecasts.</div>
      </article>
    </section>
    <section class="panel">
      <div class="panel-head"><div><h3 class="panel-title">Preset scenarios</h3><p class="panel-sub">Below normal (50%), normal (100%) and above normal (150%) rainfall over 90 days.</p></div><span class="badge source">WRD + assumptions</span></div>
      <div id="presetScenarios" class="scenario-grid"><div class="table-empty">Select a reservoir to load preset scenarios.</div></div>
    </section>
  `;
  $('#runRainForecast').addEventListener('click', () => runForecastRain());
  $('#scenarioReservoir').addEventListener('change', () => loadPresetScenarios());
  $('#runScenario').addEventListener('click', () => runCustomScenario());
  loadPresetScenarios();
}

async function runForecastRain() {
  const button = $('#runRainForecast');
  const subdivision = $('#forecastSubdivision').value;
  const horizon = $('#forecastHorizon').value;
  button.disabled = true;
  button.textContent = 'Fitting model…';
  try {
    const result = await api(`/api/rainfall/forecast?subdivision=${encodeURIComponent(subdivision)}&horizon=${horizon}`);
    if (!result.available) throw new Error(result.reason || 'Forecast unavailable');
    $('#forecastRainMeta').textContent = `${result.model} · issued ${fmtDate(result.issued_at)} · MAE ${fmt(result.metrics?.mae_mm, 1)} mm · RMSE ${fmt(result.metrics?.rmse_mm, 1)} mm · ${result.assumptions?.note || ''}`;
    makeChart('forecastRainChart', {
      type: 'line',
      data: {
        labels: result.forecast.map((item) => monthLabel(item.date)),
        datasets: [
          { label: 'Forecast', data: result.forecast.map((item) => item.value_mm), borderColor: '#22d3ee', backgroundColor: 'rgba(34,211,238,.12)', fill: true, tension: 0.35, borderWidth: 2, pointRadius: 2 },
          { label: '80% lower', data: result.forecast.map((item) => item.lower_mm), borderColor: 'rgba(148,163,184,.4)', borderDash: [4, 4], pointRadius: 0, borderWidth: 1 },
          { label: '80% upper', data: result.forecast.map((item) => item.upper_mm), borderColor: 'rgba(148,163,184,.4)', borderDash: [4, 4], pointRadius: 0, borderWidth: 1 }
        ]
      },
      options: { responsive: true, maintainAspectRatio: false, scales: { y: { beginAtZero: true, grid: { color: 'rgba(125,211,252,.07)' } }, x: { grid: { display: false } } } }
    });
    toast('Rainfall forecast generated.');
  } catch (error) {
    toast(error.message, 'error');
  } finally {
    button.disabled = false;
    button.innerHTML = `${icon('forecast')} Generate rainfall forecast`;
  }
}

async function loadPresetScenarios() {
  const id = $('#scenarioReservoir')?.value;
  if (!id) return;
  const node = $('#presetScenarios');
  node.innerHTML = `<div class="table-empty">Simulating preset scenarios…</div>`;
  try {
    const result = await api(`/api/reservoirs/${id}/scenarios?days=90&normal_rainfall_mm=250`);
    node.innerHTML = result.scenarios.map((scenario) => `
      <div class="scenario-card">
        <h4>${scenario.scenario === 'below_normal' ? 'Below normal rainfall' : scenario.scenario === 'above_normal' ? 'Above normal rainfall' : 'Normal rainfall'}</h4>
        <div class="scenario-pct" style="color:${storageColor(scenario.end_storage_pct)}">${fmt(scenario.end_storage_pct, 1)}%</div>
        <div class="scenario-note">${fmt(scenario.rainfall_mm, 0)} mm over 90 days · start ${fmt(scenario.initial_storage_pct, 1)}% · ${scenario.days_to_empty ? `empty on day ${scenario.days_to_empty}` : 'does not empty'}</div>
      </div>`).join('');
    makeChart('scenarioChart', {
      type: 'line',
      data: {
        labels: result.scenarios[0]?.series?.map((item) => `Day ${item.day}`) || [],
        datasets: result.scenarios.map((scenario, index) => ({
          label: scenario.scenario === 'below_normal' ? 'Below normal' : scenario.scenario === 'above_normal' ? 'Above normal' : 'Normal',
          data: scenario.series.map((item) => item.storage_pct),
          borderColor: ['#f87171', '#22d3ee', '#34d399'][index],
          backgroundColor: 'transparent',
          tension: 0.3,
          pointRadius: 0,
          borderWidth: 2
        }))
      },
      options: { responsive: true, maintainAspectRatio: false, scales: { y: { min: 0, max: 100, ticks: { callback: (value) => `${value}%` } }, x: { ticks: { maxTicksLimit: 8 } } } }
    });
    $('#scenarioSummary').innerHTML = result.scenarios.map((scenario) => `<div class="stat"><div class="stat-label">${scenario.scenario === 'below_normal' ? 'Below normal' : scenario.scenario === 'above_normal' ? 'Above normal' : 'Normal'}</div><div class="stat-value">${fmt(scenario.end_storage_pct, 1)}<small>% end</small></div></div>`).join('');
  } catch (error) {
    node.innerHTML = `<div class="table-empty">${esc(error.message)}</div>`;
  }
}

async function runCustomScenario() {
  const id = $('#scenarioReservoir').value;
  const button = $('#runScenario');
  const payload = {
    rainfall_mm: Number($('#scenarioRain').value),
    days: Number($('#scenarioDays').value),
    runoff_coefficient: Number($('#scenarioRunoff').value),
    evaporation_mm_day: Number($('#scenarioEvap').value),
    normal_rainfall_mm: 250,
    scenario: 'custom'
  };
  if ($('#scenarioDemand').value) payload.demand_mcm_day = Number($('#scenarioDemand').value);
  if ($('#scenarioInitial').value) payload.initial_storage_pct = Number($('#scenarioInitial').value);
  button.disabled = true;
  try {
    const result = await api(`/api/reservoirs/${id}/simulate`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload) });
    $('#scenarioSummary').innerHTML = `
      ${stat('End storage', `${fmt(result.end_storage_pct, 1)}%`)}
      ${stat('End volume', `${fmt(result.end_storage_mcm, 1)} MCM`)}
      ${stat('Days to empty', result.days_to_empty ? String(result.days_to_empty) : 'No')}
    `;
    makeChart('scenarioChart', {
      type: 'line',
      data: { labels: result.series.map((item) => `Day ${item.day}`), datasets: [{ label: 'Storage %', data: result.series.map((item) => item.storage_pct), borderColor: storageColor(result.end_storage_pct), backgroundColor: 'rgba(34,211,238,.1)', fill: true, tension: 0.3, pointRadius: 0, borderWidth: 2 }] },
      options: { responsive: true, maintainAspectRatio: false, scales: { y: { min: 0, max: 100, ticks: { callback: (value) => `${value}%` } }, x: { ticks: { maxTicksLimit: 8 } } }, plugins: { legend: { display: false } } }
    });
    toast('Custom scenario simulated.');
  } catch (error) {
    toast(error.message, 'error');
  } finally {
    button.disabled = false;
  }
}

async function renderReports() {
  const [overview, sources] = await Promise.all([api('/api/dashboard'), api('/api/data-sources')]);
  setFreshness(overview);
  const cards = [
    ['risk', 'District risk register', 'Composite risk scores, categories, indicator components and completeness.'],
    ['reservoirs', 'Reservoir storage snapshot', 'Latest live storage, designed storage and percentage for monitored projects.'],
    ['rainfall', 'District rainfall stress', '90-day actual, normal and departure values for Maharashtra districts.'],
    ['groundwater', 'Groundwater district snapshot', 'Latest median depth, station counts and observation dates.']
  ];
  $('#view').innerHTML = `
    <section class="panel">
      <div class="panel-head"><div><h3 class="panel-title">Export decision-support data</h3><p class="panel-sub">CSV for analysis, XLSX for spreadsheets, PDF for a quick brief. Every export carries the data source context.</p></div><span class="badge source">Generated locally</span></div>
      <div class="report-grid">
        ${cards.map(([key, title, description]) => `<div class="report-card"><h3>${esc(title)}</h3><p>${esc(description)}</p><div class="report-actions"><a class="btn sm" href="/api/reports/export?dataset=${key}&format=csv">CSV</a><a class="btn secondary sm" href="/api/reports/export?dataset=${key}&format=xlsx">XLSX</a><a class="btn secondary sm" href="/api/reports/export?dataset=${key}&format=pdf">PDF</a></div></div>`).join('')}
      </div>
    </section>
    <section class="grid-2">
      <article class="panel"><div class="panel-head"><div><h3 class="panel-title">Data freshness</h3><p class="panel-sub">Latest observation windows currently loaded.</p></div></div><div class="table-wrap"><table><thead><tr><th>Dataset</th><th>Latest</th><th>Source</th></tr></thead><tbody><tr><td>Reservoir storage</td><td>${fmtDate(overview.storage?.as_of)}</td><td>WRD</td></tr><tr><td>Rainfall (district)</td><td>${fmtDate(overview.rainfall?.as_of)}</td><td>IMD</td></tr><tr><td>Groundwater</td><td>${fmtDate(overview.groundwater?.latest_date)}</td><td>CGWB + GSDA</td></tr><tr><td>Risk index</td><td>${fmtDate(overview.risk?.as_of)}</td><td>AquaPredict</td></tr></tbody></table></div></article>
      <article class="panel"><div class="panel-head"><div><h3 class="panel-title">Responsible use</h3><p class="panel-sub">Reports are only as good as their source coverage.</p></div></div><div class="insight">${icon('alert')}<p>Do not present model estimates as official government forecasts. Do not use the screening index as a legal drought declaration. Cite the original publishers and observation dates.</p></div><div class="divider"></div><div class="source-meta"><span><strong>Sources loaded:</strong> ${sources.sources?.length || 0}</span><span><strong>Import logs:</strong> ${sources.import_logs?.length || 0}</span><span><strong>Method:</strong> risk v${esc(overview.risk?.method_version || '1.0')}</span></div></article>
    </section>
  `;
}

async function renderSources() {
  const data = await api('/api/data-sources');
  store.sources = data;
  $('#view').innerHTML = `
    <section class="panel">
      <div class="panel-head"><div><h3 class="panel-title">Government data registry</h3><p class="panel-sub">Publishers, coverage, units and retrieval dates. No synthetic observations are used.</p></div><span class="badge source">${data.sources.length} sources</span></div>
      <div class="source-list">
        ${data.sources.map((source) => `<div class="source-card"><div class="source-card-head"><div><h4>${esc(source.name)}</h4><p>${esc(source.publisher)}</p></div><span class="badge ${source.observation_type === 'government_observation' ? 'source' : 'model'}">${esc(source.observation_type)}</span></div><div class="source-meta"><span><strong>Coverage:</strong> ${esc(source.coverage || '—')}</span><span><strong>Units:</strong> ${esc(source.units || '—')}</span><span><strong>Updated:</strong> ${esc(source.update_frequency || '—')}</span><span><strong>Retrieved:</strong> ${fmtDate(source.retrieved_at)}</span>${source.license ? `<span><strong>License:</strong> ${esc(source.license)}</span>` : ''}</div>${source.notes ? `<p style="margin-top:8px">${esc(source.notes)}</p>` : ''}${source.url ? `<p style="margin-top:8px"><a href="${esc(source.url)}" target="_blank" rel="noreferrer">Open source</a></p>` : ''}</div>`).join('') || '<div class="table-empty">No sources registered.</div>'}
      </div>
    </section>
    <section class="grid-2">
      <article class="panel"><div class="panel-head"><div><h3 class="panel-title">Import audit log</h3><p class="panel-sub">Recent ingestion runs and validation notes.</p></div></div><div class="table-wrap"><table><thead><tr><th>File</th><th>Status</th><th class="num">Read</th><th class="num">Inserted</th><th class="num">Skipped</th></tr></thead><tbody>${(data.import_logs || []).map((log) => `<tr><td>${esc(log.filename || '—')}</td><td>${esc(log.status)}</td><td class="num">${fmtInt(log.rows_read)}</td><td class="num">${fmtInt(log.rows_inserted)}</td><td class="num">${fmtInt(log.rows_skipped)}</td></tr>`).join('') || '<tr><td colspan="5" class="table-empty">No import logs.</td></tr>'}</tbody></table></div></article>
      <article class="panel"><div class="panel-head"><div><h3 class="panel-title">Known limitations</h3><p class="panel-sub">What this build does not claim.</p></div></div><div class="insight">${icon('alert')}<p><strong>No official forecast feed:</strong> rainfall outlooks are statistical estimates. <strong>No demand dataset:</strong> reservoir demand is a transparent user/default assumption. <strong>Groundwater coverage:</strong> GSDA telemetry is current for 13 districts through December 2026; the remaining districts show their latest available 2026 observations, and CGWB manual history ends in August 2023. <strong>Reservoir coverage:</strong> WRD reports are matched to major projects; 141 matched reservoirs are not the full universe of Maharashtra tanks.</p></div><div class="divider"></div><div class="insight">${icon('info')}<p>Use the Data Sources page and API docs to inspect the exact source registry. The risk methodology endpoint returns weights and category thresholds.</p></div></article>
    </section>
  `;
}

async function init() {
  $$('[data-icon]').forEach((node) => { node.innerHTML = icon(node.dataset.icon); });
  $$('#nav .nav-item').forEach((item) => item.addEventListener('click', () => navigate(item.dataset.route)));
  $('#refreshBtn').addEventListener('click', () => navigate(location.hash.replace('#', '') || 'overview', false));
  $('#stateSelect').addEventListener('change', () => toast('This build currently contains complete Maharashtra data. Other states are shown in the all-India rainfall layer.'));
  try {
    const data = await api('/api/districts');
    store.districts = data.districts || [];
    const select = $('#districtSelect');
    select.innerHTML = `<option value="">All districts</option>${store.districts.map((district) => `<option value="${district.id}">${esc(district.name)}</option>`).join('')}`;
    select.addEventListener('change', () => {
      store.selectedDistrictId = select.value;
      navigate('overview');
    });
  } catch (error) {
    toast(`Could not load district list: ${error.message}`, 'error');
  }
  window.addEventListener('hashchange', () => navigate(location.hash.replace('#', '') || 'overview', false));
  navigate(location.hash.replace('#', '') || 'overview', false);
}

document.addEventListener('DOMContentLoaded', init);
