import React, { useEffect, useState } from 'react';
import { AlertTriangle, FileSpreadsheet, Layers, Play, Sparkles, Trash2, Upload } from 'lucide-react';
import { api } from '../api';

export default function Meta4SBEngine({ onNotify, onDataChanged }) {
  const [subTab, setSubTab] = useState('analyzer');

  // CSV Analyzer state
  const [breakevenRoas, setBreakevenRoas] = useState(1.8);
  const [targetRoas, setTargetRoas] = useState(2.5);
  const [killThreshold, setKillThreshold] = useState(50);
  const [analyzing, setAnalyzing] = useState(false);
  const [activeSnap, setActiveSnap] = useState(null);
  const [snapshots, setSnapshots] = useState([]);
  const [filterBadge, setFilterBadge] = useState('all');
  const [error, setError] = useState('');

  // 4SB Blueprint Architect state
  const [bpForm, setBpForm] = useState({
    product_name: 'OrthoCore Lumbar Kit',
    target_geo: 'GB',
    daily_budget: 70,
    aov: 92,
    interests_text: 'Back Pain Relief, Ergonomics, Home Office',
  });
  const [generatedBp, setGeneratedBp] = useState(null);
  const [savedBps, setSavedBps] = useState([]);

  useEffect(() => {
    refreshSnapshots();
    api.listBlueprints().then(setSavedBps).catch(() => {});
  }, []);

  async function refreshSnapshots() {
    try {
      const list = await api.listSnapshots();
      setSnapshots(list);
      if (list.length > 0 && !activeSnap) {
        const detail = await api.getSnapshot(list[0].id);
        setActiveSnap(detail);
      }
    } catch {
      // ignore
    }
  }

  async function handleFileUpload(e) {
    const file = e.target.files?.[0];
    if (!file) return;
    setAnalyzing(true);
    setError('');
    try {
      const snap = await api.analyzeMetaCsv(file, Number(breakevenRoas), Number(targetRoas), Number(killThreshold));
      setActiveSnap(snap);
      const list = await api.listSnapshots();
      setSnapshots(list);
      onDataChanged();
      onNotify(`Analyzed ${file.name}: ${snap.summary.kill_count} kills, ${snap.summary.scale_count} winners to scale`);
    } catch (err) {
      setError(err.message);
    } finally {
      setAnalyzing(false);
      e.target.value = '';
    }
  }

  async function handleLoadSample() {
    setAnalyzing(true);
    setError('');
    try {
      const snap = await api.analyzeSampleMeta(Number(breakevenRoas), Number(targetRoas), Number(killThreshold));
      setActiveSnap(snap);
      const list = await api.listSnapshots();
      setSnapshots(list);
      onDataChanged();
      onNotify('Analyzed sample Meta Ads export with 4SB Kill/Scale rules');
    } catch (err) {
      setError(err.message);
    } finally {
      setAnalyzing(false);
    }
  }

  async function handleSelectSnapshot(id) {
    try {
      const detail = await api.getSnapshot(id);
      setActiveSnap(detail);
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleDeleteSnapshot(id) {
    try {
      await api.deleteSnapshot(id);
      const next = snapshots.filter((s) => s.id !== id);
      setSnapshots(next);
      if (activeSnap?.id === id) {
        setActiveSnap(next.length > 0 ? await api.getSnapshot(next[0].id) : null);
      }
      onDataChanged();
      onNotify('Deleted analysis snapshot');
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleGenerateBlueprint(e) {
    e.preventDefault();
    setError('');
    try {
      const interests = bpForm.interests_text
        .split(',')
        .map((s) => s.trim())
        .filter(Boolean);
      const res = await api.createBlueprint({
        product_name: bpForm.product_name,
        target_geo: bpForm.target_geo,
        daily_budget: Number(bpForm.daily_budget),
        aov: Number(bpForm.aov),
        interests,
        save: true,
      });
      setGeneratedBp(res.blueprint);
      const list = await api.listBlueprints();
      setSavedBps(list);
      onDataChanged();
      onNotify('Generated & saved 4SB Meta ABO Campaign Blueprint');
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleDeleteBlueprint(id) {
    try {
      await api.deleteBlueprint(id);
      setSavedBps((prev) => prev.filter((b) => b.id !== id));
      onDataChanged();
    } catch (err) {
      setError(err.message);
    }
  }

  const filteredRows = (activeSnap?.rows || []).filter((r) =>
    filterBadge === 'all' ? true : r.badge === filterBadge
  );

  return (
    <div className="stack-md">
      <div className="row-wrap" style={{ justifyContent: 'space-between' }}>
        <div className="tabs-bar">
          <button
            id="tab-meta-analyzer"
            type="button"
            className={`tab-btn ${subTab === 'analyzer' ? 'active' : ''}`}
            onClick={() => setSubTab('analyzer')}
          >
            4SB CSV Kill / Scale Engine
          </button>
          <button
            id="tab-meta-architect"
            type="button"
            className={`tab-btn ${subTab === 'architect' ? 'active' : ''}`}
            onClick={() => setSubTab('architect')}
          >
            4SB Campaign Architect ($50–$70/day ABO)
          </button>
        </div>
      </div>

      {error && <div className="callout callout-kill">{error}</div>}

      {subTab === 'analyzer' && (
        <div className="stack-md">
          <section className="panel">
            <div className="panel-header">
              <div>
                <h2 className="panel-title">Meta Ads Manager CSV Uploader &amp; 4SB Decision Engine</h2>
                <p className="panel-subtitle">
                  Automatically enforces Shavaan&apos;s 3–4 day learning window, <strong>&gt;$50 / 0 sales</strong> kill threshold, hidden creative winner detection, budget guardrails ($20–$35/day), and safe +25% scaling.
                </p>
              </div>
            </div>

            <div className="form-grid" style={{ marginBottom: 16 }}>
              <div className="field">
                <label htmlFor="meta-be-roas">Break-Even ROAS</label>
                <input
                  id="meta-be-roas"
                  type="number"
                  step="0.1"
                  className="input mono"
                  value={breakevenRoas}
                  onChange={(e) => setBreakevenRoas(e.target.value)}
                />
              </div>
              <div className="field">
                <label htmlFor="meta-target-roas">Target Scale ROAS</label>
                <input
                  id="meta-target-roas"
                  type="number"
                  step="0.1"
                  className="input mono"
                  value={targetRoas}
                  onChange={(e) => setTargetRoas(e.target.value)}
                />
              </div>
              <div className="field">
                <label htmlFor="meta-kill-spend">Zero-Sale Kill Spend ($)</label>
                <input
                  id="meta-kill-spend"
                  type="number"
                  step="5"
                  className="input mono"
                  value={killThreshold}
                  onChange={(e) => setKillThreshold(e.target.value)}
                />
              </div>
            </div>

            <div className="upload-zone">
              <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
                <FileSpreadsheet size={24} color="var(--brand-emerald)" />
                <div>
                  <div style={{ fontWeight: 600 }}>Upload Ads Manager Export (.csv)</div>
                  <div style={{ fontSize: 12.5, color: 'var(--ink-secondary)' }}>
                    Supports Campaign, Ad set, Ad name, Ad set budget, Amount spent, Impressions, Clicks, Purchases, Conversion value, Reporting dates.
                  </div>
                </div>
              </div>
              <div className="row-wrap">
                <label className="btn btn-primary" style={{ cursor: 'pointer' }}>
                  <Upload size={15} /> {analyzing ? 'Analyzing...' : 'Upload Meta CSV'}
                  <input
                    id="input-meta-csv"
                    type="file"
                    accept=".csv,text/csv"
                    style={{ display: 'none' }}
                    onChange={handleFileUpload}
                    disabled={analyzing}
                  />
                </label>
                <button
                  id="btn-load-sample-csv"
                  type="button"
                  className="btn btn-secondary"
                  onClick={handleLoadSample}
                  disabled={analyzing}
                >
                  <Play size={14} /> Run Sample 4SB Audit
                </button>
              </div>
            </div>
          </section>

          {activeSnap && (
            <>
              <div className="kpi-grid">
                <div className="kpi-card">
                  <div className="kpi-label">Blended ROAS</div>
                  <div className="kpi-value">{activeSnap.summary.blended_roas.toFixed(2)}x</div>
                  <div className="kpi-meta">
                    ${activeSnap.summary.total_revenue.toFixed(2)} rev on ${activeSnap.summary.total_spend.toFixed(2)} spend
                  </div>
                </div>
                <div className="kpi-card">
                  <div className="kpi-label">Immediate KILL Flags</div>
                  <div className="kpi-value" style={{ color: 'var(--status-kill-fg)' }}>
                    {activeSnap.summary.kill_count}
                  </div>
                  <div className="kpi-meta">
                    ${activeSnap.summary.wasted_zero_sale_spend.toFixed(2)} wasted on 0-sale creatives
                  </div>
                </div>
                <div className="kpi-card">
                  <div className="kpi-label">Scale Winners (+25%)</div>
                  <div className="kpi-value" style={{ color: 'var(--status-scale-fg)' }}>
                    {activeSnap.summary.scale_count}
                  </div>
                  <div className="kpi-meta">
                    {activeSnap.summary.total_purchases} purchases · CPA{' '}
                    {activeSnap.summary.blended_cpa ? `$${activeSnap.summary.blended_cpa.toFixed(2)}` : '—'}
                  </div>
                </div>
                <div className="kpi-card">
                  <div className="kpi-label">Guardrail Warnings</div>
                  <div className="kpi-value" style={{ color: 'var(--status-hold-fg)' }}>
                    {activeSnap.summary.warning_count}
                  </div>
                  <div className="kpi-meta">
                    {activeSnap.summary.hidden_winners.length} hidden winner(s) inside weak ad sets
                  </div>
                </div>
              </div>

              {(activeSnap.summary.hidden_winners.length > 0 || activeSnap.summary.guardrail_warnings.length > 0) && (
                <div className="grid-2">
                  {activeSnap.summary.hidden_winners.length > 0 && (
                    <section className="panel">
                      <div className="panel-header" style={{ marginBottom: 12, paddingBottom: 10 }}>
                        <h3 className="panel-title" style={{ display: 'flex', alignItems: 'center', gap: 7 }}>
                          <Sparkles size={16} color="var(--brand-emerald)" /> Hidden Creative Winners Detected
                        </h3>
                      </div>
                      <div className="stack-sm">
                        {activeSnap.summary.hidden_winners.map((hw, i) => (
                          <div key={i} className="callout callout-good">
                            <strong>{hw.ad_name}</strong> ({hw.ad_set}) — {hw.note}
                          </div>
                        ))}
                      </div>
                    </section>
                  )}

                  {activeSnap.summary.guardrail_warnings.length > 0 && (
                    <section className="panel">
                      <div className="panel-header" style={{ marginBottom: 12, paddingBottom: 10 }}>
                        <h3 className="panel-title" style={{ display: 'flex', alignItems: 'center', gap: 7 }}>
                          <AlertTriangle size={16} color="var(--status-hold-fg)" /> 4SB Structure &amp; Budget Violations
                        </h3>
                      </div>
                      <div className="stack-sm">
                        {activeSnap.summary.guardrail_warnings.map((w, i) => (
                          <div key={i} className="callout callout-warn">
                            <strong>{w.rule}:</strong> {w.message}
                          </div>
                        ))}
                      </div>
                    </section>
                  )}
                </div>
              )}

              <section className="panel">
                <div className="panel-header">
                  <div>
                    <h2 className="panel-title">Creative-Level 4SB Decision Ledger — {activeSnap.filename}</h2>
                    <p className="panel-subtitle">
                      Inspect every creative before touching ad sets. Scale winners +20–30% every 2–3 days; never double overnight.
                    </p>
                  </div>
                  <div className="tabs-bar">
                    {[
                      { id: 'all', label: `All (${activeSnap.rows.length})` },
                      { id: 'kill', label: `Kill (${activeSnap.summary.kill_count})` },
                      { id: 'scale', label: `Scale (${activeSnap.summary.scale_count})` },
                      { id: 'hold', label: `Hold (${activeSnap.summary.hold_count})` },
                    ].map((f) => (
                      <button
                        key={f.id}
                        type="button"
                        className={`tab-btn ${filterBadge === f.id ? 'active' : ''}`}
                        onClick={() => setFilterBadge(f.id)}
                      >
                        {f.label}
                      </button>
                    ))}
                  </div>
                </div>

                <div className="table-wrap">
                  <table className="data-table">
                    <thead>
                      <tr>
                        <th>Action</th>
                        <th>Creative / Ad Set</th>
                        <th className="num">Days</th>
                        <th className="num">Budget</th>
                        <th className="num">Spend</th>
                        <th className="num">Sales</th>
                        <th className="num">ROAS</th>
                        <th className="num">CPM / CTR</th>
                        <th>4SB Rationale &amp; Next Step</th>
                      </tr>
                    </thead>
                    <tbody>
                      {filteredRows.map((row) => (
                        <tr key={row.id}>
                          <td>
                            <span className={`badge badge-${row.badge}`}>{row.action}</span>
                            {row.is_hidden_winner && (
                              <div style={{ marginTop: 4 }}>
                                <span className="badge badge-info">Hidden Winner</span>
                              </div>
                            )}
                          </td>
                          <td>
                            <div style={{ fontWeight: 600 }}>{row.ad_name}</div>
                            <div style={{ fontSize: 11.5, color: 'var(--ink-muted)' }}>
                              {row.ad_set} · {row.is_retargeting ? 'Retargeting' : 'Cold ABO'}
                            </div>
                          </td>
                          <td className="num">{row.days_active}d</td>
                          <td className="num">
                            ${row.adset_budget.toFixed(0)}/d
                            {row.badge === 'scale' && row.recommended_budget > 0 && (
                              <div style={{ fontSize: 11, color: 'var(--status-scale-fg)', fontWeight: 600 }}>
                                → ${row.recommended_budget.toFixed(0)}/d
                              </div>
                            )}
                          </td>
                          <td className="num">${row.spend.toFixed(2)}</td>
                          <td className="num">{row.purchases}</td>
                          <td className="num" style={{ fontWeight: 600 }}>
                            {row.roas.toFixed(2)}x
                          </td>
                          <td className="num">
                            ${row.cpm.toFixed(1)}
                            <div style={{ fontSize: 11, color: 'var(--ink-muted)' }}>{row.ctr.toFixed(2)}%</div>
                          </td>
                          <td style={{ maxWidth: 320, fontSize: 12.5, color: 'var(--ink-secondary)' }}>
                            {row.reason}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </section>
            </>
          )}

          {snapshots.length > 0 && (
            <section className="panel">
              <div className="panel-header">
                <div>
                  <h2 className="panel-title">Saved Meta Audit Snapshots ({snapshots.length})</h2>
                  <p className="panel-subtitle">Click any historical upload to review its creative kill/scale decisions.</p>
                </div>
              </div>
              <div className="row-wrap">
                {snapshots.map((s) => (
                  <div
                    key={s.id}
                    style={{
                      display: 'inline-flex',
                      alignItems: 'center',
                      gap: 8,
                      border:
                        activeSnap?.id === s.id
                          ? '1px solid var(--brand-emerald)'
                          : '1px solid var(--border-hairline)',
                      background: activeSnap?.id === s.id ? 'var(--brand-emerald-soft)' : '#faf8f4',
                      borderRadius: 'var(--radius-sm)',
                      padding: '8px 12px',
                    }}
                  >
                    <button
                      type="button"
                      className="btn btn-ghost btn-sm"
                      style={{ padding: 0 }}
                      onClick={() => handleSelectSnapshot(s.id)}
                    >
                      <strong>{s.filename}</strong> · <span className="mono">{s.blended_roas}x ROAS</span>
                    </button>
                    <button
                      type="button"
                      className="btn btn-ghost btn-sm"
                      style={{ padding: 2 }}
                      onClick={() => handleDeleteSnapshot(s.id)}
                      aria-label="Delete snapshot"
                    >
                      <Trash2 size={13} />
                    </button>
                  </div>
                ))}
              </div>
            </section>
          )}
        </div>
      )}

      {subTab === 'architect' && (
        <div className="stack-md">
          <section className="panel">
            <div className="panel-header">
              <div>
                <h2 className="panel-title">4SB Meta Ads ABO Campaign Blueprint Generator</h2>
                <p className="panel-subtitle">
                  Generates Shavaan Singh&apos;s exact launch structure: <strong>$70/day sweet spot</strong> (80% Cold across 3 ABO ad sets @ $20/day + 20% Master Retargeting @ $10/day).
                </p>
              </div>
            </div>

            <form onSubmit={handleGenerateBlueprint} className="stack-sm">
              <div className="form-grid">
                <div className="field">
                  <label htmlFor="bp-product">Product Name</label>
                  <input
                    id="bp-product"
                    className="input"
                    value={bpForm.product_name}
                    onChange={(e) => setBpForm({ ...bpForm, product_name: e.target.value })}
                  />
                </div>
                <div className="field">
                  <label htmlFor="bp-geo">European Target Market</label>
                  <select
                    id="bp-geo"
                    className="select"
                    value={bpForm.target_geo}
                    onChange={(e) => setBpForm({ ...bpForm, target_geo: e.target.value })}
                  >
                    {['GB', 'DE', 'FR', 'NL', 'ES', 'IT', 'SE', 'PL', 'US'].map((c) => (
                      <option key={c} value={c}>
                        {c}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="field">
                  <label htmlFor="bp-budget">Total Daily Budget ($50 min · $70 sweet spot)</label>
                  <input
                    id="bp-budget"
                    type="number"
                    className="input mono"
                    value={bpForm.daily_budget}
                    onChange={(e) => setBpForm({ ...bpForm, daily_budget: e.target.value })}
                  />
                </div>
                <div className="field">
                  <label htmlFor="bp-aov">Target Selling Price / AOV ($)</label>
                  <input
                    id="bp-aov"
                    type="number"
                    className="input mono"
                    value={bpForm.aov}
                    onChange={(e) => setBpForm({ ...bpForm, aov: e.target.value })}
                  />
                </div>
              </div>

              <div className="field">
                <label htmlFor="bp-interests">3 Relevant Interests for Ad Set 2 (comma-separated)</label>
                <input
                  id="bp-interests"
                  className="input"
                  value={bpForm.interests_text}
                  onChange={(e) => setBpForm({ ...bpForm, interests_text: e.target.value })}
                />
              </div>

              <div>
                <button id="btn-generate-bp" type="submit" className="btn btn-primary">
                  <Layers size={15} /> Generate &amp; Save 4SB Blueprint
                </button>
              </div>
            </form>

            {generatedBp && (
              <div className="stack-md" style={{ marginTop: 22 }}>
                {generatedBp.warnings?.map((w, i) => (
                  <div key={i} className="callout callout-warn">
                    {w}
                  </div>
                ))}

                <div className="grid-2">
                  <div
                    style={{
                      border: '1px solid var(--border-hairline)',
                      borderRadius: 'var(--radius-sm)',
                      padding: 16,
                      background: '#fcfbf8',
                    }}
                  >
                    <div className="row-wrap" style={{ justifyContent: 'space-between', marginBottom: 10 }}>
                      <strong>Cold Campaign (80% Split)</strong>
                      <span className="badge badge-scale mono">${generatedBp.cold_budget}/day · ABO</span>
                    </div>
                    <div className="mono" style={{ fontSize: 12, color: 'var(--ink-muted)', marginBottom: 12 }}>
                      {generatedBp.cold_campaign.campaign_name}
                    </div>
                    <div className="stack-sm">
                      {generatedBp.cold_campaign.ad_sets.map((as, idx) => (
                        <div key={idx} style={{ borderTop: '1px solid var(--border-hairline)', paddingTop: 10 }}>
                          <div className="row-wrap" style={{ justifyContent: 'space-between' }}>
                            <strong style={{ fontSize: 13 }}>{as.name}</strong>
                            <span className="badge badge-info mono">${as.daily_budget}/day</span>
                          </div>
                          <div style={{ fontSize: 12, color: 'var(--ink-secondary)', marginTop: 3 }}>{as.targeting}</div>
                          <ul style={{ margin: '6px 0 0 18px', padding: 0, fontSize: 12 }}>
                            {as.creatives.map((c, ci) => (
                              <li key={ci}>{c}</li>
                            ))}
                          </ul>
                        </div>
                      ))}
                    </div>
                  </div>

                  <div
                    style={{
                      border: '1px solid var(--border-hairline)',
                      borderRadius: 'var(--radius-sm)',
                      padding: 16,
                      background: '#fcfbf8',
                    }}
                  >
                    <div className="row-wrap" style={{ justifyContent: 'space-between', marginBottom: 10 }}>
                      <strong>Master Retargeting Campaign (20% Split)</strong>
                      <span className="badge badge-hold mono">${generatedBp.retargeting_budget}/day · ABO</span>
                    </div>
                    <div className="mono" style={{ fontSize: 12, color: 'var(--ink-muted)', marginBottom: 12 }}>
                      {generatedBp.retargeting_campaign.campaign_name}
                    </div>
                    {generatedBp.retargeting_campaign.ad_sets.length > 0 ? (
                      generatedBp.retargeting_campaign.ad_sets.map((as, idx) => (
                        <div key={idx} style={{ borderTop: '1px solid var(--border-hairline)', paddingTop: 10 }}>
                          <strong style={{ fontSize: 13 }}>{as.name}</strong>
                          <div style={{ fontSize: 12, fontWeight: 600, marginTop: 8 }}>Warm 30-Day Audiences:</div>
                          <ul style={{ margin: '4px 0 10px 18px', padding: 0, fontSize: 12 }}>
                            {as.audiences.map((a, ai) => (
                              <li key={ai}>{a}</li>
                            ))}
                          </ul>
                          <div style={{ fontSize: 12, fontWeight: 600 }}>Retargeting Creatives:</div>
                          <ul style={{ margin: '4px 0 0 18px', padding: 0, fontSize: 12 }}>
                            {as.creatives.map((c, ci) => (
                              <li key={ci}>{c}</li>
                            ))}
                          </ul>
                        </div>
                      ))
                    ) : (
                      <div className="callout callout-warn">
                        Retargeting disabled below $50/day total budget.
                      </div>
                    )}

                    <div style={{ borderTop: '1px solid var(--border-hairline)', marginTop: 14, paddingTop: 12 }}>
                      <div style={{ fontSize: 12, fontWeight: 700, marginBottom: 6 }}>4SB Operating Rules:</div>
                      <ul style={{ margin: '0 0 0 18px', padding: 0, fontSize: 12, color: 'var(--ink-secondary)' }}>
                        {generatedBp.operating_rules.map((r, ri) => (
                          <li key={ri} style={{ marginBottom: 3 }}>
                            {r}
                          </li>
                        ))}
                      </ul>
                    </div>
                  </div>
                </div>
              </div>
            )}
          </section>

          {savedBps.length > 0 && (
            <section className="panel">
              <div className="panel-header">
                <h2 className="panel-title">Saved 4SB Campaign Blueprints ({savedBps.length})</h2>
              </div>
              <div className="table-wrap">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Blueprint</th>
                      <th>Market</th>
                      <th className="num">Daily Total</th>
                      <th className="num">Cold / RT Split</th>
                      <th />
                    </tr>
                  </thead>
                  <tbody>
                    {savedBps.map((b) => (
                      <tr key={b.id}>
                        <td>
                          <strong>{b.name}</strong>
                        </td>
                        <td>
                          <span className="badge badge-neutral mono">{b.target_geo}</span>
                        </td>
                        <td className="num">${b.daily_budget}/d</td>
                        <td className="num">
                          ${b.cold_budget} / ${b.retargeting_budget}
                        </td>
                        <td className="num">
                          <button
                            type="button"
                            className="btn btn-ghost btn-sm"
                            onClick={() => setGeneratedBp(b.blueprint)}
                          >
                            View
                          </button>
                          <button
                            type="button"
                            className="btn btn-ghost btn-sm"
                            onClick={() => handleDeleteBlueprint(b.id)}
                          >
                            <Trash2 size={13} />
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          )}
        </div>
      )}
    </div>
  );
}
