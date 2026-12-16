import React, { useEffect, useState } from 'react';
import {
  Bell,
  Clock,
  Copy,
  ExternalLink,
  MessageSquareWarning,
  Plus,
  RefreshCw,
  Settings,
  ShieldAlert,
  Sliders,
  Trash2,
} from 'lucide-react';
import { api } from '../api';

export default function IntelligenceSuite({ onNotify, onDataChanged }) {
  const [subTab, setSubTab] = useState('digest');
  const [error, setError] = useState('');

  // Weekly Top 3 Digest (#18)
  const [digestGeo, setDigestGeo] = useState('DE');
  const [digestLoading, setDigestLoading] = useState(false);
  const [digest, setDigest] = useState(null);

  // Complaint Miner (#13)
  const [compKw, setCompKw] = useState('acupressure mat');
  const [pastedReviews, setPastedReviews] = useState(
    'Spikes felt cheap and plastic smelled strongly of chemicals out of the box.\nFoam flattened after 3 weeks of daily use and the cover was impossible to wash.\nTook 3 weeks to arrive from China and they refused an EU return.'
  );
  const [compLoading, setCompLoading] = useState(false);
  const [compResult, setCompResult] = useState(null);

  // Kill Test Card (#15)
  const [kcForm, setKcForm] = useState({
    keyword: 'acupressure mat',
    target_geo: 'DE',
    cogs: 22,
    shipping_buffer: 8,
    selling_price: 100,
    return_rate_pct: 8,
  });
  const [killCard, setKillCard] = useState(null);
  const [kcLoading, setKcLoading] = useState(false);

  // Time Machine (#17)
  const [tmGeo, setTmGeo] = useState('DE');
  const [tmLoading, setTmLoading] = useState(false);
  const [tmResult, setTmResult] = useState(null);

  // Learning Loop (#16) & Centralized Settings (#1, #3)
  const [learningData, setLearningData] = useState(null);
  const [outcomeForm, setOutcomeForm] = useState({
    product_name: 'SpinaWell Organic Mat',
    keyword: 'acupressure mat',
    target_geo: 'DE',
    predicted_meta_signal: 84,
    predicted_evergreen_floor: 79,
    predicted_momentum_90d: 68,
    predicted_survivorship: 80,
    ad_spend: 260,
    revenue: 780,
    orders: 8,
    outcome: 'winner',
    failure_reason: '',
  });
  const [settings, setSettings] = useState(null);
  const [settingsForm, setSettingsForm] = useState({
    meta_api_version: 'v27.0',
    reference_keyword: 'water bottle',
    default_return_rate_pct: 8,
    eu_parcel_duty_eur: 3,
  });

  useEffect(() => {
    api.listWeeklyDigests().then((list) => {
      if (list.length > 0) setDigest(list[0]);
    }).catch(() => {});
    loadLearningAndSettings();
  }, []);

  async function loadLearningAndSettings() {
    try {
      const [ld, st] = await Promise.all([api.getLearningOutcomes(), api.getSettings()]);
      setLearningData(ld);
      setSettings(st);
      setSettingsForm({
        meta_api_version: st.meta_api_version,
        reference_keyword: st.reference_keyword,
        default_return_rate_pct: st.default_return_rate_pct,
        eu_parcel_duty_eur: st.eu_parcel_duty_eur,
      });
    } catch {
      // ignore
    }
  }

  async function handleGenerateDigest() {
    setDigestLoading(true);
    setError('');
    try {
      const res = await api.generateWeeklyDigest({ target_geo: digestGeo, include_time_machine: false });
      setDigest(res);
      onNotify(`Generated Weekly Top 3 Alert (${res.week_label})`);
    } catch (err) {
      setError(err.message);
    } finally {
      setDigestLoading(false);
    }
  }

  async function handleMineComplaints(e) {
    e.preventDefault();
    setCompLoading(true);
    setError('');
    try {
      const res = await api.mineComplaints({
        keyword: compKw,
        pasted_reviews: pastedReviews,
        include_live_search: true,
      });
      setCompResult(res);
      onNotify(`Mined ${res.total_reviews_scanned} complaints for "${compKw}"`);
    } catch (err) {
      setError(err.message);
    } finally {
      setCompLoading(false);
    }
  }

  async function handleBuildKillCard(e) {
    e.preventDefault();
    setKcLoading(true);
    setError('');
    try {
      const res = await api.generateKillCard({
        keyword: kcForm.keyword,
        target_geo: kcForm.target_geo,
        cogs: Number(kcForm.cogs),
        shipping_buffer: Number(kcForm.shipping_buffer),
        selling_price: kcForm.selling_price ? Number(kcForm.selling_price) : null,
        return_rate_pct: Number(kcForm.return_rate_pct),
        complaint_hooks: compResult?.recommended_ad_hooks || null,
      });
      setKillCard(res);
      onNotify(`Generated Kill Test Card for "${kcForm.keyword}"`);
    } catch (err) {
      setError(err.message);
    } finally {
      setKcLoading(false);
    }
  }

  async function handleRunTimeMachine() {
    setTmLoading(true);
    setError('');
    try {
      const res = await api.runTimeMachine({ geo: tmGeo, months_back: 6 });
      setTmResult(res);
      onNotify(`Time Machine verified ${res.summary.total_evaluated} products (${res.summary.hit_rate_pct}% hit rate)`);
    } catch (err) {
      setError(err.message);
    } finally {
      setTmLoading(false);
    }
  }

  async function handleLogOutcome(e) {
    e.preventDefault();
    setError('');
    try {
      await api.logLearningOutcome({
        ...outcomeForm,
        predicted_meta_signal: Number(outcomeForm.predicted_meta_signal),
        predicted_evergreen_floor: Number(outcomeForm.predicted_evergreen_floor),
        predicted_momentum_90d: Number(outcomeForm.predicted_momentum_90d),
        predicted_survivorship: Number(outcomeForm.predicted_survivorship),
        ad_spend: Number(outcomeForm.ad_spend),
        revenue: Number(outcomeForm.revenue),
        orders: Number(outcomeForm.orders),
      });
      await loadLearningAndSettings();
      onNotify('Logged real test outcome to Learning Loop');
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleDeleteOutcome(id) {
    try {
      await api.deleteLearningOutcome(id);
      await loadLearningAndSettings();
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleApplyWeights() {
    try {
      await api.applyCalibratedWeights();
      await loadLearningAndSettings();
      onDataChanged();
      onNotify('Applied empirically calibrated scoring weights');
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleSaveSettings(e) {
    e.preventDefault();
    setError('');
    try {
      const updated = await api.patchSettings({
        meta_api_version: settingsForm.meta_api_version,
        reference_keyword: settingsForm.reference_keyword,
        default_return_rate_pct: Number(settingsForm.default_return_rate_pct),
        eu_parcel_duty_eur: Number(settingsForm.eu_parcel_duty_eur),
      });
      setSettings(updated);
      onDataChanged();
      onNotify(`Saved centralized settings (Meta ${updated.meta_api_version}, Anchor: "${updated.reference_keyword}")`);
    } catch (err) {
      setError(err.message);
    }
  }

  function copyText(text, label) {
    if (navigator.clipboard) {
      navigator.clipboard.writeText(text);
      onNotify(`Copied ${label} to clipboard`);
    }
  }

  return (
    <div className="stack-md">
      <div className="row-wrap">
        <div className="tabs-bar" style={{ flexWrap: 'wrap' }}>
          <button
            id="tab-ops-digest"
            type="button"
            className={`tab-btn ${subTab === 'digest' ? 'active' : ''}`}
            onClick={() => setSubTab('digest')}
          >
            Weekly Top 3 Alert
          </button>
          <button
            id="tab-ops-complaints"
            type="button"
            className={`tab-btn ${subTab === 'complaints' ? 'active' : ''}`}
            onClick={() => setSubTab('complaints')}
          >
            Complaint Miner
          </button>
          <button
            id="tab-ops-killcard"
            type="button"
            className={`tab-btn ${subTab === 'killcard' ? 'active' : ''}`}
            onClick={() => setSubTab('killcard')}
          >
            Kill Test Card
          </button>
          <button
            id="tab-ops-timemachine"
            type="button"
            className={`tab-btn ${subTab === 'timemachine' ? 'active' : ''}`}
            onClick={() => setSubTab('timemachine')}
          >
            6-Month Time Machine
          </button>
          <button
            id="tab-ops-learning"
            type="button"
            className={`tab-btn ${subTab === 'learning' ? 'active' : ''}`}
            onClick={() => setSubTab('learning')}
          >
            Learning Loop &amp; Settings
          </button>
        </div>
      </div>

      {error && <div className="callout callout-kill">{error}</div>}

      {/* ---------------- 1. WEEKLY TOP 3 ALERT (#18) ---------------- */}
      {subTab === 'digest' && (
        <section className="panel">
          <div className="panel-header">
            <div>
              <h2 className="panel-title">Weekly Top 3 Intelligence Alert</h2>
              <p className="panel-subtitle">
                Auto-compiles what rose (passing EU margin &amp; compliance Hard Stops), what died in the Ad Graveyard, and your top 3 moves this week.
              </p>
            </div>
            <div className="row-wrap" style={{ gap: 8 }}>
              <select
                className="select"
                style={{ width: 90, padding: '6px 8px' }}
                value={digestGeo}
                onChange={(e) => setDigestGeo(e.target.value)}
              >
                {['DE', 'GB', 'FR', 'NL', 'ES', 'IT', 'PL', 'SE'].map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>
              <button
                id="btn-generate-digest"
                type="button"
                className="btn btn-primary btn-sm"
                onClick={handleGenerateDigest}
                disabled={digestLoading}
              >
                <Bell size={14} /> {digestLoading ? 'Compiling Alert...' : 'Generate Weekly Top 3'}
              </button>
              {digest && (
                <button
                  type="button"
                  className="btn btn-secondary btn-sm"
                  onClick={() => copyText(digest.markdown_text, 'Weekly Top 3 Markdown')}
                >
                  <Copy size={13} /> Copy Markdown
                </button>
              )}
            </div>
          </div>

          {!digest ? (
            <div className="empty-state">Click &ldquo;Generate Weekly Top 3&rdquo; to compile this week&apos;s winners, graveyard casualties, and action plan.</div>
          ) : (
            <div className="stack-md">
              <div className="grid-2">
                <div style={{ border: '1px solid var(--border-hairline)', borderRadius: 'var(--radius-sm)', padding: 16, background: '#f5fbf8' }}>
                  <h3 style={{ margin: '0 0 10px', fontSize: 15, color: 'var(--status-scale-fg)' }}>
                    Top 3 Rising Evergreen Winners ({digest.week_label})
                  </h3>
                  {digest.top_rising.map((r, i) => (
                    <div key={i} className="split-list-item">
                      <div>
                        <div style={{ fontWeight: 700, textTransform: 'capitalize' }}>
                          {i + 1}. {r.keyword} ({r.target_geo}) — <span className="mono">{r.score_display}</span>
                        </div>
                        <div style={{ fontSize: 12.5, color: 'var(--ink-secondary)', marginTop: 3 }}>{r.why}</div>
                        <div style={{ marginTop: 5 }}>
                          <span className="badge badge-info">{r.compliance_gate}</span>
                        </div>
                      </div>
                    </div>
                  ))}
                </div>

                <div style={{ border: '1px solid var(--border-hairline)', borderRadius: 'var(--radius-sm)', padding: 16, background: '#fdf6f5' }}>
                  <h3 style={{ margin: '0 0 10px', fontSize: 15, color: 'var(--status-kill-fg)' }}>
                    Top 3 Graveyard / Died &amp; Rejected Signals
                  </h3>
                  {digest.top_died_or_rejected.map((d, i) => (
                    <div key={i} className="split-list-item">
                      <div>
                        <div style={{ fontWeight: 700, textTransform: 'capitalize' }}>
                          {i + 1}. {d.keyword} ({d.target_geo}) — <span className="badge badge-kill">{d.status}</span>
                        </div>
                        <div style={{ fontSize: 12.5, color: '#7c1c15', marginTop: 4 }}>{d.why}</div>
                      </div>
                    </div>
                  ))}
                </div>
              </div>

              <div className="callout">
                <strong>Top 3 Actions This Week:</strong>
                <ol style={{ margin: '6px 0 0 18px', padding: 0 }}>
                  {digest.next_actions.map((a, i) => (
                    <li key={i} style={{ marginBottom: 4 }}>
                      {a}
                    </li>
                  ))}
                </ol>
              </div>
            </div>
          )}
        </section>
      )}

      {/* ---------------- 2. COMPLAINT MINER (#13) ---------------- */}
      {subTab === 'complaints' && (
        <section className="panel">
          <div className="panel-header">
            <div>
              <h2 className="panel-title">Competitor Complaint Miner (Bad Reviews → Factory Fixes &amp; Ad Angles)</h2>
              <p className="panel-subtitle">
                Paste 1★–3★ reviews from Trustpilot/Amazon and combine with live buyer complaint threads to generate your Supply Handlers factory brief and 3 ad hooks.
              </p>
            </div>
          </div>

          <form onSubmit={handleMineComplaints} className="stack-sm">
            <div className="form-grid">
              <div className="field">
                <label htmlFor="cm-kw">Product Keyword</label>
                <input id="cm-kw" className="input" value={compKw} onChange={(e) => setCompKw(e.target.value)} />
              </div>
              <div style={{ alignSelf: 'end' }}>
                <button id="btn-mine-complaints" type="submit" className="btn btn-primary" disabled={compLoading}>
                  <MessageSquareWarning size={15} /> {compLoading ? 'Mining Complaints...' : 'Mine Complaints & Build Fixes'}
                </button>
              </div>
            </div>
            <div className="field">
              <label htmlFor="cm-reviews">Paste Competitor 1★–3★ Reviews (one per line)</label>
              <textarea
                id="cm-reviews"
                className="textarea"
                value={pastedReviews}
                onChange={(e) => setPastedReviews(e.target.value)}
              />
            </div>
          </form>

          {compResult && (
            <div className="stack-md" style={{ marginTop: 18 }}>
              <div className="callout callout-good">
                <strong>3 Complaint-Backed Ad Hooks ({compResult.total_reviews_scanned} sources analyzed):</strong>
                <ul style={{ margin: '6px 0 0 18px', padding: 0 }}>
                  {compResult.recommended_ad_hooks.map((h, i) => (
                    <li key={i} style={{ marginBottom: 4 }}>
                      {h}
                    </li>
                  ))}
                </ul>
              </div>

              <div className="grid-2">
                {compResult.clusters.map((cl) => (
                  <div
                    key={cl.id}
                    style={{
                      border: '1px solid var(--border-hairline)',
                      borderRadius: 'var(--radius-sm)',
                      padding: 15,
                      background: '#fcfbf8',
                    }}
                  >
                    <div className="row-wrap" style={{ justifyContent: 'space-between', marginBottom: 8 }}>
                      <strong>{cl.theme}</strong>
                      <span className="badge badge-hold mono">{cl.mentions} mentions</span>
                    </div>
                    <div style={{ fontSize: 12.5, marginBottom: 6 }}>
                      <strong>Factory Spec Upgrade:</strong> {cl.factory_improvement}
                    </div>
                    <div style={{ fontSize: 12.5, color: 'var(--brand-emerald)' }}>
                      <strong>Direct Ad Angle:</strong> {cl.ad_angle}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </section>
      )}

      {/* ---------------- 3. KILL TEST CARD (#15) ---------------- */}
      {subTab === 'killcard' && (
        <section className="panel">
          <div className="panel-header">
            <div>
              <h2 className="panel-title">4SB Kill Test Card Generator</h2>
              <p className="panel-subtitle">
                Every candidate gets an exact 4-day test cap, true EU break-even CPA (after VAT, €3 parcel duty, fees &amp; returns), 3 ad hooks, and hard stop rules.
              </p>
            </div>
          </div>

          <form onSubmit={handleBuildKillCard} className="form-grid" style={{ alignItems: 'end' }}>
            <div className="field">
              <label>Product Keyword</label>
              <input className="input" value={kcForm.keyword} onChange={(e) => setKcForm({ ...kcForm, keyword: e.target.value })} />
            </div>
            <div className="field">
              <label>Target Market</label>
              <select className="select" value={kcForm.target_geo} onChange={(e) => setKcForm({ ...kcForm, target_geo: e.target.value })}>
                {['DE', 'FR', 'NL', 'ES', 'IT', 'PL', 'SE', 'GB', 'US'].map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>
            </div>
            <div className="field">
              <label>Gross Price</label>
              <input type="number" className="input mono" value={kcForm.selling_price} onChange={(e) => setKcForm({ ...kcForm, selling_price: e.target.value })} />
            </div>
            <div className="field">
              <label>COGS</label>
              <input type="number" className="input mono" value={kcForm.cogs} onChange={(e) => setKcForm({ ...kcForm, cogs: e.target.value })} />
            </div>
            <div className="field">
              <label>Shipping</label>
              <input type="number" className="input mono" value={kcForm.shipping_buffer} onChange={(e) => setKcForm({ ...kcForm, shipping_buffer: e.target.value })} />
            </div>
            <button id="btn-build-killcard" type="submit" className="btn btn-primary" disabled={kcLoading}>
              <ShieldAlert size={15} /> {kcLoading ? 'Building...' : 'Generate Kill Card'}
            </button>
          </form>

          {killCard && (
            <div className="stack-md" style={{ marginTop: 20 }}>
              {killCard.launch_blocked && (
                <div className="callout callout-kill">
                  <strong>LAUNCH BLOCKED — HARD STOP:</strong> {killCard.hard_stop_reasons.join(' · ')}
                </div>
              )}
              {killCard.compliance_warnings?.length > 0 && (
                <div className="callout callout-warn">
                  <strong>EU Compliance Gate ({killCard.compliance_gate}):</strong> {killCard.compliance_warnings.join(' · ')}
                </div>
              )}

              <div className="kpi-grid">
                <div className="kpi-card">
                  <div className="kpi-label">4-Day Test Budget Cap</div>
                  <div className="kpi-value">
                    {killCard.currency_symbol}
                    {killCard.budget_plan.total_test_cap}
                  </div>
                  <div className="kpi-meta">{killCard.budget_plan.daily_abo_budget}/day ABO × 4 days</div>
                </div>
                <div className="kpi-card">
                  <div className="kpi-label">True EU Break-Even CPA</div>
                  <div className="kpi-value">
                    {killCard.currency_symbol}
                    {killCard.unit_economics.true_breakeven_cpa}
                  </div>
                  <div className="kpi-meta">
                    After {killCard.unit_economics.vat_rate_pct}% VAT, {killCard.currency_symbol}
                    {killCard.unit_economics.eu_parcel_duty} duty &amp; returns
                  </div>
                </div>
                <div className="kpi-card">
                  <div className="kpi-label">True Break-Even ROAS</div>
                  <div className="kpi-value">{killCard.unit_economics.true_breakeven_roas}x</div>
                  <div className="kpi-meta">
                    Target CPA: {killCard.currency_symbol}
                    {killCard.unit_economics.target_profitable_cpa}
                  </div>
                </div>
                <div className="kpi-card">
                  <div className="kpi-label">Pre-Returns Contribution</div>
                  <div className="kpi-value">
                    {killCard.currency_symbol}
                    {killCard.unit_economics.contribution_before_ads_and_returns}
                  </div>
                  <div className="kpi-meta">
                    Returns reserve: -{killCard.currency_symbol}
                    {killCard.unit_economics.expected_returns_reserve}/order
                  </div>
                </div>
              </div>

              <div className="grid-2">
                <div style={{ border: '1px solid var(--border-hairline)', borderRadius: 'var(--radius-sm)', padding: 16 }}>
                  <h3 style={{ margin: '0 0 8px', fontSize: 14 }}>3 Launch Creative Hooks</h3>
                  <ol style={{ margin: '0 0 0 18px', padding: 0, fontSize: 13 }}>
                    {killCard.three_hooks.map((h, i) => (
                      <li key={i} style={{ marginBottom: 6 }}>
                        {h}
                      </li>
                    ))}
                  </ol>
                </div>
                <div style={{ border: '1px solid var(--border-hairline)', borderRadius: 'var(--radius-sm)', padding: 16 }}>
                  <h3 style={{ margin: '0 0 8px', fontSize: 14, color: 'var(--status-kill-fg)' }}>Exact Stop &amp; Scale Rules</h3>
                  <ul style={{ margin: '0 0 0 18px', padding: 0, fontSize: 13 }}>
                    {killCard.stop_rules.map((r, i) => (
                      <li key={i} style={{ marginBottom: 6 }}>
                        {r}
                      </li>
                    ))}
                  </ul>
                </div>
              </div>
            </div>
          )}
        </section>
      )}

      {/* ---------------- 4. 6-MONTH TIME MACHINE (#17) ---------------- */}
      {subTab === 'timemachine' && (
        <section className="panel">
          <div className="panel-header">
            <div>
              <h2 className="panel-title">6-Month Time Machine Backtester</h2>
              <p className="panel-subtitle">
                Scores your watchlist using <strong>strictly data available 6 months ago</strong> (blind to the last 6 months), then verifies whether the picks actually held up.
              </p>
            </div>
            <div className="row-wrap" style={{ gap: 8 }}>
              <select
                className="select"
                style={{ width: 90, padding: '6px 8px' }}
                value={tmGeo}
                onChange={(e) => setTmGeo(e.target.value)}
              >
                {['DE', 'GB', 'FR', 'NL', 'ES', 'IT', 'PL', 'SE'].map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>
              <button
                id="btn-run-timemachine"
                type="button"
                className="btn btn-primary btn-sm"
                onClick={handleRunTimeMachine}
                disabled={tmLoading}
              >
                <Clock size={14} /> {tmLoading ? 'Backtesting 6 Months...' : 'Run 6-Month Time Machine'}
              </button>
            </div>
          </div>

          {tmResult && (
            <div className="stack-md">
              <div className="kpi-grid">
                <div className="kpi-card">
                  <div className="kpi-label">Blind Cutoff Date</div>
                  <div className="kpi-value" style={{ fontSize: 20 }}>
                    {tmResult.as_of_date}
                  </div>
                  <div className="kpi-meta">Verified through {tmResult.verified_through}</div>
                </div>
                <div className="kpi-card">
                  <div className="kpi-label">Historical Picks Made</div>
                  <div className="kpi-value">{tmResult.summary.historical_picks}</div>
                  <div className="kpi-meta">Out of {tmResult.summary.total_evaluated} evaluated</div>
                </div>
                <div className="kpi-card">
                  <div className="kpi-label">6-Month Hit Rate</div>
                  <div className="kpi-value" style={{ color: 'var(--status-scale-fg)' }}>
                    {tmResult.summary.hit_rate_pct}%
                  </div>
                  <div className="kpi-meta">
                    {tmResult.summary.picks_held_up} held up · {tmResult.summary.false_positives} faded
                  </div>
                </div>
                <div className="kpi-card">
                  <div className="kpi-label">Reference Anchor</div>
                  <div className="kpi-value" style={{ fontSize: 17 }}>
                    {tmResult.reference_keyword}
                  </div>
                  <div className="kpi-meta">Fixed comparability baseline</div>
                </div>
              </div>

              <div className="table-wrap">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Keyword</th>
                      <th className="num">Score (6m Ago)</th>
                      <th>Season Flag (6m Ago)</th>
                      <th>Picked?</th>
                      <th className="num">Actual Next 6m vs PY</th>
                      <th>Backtest Verdict</th>
                    </tr>
                  </thead>
                  <tbody>
                    {tmResult.items.map((r) => (
                      <tr key={r.keyword}>
                        <td style={{ fontWeight: 600, textTransform: 'capitalize' }}>{r.keyword}</td>
                        <td className="num">{r.historical_score}</td>
                        <td>{r.historical_season_flag}</td>
                        <td>
                          <span className={`badge ${r.would_have_picked ? 'badge-info' : 'badge-neutral'}`}>
                            {r.would_have_picked ? 'PICKED' : 'Skipped'}
                          </span>
                        </td>
                        <td
                          className="num"
                          style={{
                            color: r.actual_6m_vs_prior_yr_pct >= 0 ? 'var(--status-scale-fg)' : 'var(--status-kill-fg)',
                            fontWeight: 600,
                          }}
                        >
                          {r.actual_6m_vs_prior_yr_pct >= 0 ? '+' : ''}
                          {r.actual_6m_vs_prior_yr_pct}%
                        </td>
                        <td>
                          <span
                            className={`badge ${
                              r.outcome_label.includes('True Positive')
                                ? 'badge-scale'
                                : r.outcome_label.includes('False Positive')
                                ? 'badge-kill'
                                : 'badge-neutral'
                            }`}
                          >
                            {r.outcome_label}
                          </span>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </section>
      )}

      {/* ---------------- 5. LEARNING LOOP (#16) & SYSTEM SETTINGS (#1, #3) ---------------- */}
      {subTab === 'learning' && (
        <div className="stack-md">
          <div className="grid-2">
            <section className="panel">
              <div className="panel-header">
                <div>
                  <h2 className="panel-title" style={{ display: 'flex', alignItems: 'center', gap: 7 }}>
                    <Settings size={17} /> Centralized System Settings
                  </h2>
                  <p className="panel-subtitle">
                    One setting for Meta Graph API version (replaces deprecated v21.0) and fixed Trends reference anchor.
                  </p>
                </div>
              </div>

              <form onSubmit={handleSaveSettings} className="stack-sm">
                <div className="form-grid">
                  <div className="field">
                    <label htmlFor="set-meta-ver">Meta Graph API Version</label>
                    <input
                      id="set-meta-ver"
                      className="input mono"
                      value={settingsForm.meta_api_version}
                      onChange={(e) => setSettingsForm({ ...settingsForm, meta_api_version: e.target.value })}
                    />
                  </div>
                  <div className="field">
                    <label htmlFor="set-ref-kw">Fixed Trends Reference Keyword</label>
                    <input
                      id="set-ref-kw"
                      className="input"
                      value={settingsForm.reference_keyword}
                      onChange={(e) => setSettingsForm({ ...settingsForm, reference_keyword: e.target.value })}
                    />
                  </div>
                  <div className="field">
                    <label htmlFor="set-duty">EU Non-EU Parcel Duty (€)</label>
                    <input
                      id="set-duty"
                      type="number"
                      step="0.5"
                      className="input mono"
                      value={settingsForm.eu_parcel_duty_eur}
                      onChange={(e) => setSettingsForm({ ...settingsForm, eu_parcel_duty_eur: e.target.value })}
                    />
                  </div>
                  <div className="field">
                    <label htmlFor="set-ret">Default Return Rate (%)</label>
                    <input
                      id="set-ret"
                      type="number"
                      step="0.5"
                      className="input mono"
                      value={settingsForm.default_return_rate_pct}
                      onChange={(e) => setSettingsForm({ ...settingsForm, default_return_rate_pct: e.target.value })}
                    />
                  </div>
                </div>

                {settings && (
                  <div className="callout" style={{ fontSize: 12 }}>
                    <div>
                      <strong>Active Meta Endpoint:</strong> <code className="mono">{settings.meta_endpoint}</code>
                    </div>
                    <div style={{ marginTop: 4 }}>
                      <strong>Official Google Trends API:</strong> {settings.google_trends_api?.status} ·{' '}
                      <a href={settings.google_trends_api?.apply_url} target="_blank" rel="noreferrer">
                        Apply for tester access <ExternalLink size={11} />
                      </a>
                    </div>
                  </div>
                )}

                <div>
                  <button id="btn-save-settings" type="submit" className="btn btn-primary">
                    Save Settings
                  </button>
                </div>
              </form>
            </section>

            <section className="panel">
              <div className="panel-header">
                <div>
                  <h2 className="panel-title" style={{ display: 'flex', alignItems: 'center', gap: 7 }}>
                    <Sliders size={17} /> Empirical Weight Calibration (Learning Loop)
                  </h2>
                  <p className="panel-subtitle">
                    Replaces initial scoring weight guesses with weights calibrated from your real logged ad tests.
                  </p>
                </div>
              </div>

              {learningData && (
                <div className="stack-sm">
                  <div className="callout">
                    <div>
                      <strong>Active Weights ({learningData.weights_source}):</strong>{' '}
                      <span className="mono">
                        Meta {Math.round((learningData.current_weights.meta_signal || 0) * 100)}% · Evergreen{' '}
                        {Math.round((learningData.current_weights.evergreen_floor || 0) * 100)}% · 90D{' '}
                        {Math.round((learningData.current_weights.momentum_90d || 0) * 100)}% · Graveyard{' '}
                        {Math.round((learningData.current_weights.survivorship || 0) * 100)}%
                      </span>
                    </div>
                    <div style={{ marginTop: 4, fontSize: 12 }}>
                      Status: {learningData.calibration.calibration_confidence} · Logged: {learningData.calibration.total_tests} tests (
                      {learningData.calibration.winners}W / {learningData.calibration.losers}L · {learningData.calibration.blended_roas}x ROAS)
                    </div>
                  </div>

                  {learningData.calibration.signal_attribution?.length > 0 && (
                    <div className="table-wrap">
                      <table className="data-table">
                        <thead>
                          <tr>
                            <th>Signal</th>
                            <th className="num">Winners Avg</th>
                            <th className="num">Losers Avg</th>
                            <th className="num">Recommended Wt</th>
                          </tr>
                        </thead>
                        <tbody>
                          {learningData.calibration.signal_attribution.map((s) => (
                            <tr key={s.signal}>
                              <td>{s.label}</td>
                              <td className="num">{s.winner_avg}</td>
                              <td className="num">{s.non_winner_avg}</td>
                              <td className="num" style={{ fontWeight: 700 }}>
                                {Math.round((learningData.calibration.recommended_weights[s.signal] || 0) * 100)}%
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}

                  <div>
                    <button
                      id="btn-apply-weights"
                      type="button"
                      className="btn btn-primary btn-sm"
                      onClick={handleApplyWeights}
                    >
                      <RefreshCw size={13} /> Apply Calibrated Weights to Radar
                    </button>
                  </div>
                </div>
              )}
            </section>
          </div>

          <section className="panel">
            <div className="panel-header">
              <div>
                <h2 className="panel-title">Log Real Product Test Outcome</h2>
                <p className="panel-subtitle">Record every live test&apos;s spend, revenue, and outcome so the Learning Loop improves future rankings.</p>
              </div>
            </div>

            <form onSubmit={handleLogOutcome} className="form-grid" style={{ alignItems: 'end', marginBottom: 18 }}>
              <div className="field">
                <label>Product Name</label>
                <input className="input" value={outcomeForm.product_name} onChange={(e) => setOutcomeForm({ ...outcomeForm, product_name: e.target.value })} />
              </div>
              <div className="field">
                <label>Keyword</label>
                <input className="input" value={outcomeForm.keyword} onChange={(e) => setOutcomeForm({ ...outcomeForm, keyword: e.target.value })} />
              </div>
              <div className="field">
                <label>Ad Spend (€)</label>
                <input type="number" className="input mono" value={outcomeForm.ad_spend} onChange={(e) => setOutcomeForm({ ...outcomeForm, ad_spend: e.target.value })} />
              </div>
              <div className="field">
                <label>Revenue (€)</label>
                <input type="number" className="input mono" value={outcomeForm.revenue} onChange={(e) => setOutcomeForm({ ...outcomeForm, revenue: e.target.value })} />
              </div>
              <div className="field">
                <label>Orders</label>
                <input type="number" className="input mono" value={outcomeForm.orders} onChange={(e) => setOutcomeForm({ ...outcomeForm, orders: e.target.value })} />
              </div>
              <div className="field">
                <label>Outcome</label>
                <select className="select" value={outcomeForm.outcome} onChange={(e) => setOutcomeForm({ ...outcomeForm, outcome: e.target.value })}>
                  <option value="winner">Winner</option>
                  <option value="breakeven">Break-Even</option>
                  <option value="loser">Loser / Killed</option>
                </select>
              </div>
              <button id="btn-log-outcome" type="submit" className="btn btn-primary">
                <Plus size={14} /> Log Test
              </button>
            </form>

            {learningData?.outcomes?.length > 0 && (
              <div className="table-wrap">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Product</th>
                      <th>Geo</th>
                      <th className="num">Spend</th>
                      <th className="num">Revenue</th>
                      <th className="num">Real ROAS</th>
                      <th>Outcome</th>
                      <th />
                    </tr>
                  </thead>
                  <tbody>
                    {learningData.outcomes.map((o) => (
                      <tr key={o.id}>
                        <td>
                          <strong>{o.product_name}</strong> <span style={{ color: 'var(--ink-muted)' }}>({o.keyword})</span>
                        </td>
                        <td className="mono">{o.target_geo}</td>
                        <td className="num">€{o.ad_spend}</td>
                        <td className="num">€{o.revenue}</td>
                        <td className="num">{o.real_roas}x</td>
                        <td>
                          <span className={`badge ${o.outcome === 'winner' ? 'badge-scale' : o.outcome === 'loser' ? 'badge-kill' : 'badge-hold'}`}>
                            {o.outcome}
                          </span>
                        </td>
                        <td className="num">
                          <button type="button" className="btn btn-ghost btn-sm" onClick={() => handleDeleteOutcome(o.id)}>
                            <Trash2 size={13} />
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        </div>
      )}
    </div>
  );
}
