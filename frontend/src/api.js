/** REST API client for 4SB BrandOS FastAPI backend. */

const API_BASE = '/api';

async function request(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, options);
  if (!res.ok) {
    let msg = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      if (body && body.detail) msg = body.detail;
    } catch {
      // ignore json parse error
    }
    throw new Error(msg);
  }
  return res.json();
}

export const api = {
  getOverview: () => request('/overview'),
  getMarkets: () => request('/markets'),

  // Trends & Niches
  validateTrend: (keyword, geo) =>
    request('/trends/validate', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ keyword, geo }),
    }),
  uploadTrendsCsv: (file, geo) => {
    const fd = new FormData();
    fd.append('file', file);
    fd.append('geo', geo);
    return request('/trends/upload-csv', { method: 'POST', body: fd });
  },
  getTrendingRss: (geo) => request(`/trends/trending-rss?geo=${encodeURIComponent(geo)}`),
  listNiches: () => request('/niches'),
  saveNiche: (payload) =>
    request('/niches', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  deleteNiche: (id) => request(`/niches/${id}`, { method: 'DELETE' }),

  // Reddit Pain-Point Miner
  getRedditPresets: () => request('/reddit/presets'),
  searchReddit: (payload) =>
    request('/reddit/search', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  listPainPoints: () => request('/pain-points'),
  savePainPoint: (payload) =>
    request('/pain-points', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  deletePainPoint: (id) => request(`/pain-points/${id}`, { method: 'DELETE' }),

  // Products, Pricing & Supply Chain
  evaluatePricing: (payload) =>
    request('/pricing/evaluate', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  listProducts: () => request('/products'),
  createProduct: (payload) =>
    request('/products', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  updateProduct: (id, payload) =>
    request(`/products/${id}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  deleteProduct: (id) => request(`/products/${id}`, { method: 'DELETE' }),

  // Competitor Vault & Copy Rewriter
  listCompetitors: () => request('/competitors'),
  createCompetitor: (payload) =>
    request('/competitors', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  updateCompetitor: (id, payload) =>
    request(`/competitors/${id}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  deleteCompetitor: (id) => request(`/competitors/${id}`, { method: 'DELETE' }),
  rewriteCopy: (payload) =>
    request('/competitors/rewrite-copy', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),

  // Meta 4SB Architect & CSV Analyzer
  createBlueprint: (payload) =>
    request('/meta/blueprint', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  listBlueprints: () => request('/meta/blueprints'),
  deleteBlueprint: (id) => request(`/meta/blueprints/${id}`, { method: 'DELETE' }),
  analyzeMetaCsv: (file, breakevenRoas, targetRoas, killThreshold) => {
    const fd = new FormData();
    fd.append('file', file);
    fd.append('breakeven_roas', String(breakevenRoas));
    fd.append('target_roas', String(targetRoas));
    fd.append('kill_spend_threshold', String(killThreshold));
    return request('/meta/analyze-csv', { method: 'POST', body: fd });
  },
  analyzeSampleMeta: (breakevenRoas, targetRoas, killThreshold) =>
    request('/meta/analyze-sample', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        breakeven_roas: breakevenRoas,
        target_roas: targetRoas,
        kill_spend_threshold: killThreshold,
      }),
    }),
  listSnapshots: () => request('/meta/snapshots'),
  getSnapshot: (id) => request(`/meta/snapshots/${id}`),
  deleteSnapshot: (id) => request(`/meta/snapshots/${id}`, { method: 'DELETE' }),

  // 90-Day Trending Evergreen Radar & Meta EU Ad Library Cross-Scorer
  getRadarMetaStatus: () => request('/radar/meta-status'),
  listRadarWatchlist: () => request('/radar/watchlist'),
  addRadarWatchlist: (payload) =>
    request('/radar/watchlist', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  deleteRadarWatchlist: (id) => request(`/radar/watchlist/${id}`, { method: 'DELETE' }),
  runRadarScan: (payload) =>
    request('/radar/scan', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  runMetaEuScan: (payload) =>
    request('/radar/meta-eu-scan', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  importAdLibrary: (file, defaultGeo, minActiveDays) => {
    const fd = new FormData();
    fd.append('file', file);
    fd.append('default_geo', defaultGeo);
    fd.append('min_active_days', String(minActiveDays));
    return request('/radar/import-ads', { method: 'POST', body: fd });
  },
  analyzeSampleEuAds: (defaultGeo, minActiveDays) =>
    request('/radar/analyze-sample-ads', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ default_geo: defaultGeo, min_active_days: minActiveDays }),
    }),
  listRadarScans: () => request('/radar/scans'),
  getRadarScan: (id) => request(`/radar/scans/${id}`),

  // Centralized Settings & EU Compliance Gate
  getSettings: () => request('/settings'),
  patchSettings: (payload) =>
    request('/settings', {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  auditCompliance: (payload) =>
    request('/compliance/audit', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),

  // Intelligence Suite: Complaint Miner, Kill Cards, Time Machine, Learning Loop, Weekly Digest
  mineComplaints: (payload) =>
    request('/intelligence/complaints', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  generateKillCard: (payload) =>
    request('/intelligence/kill-card', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  runTimeMachine: (payload) =>
    request('/intelligence/time-machine', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  getLearningOutcomes: () => request('/learning/outcomes'),
  logLearningOutcome: (payload) =>
    request('/learning/outcomes', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  deleteLearningOutcome: (id) => request(`/learning/outcomes/${id}`, { method: 'DELETE' }),
  applyCalibratedWeights: () =>
    request('/learning/apply-weights', { method: 'POST' }),
  generateWeeklyDigest: (payload) =>
    request('/digest/weekly', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  listWeeklyDigests: () => request('/digest/weekly'),

  // Storefront Publisher & Complete Launch Kits
  listStorefront: () => request('/storefront/listings'),
  publishStorefront: (payload) =>
    request('/storefront/publish', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  deleteStorefrontListing: (id) => request(`/storefront/listings/${id}`, { method: 'DELETE' }),

  // Autonomous Autopilot, Meta Ads API, CJ Sourcing & Creative Factory
  getAutopilotStatus: () => request('/autopilot/status'),
  patchAutopilotConfig: (payload) =>
    request('/autopilot/config', {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  runAutopilotCycle: (cycle) =>
    request(`/autopilot/run/${cycle}`, {
      method: 'POST',
    }),
  triggerKillSwitch: () =>
    request('/autopilot/kill-switch', {
      method: 'POST',
    }),
  searchCjSuppliers: (payload) =>
    request('/sourcing/cj/search', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  generateCreatives: (slug) =>
    request(`/creatives/generate/${encodeURIComponent(slug)}`, {
      method: 'POST',
    }),
  renderVideoCreative: (creativeId, preferMode = 'auto') =>
    request(`/creatives/${creativeId}/render-video`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ prefer_mode: preferMode }),
    }),
  syncVideoRenders: () =>
    request('/creatives/sync-renders', {
      method: 'POST',
    }),
};

