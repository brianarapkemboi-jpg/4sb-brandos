import React, { useEffect, useState } from 'react';
import { BookmarkPlus, ExternalLink, RefreshCw, Search, Trash2, Upload } from 'lucide-react';
import { api } from '../api';

function TrendChart({ series, keyword }) {
  const [hoverIdx, setHoverIdx] = useState(null);

  if (!series || series.length < 2) {
    return (
      <div className="empty-state">
        No multi-year time series available for this exact phrase yet. Click &ldquo;Open Google Trends 5Y&rdquo; or upload a multiTimeline.csv export to plot the curve.
      </div>
    );
  }

  const W = 720;
  const H = 240;
  const padL = 38;
  const padR = 16;
  const padT = 18;
  const padB = 34;
  const plotW = W - padL - padR;
  const plotH = H - padT - padB;

  const points = series.map((pt, idx) => {
    const x = padL + (idx / Math.max(1, series.length - 1)) * plotW;
    const val = Math.max(0, Math.min(100, Number(pt.value) || 0));
    const y = padT + plotH - (val / 100) * plotH;
    return { x, y, ...pt, val };
  });

  const linePath = points.map((p, i) => `${i === 0 ? 'M' : 'L'} ${p.x.toFixed(1)} ${p.y.toFixed(1)}`).join(' ');
  const areaPath = `${linePath} L ${points[points.length - 1].x.toFixed(1)} ${(padT + plotH).toFixed(1)} L ${points[0].x.toFixed(1)} ${(padT + plotH).toFixed(1)} Z`;

  const meanVal = points.reduce((acc, p) => acc + p.val, 0) / points.length;
  const floorY = padT + plotH - (Math.max(15, meanVal * 0.45) / 100) * plotH;

  const activePt = hoverIdx !== null ? points[hoverIdx] : points[points.length - 1];
  const labelIndices = [0, Math.floor(points.length * 0.33), Math.floor(points.length * 0.66), points.length - 1];

  return (
    <div className="chart-box">
      <div className="row-wrap" style={{ justifyContent: 'space-between', marginBottom: 10 }}>
        <div>
          <strong style={{ fontSize: 13.5 }}>5-Year Demand Curve — {keyword}</strong>
          <span style={{ fontSize: 12, color: 'var(--ink-muted)', marginLeft: 10 }}>
            Normalized 0–100 · Dashed line = healthy evergreen floor
          </span>
        </div>
        {activePt && (
          <div className="mono" style={{ fontSize: 12.5, color: 'var(--brand-emerald)', fontWeight: 600 }}>
            {activePt.date}: {activePt.val}/100
            {activePt.raw_views ? ` (${Number(activePt.raw_views).toLocaleString()} views)` : ''}
          </div>
        )}
      </div>

      <svg
        viewBox={`0 0 ${W} ${H}`}
        className="chart-svg"
        onMouseLeave={() => setHoverIdx(null)}
        role="img"
        aria-label={`5-year trend chart for ${keyword}`}
      >
        {[0, 25, 50, 75, 100].map((tick) => {
          const y = padT + plotH - (tick / 100) * plotH;
          return (
            <g key={tick}>
              <line x1={padL} y1={y} x2={W - padR} y2={y} stroke="#e6e1d7" strokeWidth="1" />
              <text x={padL - 8} y={y + 4} textAnchor="end" fontSize="10.5" fill="#77807c" fontFamily="JetBrains Mono, monospace">
                {tick}
              </text>
            </g>
          );
        })}

        <line
          x1={padL}
          y1={floorY}
          x2={W - padR}
          y2={floorY}
          stroke="#ad630c"
          strokeWidth="1.2"
          strokeDasharray="4 4"
        />

        <path d={areaPath} fill="rgba(17, 94, 73, 0.11)" />
        <path d={linePath} fill="none" stroke="#115e49" strokeWidth="2.2" strokeLinejoin="round" />

        {labelIndices.map((idx) => {
          const p = points[idx];
          if (!p) return null;
          return (
            <text
              key={idx}
              x={p.x}
              y={H - 10}
              textAnchor={idx === 0 ? 'start' : idx === points.length - 1 ? 'end' : 'middle'}
              fontSize="10.5"
              fill="#545d59"
              fontFamily="JetBrains Mono, monospace"
            >
              {p.date}
            </text>
          );
        })}

        {activePt && (
          <g>
            <line x1={activePt.x} y1={padT} x2={activePt.x} y2={padT + plotH} stroke="#115e49" strokeOpacity="0.35" strokeWidth="1" />
            <circle cx={activePt.x} cy={activePt.y} r="4.5" fill="#115e49" stroke="#ffffff" strokeWidth="2" />
          </g>
        )}

        {points.map((p, idx) => (
          <rect
            key={idx}
            x={p.x - plotW / Math.max(10, points.length * 2)}
            y={padT}
            width={Math.max(8, plotW / Math.max(1, points.length))}
            height={plotH}
            fill="transparent"
            onMouseEnter={() => setHoverIdx(idx)}
          />
        ))}
      </svg>
    </div>
  );
}

