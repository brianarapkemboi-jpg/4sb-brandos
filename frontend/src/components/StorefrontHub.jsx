import React, { useEffect, useState } from 'react';
import {
  Copy,
  Download,
  ExternalLink,
  Package,
  Plus,
  ShoppingBag,
  Store,
  Trash2,
} from 'lucide-react';
import { api } from '../api';

export default function StorefrontHub({ onNotify }) {
  const [listings, setListings] = useState([]);
  const [selected, setSelected] = useState(null);
  const [detailTab, setDetailTab] = useState('seo');
  const [publishing, setPublishing] = useState(false);
  const [error, setError] = useState('');

  const [form, setForm] = useState({
    product_name: 'ErgoKneel Birch Posture Chair',
    keyword: 'ergonomic kneeling chair',
    sub_niche: 'Home Office Professionals 30-55',
    target_geo: 'DE',
    cogs: 28,
    shipping_buffer: 12,
    selling_price: 129,
  });

  useEffect(() => {
    refreshListings();
  }, []);

  async function refreshListings(selectSlug) {
    try {
      const data = await api.listStorefront();
      setListings(data);
      if (selectSlug) {
        const hit = data.find((d) => d.slug === selectSlug);
        if (hit) setSelected(hit);
      } else if (!selected && data.length > 0) {
        setSelected(data[0]);
      } else if (selected) {
        const still = data.find((d) => d.id === selected.id);
        setSelected(still || data[0] || null);
      }
    } catch (err) {
      setError(err.message);
    }
  }

  async function handlePublish(e) {
    e.preventDefault();
    if (!form.product_name.trim() || !form.keyword.trim()) {
      setError('Enter both Product Name and Keyword.');
      return;
    }
    setPublishing(true);
    setError('');
    try {
      const created = await api.publishStorefront({
        product_name: form.product_name.trim(),
        keyword: form.keyword.trim(),
        sub_niche: form.sub_niche.trim(),
        target_geo: form.target_geo,
        cogs: Number(form.cogs),
        shipping_buffer: Number(form.shipping_buffer),
        selling_price: form.selling_price ? Number(form.selling_price) : null,
      });
      await refreshListings(created.slug);
      onNotify(`Published "${created.product_name}" to live storefront (/store/p/${created.slug})`);
    } catch (err) {
      setError(err.message);
    } finally {
      setPublishing(false);
    }
  }

  async function handleDelete(id) {
    try {
      await api.deleteStorefrontListing(id);
      await refreshListings();
      onNotify('Removed product from storefront');
    } catch (err) {
      setError(err.message);
    }
  }

  function copyText(text, label) {
    if (navigator.clipboard) {
      navigator.clipboard.writeText(text);
      onNotify(`Copied ${label}`);
    }
  }

  const kit = selected?.kit || null;
  const sym = selected?.currency_symbol || '€';

  return (
    <div className="stack-md">
      <section className="panel">
        <div className="panel-header">
          <div>
            <h2 className="panel-title" style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
              <Store size={19} color="var(--brand-emerald)" /> Live Customer E-Commerce Storefront &amp; Seller Launch Kits
            </h2>
            <p className="panel-subtitle">
              Send any validated winner straight to your live branded store (<code>/store</code>), with complete SEO tags, Meta &amp; Google ads, EU VAT pricing, supplier RFQ links, and 1-click Shopify CSV export.
            </p>
          </div>
          <div className="row-wrap" style={{ gap: 8 }}>
            <a id="btn-open-live-store" href="/store" className="btn btn-primary btn-sm">
              <ShoppingBag size={14} /> Open Live Storefront (/store)
            </a>
            <a
              id="btn-export-shopify-csv"
              href="/api/storefront/export-shopify-csv"
              download="shopify_products_export.csv"
              className="btn btn-secondary btn-sm"
            >
              <Download size={14} /> Export Shopify CSV
            </a>
          </div>
        </div>

        <form onSubmit={handlePublish} className="form-grid" style={{ alignItems: 'end' }}>
          <div className="field">
            <label htmlFor="sf-name">Brand Product Name</label>
            <input id="sf-name" className="input" value={form.product_name} onChange={(e) => setForm({ ...form, product_name: e.target.value })} />
          </div>
          <div className="field">
            <label htmlFor="sf-kw">Primary Keyword</label>
            <input id="sf-kw" className="input" value={form.keyword} onChange={(e) => setForm({ ...form, keyword: e.target.value })} />
          </div>
          <div className="field">
            <label htmlFor="sf-geo">Target Market</label>
            <select id="sf-geo" className="select" value={form.target_geo} onChange={(e) => setForm({ ...form, target_geo: e.target.value })}>
              {['DE', 'GB', 'FR', 'NL', 'PL', 'IT', 'ES', 'SE', 'US'].map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
            </select>
          </div>
          <div className="field">
            <label htmlFor="sf-price">Retail Price (VAT Incl.)</label>
            <input id="sf-price" type="number" className="input mono" value={form.selling_price} onChange={(e) => setForm({ ...form, selling_price: e.target.value })} />
          </div>
          <div className="field">
            <label htmlFor="sf-cogs">COGS</label>
            <input id="sf-cogs" type="number" className="input mono" value={form.cogs} onChange={(e) => setForm({ ...form, cogs: e.target.value })} />
          </div>
          <button id="btn-publish-storefront" type="submit" className="btn btn-primary" disabled={publishing}>
            <Plus size={15} /> {publishing ? 'Publishing...' : 'Publish to Store'}
          </button>
        </form>

        {error && (
          <div className="callout callout-kill" style={{ marginTop: 12 }}>
            {error}
          </div>
        )}
      </section>

      <div className="grid-storefront-split">
        <section className="panel">
          <div className="panel-header" style={{ marginBottom: 12, paddingBottom: 10 }}>
            <div>
              <h3 className="panel-title">Published Products ({listings.length})</h3>
              <p className="panel-subtitle">Select a product to inspect its full Launch Kit.</p>
            </div>
          </div>

          <div className="stack-sm">
            {listings.map((item) => {
              const active = selected?.id === item.id;
              return (
                <div
                  key={item.id}
                  onClick={() => setSelected(item)}
                  style={{
                    border: active ? '1.5px solid var(--brand-emerald)' : '1px solid var(--border-hairline)',
                    background: active ? 'var(--brand-emerald-soft)' : '#fcfbf8',
                    borderRadius: 'var(--radius-sm)',
                    padding: '12px 14px',
                    cursor: 'pointer',
                  }}
                >
                  <div className="row-wrap" style={{ justifyContent: 'space-between', alignItems: 'flex-start' }}>
                    <div style={{ minWidth: 0, flex: 1 }}>
                      <div style={{ fontWeight: 700, fontSize: 13.5 }}>{item.product_name}</div>
                      <div style={{ fontSize: 12, color: 'var(--ink-secondary)', marginTop: 2 }}>
                        <span className="mono">{item.target_geo}</span> ·{' '}
                        <strong className="mono">
                          {item.currency_symbol}
                          {Number(item.selling_price).toFixed(0)}
                        </strong>{' '}
                        · {item.keyword}
                      </div>
                    </div>
                    <button
                      type="button"
                      className="btn btn-ghost btn-sm"
                      style={{ padding: 4 }}
                      onClick={(e) => {
                        e.stopPropagation();
                        handleDelete(item.id);
                      }}
                      aria-label={`Remove ${item.product_name}`}
                    >
                      <Trash2 size={13} />
                    </button>
                  </div>
                  <div className="row-wrap" style={{ marginTop: 8, gap: 6 }}>
                    <a
                      href={`/store/p/${item.slug}`}
                      className="btn btn-secondary btn-sm"
                      onClick={(e) => e.stopPropagation()}
                    >
                      Open Live Page
                    </a>
                  </div>
                </div>
              );
            })}
          </div>
        </section>

        <section className="panel">
          {!selected || !kit ? (
            <div className="empty-state">Select or publish a product to view its complete SEO, Ads, Pricing, Sourcing &amp; Sales Channel Launch Kit.</div>
          ) : (
            <div className="stack-md">
              <div className="panel-header" style={{ marginBottom: 4, paddingBottom: 12 }}>
                <div>
                  <h2 className="panel-title">{selected.product_name} — Complete Launch Kit</h2>
                  <p className="panel-subtitle">
                    Live URL: <code>/store/p/{selected.slug}</code> · {kit.country_name} ({kit.currency}) · True Max CPA{' '}
                    <strong className="mono">
                      {sym}
                      {kit.economics?.max_cpa}
                    </strong>{' '}
                    (BE ROAS <strong className="mono">{kit.economics?.breakeven_roas}x</strong>)
                  </p>
                </div>
                <a href={`/store/p/${selected.slug}`} className="btn btn-primary btn-sm">
                  View Live Product Page
                </a>
              </div>

              <div className="tabs-bar" style={{ flexWrap: 'wrap' }}>
                {[
                  { id: 'seo', label: 'SEO & Store Page' },
                  { id: 'ads', label: 'Meta & Google Ads' },
                  { id: 'pricing', label: 'Prices & Bundles' },
                  { id: 'source', label: 'Where to Source' },
                  { id: 'sell', label: 'Where to Sell' },
                ].map((t) => (
                  <button
                    key={t.id}
                    id={`tab-kit-${t.id}`}
                    type="button"
                    className={`tab-btn ${detailTab === t.id ? 'active' : ''}`}
                    onClick={() => setDetailTab(t.id)}
                  >
                    {t.label}
                  </button>
                ))}
              </div>

              {/* 1. SEO & STORE PAGE */}
              {detailTab === 'seo' && (
                <div className="stack-sm">
                  <div className="callout">
                    <div>
                      <strong>SEO Title Tag:</strong> {kit.seo.title_tag}
                    </div>
                    <div style={{ marginTop: 6 }}>
                      <strong>Meta Description:</strong> {kit.seo.meta_description}
                    </div>
                    <div style={{ marginTop: 6 }}>
                      <strong>URL Slug:</strong> <code>{kit.seo.url_slug}</code>
                    </div>
                    <div className="row-wrap" style={{ marginTop: 8, gap: 6 }}>
                      {kit.seo.keywords.map((kw) => (
                        <span key={kw} className="badge badge-info">
                          {kw}
                        </span>
                      ))}
                    </div>
                  </div>

                  <div className="row-wrap" style={{ justifyContent: 'space-between' }}>
                    <strong style={{ fontSize: 13 }}>JSON-LD Product Schema (Embedded Live on /store/p/{selected.slug})</strong>
                    <button
                      type="button"
                      className="btn btn-secondary btn-sm"
                      onClick={() => copyText(JSON.stringify(kit.seo.json_ld, null, 2), 'JSON-LD Schema')}
                    >
                      <Copy size={12} /> Copy Schema
                    </button>
                  </div>
                  <div className="code-block" style={{ fontSize: 11.5 }}>
                    {JSON.stringify(kit.seo.json_ld, null, 2)}
                  </div>
                </div>
              )}

              {/* 2. META & GOOGLE ADS */}
              {detailTab === 'ads' && (
                <div className="stack-sm">
                  <div className="row-wrap" style={{ justifyContent: 'space-between' }}>
                    <strong style={{ fontSize: 13 }}>Ready-to-Launch Meta Primary Text (Emoji Scroll-Stopper)</strong>
                    <button
                      type="button"
                      className="btn btn-secondary btn-sm"
                      onClick={() => copyText(kit.ads_kit.meta_primary_text, 'Meta Ad Copy')}
                    >
                      <Copy size={12} /> Copy Ad
                    </button>
                  </div>
                  <div className="code-block">{kit.ads_kit.meta_primary_text}</div>
                  <div style={{ fontSize: 13 }}>
                    <strong>Meta Headline:</strong> {kit.ads_kit.meta_headline}
                  </div>

                  <div className="grid-2">
                    <div style={{ border: '1px solid var(--border-hairline)', borderRadius: 'var(--radius-sm)', padding: 14 }}>
                      <strong style={{ fontSize: 13 }}>3 Video Hook Scripts</strong>
                      <ol style={{ margin: '8px 0 0 18px', padding: 0, fontSize: 12.5 }}>
                        {kit.ads_kit.video_hooks.map((h, i) => (
                          <li key={i} style={{ marginBottom: 5 }}>
                            {h}
                          </li>
                        ))}
                      </ol>
                    </div>
                    <div style={{ border: '1px solid var(--border-hairline)', borderRadius: 'var(--radius-sm)', padding: 14 }}>
                      <strong style={{ fontSize: 13 }}>Google Search Ads (High-Intent Capture)</strong>
                      <ul style={{ margin: '8px 0 0 18px', padding: 0, fontSize: 12.5 }}>
                        {kit.ads_kit.google_search_ads.headlines.map((h, i) => (
                          <li key={i} style={{ marginBottom: 4 }}>
                            <strong>H{i + 1}:</strong> {h}
                          </li>
                        ))}
                      </ul>
                      <div style={{ fontSize: 12, color: 'var(--ink-secondary)', marginTop: 6 }}>
                        {kit.ads_kit.google_search_ads.descriptions[0]}
                      </div>
                    </div>
                  </div>
                </div>
              )}

              {/* 3. PRICES & BUNDLES */}
              {detailTab === 'pricing' && (
                <div className="stack-sm">
                  <div className="grid-3">
                    {kit.bundle_tiers.map((b) => (
                      <div key={b.id} className="kpi-card" style={{ padding: 14 }}>
                        <span className="badge badge-scale">{b.badge}</span>
                        <div style={{ fontWeight: 700, marginTop: 8 }}>{b.name}</div>
                        <div className="kpi-value" style={{ fontSize: 22 }}>
                          {sym}
                          {Number(b.price).toFixed(2)}
                        </div>
                        <div className="kpi-meta">{b.savings_label}</div>
                      </div>
                    ))}
                  </div>
                  <div className="callout callout-good">
                    <strong>EU Unit Economics ({kit.target_geo} · {kit.economics.vat_rate_pct}% VAT):</strong> Net ex-VAT{' '}
                    <span className="mono">{sym}{kit.economics.net_revenue_ex_vat}</span> · EU Duty{' '}
                    <span className="mono">{sym}{kit.economics.eu_parcel_duty}</span> · Before Ads &amp; Returns{' '}
                    <span className="mono">{sym}{kit.economics.contribution_before_ads_and_returns}</span> ·{' '}
                    <strong>True Max CPA {sym}{kit.economics.max_cpa}</strong> (Break-Even ROAS{' '}
                    <span className="mono">{kit.economics.breakeven_roas}x</span>).
                  </div>
                </div>
              )}

              {/* 4. WHERE TO SOURCE */}
              {detailTab === 'source' && (
                <div className="stack-sm">
                  <div style={{ fontWeight: 700, fontSize: 13 }}>Phase 1 — Test Suppliers (0 MOQ)</div>
                  {kit.sourcing.phase_1_test_suppliers.map((s, i) => (
                    <div key={i} className="split-list-item">
                      <div>
                        <div style={{ fontWeight: 600 }}>
                          {s.name} <span className="badge badge-info" style={{ marginLeft: 6 }}>{s.tier}</span>
                        </div>
                        <div style={{ fontSize: 12.5, color: 'var(--ink-secondary)', marginTop: 2 }}>{s.notes}</div>
                      </div>
                      <a href={s.url} target="_blank" rel="noreferrer" className="btn btn-secondary btn-sm">
                        Source <ExternalLink size={12} />
                      </a>
                    </div>
                  ))}

                  <div style={{ fontWeight: 700, fontSize: 13, marginTop: 6 }}>Phase 2 — Scale &amp; Private Label (Eliminates €3 Parcel Duty via EU 3PL)</div>
                  {kit.sourcing.phase_2_scale_suppliers.map((s, i) => (
                    <div key={i} className="split-list-item">
                      <div>
                        <div style={{ fontWeight: 600 }}>
                          {s.name} <span className="badge badge-scale" style={{ marginLeft: 6 }}>{s.tier}</span>
                        </div>
                        <div style={{ fontSize: 12.5, color: 'var(--ink-secondary)', marginTop: 2 }}>{s.notes}</div>
                      </div>
                      <a href={s.url} target="_blank" rel="noreferrer" className="btn btn-primary btn-sm">
                        Quote <ExternalLink size={12} />
                      </a>
                    </div>
                  ))}

                  <div className="row-wrap" style={{ justifyContent: 'space-between', marginTop: 6 }}>
                    <strong style={{ fontSize: 13, display: 'flex', alignItems: 'center', gap: 6 }}>
                      <Package size={14} /> Copy-Ready Supplier RFQ / Private-Label Brief
                    </strong>
                    <button
                      type="button"
                      className="btn btn-secondary btn-sm"
                      onClick={() => copyText(kit.sourcing.rfq_template, 'Supplier RFQ Brief')}
                    >
                      <Copy size={12} /> Copy RFQ
                    </button>
                  </div>
                  <div className="code-block">{kit.sourcing.rfq_template}</div>
                </div>
              )}

              {/* 5. WHERE TO SELL */}
              {detailTab === 'sell' && (
                <div className="stack-sm">
                  <div className="callout callout-good">
                    <strong>Recommended Rollout for {kit.country_name}:</strong> Launch on your own <strong>Shopify store</strong> (export directly via the <em>Export Shopify CSV</em> button above) to own your pixel &amp; email LTV, then expand winners to TikTok Shop and regional EU marketplaces.
                  </div>
                  {kit.where_to_sell.map((ch, i) => (
                    <div key={i} className="split-list-item">
                      <div>
                        <div style={{ fontWeight: 700 }}>
                          {i + 1}. {ch.channel}{' '}
                          <span className={`badge ${i === 0 ? 'badge-scale' : 'badge-neutral'}`} style={{ marginLeft: 6 }}>
                            {ch.role}
                          </span>
                        </div>
                        <div style={{ fontSize: 12.5, color: 'var(--ink-secondary)', marginTop: 3 }}>{ch.why}</div>
                      </div>
                      <a href={ch.url} target="_blank" rel="noreferrer" className="btn btn-secondary btn-sm">
                        Open <ExternalLink size={12} />
                      </a>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
