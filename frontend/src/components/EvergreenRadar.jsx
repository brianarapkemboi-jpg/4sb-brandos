import React, { useEffect, useState } from 'react';
import {
  ArrowUpRight,
  ExternalLink,
  FileSpreadsheet,
  Globe2,
  KeyRound,
  Play,
  Plus,
  Radar,
  Send,
  ShieldAlert,
  Skull,
  Sparkles,
  Trash2,
  Upload,
} from 'lucide-react';
import { api } from '../api';

function Sparkline({ values }) {
  if (!values || values.length < 2) {
    return <span style={{ fontSize: 11.5, color: 'var(--ink-muted)' }}>—</span>;
  }
  const w = 86;
  const h = 26;
  const minV = Math.min(...values);
  const maxV = Math.max(...values);
  const span = maxV - minV || 1;
  const pts = values
    .map((v, i) => {
      const x = 2 + (i / (values.length - 1)) * (w - 4);
      const y = h - 3 - ((v - minV) / span) * (h - 6);
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    })
    .join(' ');
  const rising = values[values.length - 1] >= values[0];
  return (
    <svg width={w} height={h} viewBox={`0 0 ${w} ${h}`} aria-label="12-month trend sparkline">
      <polyline
        fill="none"
        stroke={rising ? '#115e49' : '#9a5708'}
        strokeWidth="1.9"
        strokeLinejoin="round"
        strokeLinecap="round"
        points={pts}
      />
    </svg>
  );
}

const CATEGORIES = ['All', 'Health & Mobility', 'Sleep & Recovery', 'Women 35-65 Wellness', 'Active 35+ & Hyrox', 'Desk & Focus'];
const EU_MATRIX_COLS = ['DE', 'GB', 'FR', 'NL', 'ES', 'IT', 'SE', 'PL'];