export default function NicheTrendsLab({ onNotify, onDataChanged }) {
  const [markets, setMarkets] = useState([]);
  const [keyword, setKeyword] = useState('posture corrector');
  const [geo, setGeo] = useState('GB');
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState('');

  const [rssGeo, setRssGeo] = useState('GB');
  const [rssLoading, setRssLoading] = useState(false);
  const [rssData, setRssData] = useState(null);

  const [savedNiches, setSavedNiches] = useState([]);
  const [saveMarket, setSaveMarket] = useState('Health & Mobility');
  const [saveNiche, setSaveNiche] = useState('Posture & Back Relief');
  const [saveSubNiche, setSaveSubNiche] = useState('');

  useEffect(() => {
    api.getMarkets().then(setMarkets).catch(() => {});
    api.listNiches().then(setSavedNiches).catch(() => {});
    loadRss('GB');
  }, []);

  async function loadRss(targetGeo) {
    setRssLoading(true);
    try {
      const res = await api.getTrendingRss(targetGeo);
      setRssData(res);
    } catch (err) {
      setRssData({ geo: targetGeo, items: [], error: err.message });
    } finally {
      setRssLoading(false);
    }
  }

  async function runValidation(e, overrideKw, overrideGeo) {
    if (e) e.preventDefault();
    const kw = (overrideKw ?? keyword).trim();
    const g = overrideGeo ?? geo;
    if (!kw) return;
    setKeyword(kw);
    setGeo(g);
    setLoading(true);
    setError('');
    try {
      const res = await api.validateTrend(kw, g);
      setResult(res);
      setSaveSubNiche(`${kw} (${g})`);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  async function handleTrendsCsvUpload(e) {
    const file = e.target.files?.[0];
    if (!file) return;
    setLoading(true);
    setError('');
    try {
      const res = await api.uploadTrendsCsv(file, geo);
      setResult({
        ...res,
        google_suggest: [],
        sub_niche_angles: [],
        source_note: 'Parsed directly from your uploaded Google Trends multiTimeline.csv file.',
      });
      setKeyword(res.keyword);
      setSaveSubNiche(`${res.keyword} (${geo})`);
      onNotify(`Analyzed Google Trends CSV for "${res.keyword}"`);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
      e.target.value = '';
    }
  }

  async function handleSaveNiche() {
    if (!result) return;
    try {
      await api.saveNiche({
        market: saveMarket || 'General Health',
        niche: saveNiche || result.keyword,
        sub_niche: saveSubNiche || result.keyword,
        keyword: result.keyword,
        target_geo: result.target_geo,
        consistency_score: result.metrics.consistency_score,
        seasonality_index: result.metrics.seasonality_index,
        yoy_growth_pct: result.metrics.yoy_growth_pct,
        eu_advantage_score: result.metrics.eu_advantage_score,
        verdict: result.metrics.verdict,
        data_source: result.data_source,
        trend_series: result.series || [],
        notes: (result.metrics.guidance || []).join(' '),
      });
      const updated = await api.listNiches();
      setSavedNiches(updated);
      onDataChanged();
      onNotify(`Saved "${result.keyword}" (${result.target_geo}) to Niche Vault`);
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleDeleteNiche(id) {
    try {
      await api.deleteNiche(id);
      setSavedNiches((prev) => prev.filter((n) => n.id !== id));
      onDataChanged();
      onNotify('Removed niche from vault');
    } catch (err) {
      setError(err.message);
    }
  }

  const verdictBadge = (verdict) => {
    if (!verdict) return 'badge-neutral';
    if (verdict.includes('Strong')) return 'badge-scale';
    if (verdict.includes('Promising')) return 'badge-hold';
    return 'badge-kill';
  };

  return (
    <div className="stack-md">
      <section className="panel">
        <div className="panel-header">
          <div>
            <h2 className="panel-title">5-Year Evergreen Demand &amp; European Market Validator</h2>
            <p className="panel-subtitle">
              Spend your daily research hour verifying consistent 5-year demand in lower-CPM European markets (GB, DE, FR, NL, SE, ES, IT) before testing ads.
            </p>
          </div>
          <label className="btn btn-secondary btn-sm" style={{ cursor: 'pointer' }}>
            <Upload size={14} /> Import Google Trends CSV
            <input
              id="input-trends-csv"
              type="file"
              accept=".csv,text/csv"
              style={{ display: 'none' }}
              onChange={handleTrendsCsvUpload}
            />
          </label>
        </div>

        <form onSubmit={runValidation} className="form-grid" style={{ alignItems: 'end' }}>
          <div className="field" style={{ gridColumn: 'span 2' }}>
            <label htmlFor="input-trend-keyword">Product or Niche Keyword</label>
            <input
              id="input-trend-keyword"
              className="input"
              value={keyword}
              onChange={(e) => setKeyword(e.target.value)}
              placeholder="e.g., lumbar support pillow, cooling blanket, red light therapy, compression socks"
            />
          </div>
          <div className="field">
            <label htmlFor="select-trend-geo">Target Market (EU Recommended)</label>
            <select
              id="select-trend-geo"
              className="select"
              value={geo}
              onChange={(e) => setGeo(e.target.value)}
            >
              {(markets.length
                ? markets
                : [
                    { code: 'GB', name: 'United Kingdom', region: 'Europe' },
                    { code: 'DE', name: 'Germany', region: 'Europe' },
                    { code: 'FR', name: 'France', region: 'Europe' },
                    { code: 'NL', name: 'Netherlands', region: 'Europe' },
                    { code: 'US', name: 'United States', region: 'North America' },
                  ]
              ).map((m) => (
                <option key={m.code} value={m.code}>
                  {m.code} · {m.name} ({m.region === 'Europe' ? 'EU' : 'NA'})
                </option>
              ))}
            </select>
          </div>
          <div>
            <button id="btn-run-trend" type="submit" className="btn btn-primary" style={{ width: '100%' }} disabled={loading}>
              <Search size={15} /> {loading ? 'Validating 5Y Demand...' : 'Validate 5-Year Demand'}
            </button>
          </div>
        </form>

        <div className="row-wrap" style={{ marginTop: 12 }}>
          <span style={{ fontSize: 12, color: 'var(--ink-muted)' }}>Quick test niches:</span>
          {['posture corrector', 'weighted blanket', 'acupressure mat', 'knee brace', 'red light therapy'].map((preset) => (
            <button
              key={preset}
              type="button"
              className="btn btn-ghost btn-sm"
              onClick={() => runValidation(null, preset, geo)}
            >
              {preset}
            </button>
          ))}
        </div>

        {error && (
          <div className="callout callout-kill" style={{ marginTop: 14 }}>
            {error}
          </div>
        )}

        {result && (
          <div className="stack-md" style={{ marginTop: 20 }}>
            <div className="kpi-grid">
              <div className="kpi-card">
                <div className="kpi-label">5Y Consistency Score</div>
                <div className="kpi-value">{result.metrics.consistency_score}</div>
                <div className="kpi-meta">
                  <span className={`badge ${verdictBadge(result.metrics.verdict)}`}>{result.metrics.verdict}</span>
                </div>
              </div>
              <div className="kpi-card">
                <div className="kpi-label">Seasonality Index</div>
                <div className="kpi-value">{result.metrics.seasonality_index}</div>
                <div className="kpi-meta">&lt; 0.22 = Steady Year-Round Evergreen</div>
              </div>
              <div className="kpi-card">
                <div className="kpi-label">Multi-Year Growth</div>
                <div className="kpi-value">
                  {result.metrics.yoy_growth_pct >= 0 ? '+' : ''}
                  {result.metrics.yoy_growth_pct}%
                </div>
                <div className="kpi-meta">Recent 12m vs baseline 12m</div>
              </div>
              <div className="kpi-card">
                <div className="kpi-label">EU Market Edge ({result.target_geo})</div>
                <div className="kpi-value">{result.metrics.eu_advantage_score}</div>
                <div className="kpi-meta">
                  {result.target_geo === 'US' ? 'High US CPM competition' : 'Lower EU Meta auction density'}
                </div>
              </div>
            </div>

            <TrendChart series={result.series} keyword={`${result.keyword} (${result.target_geo})`} />

            <div className="callout">
              <div style={{ fontWeight: 600, marginBottom: 4 }}>Data Source: {result.data_source}</div>
              <div style={{ fontSize: 12.5, color: 'var(--ink-secondary)' }}>{result.source_note}</div>
              <ul style={{ margin: '8px 0 10px 18px', padding: 0 }}>
                {(result.metrics.guidance || []).map((g, i) => (
                  <li key={i} style={{ marginBottom: 3 }}>
                    {g}
                  </li>
                ))}
              </ul>
              <div className="row-wrap">
                {result.links?.google_trends_5y && (
                  <a href={result.links.google_trends_5y} target="_blank" rel="noreferrer" className="btn btn-secondary btn-sm">
                    Open Google Trends 5Y ({result.target_geo}) <ExternalLink size={13} />
                  </a>
                )}
                {result.links?.meta_ad_library && (
                  <a href={result.links.meta_ad_library} target="_blank" rel="noreferrer" className="btn btn-secondary btn-sm">
                    Inspect Meta Ad Library ({result.target_geo}) <ExternalLink size={13} />
                  </a>
                )}
              </div>
            </div>

            {result.sub_niche_angles && result.sub_niche_angles.length > 0 && (
              <div>
                <h3 style={{ fontSize: 14, fontWeight: 700, margin: '0 0 10px' }}>
                  Market → Niche → Deep Sub-Niche Narrowing (Live {result.target_geo} Google Suggest)
                </h3>
                <div className="grid-3">
                  {result.sub_niche_angles.map((sn, idx) => (
                    <div
                      key={idx}
                      style={{
                        border: '1px solid var(--border-hairline)',
                        borderRadius: 'var(--radius-sm)',
                        padding: '12px 14px',
                        background: '#faf8f4',
                      }}
                    >
                      <div style={{ fontWeight: 600, fontSize: 13.5 }}>{sn.sub_niche}</div>
                      <div style={{ fontSize: 12, color: 'var(--brand-emerald)', marginTop: 4 }}>{sn.angle}</div>
                      <div style={{ fontSize: 12, color: 'var(--ink-secondary)', marginTop: 4 }}>{sn.positioning}</div>
                      <button
                        type="button"
                        className="btn btn-ghost btn-sm"
                        style={{ marginTop: 6, paddingLeft: 0 }}
                        onClick={() => setSaveSubNiche(sn.sub_niche)}
                      >
                        Use as Sub-Niche →
                      </button>
                    </div>
                  ))}
                </div>
              </div>
            )}

            <div
              style={{
                borderTop: '1px solid var(--border-hairline)',
                paddingTop: 16,
                display: 'grid',
                gridTemplateColumns: 'repeat(auto-fit, minmax(170px, 1fr))',
                gap: 12,
                alignItems: 'end',
              }}
            >
              <div className="field">
                <label>Market</label>
                <input className="input" value={saveMarket} onChange={(e) => setSaveMarket(e.target.value)} />
              </div>
              <div className="field">
                <label>Niche</label>
                <input className="input" value={saveNiche} onChange={(e) => setSaveNiche(e.target.value)} />
              </div>
              <div className="field">
                <label>Deep Sub-Niche</label>
                <input className="input" value={saveSubNiche} onChange={(e) => setSaveSubNiche(e.target.value)} />
              </div>
              <button id="btn-save-niche" type="button" className="btn btn-primary" onClick={handleSaveNiche}>
                <BookmarkPlus size={15} /> Save to Niche Vault
              </button>
            </div>
          </div>
        )}
      </section>

      <div className="grid-split-wide">
        <section className="panel">
          <div className="panel-header">
            <div>
              <h2 className="panel-title">Saved Sub-Niche Vault ({savedNiches.length})</h2>
              <p className="panel-subtitle">Shortlisted evergreen sub-niches ready for Reddit pain validation and product sourcing.</p>
            </div>
          </div>
          {savedNiches.length === 0 ? (
            <div className="empty-state">No saved niches yet. Validate a keyword above and save your winners.</div>
          ) : (
            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Sub-Niche &amp; Keyword</th>
                    <th>Geo</th>
                    <th className="num">5Y Score</th>
                    <th className="num">Growth</th>
                    <th>Verdict</th>
                    <th />
                  </tr>
                </thead>
                <tbody>
                  {savedNiches.map((n) => (
                    <tr key={n.id}>
                      <td>
                        <div style={{ fontWeight: 600 }}>{n.sub_niche}</div>
                        <div style={{ fontSize: 12, color: 'var(--ink-muted)' }}>
                          {n.market} → {n.niche} · <code>{n.keyword}</code>
                        </div>
                      </td>
                      <td>
                        <span className="badge badge-neutral mono">{n.target_geo}</span>
                      </td>
                      <td className="num">{n.consistency_score}</td>
                      <td className="num">
                        {n.yoy_growth_pct >= 0 ? '+' : ''}
                        {n.yoy_growth_pct}%
                      </td>
                      <td>
                        <span className={`badge ${verdictBadge(n.verdict)}`}>{n.verdict}</span>
                      </td>
                      <td>
                        <button
                          type="button"
                          className="btn btn-ghost btn-sm"
                          onClick={() => handleDeleteNiche(n.id)}
                          aria-label={`Delete ${n.sub_niche}`}
                        >
                          <Trash2 size={14} />
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>

        <section className="panel">
          <div className="panel-header">
            <div>
              <h2 className="panel-title">Live Google Trends EU Radar</h2>
              <p className="panel-subtitle">Real-time regional trending feed from Google Trends RSS.</p>
            </div>
            <div className="row-wrap" style={{ gap: 6 }}>
              <select
                aria-label="Trending RSS country"
                className="select"
                style={{ width: 92, padding: '6px 8px', fontSize: 12.5 }}
                value={rssGeo}
                onChange={(e) => {
                  setRssGeo(e.target.value);
                  loadRss(e.target.value);
                }}
              >
                {['GB', 'DE', 'FR', 'NL', 'ES', 'IT', 'SE', 'US'].map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>
              <button type="button" className="btn btn-secondary btn-sm" onClick={() => loadRss(rssGeo)} disabled={rssLoading}>
                <RefreshCw size={13} />
              </button>
            </div>
          </div>

          {rssLoading ? (
            <div className="empty-state">Fetching live Google Trends RSS ({rssGeo})...</div>
          ) : rssData?.error ? (
            <div className="callout callout-warn">{rssData.error}</div>
          ) : (
            <div style={{ maxHeight: 390, overflowY: 'auto' }}>
              {(rssData?.items || []).slice(0, 12).map((item, idx) => (
                <div key={idx} className="split-list-item">
                  <div style={{ minWidth: 0 }}>
                    <div style={{ fontWeight: 600, fontSize: 13 }}>{item.title}</div>
                    {item.context && (
                      <div style={{ fontSize: 12, color: 'var(--ink-muted)', marginTop: 2 }}>{item.context}</div>
                    )}
                  </div>
                  <div className="row-wrap" style={{ gap: 6, flexShrink: 0 }}>
                    <span className="badge badge-info mono">{item.approx_traffic}</span>
                    <button
                      type="button"
                      className="btn btn-ghost btn-sm"
                      onClick={() => runValidation(null, item.title, rssGeo)}
                    >
                      Test 5Y
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
