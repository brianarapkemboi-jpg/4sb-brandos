import React, { useEffect, useState } from 'react';
import { ArrowRight, CheckCircle2, Globe2, Layers, ShieldAlert, TrendingUp } from 'lucide-react';
import { api } from '../api';

const STAGE_LABELS = {
  research: { label: 'Researching', cls: 'badge-neutral' },
  test_cj_zendrop: { label: 'Testing (CJ / Zendrop)', cls: 'badge-info' },
  validated_winner: { label: 'Validated Winner', cls: 'badge-hold' },
  private_agent_branded: { label: 'Private Agent Branded', cls: 'badge-scale' },
};

export default function OverviewCommand({ onNavigate, refreshKey }) {
  const [data, setData] = useState(null);
  const [error, setError] = useState('');

  useEffect(() => {
    let alive = true;
    api
      .getOverview()
      .then((res) => {
        if (alive) setData(res);
      })
      .catch((err) => {
        if (alive) setError(err.message);
      });
    return () => {
      alive = false;
    };
  }, [refreshKey]);

  if (error) {
    return <div className="callout callout-kill">Could not load system overview: {error}</div>;
  }
  if (!data) {
    return <div className="panel">Loading command overview...</div>;
  }

  const { counts, avg_selling_price, stage_counts, latest_snapshot, recent_products, recent_niches } = data;

  const pipelineSteps = [
    {
      num: '01',
      tab: 'trends',
      title: 'EU 5-Year Trends',
      stat: `${counts.evergreen_niches} evergreen · ${counts.eu_niches} EU markets`,
    },
    {
      num: '02',
      tab: 'reddit',
      title: 'Reddit Pain Miner',
      stat: `${counts.pain_points} buyer pain points logged`,
    },
    {
      num: '03',
      tab: 'products',
      title: 'Pricing & Sourcing',
      stat: `${counts.products} products · ${stage_counts.private_agent_branded} private-label`,
    },
    {
      num: '04',
      tab: 'competitors',
      title: '4SB Competitor Vault',
      stat: `${counts.proven_competitors} active 30+ day benchmarks`,
    },
    {
      num: '05',
      tab: 'meta',
      title: 'Meta 4SB Kill / Scale',
      stat: latest_snapshot
        ? `${latest_snapshot.blended_roas}x ROAS · ${latest_snapshot.kill_count} kills`
        : `${counts.blueprints} blueprints · Upload CSV`,
    },
  ];

  return (
    <div className="stack-md">
      <div className="kpi-grid">
        <div className="kpi-card">
          <div className="kpi-label">Avg Brand Selling Price</div>
          <div className="kpi-value">${avg_selling_price.toFixed(0)}</div>
          <div className="kpi-meta">Target sweet spot: $80–$150 (avoids $20–$40 wars)</div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">EU Validated Sub-Niches</div>
          <div className="kpi-value">
            {counts.eu_niches}
            <span style={{ fontSize: 15, color: 'var(--ink-muted)', fontWeight: 400 }}> / {counts.niches}</span>
          </div>
          <div className="kpi-meta">{counts.evergreen_niches} pass 5-year steady demand floor</div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">Test-to-Brand Graduates</div>
          <div className="kpi-value">
            {stage_counts.validated_winner + stage_counts.private_agent_branded}
          </div>
          <div className="kpi-meta">
            {stage_counts.test_cj_zendrop} testing · {stage_counts.private_agent_branded} with Private Agent
          </div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">Latest Meta 4SB Snapshot</div>
          <div className="kpi-value">
            {latest_snapshot ? `${latest_snapshot.blended_roas.toFixed(2)}x` : 'Ready'}
          </div>
          <div className="kpi-meta">
            {latest_snapshot
              ? `${latest_snapshot.scale_count} scale · ${latest_snapshot.kill_count} kill · ${latest_snapshot.warning_count} guardrails`
              : 'Import Ads Manager CSV in Step 05'}
          </div>
        </div>
      </div>

      <section className="panel">
        <div className="panel-header">
          <div>
            <h2 className="panel-title">Test-to-Brand Execution Pipeline</h2>
            <p className="panel-subtitle">
              Follow the exact sequence from Shavaan Singh&apos;s 4SB Strategy and Supply Handlers&apos; European branding model.
            </p>
          </div>
          <div className="row-wrap" style={{ gap: 8 }}>
            <button
              id="btn-jump-radar"
              type="button"
              className="btn btn-secondary btn-sm"
              onClick={() => onNavigate('radar')}
            >
              90D Evergreen Radar
            </button>
            <button
              id="btn-jump-meta"
              type="button"
              className="btn btn-primary btn-sm"
              onClick={() => onNavigate('meta')}
            >
              Open 4SB Kill/Scale Engine <ArrowRight size={14} />
            </button>
          </div>
        </div>
        <div className="pipeline-strip">
          {pipelineSteps.map((step) => (
            <button
              key={step.tab}
              type="button"
              className="pipeline-step"
              onClick={() => onNavigate(step.tab)}
            >
              <div className="pipeline-step-num">STEP {step.num}</div>
              <div className="pipeline-step-title">{step.title}</div>
              <div className="pipeline-step-count">{step.stat}</div>
            </button>
          ))}
        </div>
      </section>

      <div className="grid-split-wide">
        <section className="panel">
          <div className="panel-header">
            <div>
              <h2 className="panel-title">Active Brand &amp; Sourcing Portfolio</h2>
              <p className="panel-subtitle">
                Validate via CJ / Zendrop first, then graduate winning products to Private Sourcing Agents for custom branding.
              </p>
            </div>
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              onClick={() => onNavigate('products')}
            >
              Manage Products
            </button>
          </div>
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Product / Sub-Niche</th>
                  <th>Market</th>
                  <th className="num">Price</th>
                  <th>Stage</th>
                  <th>Launch Readiness</th>
                </tr>
              </thead>
              <tbody>
                {recent_products.map((p) => {
                  const st = STAGE_LABELS[p.sourcing_stage] || STAGE_LABELS.research;
                  return (
                    <tr key={p.id}>
                      <td>
                        <div style={{ fontWeight: 600 }}>{p.name}</div>
                        <div style={{ fontSize: 12, color: 'var(--ink-muted)' }}>{p.sub_niche}</div>
                      </td>
                      <td>
                        <span className="badge badge-neutral mono">{p.target_geo}</span>
                      </td>
                      <td className="num">${Number(p.selling_price).toFixed(0)}</td>
                      <td>
                        <span className={`badge ${st.cls}`}>{st.label}</span>
                      </td>
                      <td>
                        <div className="row-wrap" style={{ gap: 6 }}>
                          <span className={`badge ${p.shopify_ready ? 'badge-scale' : 'badge-neutral'}`}>
                            Shopify {p.shopify_ready ? 'OK' : 'Pending'}
                          </span>
                          <span className={`badge ${p.email_ltv_ready ? 'badge-scale' : 'badge-neutral'}`}>
                            Email LTV {p.email_ltv_ready ? 'OK' : 'Pending'}
                          </span>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </section>

        <section className="panel">
          <div className="panel-header">
            <div>
              <h2 className="panel-title">Enforced 4SB &amp; Supply Chain Rules</h2>
              <p className="panel-subtitle">Hard-coded guardrails active across every module.</p>
            </div>
          </div>
          <div className="stack-sm">
            <div className="split-list-item" style={{ paddingTop: 0 }}>
              <div>
                <div style={{ fontWeight: 600, display: 'flex', alignItems: 'center', gap: 6 }}>
                  <Globe2 size={15} color="var(--brand-emerald)" /> European Markets Over Saturated US
                </div>
                <div style={{ fontSize: 12.5, color: 'var(--ink-secondary)', marginTop: 3 }}>
                  Prioritize UK, DE, FR, NL, SE, ES, IT with 5-year steady demand instead of burning ad spend in US dropship auctions.
                </div>
              </div>
            </div>
            <div className="split-list-item">
              <div>
                <div style={{ fontWeight: 600, display: 'flex', alignItems: 'center', gap: 6 }}>
                  <TrendingUp size={15} color="var(--brand-emerald)" /> Exact Pricing Formula
                </div>
                <div className="mono" style={{ fontSize: 12, color: 'var(--ink-secondary)', marginTop: 4 }}>
                  Price = (COGS + Shipping [$5–$10] + Ad [$20]) × 2
                </div>
              </div>
            </div>
            <div className="split-list-item">
              <div>
                <div style={{ fontWeight: 600, display: 'flex', alignItems: 'center', gap: 6 }}>
                  <Layers size={15} color="var(--brand-emerald)" /> 4SB Launch Architecture ($50–$70/day ABO)
                </div>
                <div style={{ fontSize: 12.5, color: 'var(--ink-secondary)', marginTop: 3 }}>
                  80% Cold (3 ad sets @ $20–$35/day, max 4 creatives each: Videos + Carousels + Statics) + 20% Master Retargeting (30d 25% VV, LPV, IG visits).
                </div>
              </div>
            </div>
            <div className="split-list-item">
              <div>
                <div style={{ fontWeight: 600, display: 'flex', alignItems: 'center', gap: 6 }}>
                  <ShieldAlert size={15} color="var(--status-kill-fg)" /> Kill &amp; Scale Discipline
                </div>
                <div style={{ fontSize: 12.5, color: 'var(--ink-secondary)', marginTop: 3 }}>
                  Wait 3–4 days · Kill creatives &gt;$50 spend with 0 sales · Inspect hidden winners inside weak ad sets · Scale +20–30% every 2–3 days.
                </div>
              </div>
            </div>
            <div className="split-list-item">
              <div>
                <div style={{ fontWeight: 600, display: 'flex', alignItems: 'center', gap: 6 }}>
                  <CheckCircle2 size={15} color="var(--brand-emerald)" /> Saved EU Evergreen Niches ({recent_niches.length})
                </div>
                <div className="row-wrap" style={{ marginTop: 6 }}>
                  {recent_niches.map((n) => (
                    <span key={n.id} className="badge badge-neutral">
                      {n.target_geo} · {n.keyword} ({n.consistency_score})
                    </span>
                  ))}
                </div>
              </div>
            </div>
          </div>
        </section>
      </div>
    </div>
  );
}