export default function EvergreenRadar({ onNotify, onDataChanged }) {
  const [subTab, setSubTab] = useState('metaCross');

  // Mode A: Live Zero-Key 90-Day Anchored Scanner
  const [geo, setGeo] = useState('DE');
  const [category, setCategory] = useState('All');
  const [watchlist, setWatchlist] = useState([]);
  const [newKw, setNewKw] = useState('');
  const [newCat, setNewCat] = useState('Health & Mobility');
  const [newCogs, setNewCogs] = useState(18);
  const [scanning, setScanning] = useState(false);
  const [radarResult, setRadarResult] = useState(null);

  // Mode B & C: Meta EU Ads + Ad Graveyard + Auto-Discovery + Country Gaps
  const [metaStatus, setMetaStatus] = useState({
    env_token_configured: false,
    meta_api_version: 'v27.0',
    reference_keyword: 'water bottle',
  });
  const [metaKw, setMetaKw] = useState('acupressure mat');
  const [metaGeo, setMetaGeo] = useState('DE');
  const [metaMinDays, setMetaMinDays] = useState(30);
  const [includeGraveyard, setIncludeGraveyard] = useState(true);
  const [metaToken, setMetaToken] = useState('');
  const [metaLoading, setMetaLoading] = useState(false);
  const [metaResult, setMetaResult] = useState(null);

  const [error, setError] = useState('');

  useEffect(() => {
    api.listRadarWatchlist().then(setWatchlist).catch(() => {});
    api.getRadarMetaStatus().then(setMetaStatus).catch(() => {});
  }, []);

  async function handleRun90dScan(e) {
    if (e) e.preventDefault();
    setScanning(true);
    setError('');
    try {
      const res = await api.runRadarScan({ geo, category });
      setRadarResult(res);
      onNotify(`Scanned ${res.summary.total_scanned} anchored evergreen items in ${res.target_geo}`);
    } catch (err) {
      setError(err.message);
    } finally {
      setScanning(false);
    }
  }

  async function handleAddWatchlist(e, quickKw) {
    if (e) e.preventDefault();
    const targetKw = (quickKw ?? newKw).trim();
    if (!targetKw) return;
    setError('');
    try {
      await api.addRadarWatchlist({
        keyword: targetKw,
        category: newCat,
        est_cogs: Number(newCogs) || 18,
      });
      const updated = await api.listRadarWatchlist();
      setWatchlist(updated);
      if (!quickKw) setNewKw('');
      onNotify(`Added "${targetKw}" to watchlist`);
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleDeleteWatchlist(id) {
    try {
      await api.deleteRadarWatchlist(id);
      setWatchlist((prev) => prev.filter((w) => w.id !== id));
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleRunMetaApiScan(e) {
    e.preventDefault();
    setMetaLoading(true);
    setError('');
    try {
      const res = await api.runMetaEuScan({
        keyword: metaKw,
        geo: metaGeo,
        access_token: metaToken,
        min_active_days: Number(metaMinDays) || 30,
        limit: 60,
        include_graveyard: includeGraveyard,
      });
      setMetaResult(res);
      onNotify(`Meta EU API (${metaStatus.meta_api_version}) analyzed ${res.summary.total_ads_analyzed} active & graveyard ads`);
    } catch (err) {
      setError(err.message);
    } finally {
      setMetaLoading(false);
    }
  }

  async function handleRunSampleEuAds() {
    setMetaLoading(true);
    setError('');
    try {
      const res = await api.analyzeSampleEuAds(metaGeo, Number(metaMinDays) || 30);
      setMetaResult(res);
      onNotify(
        `Analyzed ${res.summary.total_ads_analyzed} EU ads (${res.summary.veteran_180d_ads} 6m+ veterans, ${res.summary.graveyard_dead_ads} graveyard dead ads)`
      );
    } catch (err) {
      setError(err.message);
    } finally {
      setMetaLoading(false);
    }
  }

  async function handleUploadAdsFile(e) {
    const file = e.target.files?.[0];
    if (!file) return;
    setMetaLoading(true);
    setError('');
    try {
      const res = await api.importAdLibrary(file, metaGeo, Number(metaMinDays) || 30);
      setMetaResult(res);
      onNotify(`Cross-scored ${res.summary.total_ads_analyzed} ads from ${file.name}`);
    } catch (err) {
      setError(err.message);
    } finally {
      setMetaLoading(false);
      e.target.value = '';
    }
  }

  async function promoteToPricing(item) {
    const kwTitle = item.keyword
      .split(' ')
      .map((w) => w.charAt(0).toUpperCase() + w.slice(1))
      .join(' ');
    try {
      await api.createProduct({
        name: `${kwTitle} EU Brand`,
        sub_niche: item.sub_niche || `${kwTitle} (${item.target_geo})`,
        target_geo: item.target_geo,
        cogs: item.est_cogs || 18,
        shipping_buffer: 8,
        marketing_expense: 20,
        supplier_orders: 320,
        supplier_rating: 4.7,
        verified_photos: true,
        evergreen_problem: !item.is_winter_peaking,
        sourcing_stage: 'research',
        notes: `Promoted from Radar v2 (${item.score_display}).`,
      });
      onDataChanged();
      onNotify(`Promoted "${kwTitle}" to Pricing & Sourcing Pipeline`);
    } catch (err) {
      setError(err.message);
    }
  }

  async function publishToStore(item) {
    const kwTitle = item.keyword
      .split(' ')
      .map((w) => w.charAt(0).toUpperCase() + w.slice(1))
      .join(' ');
    try {
      const created = await api.publishStorefront({
        product_name: `${kwTitle} EU Pro`,
        keyword: item.keyword,
        sub_niche: item.sub_niche || `${kwTitle} (${item.target_geo})`,
        target_geo: item.target_geo,
        cogs: item.est_cogs || 18,
        shipping_buffer: 8,
        selling_price: item.eu_economics?.selling_price || item.shavaan_formula_price || 99,
      });
      onNotify(`Sent "${created.product_name}" to Storefront (/store/p/${created.slug}) + Full Launch Kit!`);
    } catch (err) {
      setError(err.message);
    }
  }

  async function promoteBrandToVault(opp, brand) {
    try {
      await api.createCompetitor({
        brand_name: brand.page_name,
        sub_niche: `${opp.keyword} (${opp.target_geo})`,
        target_geo: opp.target_geo,
        website_url: brand.landing_page_url || '',
        ad_library_url: brand.ad_snapshot_url || opp.links?.meta_ad_library_all || '',
        active_days: brand.longest_active_days,
        offer_hook: `${brand.active_ads} active ads · ${brand.veteran_180d_ads} 6m+ veterans · ${brand.eu_total_reach.toLocaleString()} EU reach`,
        market_standard_score: Math.min(95, Math.round(opp.meta_signal_score)),
        original_copy: brand.sample_copy || '',
        notes: `Graveyard: ${opp.graveyard.summary} · ${opp.score_display}`,
      });
      onDataChanged();
      onNotify(`Sent "${brand.page_name}" (${brand.longest_active_days}d) to Competitor 4SB Vault`);
    } catch (err) {
      setError(err.message);
    }
  }

  const statusCls = (label) => {
    if (!label) return 'badge-neutral';
    if (label.includes('REJECTED') || label.includes('Fad') || label.includes('Unproven')) return 'badge-kill';
    if (label.includes('Breakout') || label.includes('Prime') || label.includes('Steady')) return 'badge-scale';
    return 'badge-hold';
  };

  const confCls = (level) => {
    if (!level) return 'badge-neutral';
    if (level.includes('High')) return 'badge-scale';
    if (level.includes('Medium')) return 'badge-info';
    return 'badge-hold';
  };

  return (
    <div className="stack-md">
      <div className="row-wrap" style={{ justifyContent: 'space-between' }}>
        <div className="tabs-bar" style={{ flexWrap: 'wrap' }}>
          <button
            id="tab-radar-meta"
            type="button"
            className={`tab-btn ${subTab === 'metaCross' ? 'active' : ''}`}
            onClick={() => setSubTab('metaCross')}
          >
            Meta EU Ads, Graveyard &amp; Auto-Discovery
          </button>
          <button
            id="tab-radar-gaps"
            type="button"
            className={`tab-btn ${subTab === 'countryGaps' ? 'active' : ''}`}
            onClick={() => setSubTab('countryGaps')}
          >
            EU Country Gap Finder ({metaResult?.country_gaps?.length || 0})
          </button>
          <button
            id="tab-radar-trends"
            type="button"
            className={`tab-btn ${subTab === 'trends90d' ? 'active' : ''}`}
            onClick={() => setSubTab('trends90d')}
          >
            Anchored 90D × 5Y Scanner
          </button>
        </div>

        <span className="rule-chip">
          Meta {metaStatus.meta_api_version || 'v27.0'} · Anchor: &ldquo;{metaStatus.reference_keyword || 'water bottle'}&rdquo;
        </span>
      </div>

      {error && <div className="callout callout-kill">{error}</div>}

      {/* ---------------- TAB 1: META EU ADS + AD GRAVEYARD + AUTO-DISCOVERY ---------------- */}
      {subTab === 'metaCross' && (
        <div className="stack-md">
          <div className="grid-2">
            <section className="panel">
              <div className="panel-header">
                <div>
                  <h2 className="panel-title">Live Meta EU Ad Library API ({metaStatus.meta_api_version || 'v27.0'})</h2>
                  <p className="panel-subtitle">
                    Pulls BOTH <strong>ACTIVE (including 6+ month evergreen veterans)</strong> AND <strong>INACTIVE 1-year Ad Graveyard</strong> commercial EU ads.
                  </p>
                </div>
                <span className={`badge ${metaStatus.env_token_configured ? 'badge-scale' : 'badge-neutral'}`}>
                  <KeyRound size={12} /> {metaStatus.env_token_configured ? 'Env Token Ready' : 'Token Needed for Live'}
                </span>
              </div>

              <form onSubmit={handleRunMetaApiScan} className="stack-sm">
                <div className="form-grid">
                  <div className="field">
                    <label htmlFor="meta-eu-kw">Keyword (or &ldquo;free shipping&rdquo; / &ldquo;30-Tage&rdquo; for Auto-Discovery)</label>
                    <input
                      id="meta-eu-kw"
                      className="input"
                      value={metaKw}
                      onChange={(e) => setMetaKw(e.target.value)}
                    />
                  </div>
                  <div className="field">
                    <label htmlFor="meta-eu-geo">EU DSA Country</label>
                    <select id="meta-eu-geo" className="select" value={metaGeo} onChange={(e) => setMetaGeo(e.target.value)}>
                      {EU_MATRIX_COLS.map((c) => (
                        <option key={c} value={c}>
                          {c}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div className="field">
                    <label htmlFor="meta-min-days">Min Proven Days</label>
                    <input
                      id="meta-min-days"
                      type="number"
                      className="input mono"
                      value={metaMinDays}
                      onChange={(e) => setMetaMinDays(e.target.value)}
                    />
                  </div>
                </div>

                {!metaStatus.env_token_configured && (
                  <div className="field">
                    <label htmlFor="meta-token">Meta Ad Library Token (version configured in Validation &amp; Ops → Settings)</label>
                    <input
                      id="meta-token"
                      type="password"
                      className="input mono"
                      value={metaToken}
                      onChange={(e) => setMetaToken(e.target.value)}
                      placeholder="EAAG... (or set META_AD_LIBRARY_TOKEN)"
                    />
                  </div>
                )}

                <label className="checkbox-row">
                  <input
                    type="checkbox"
                    checked={includeGraveyard}
                    onChange={(e) => setIncludeGraveyard(e.target.checked)}
                  />
                  Include 1-Year Ad Graveyard (INACTIVE dead ads to measure brand survival rate)
                </label>

                <div className="row-wrap">
                  <button id="btn-meta-eu-api" type="submit" className="btn btn-primary" disabled={metaLoading}>
                    <ArrowUpRight size={15} /> {metaLoading ? 'Querying Live Meta API...' : `Run Live Meta EU API (${metaStatus.meta_api_version || 'v27.0'})`}
                  </button>
                </div>
              </form>
            </section>

            <section className="panel">
              <div className="panel-header">
                <div>
                  <h2 className="panel-title">Ad Graveyard &amp; Auto-Discovery Export Analyzer</h2>
                  <p className="panel-subtitle">
                    Upload `.csv`/`.json` (active + inactive ads + landing URLs), or run the upgraded EU benchmark with 6+ month veterans, dead brands, and auto-discovered niches.
                  </p>
                </div>
              </div>

              <div className="upload-zone" style={{ flexDirection: 'column', alignItems: 'flex-start' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                  <FileSpreadsheet size={22} color="var(--brand-emerald)" />
                  <div style={{ fontSize: 12.5, color: 'var(--ink-secondary)' }}>
                    Supports <code>ad_active_status</code> (<code>ACTIVE</code>/<code>INACTIVE</code>), <code>ad_delivery_start_time</code>,{' '}
                    <code>ad_delivery_stop_time</code>, <code>landing_page_url</code>, and <code>eu_total_reach</code>.
                  </div>
                </div>
                <div className="row-wrap" style={{ marginTop: 8 }}>
                  <label className="btn btn-primary" style={{ cursor: 'pointer' }}>
                    <Upload size={14} /> Upload Ad Export (.csv/.json)
                    <input
                      id="input-radar-ads-file"
                      type="file"
                      accept=".csv,.json,text/csv,application/json"
                      style={{ display: 'none' }}
                      onChange={handleUploadAdsFile}
                      disabled={metaLoading}
                    />
                  </label>
                  <button
                    id="btn-sample-eu-ads"
                    type="button"
                    className="btn btn-secondary"
                    onClick={handleRunSampleEuAds}
                    disabled={metaLoading}
                  >
                    <Play size={14} /> {metaLoading ? 'Cross-Scoring...' : 'Run EU Graveyard & Veterans Audit'}
                  </button>
                </div>
              </div>
            </section>
          </div>

          {metaResult && (
            <div className="stack-md">
              <div className="kpi-grid">
                <div className="kpi-card">
                  <div className="kpi-label">Active vs. Graveyard Ads</div>
                  <div className="kpi-value">
                    {metaResult.summary.active_ads}
                    <span style={{ fontSize: 15, color: 'var(--status-kill-fg)' }}> / {metaResult.summary.graveyard_dead_ads} dead</span>
                  </div>
                  <div className="kpi-meta">{metaResult.summary.veteran_180d_ads} evergreen veterans running 6+ months</div>
                </div>
                <div className="kpi-card">
                  <div className="kpi-label">Auto-Discovered Niches</div>
                  <div className="kpi-value" style={{ color: 'var(--brand-emerald)' }}>
                    {metaResult.summary.auto_discovered_count}
                  </div>
                  <div className="kpi-meta">Extracted from landing pages &amp; ad copy (not on watchlist)</div>
                </div>
                <div className="kpi-card">
                  <div className="kpi-label">Hard Stop Rejections</div>
                  <div className="kpi-value" style={{ color: 'var(--status-kill-fg)' }}>
                    {metaResult.summary.hard_stop_rejected_count}
                  </div>
                  <div className="kpi-meta">Rejected on Graveyard collapse, margin, or legal risk</div>
                </div>
                <div className="kpi-card">
                  <div className="kpi-label">EU Country Gaps Found</div>
                  <div className="kpi-value">{metaResult.summary.country_gaps_count}</div>
                  <div className="kpi-meta">
                    Total active reach:{' '}
                    {metaResult.summary.total_eu_reach >= 1000000
                      ? `${(metaResult.summary.total_eu_reach / 1000000).toFixed(2)}M`
                      : `${Math.round(metaResult.summary.total_eu_reach / 1000)}K`}
                  </div>
                </div>
              </div>

              {metaResult.auto_discovered?.length > 0 && (
                <section className="panel">
                  <div className="panel-header" style={{ marginBottom: 12, paddingBottom: 10 }}>
                    <div>
                      <h3 className="panel-title" style={{ display: 'flex', alignItems: 'center', gap: 7 }}>
                        <Sparkles size={16} color="var(--brand-emerald)" /> Auto-Discovered Products (No Watchlist Needed)
                      </h3>
                      <p className="panel-subtitle">Extracted automatically from active EU ad copy &amp; landing page URLs.</p>
                    </div>
                  </div>
                  <div className="grid-2">
                    {metaResult.auto_discovered.map((adItem, i) => (
                      <div
                        key={i}
                        style={{
                          border: '1px solid var(--border-hairline)',
                          borderRadius: 'var(--radius-sm)',
                          padding: '12px 14px',
                          background: '#f5fbf8',
                          display: 'flex',
                          justifyContent: 'space-between',
                          alignItems: 'center',
                          gap: 10,
                        }}
                      >
                        <div>
                          <div style={{ fontWeight: 700, textTransform: 'capitalize' }}>
                            {adItem.keyword} <span className="badge badge-neutral mono">{adItem.target_geo}</span>
                          </div>
                          <div style={{ fontSize: 12, color: 'var(--ink-secondary)', marginTop: 3 }}>
                            Score <strong className="mono">{adItem.composite_score}</strong> ({adItem.confidence_level}) ·{' '}
                            {adItem.longest_active_days}d veteran · {adItem.total_eu_reach.toLocaleString()} reach
                          </div>
                        </div>
                        <button
                          type="button"
                          className="btn btn-primary btn-sm"
                          onClick={() => handleAddWatchlist(null, adItem.keyword)}
                        >
                          <Plus size={13} /> Watchlist
                        </button>
                      </div>
                    ))}
                  </div>
                </section>
              )}

              <section className="panel">
                <div className="panel-header">
                  <div>
                    <h2 className="panel-title">Ranked Opportunities — Confidence Grades, Ad Graveyard &amp; Hard Stops</h2>
                    <p className="panel-subtitle">
                      Longevity alone isn&apos;t profit: requires fresh creative launches, multi-country scaling, healthy survivorship, EU VAT+€3 duty margin, and compliance clearance.
                    </p>
                  </div>
                </div>

                <div className="stack-md">
                  {metaResult.items.map((opp, idx) => (
                    <div
                      key={`${opp.keyword}-${idx}`}
                      style={{
                        border: opp.hard_stop_rejected ? '1px solid #e7b9b5' : '1px solid var(--border-hairline)',
                        borderRadius: 'var(--radius-sm)',
                        padding: '16px 18px',
                        background: opp.hard_stop_rejected ? '#fdf7f6' : '#fcfbf8',
                      }}
                    >
                      <div className="row-wrap" style={{ justifyContent: 'space-between', marginBottom: 10 }}>
                        <div>
                          <div className="row-wrap" style={{ gap: 7 }}>
                            <strong style={{ fontSize: 16, textTransform: 'capitalize' }}>{opp.keyword}</strong>
                            {opp.is_new_discovery && <span className="badge badge-scale">Auto-Discovered</span>}
                            <span className="badge badge-neutral mono">{opp.target_geo}</span>
                            <span className={`badge ${statusCls(opp.verdict)}`}>{opp.verdict}</span>
                            <span className={`badge mono ${confCls(opp.confidence?.level)}`}>{opp.score_display}</span>
                          </div>

                          <div className="row-wrap" style={{ gap: 8, marginTop: 7 }}>
                            <span className={`badge ${opp.graveyard.warning ? 'badge-kill' : 'badge-neutral'}`}>
                              <Skull size={12} /> Graveyard: {opp.graveyard.summary}
                            </span>
                            <span className={`badge ${opp.has_fresh_creatives ? 'badge-scale' : 'badge-hold'}`}>
                              {opp.has_fresh_creatives ? 'Fresh <30d Creatives Active' : 'No Fresh Creative Launches'}
                            </span>
                            <span className="badge badge-info mono">
                              {opp.active_countries.length} EU Market{opp.active_countries.length !== 1 ? 's' : ''}:{' '}
                              {opp.active_countries.join(', ') || opp.target_geo}
                            </span>
                            <span className="badge badge-neutral mono">
                              EU Max CPA {opp.eu_economics.currency_symbol}
                              {opp.eu_economics.max_cpa} (BE {opp.eu_economics.breakeven_roas}x)
                            </span>
                            <span className={`badge ${opp.compliance.risk_level === 'high' || opp.compliance.risk_level === 'critical' ? 'badge-kill' : 'badge-neutral'}`}>
                              <ShieldAlert size={12} /> {opp.compliance.gate_status}
                            </span>
                          </div>

                          {opp.hard_stop_reasons?.length > 0 && (
                            <div className="callout callout-kill" style={{ marginTop: 10, padding: '8px 12px', fontSize: 12.5 }}>
                              {opp.hard_stop_reasons.join(' · ')}
                            </div>
                          )}
                          {opp.seasonal_warning && (
                            <div className="callout callout-warn" style={{ marginTop: 8, padding: '8px 12px', fontSize: 12.5 }}>
                              {opp.seasonal_warning}
                            </div>
                          )}
                          {opp.confidence?.reasons?.length > 0 && (
                            <div style={{ fontSize: 11.5, color: 'var(--ink-muted)', marginTop: 6 }}>
                              Confidence caveats: {opp.confidence.reasons.join(' · ')}
                            </div>
                          )}
                        </div>

                        <div className="row-wrap" style={{ gap: 8 }}>
                          <a
                            href={opp.links.meta_ad_library_all}
                            target="_blank"
                            rel="noreferrer"
                            className="btn btn-secondary btn-sm"
                          >
                            All EU Ads <ExternalLink size={12} />
                          </a>
                          {!opp.hard_stop_rejected && (
                            <>
                              <button
                                type="button"
                                className="btn btn-secondary btn-sm"
                                onClick={() => promoteToPricing({ ...opp, est_cogs: 18 })}
                              >
                                <Plus size={13} /> Pipeline
                              </button>
                              <button
                                type="button"
                                className="btn btn-primary btn-sm"
                                onClick={() => publishToStore({ ...opp, est_cogs: 18 })}
                              >
                                To Store
                              </button>
                            </>
                          )}
                        </div>
                      </div>

                      <div className="table-wrap" style={{ borderTop: '1px solid var(--border-hairline)', paddingTop: 10 }}>
                        <table className="data-table">
                          <thead>
                            <tr>
                              <th>Advertiser</th>
                              <th>Status</th>
                              <th className="num">Active / Dead</th>
                              <th className="num">6m+ Vet / Fresh</th>
                              <th className="num">Longest</th>
                              <th className="num">EU Reach</th>
                              <th>Markets</th>
                              <th />
                            </tr>
                          </thead>
                          <tbody>
                            {opp.brands.slice(0, 6).map((b, bi) => (
                              <tr key={bi}>
                                <td>
                                  <strong>{b.page_name}</strong>
                                  {b.is_stale_unproven && (
                                    <span className="badge badge-hold" style={{ marginLeft: 6 }}>
                                      Stale
                                    </span>
                                  )}
                                </td>
                                <td>
                                  <span className={`badge ${b.status === 'ACTIVE' ? (b.is_scaling ? 'badge-scale' : 'badge-info') : 'badge-kill'}`}>
                                    {b.status === 'ACTIVE' ? (b.is_scaling ? 'SCALING' : 'ACTIVE') : 'QUIT'}
                                  </span>
                                </td>
                                <td className="num">
                                  {b.active_ads} / {b.dead_ads}
                                </td>
                                <td className="num">
                                  {b.veteran_180d_ads} / {b.fresh_creatives_30d}
                                </td>
                                <td className="num">{b.longest_active_days}d</td>
                                <td className="num">{b.eu_total_reach.toLocaleString()}</td>
                                <td className="mono" style={{ fontSize: 11.5 }}>
                                  {b.countries.join(', ') || '—'}
                                </td>
                                <td className="num">
                                  {b.status === 'ACTIVE' && (
                                    <button
                                      type="button"
                                      className="btn btn-secondary btn-sm"
                                      onClick={() => promoteBrandToVault(opp, b)}
                                    >
                                      <Send size={12} /> Vault
                                    </button>
                                  )}
                                </td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    </div>
                  ))}
                </div>
              </section>
            </div>
          )}
        </div>
      )}

      {/* ---------------- TAB 2: EU COUNTRY GAP FINDER (#12) ---------------- */}
      {subTab === 'countryGaps' && (
        <section className="panel">
          <div className="panel-header">
            <div>
              <h2 className="panel-title" style={{ display: 'flex', alignItems: 'center', gap: 7 }}>
                <Globe2 size={18} color="var(--brand-emerald)" /> EU Country Gap Finder (Cross-Market Arbitrage)
              </h2>
              <p className="panel-subtitle">
                Spots evergreen products scaling heavily in Germany/UK/Netherlands with 0–1 advertisers in Poland, Italy, Spain, or Sweden.
              </p>
            </div>
            {!metaResult && (
              <button type="button" className="btn btn-primary btn-sm" onClick={handleRunSampleEuAds} disabled={metaLoading}>
                <Play size={13} /> Load Sample EU Matrix
              </button>
            )}
          </div>

          {!metaResult?.country_gaps?.length ? (
            <div className="empty-state">
              Run an EU Meta Ads scan or Sample Audit first to populate the cross-country EU arbitrage matrix.
            </div>
          ) : (
            <div className="stack-md">
              {metaResult.country_gaps.map((gap, idx) => (
                <div
                  key={idx}
                  style={{
                    border: '1px solid var(--border-hairline)',
                    borderRadius: 'var(--radius-sm)',
                    padding: 16,
                    background: '#fcfbf8',
                  }}
                >
                  <div className="row-wrap" style={{ justifyContent: 'space-between', marginBottom: 10 }}>
                    <div>
                      <strong style={{ fontSize: 15, textTransform: 'capitalize' }}>{gap.keyword}</strong>{' '}
                      <span className="badge badge-scale mono">{gap.composite_score} · {gap.confidence_level}</span>
                      <div style={{ fontSize: 12.5, color: 'var(--ink-secondary)', marginTop: 4 }}>
                        <strong>Scaling in:</strong> {gap.scaling_in}
                      </div>
                    </div>
                    <div className="row-wrap" style={{ gap: 6 }}>
                      {gap.open_links.map((ol) => (
                        <a
                          key={ol.country}
                          href={ol.ad_library_url}
                          target="_blank"
                          rel="noreferrer"
                          className="btn btn-secondary btn-sm"
                        >
                          Open Gap: {ol.country} ({ol.active_brands}) <ExternalLink size={11} />
                        </a>
                      ))}
                    </div>
                  </div>

                  <div className="table-wrap">
                    <table className="data-table">
                      <thead>
                        <tr>
                          {EU_MATRIX_COLS.map((c) => (
                            <th key={c} className="num">
                              {c}
                            </th>
                          ))}
                        </tr>
                      </thead>
                      <tbody>
                        <tr>
                          {EU_MATRIX_COLS.map((c) => {
                            const cell = gap.matrix[c] || { active_brands: 0, eu_reach: 0 };
                            const isOpen = cell.active_brands === 0;
                            return (
                              <td key={c} className="num">
                                <span className={`badge ${isOpen ? 'badge-scale' : 'badge-neutral'}`}>
                                  {isOpen ? '0 · OPEN' : `${cell.active_brands} (${Math.round(cell.eu_reach / 1000)}K)`}
                                </span>
                              </td>
                            );
                          })}
                        </tr>
                      </tbody>
                    </table>
                  </div>
                </div>
              ))}
            </div>
          )}
        </section>
      )}

      {/* ---------------- TAB 3: ANCHORED 90-DAY x 5-YEAR SCANNER ---------------- */}
      {subTab === 'trends90d' && (
        <div className="stack-md">
          <section className="panel">
            <div className="panel-header">
              <div>
                <h2 className="panel-title">Fixed-Anchor 90D × 5Y Evergreen Scanner</h2>
                <p className="panel-subtitle">
                  Scores every watchlist product against fixed anchor <strong>&ldquo;{metaStatus.reference_keyword || 'water bottle'}&rdquo;</strong>, flags winter-peaking items (e.g. weighted blankets), and applies EU VAT + €3 duty + MDR gates.
                </p>
              </div>
            </div>

            <form onSubmit={handleRun90dScan} className="form-grid" style={{ alignItems: 'end' }}>
              <div className="field">
                <label htmlFor="radar-geo">Target Market</label>
                <select id="radar-geo" className="select" value={geo} onChange={(e) => setGeo(e.target.value)}>
                  <option value="DE">DE · Germany (19% VAT + €3 Duty)</option>
                  <option value="FR">FR · France (20% VAT + €3 Duty)</option>
                  <option value="NL">NL · Netherlands (21% VAT + €3 Duty)</option>
                  <option value="PL">PL · Poland (23% VAT + €3 Duty)</option>
                  <option value="IT">IT · Italy (22% VAT + €3 Duty)</option>
                  <option value="ES">ES · Spain (21% VAT + €3 Duty)</option>
                  <option value="SE">SE · Sweden (25% VAT + €3 Duty)</option>
                  <option value="GB">GB · United Kingdom (20% VAT)</option>
                  <option value="US">US · United States</option>
                </select>
              </div>
              <div className="field">
                <label htmlFor="radar-cat">Category</label>
                <select id="radar-cat" className="select" value={category} onChange={(e) => setCategory(e.target.value)}>
                  {CATEGORIES.map((c) => (
                    <option key={c} value={c}>
                      {c}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <button id="btn-run-90d-radar" type="submit" className="btn btn-primary" style={{ width: '100%' }} disabled={scanning}>
                  <Radar size={15} /> {scanning ? 'Scanning Anchored Signals...' : 'Run Anchored 90D Scan'}
                </button>
              </div>
            </form>

            {radarResult && (
              <div className="stack-md" style={{ marginTop: 20 }}>
                <div className="kpi-grid">
                  <div className="kpi-card">
                    <div className="kpi-label">Anchored Watchlist</div>
                    <div className="kpi-value">{radarResult.summary.total_scanned}</div>
                    <div className="kpi-meta">Anchor: &ldquo;{radarResult.reference_keyword}&rdquo; ({radarResult.target_geo})</div>
                  </div>
                  <div className="kpi-card">
                    <div className="kpi-label">Clean Evergreen Winners</div>
                    <div className="kpi-value" style={{ color: 'var(--status-scale-fg)' }}>
                      {radarResult.summary.breakout_count + radarResult.summary.steady_count}
                    </div>
                    <div className="kpi-meta">Passed EU margin, seasonality &amp; MDR gates</div>
                  </div>
                  <div className="kpi-card">
                    <div className="kpi-label">Seasonal / Winter Flags</div>
                    <div className="kpi-value" style={{ color: 'var(--status-hold-fg)' }}>
                      {radarResult.summary.seasonal_flagged_count}
                    </div>
                    <div className="kpi-meta">Judged vs. exact same months last year</div>
                  </div>
                  <div className="kpi-card">
                    <div className="kpi-label">Hard Stop / MDR Hold</div>
                    <div className="kpi-value" style={{ color: 'var(--status-kill-fg)' }}>
                      {radarResult.summary.hard_stop_or_compliance_count}
                    </div>
                    <div className="kpi-meta">Margin / legal / medical-device gates</div>
                  </div>
                </div>

                <div className="table-wrap">
                  <table className="data-table">
                    <thead>
                      <tr>
                        <th>Product</th>
                        <th>Verdict &amp; Season</th>
                        <th className="num">Score · Confidence</th>
                        <th className="num">Same-Yr YoY</th>
                        <th className="num">EU Max CPA</th>
                        <th>12m</th>
                        <th>Actions</th>
                      </tr>
                    </thead>
                    <tbody>
                      {radarResult.items.map((item) => (
                        <tr key={item.keyword}>
                          <td>
                            <div style={{ fontWeight: 600, textTransform: 'capitalize' }}>{item.keyword}</div>
                            <div style={{ fontSize: 11, color: 'var(--ink-muted)' }}>{item.compliance_gate}</div>
                          </td>
                          <td>
                            <span className={`badge ${statusCls(item.classification)}`}>{item.classification}</span>
                            <div style={{ fontSize: 11, color: 'var(--ink-muted)', marginTop: 3 }}>{item.peak_season}</div>
                          </td>
                          <td className="num">
                            <span className={`badge mono ${confCls(item.confidence?.level)}`}>{item.score_display}</span>
                          </td>
                          <td
                            className="num"
                            style={{
                              color: item.yoy_90d_pct >= 0 ? 'var(--status-scale-fg)' : 'var(--status-kill-fg)',
                              fontWeight: 600,
                            }}
                          >
                            {item.yoy_90d_pct >= 0 ? '+' : ''}
                            {item.yoy_90d_pct}%
                          </td>
                          <td className="num">
                            €{item.true_eu_max_cpa}
                            <div style={{ fontSize: 10.5, color: 'var(--ink-muted)' }}>BE {item.true_eu_breakeven_roas}x</div>
                          </td>
                          <td>
                            <Sparkline values={item.sparkline_12m} />
                          </td>
                          <td>
                            <div className="row-wrap" style={{ gap: 6 }}>
                              <a href={item.links.meta_ad_library_all} target="_blank" rel="noreferrer" className="btn btn-secondary btn-sm">
                                Meta Ads <ExternalLink size={11} />
                              </a>
                              {!item.hard_stop_rejected && (
                                <button type="button" className="btn btn-primary btn-sm" onClick={() => promoteToPricing(item)}>
                                  + Pipe
                                </button>
                              )}
                            </div>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}
          </section>

          <section className="panel">
            <div className="panel-header">
              <div>
                <h2 className="panel-title">Customizable Watchlist ({watchlist.length})</h2>
              </div>
            </div>
            <form onSubmit={(e) => handleAddWatchlist(e)} className="form-grid" style={{ alignItems: 'end', marginBottom: 14 }}>
              <div className="field" style={{ gridColumn: 'span 2' }}>
                <label htmlFor="wl-kw">Add Keyword</label>
                <input id="wl-kw" className="input" value={newKw} onChange={(e) => setNewKw(e.target.value)} placeholder="e.g., silk pillowcase" />
              </div>
              <div className="field">
                <label htmlFor="wl-cat">Category</label>
                <select id="wl-cat" className="select" value={newCat} onChange={(e) => setNewCat(e.target.value)}>
                  {CATEGORIES.filter((c) => c !== 'All').map((c) => (
                    <option key={c} value={c}>
                      {c}
                    </option>
                  ))}
                </select>
              </div>
              <div className="field">
                <label htmlFor="wl-cogs">Est. COGS (€)</label>
                <input id="wl-cogs" type="number" className="input mono" value={newCogs} onChange={(e) => setNewCogs(e.target.value)} />
              </div>
              <button id="btn-add-wl" type="submit" className="btn btn-secondary">
                <Plus size={14} /> Add
              </button>
            </form>
            <div className="row-wrap" style={{ gap: 8 }}>
              {watchlist.map((item) => (
                <div
                  key={item.id}
                  style={{
                    display: 'inline-flex',
                    alignItems: 'center',
                    gap: 8,
                    border: '1px solid var(--border-hairline)',
                    borderRadius: 'var(--radius-sm)',
                    padding: '6px 10px',
                    background: '#faf8f4',
                    fontSize: 12.5,
                  }}
                >
                  <strong style={{ textTransform: 'capitalize' }}>{item.keyword}</strong>
                  <span className="mono" style={{ fontSize: 11.5, color: 'var(--brand-emerald)' }}>
                    €{item.est_cogs}
                  </span>
                  <button type="button" className="btn btn-ghost btn-sm" style={{ padding: 2 }} onClick={() => handleDeleteWatchlist(item.id)}>
                    <Trash2 size={12} />
                  </button>
                </div>
              ))}
            </div>
          </section>
        </div>
      )}
    </div>
  );
}
