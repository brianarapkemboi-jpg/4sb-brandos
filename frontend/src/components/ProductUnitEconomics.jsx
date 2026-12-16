import React, { useEffect, useState } from 'react';
import { Calculator, CheckCircle2, Plus, ShieldAlert, Trash2, XCircle } from 'lucide-react';
import { api } from '../api';

const STAGES = [
  { value: 'research', label: '1. Researching' },
  { value: 'test_cj_zendrop', label: '2. Test Phase (CJ / Zendrop)' },
  { value: 'validated_winner', label: '3. Validated Winner (4SB)' },
  { value: 'private_agent_branded', label: '4. Private Agent + EU 3PL' },
];

export default function ProductUnitEconomics({ onNotify, onDataChanged }) {
  const [form, setForm] = useState({
    name: 'Organic Linen Acupressure Mat',
    sub_niche: 'Desk Workers 35-55 Back Tension',
    target_geo: 'DE',
    cogs: 22,
    shipping_buffer: 8,
    marketing_expense: 20,
    custom_selling_price: '100',
    private_agent_cogs: 13.5,
    return_rate_pct: 8,
    return_handling_cost: 6,
    non_eu_origin: true,
    has_eu_responsible_person: false,
    has_mdr_ce_docs: false,
    ad_claims: '',
    supplier_orders: 350,
    supplier_rating: 4.7,
    verified_photos: true,
    evergreen_problem: true,
    sourcing_stage: 'test_cj_zendrop',
    notes: '',
  });

  const [evalData, setEvalData] = useState(null);
  const [products, setProducts] = useState([]);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    api.listProducts().then(setProducts).catch(() => {});
  }, []);

  useEffect(() => {
    const timer = setTimeout(() => {
      const cogs = Number(form.cogs);
      if (!cogs || cogs <= 0) return;
      api
        .evaluatePricing({
          cogs,
          shipping_buffer: Number(form.shipping_buffer) || 0,
          marketing_expense: Number(form.marketing_expense) || 0,
          custom_selling_price: form.custom_selling_price ? Number(form.custom_selling_price) : null,
          private_agent_cogs: form.private_agent_cogs ? Number(form.private_agent_cogs) : null,
          supplier_orders: Number(form.supplier_orders) || 0,
          supplier_rating: Number(form.supplier_rating) || 0,
          verified_photos: form.verified_photos,
          evergreen_problem: form.evergreen_problem,
          target_geo: form.target_geo,
          non_eu_origin: form.non_eu_origin,
          return_rate_pct: Number(form.return_rate_pct) || 0,
          return_handling_cost: Number(form.return_handling_cost) || 0,
          product_name: form.name,
          keyword: form.sub_niche,
          ad_claims: form.ad_claims,
          has_eu_responsible_person: form.has_eu_responsible_person,
          has_mdr_ce_docs: form.has_mdr_ce_docs,
        })
        .then(setEvalData)
        .catch(() => {});
    }, 150);
    return () => clearTimeout(timer);
  }, [
    form.name,
    form.sub_niche,
    form.target_geo,
    form.cogs,
    form.shipping_buffer,
    form.marketing_expense,
    form.custom_selling_price,
    form.private_agent_cogs,
    form.return_rate_pct,
    form.return_handling_cost,
    form.non_eu_origin,
    form.has_eu_responsible_person,
    form.has_mdr_ce_docs,
    form.ad_claims,
    form.supplier_orders,
    form.supplier_rating,
    form.verified_photos,
    form.evergreen_problem,
  ]);

  function updateField(key, value) {
    setForm((prev) => ({ ...prev, [key]: value }));
  }

  async function handleSaveProduct(e) {
    e.preventDefault();
    if (!form.name.trim() || !form.sub_niche.trim()) {
      setError('Enter both a Product Name and Deep Sub-Niche to save.');
      return;
    }
    setSaving(true);
    setError('');
    try {
      await api.createProduct({
        name: form.name.trim(),
        sub_niche: form.sub_niche.trim(),
        target_geo: form.target_geo,
        cogs: Number(form.cogs),
        shipping_buffer: Number(form.shipping_buffer) || 0,
        marketing_expense: Number(form.marketing_expense) || 0,
        selling_price: form.custom_selling_price ? Number(form.custom_selling_price) : null,
        private_agent_cogs: form.private_agent_cogs ? Number(form.private_agent_cogs) : null,
        supplier_orders: Number(form.supplier_orders) || 0,
        supplier_rating: Number(form.supplier_rating) || 0,
        verified_photos: form.verified_photos,
        evergreen_problem: form.evergreen_problem,
        sourcing_stage: form.sourcing_stage,
        notes: form.notes,
      });
      const updated = await api.listProducts();
      setProducts(updated);
      onDataChanged();
      onNotify('Saved product to EU Test-to-Brand Pipeline');
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  }

  async function handlePatch(id, patch) {
    try {
      const updatedItem = await api.updateProduct(id, patch);
      setProducts((prev) => prev.map((p) => (p.id === id ? updatedItem : p)));
      onDataChanged();
      onNotify('Updated product pipeline status');
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleDelete(id) {
    try {
      await api.deleteProduct(id);
      setProducts((prev) => prev.filter((p) => p.id !== id));
      onDataChanged();
      onNotify('Deleted product');
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleSendToStore(p) {
    try {
      const created = await api.publishStorefront({
        product_name: p.name,
        keyword: p.sub_niche || p.name,
        sub_niche: p.sub_niche,
        target_geo: p.target_geo,
        cogs: Number(p.cogs),
        shipping_buffer: Number(p.shipping_buffer),
        selling_price: Number(p.selling_price),
      });
      onNotify(`Published "${created.product_name}" to Storefront (/store/p/${created.slug}) & Launch Kits!`);
    } catch (err) {
      setError(err.message);
    }
  }

  const sym = evalData?.currency_symbol || '€';

  return (
    <div className="stack-md">
      <div className="grid-split-wide">
        <section className="panel">
          <div className="panel-header">
            <div>
              <h2 className="panel-title">True EU Landed Profit Math &amp; Compliance Gate</h2>
              <p className="panel-subtitle">
                Calculates exact <strong>VAT deduction</strong>, <strong>2026 EU €3/item non-EU parcel duty</strong>, payment fees, returns reserve, and <strong>GPSR / MDR Hard Stops</strong>.
              </p>
            </div>
          </div>

          <form onSubmit={handleSaveProduct} className="stack-sm">
            <div className="form-grid">
              <div className="field">
                <label htmlFor="prod-name">Product / Brand Offer Name</label>
                <input
                  id="prod-name"
                  className="input"
                  value={form.name}
                  onChange={(e) => updateField('name', e.target.value)}
                />
              </div>
              <div className="field">
                <label htmlFor="prod-subniche">Deep Sub-Niche / Keyword</label>
                <input
                  id="prod-subniche"
                  className="input"
                  value={form.sub_niche}
                  onChange={(e) => updateField('sub_niche', e.target.value)}
                />
              </div>
              <div className="field">
                <label htmlFor="prod-geo">Target Market (VAT Auto-Loaded)</label>
                <select id="prod-geo" className="select" value={form.target_geo} onChange={(e) => updateField('target_geo', e.target.value)}>
                  <option value="DE">DE · Germany (19% VAT + €3 Duty)</option>
                  <option value="FR">FR · France (20% VAT + €3 Duty)</option>
                  <option value="NL">NL · Netherlands (21% VAT + €3 Duty)</option>
                  <option value="ES">ES · Spain (21% VAT + €3 Duty)</option>
                  <option value="IT">IT · Italy (22% VAT + €3 Duty)</option>
                  <option value="PL">PL · Poland (23% VAT + €3 Duty)</option>
                  <option value="SE">SE · Sweden (25% VAT + €3 Duty)</option>
                  <option value="GB">GB · United Kingdom (20% VAT)</option>
                  <option value="US">US · United States (0% VAT)</option>
                </select>
              </div>
            </div>

            <div className="form-grid">
              <div className="field">
                <label htmlFor="prod-custom-price">Gross Retail Price ({sym})</label>
                <input
                  id="prod-custom-price"
                  type="number"
                  step="1"
                  className="input mono"
                  value={form.custom_selling_price}
                  onChange={(e) => updateField('custom_selling_price', e.target.value)}
                  placeholder={evalData ? `Auto: ${evalData.formula_price}` : '100'}
                />
              </div>
              <div className="field">
                <label htmlFor="prod-cogs">Product COGS ({sym})</label>
                <input id="prod-cogs" type="number" step="0.5" className="input mono" value={form.cogs} onChange={(e) => updateField('cogs', e.target.value)} />
              </div>
              <div className="field">
                <label htmlFor="prod-ship">Shipping ({sym})</label>
                <input id="prod-ship" type="number" step="0.5" className="input mono" value={form.shipping_buffer} onChange={(e) => updateField('shipping_buffer', e.target.value)} />
              </div>
              <div className="field">
                <label htmlFor="prod-ret">Return Rate (%)</label>
                <input id="prod-ret" type="number" step="1" className="input mono" value={form.return_rate_pct} onChange={(e) => updateField('return_rate_pct', e.target.value)} />
              </div>
            </div>

            <div className="form-grid">
              <div className="field">
                <label htmlFor="prod-agent-cogs">Private Agent Factory COGS ({sym})</label>
                <input
                  id="prod-agent-cogs"
                  type="number"
                  step="0.5"
                  className="input mono"
                  value={form.private_agent_cogs}
                  onChange={(e) => updateField('private_agent_cogs', e.target.value)}
                />
              </div>
              <div className="field">
                <label htmlFor="prod-mktg">Target Ad CPA ({sym})</label>
                <input
                  id="prod-mktg"
                  type="number"
                  step="1"
                  className="input mono"
                  value={form.marketing_expense}
                  onChange={(e) => updateField('marketing_expense', e.target.value)}
                />
              </div>
              <div className="field">
                <label htmlFor="prod-orders">Supplier Orders</label>
                <input id="prod-orders" type="number" className="input mono" value={form.supplier_orders} onChange={(e) => updateField('supplier_orders', e.target.value)} />
              </div>
              <div className="field">
                <label htmlFor="prod-rating">Rating (★)</label>
                <input id="prod-rating" type="number" step="0.1" max="5" className="input mono" value={form.supplier_rating} onChange={(e) => updateField('supplier_rating', e.target.value)} />
              </div>
            </div>

            <div className="field">
              <label htmlFor="prod-claims">Planned Ad Claims (checked against EU MDR &amp; Legal Hard Stops)</label>
              <input
                id="prod-claims"
                className="input"
                value={form.ad_claims}
                onChange={(e) => updateField('ad_claims', e.target.value)}
                placeholder="e.g., Test typing 'red light therapy' or 'cures arthritis' to verify Compliance Hard Stops"
              />
            </div>

            <div className="row-wrap" style={{ gap: 16, marginTop: 4 }}>
              <label className="checkbox-row">
                <input type="checkbox" checked={form.non_eu_origin} onChange={(e) => updateField('non_eu_origin', e.target.checked)} />
                Ships from Outside EU (€3/item duty ≤€150 + GPSR)
              </label>
              <label className="checkbox-row">
                <input
                  type="checkbox"
                  checked={form.has_eu_responsible_person}
                  onChange={(e) => updateField('has_eu_responsible_person', e.target.checked)}
                />
                EU GPSR Responsible Person Appointed
              </label>
              <label className="checkbox-row">
                <input type="checkbox" checked={form.has_mdr_ce_docs} onChange={(e) => updateField('has_mdr_ce_docs', e.target.checked)} />
                CE / MDR Docs Verified
              </label>
            </div>

            {error && <div className="callout callout-kill">{error}</div>}

            <div className="row-wrap" style={{ marginTop: 4 }}>
              <button id="btn-save-product" type="submit" className="btn btn-primary" disabled={saving}>
                <Plus size={15} /> {saving ? 'Saving...' : 'Save Product to Pipeline'}
              </button>
            </div>
          </form>
        </section>

        <section className="panel">
          <div className="panel-header">
            <div>
              <h2 className="panel-title">EU Landed Profit Waterfall &amp; Hard Stops</h2>
              <p className="panel-subtitle">Exact net left before ads after VAT, €3 duty, fees &amp; returns.</p>
            </div>
            {evalData && (
              <span
                className={`badge mono ${
                  evalData.hard_stop_rejected
                    ? 'badge-kill'
                    : evalData.compliance?.risk_level === 'high'
                    ? 'badge-hold'
                    : evalData.qualification_score >= 82
                    ? 'badge-scale'
                    : 'badge-hold'
                }`}
              >
                {evalData.grade}
              </span>
            )}
          </div>

          {evalData ? (
            <div className="stack-sm">
              {evalData.hard_stop_rejected && (
                <div className="callout callout-kill">
                  <strong>REJECTED — HARD STOP:</strong> {evalData.hard_stop_reasons.join(' · ')}
                </div>
              )}

              <div className="code-block" style={{ fontSize: 12 }}>
                {`Gross Sale (${evalData.target_geo}):          ${sym}${evalData.selling_price.toFixed(2)}\n`}
                {`- VAT (${evalData.vat_rate_pct}%):              -${sym}${evalData.vat_amount.toFixed(2)}  → Net ${sym}${evalData.net_revenue_ex_vat.toFixed(2)}\n`}
                {`- Product COGS:            -${sym}${Number(form.cogs).toFixed(2)}\n`}
                {`- Shipping:                -${sym}${Number(form.shipping_buffer).toFixed(2)}\n`}
                {`- EU €3 Parcel Duty:       -${sym}${evalData.eu_parcel_duty.toFixed(2)}\n`}
                {`- Payment Fees (2.9%+0.3): -${sym}${evalData.payment_fee.toFixed(2)}\n`}
                {`= Before Ads & Returns:     ${sym}${evalData.contribution_before_ads_and_returns.toFixed(2)}\n`}
                {`- Returns Reserve (${evalData.return_rate_pct}%):   -${sym}${evalData.expected_returns_reserve.toFixed(2)}\n`}
                {`= TRUE MAX CPA (BE ${evalData.breakeven_roas}x):  ${sym}${evalData.true_contribution_before_ads.toFixed(2)}`}
              </div>

              <div
                className={`callout ${
                  evalData.compliance.risk_level === 'critical'
                    ? 'callout-kill'
                    : evalData.compliance.risk_level === 'high' || evalData.compliance.risk_level === 'medium'
                    ? 'callout-warn'
                    : 'callout-good'
                }`}
              >
                <div style={{ fontWeight: 700, display: 'flex', alignItems: 'center', gap: 6 }}>
                  <ShieldAlert size={15} /> EU Compliance Gate: {evalData.compliance.gate_status}
                </div>
                {evalData.compliance.warnings?.map((w, i) => (
                  <div key={i} style={{ fontSize: 12, marginTop: 4 }}>
                    • {w}
                  </div>
                ))}
                {evalData.compliance.mdr_flags?.map((m, i) => (
                  <div key={i} style={{ fontSize: 12, marginTop: 4 }}>
                    • <strong>{m.trigger}:</strong> {m.rule}
                  </div>
                ))}
              </div>

              <div className="callout callout-good">
                <div style={{ fontWeight: 700, display: 'flex', alignItems: 'center', gap: 6 }}>
                  <Calculator size={15} /> Private Agent + EU 3PL Uplift (Eliminates €3 Parcel Duty)
                </div>
                <div style={{ marginTop: 5, fontSize: 12.5 }}>
                  Net profit/order (@ {sym}
                  {Number(form.marketing_expense)} CPA):{' '}
                  <strong className="mono">
                    {sym}
                    {evalData.private_label_comparison.test_phase_net_profit.toFixed(2)}
                  </strong>{' '}
                  →{' '}
                  <strong className="mono">
                    {sym}
                    {evalData.private_label_comparison.agent_net_profit.toFixed(2)}
                  </strong>{' '}
                  (Break-Even ROAS drops to <strong className="mono">{evalData.private_label_comparison.agent_breakeven_roas}x</strong> ·{' '}
                  <strong className="mono">
                    +{sym}
                    {evalData.private_label_comparison.monthly_uplift_30_orders_day.toLocaleString()}/mo
                  </strong>{' '}
                  at 30 orders/day).
                </div>
              </div>

              <div>
                {evalData.checks.map((c, idx) => (
                  <div key={idx} className="split-list-item" style={{ padding: '8px 0' }}>
                    <div style={{ display: 'flex', gap: 8, alignItems: 'flex-start' }}>
                      {c.passed ? (
                        <CheckCircle2 size={15} color="var(--status-scale-fg)" style={{ marginTop: 2, flexShrink: 0 }} />
                      ) : (
                        <XCircle size={15} color="var(--status-kill-fg)" style={{ marginTop: 2, flexShrink: 0 }} />
                      )}
                      <div>
                        <div style={{ fontWeight: 600, fontSize: 12.5 }}>{c.rule}</div>
                        <div style={{ fontSize: 12, color: 'var(--ink-secondary)' }}>{c.detail}</div>
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          ) : (
            <div className="empty-state">Enter COGS to compute EU landed profit math.</div>
          )}
        </section>
      </div>

      <section className="panel">
        <div className="panel-header">
          <div>
            <h2 className="panel-title">Test-to-Brand Product &amp; Supply Chain Pipeline ({products.length})</h2>
          </div>
        </div>
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Product &amp; Sub-Niche</th>
                <th>Geo</th>
                <th className="num">Price</th>
                <th className="num">True Max CPA</th>
                <th className="num">BE ROAS</th>
                <th>Sourcing Stage</th>
                <th>Store &amp; LTV</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {products.map((p) => (
                <tr key={p.id}>
                  <td>
                    <div style={{ fontWeight: 600 }}>{p.name}</div>
                    <div style={{ fontSize: 12, color: 'var(--ink-muted)' }}>{p.sub_niche}</div>
                  </td>
                  <td>
                    <span className="badge badge-neutral mono">{p.target_geo}</span>
                  </td>
                  <td className="num">
                    {p.economics?.currency_symbol || '€'}
                    {Number(p.selling_price).toFixed(0)}
                  </td>
                  <td className="num">
                    {p.economics?.currency_symbol || '€'}
                    {p.economics?.max_cpa ?? '-'}
                  </td>
                  <td className="num">{p.economics?.breakeven_roas ?? '-'}x</td>
                  <td>
                    <select
                      aria-label={`Stage for ${p.name}`}
                      className="select"
                      style={{ padding: '6px 8px', fontSize: 12, minWidth: 175 }}
                      value={p.sourcing_stage}
                      onChange={(e) => handlePatch(p.id, { sourcing_stage: e.target.value })}
                    >
                      {STAGES.map((s) => (
                        <option key={s.value} value={s.value}>
                          {s.label}
                        </option>
                      ))}
                    </select>
                  </td>
                  <td>
                    <div className="stack-sm" style={{ gap: 5 }}>
                      <label className="checkbox-row" style={{ fontSize: 12 }}>
                        <input type="checkbox" checked={Boolean(p.shopify_ready)} onChange={(e) => handlePatch(p.id, { shopify_ready: e.target.checked })} />
                        Shopify + Shop Pay
                      </label>
                      <label className="checkbox-row" style={{ fontSize: 12 }}>
                        <input type="checkbox" checked={Boolean(p.email_ltv_ready)} onChange={(e) => handlePatch(p.id, { email_ltv_ready: e.target.checked })} />
                        Email LTV Flows
                      </label>
                    </div>
                  </td>
                  <td className="num">
                    <div className="row-wrap" style={{ gap: 4, justifyContent: 'flex-end' }}>
                      <button
                        type="button"
                        className="btn btn-primary btn-sm"
                        onClick={() => handleSendToStore(p)}
                        title="Publish product to /store with SEO, Ads, Sourcing & Sales Kit"
                      >
                        To Store
                      </button>
                      <button type="button" className="btn btn-ghost btn-sm" onClick={() => handleDelete(p.id)} aria-label={`Delete ${p.name}`}>
                        <Trash2 size={14} />
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
