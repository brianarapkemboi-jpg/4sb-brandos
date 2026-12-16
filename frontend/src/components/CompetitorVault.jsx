import React, { useEffect, useState } from 'react';
import { Copy, ExternalLink, Plus, Sparkles, Trash2 } from 'lucide-react';
import { api } from '../api';

export default function CompetitorVault({ onNotify, onDataChanged }) {
  const [competitors, setCompetitors] = useState([]);
  const [form, setForm] = useState({
    brand_name: '',
    sub_niche: '',
    target_geo: 'GB',
    website_url: '',
    ad_library_url: '',
    active_days: 45,
    offer_hook: '25% Off Launch Bundle + 60-Day Trial',
    market_standard_score: 60,
    original_copy: '',
    notes: '',
  });

  const [rewriter, setRewriter] = useState({
    product_name: 'OrthoCore Lumbar Kit',
    target_geo: 'GB',
    niche_theme: 'health',
    offer_hook: '25% Off Launch Bundle + 60-Day Comfort Guarantee',
    original_copy:
      'Stop suffering from lower back ache after 8 hours at your desk. Our dual-density cushion supports your spine all day without flattening.',
  });
  const [rewrittenResult, setRewrittenResult] = useState(null);
  const [rewriting, setRewriting] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    api.listCompetitors().then(setCompetitors).catch(() => {});
  }, []);

  async function handleAddCompetitor(e) {
    e.preventDefault();
    if (!form.brand_name.trim() || !form.sub_niche.trim()) {
      setError('Enter Competitor Brand Name and Sub-Niche.');
      return;
    }
    setError('');
    const fallbackAdLib = `https://www.facebook.com/ads/library/?active_status=active&ad_type=all&country=${encodeURIComponent(
      form.target_geo
    )}&q=${encodeURIComponent(form.brand_name.trim())}`;
    try {
      await api.createCompetitor({
        ...form,
        active_days: Number(form.active_days) || 0,
        market_standard_score: Number(form.market_standard_score) || 55,
        ad_library_url: form.ad_library_url.trim() || fallbackAdLib,
        rewritten_copy: rewrittenResult?.primary_text || '',
      });
      const updated = await api.listCompetitors();
      setCompetitors(updated);
      setForm((prev) => ({ ...prev, brand_name: '', website_url: '', ad_library_url: '', original_copy: '', notes: '' }));
      onDataChanged();
      onNotify('Added competitor benchmark to 4SB Vault');
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleRewrite(e) {
    e.preventDefault();
    setRewriting(true);
    setError('');
    try {
      const res = await api.rewriteCopy(rewriter);
      setRewrittenResult(res);
    } catch (err) {
      setError(err.message);
    } finally {
      setRewriting(false);
    }
  }

  async function toggleCreative(comp, groupKey, itemIdx) {
    const nextCreatives = {
      ...comp.creatives,
      [groupKey]: comp.creatives[groupKey].map((item, i) =>
        i === itemIdx ? { ...item, done: !item.done } : item
      ),
    };
    try {
      const updated = await api.updateCompetitor(comp.id, { creatives: nextCreatives });
      setCompetitors((prev) => prev.map((c) => (c.id === comp.id ? updated : c)));
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleDelete(id) {
    try {
      await api.deleteCompetitor(id);
      setCompetitors((prev) => prev.filter((c) => c.id !== id));
      onDataChanged();
      onNotify('Removed competitor entry');
    } catch (err) {
      setError(err.message);
    }
  }

  function copyText(text) {
    if (navigator.clipboard) {
      navigator.clipboard.writeText(text);
      onNotify('Copied ad copy to clipboard');
    }
  }

  return (
    <div className="stack-md">
      <div className="grid-2">
        <section className="panel">
          <div className="panel-header">
            <div>
              <h2 className="panel-title">4SB Step 1 — Log Competitor &ldquo;Market Standard&rdquo;</h2>
              <p className="panel-subtitle">
                Find competitors on Meta Ad Library running active ads for <strong>1–2+ months</strong> (profitability signal), then launch 5–10% stronger.
              </p>
            </div>
          </div>

          <form onSubmit={handleAddCompetitor} className="stack-sm">
            <div className="form-grid">
              <div className="field">
                <label htmlFor="comp-brand">Competitor Brand</label>
                <input
                  id="comp-brand"
                  className="input"
                  value={form.brand_name}
                  onChange={(e) => setForm({ ...form, brand_name: e.target.value })}
                  placeholder="e.g., ErgoSleep DE"
                />
              </div>
              <div className="field">
                <label htmlFor="comp-subniche">Sub-Niche</label>
                <input
                  id="comp-subniche"
                  className="input"
                  value={form.sub_niche}
                  onChange={(e) => setForm({ ...form, sub_niche: e.target.value })}
                  placeholder="e.g., Cooling Sleep Gear"
                />
              </div>
            </div>

            <div className="form-grid">
              <div className="field">
                <label htmlFor="comp-geo">Market</label>
                <select
                  id="comp-geo"
                  className="select"
                  value={form.target_geo}
                  onChange={(e) => setForm({ ...form, target_geo: e.target.value })}
                >
                  {['GB', 'DE', 'FR', 'NL', 'ES', 'IT', 'SE', 'US'].map((c) => (
                    <option key={c} value={c}>
                      {c}
                    </option>
                  ))}
                </select>
              </div>
              <div className="field">
                <label htmlFor="comp-days">Ad Active Days (30–60+ = Proven)</label>
                <input
                  id="comp-days"
                  type="number"
                  className="input mono"
                  value={form.active_days}
                  onChange={(e) => setForm({ ...form, active_days: e.target.value })}
                />
              </div>
              <div className="field">
                <label htmlFor="comp-score">Market Std Score (0–100)</label>
                <input
                  id="comp-score"
                  type="number"
                  max="100"
                  className="input mono"
                  value={form.market_standard_score}
                  onChange={(e) => setForm({ ...form, market_standard_score: e.target.value })}
                />
              </div>
            </div>

            <div className="form-grid">
              <div className="field">
                <label htmlFor="comp-offer">Competitor Offer / Discount Hook</label>
                <input
                  id="comp-offer"
                  className="input"
                  value={form.offer_hook}
                  onChange={(e) => setForm({ ...form, offer_hook: e.target.value })}
                />
              </div>
              <div className="field">
                <label htmlFor="comp-adlib">Meta Ad Library URL (auto-generated if blank)</label>
                <input
                  id="comp-adlib"
                  className="input"
                  value={form.ad_library_url}
                  onChange={(e) => setForm({ ...form, ad_library_url: e.target.value })}
                  placeholder="https://www.facebook.com/ads/library/..."
                />
              </div>
            </div>

            <div className="field">
              <label htmlFor="comp-notes">Winning Creative &amp; Landing Page Notes</label>
              <input
                id="comp-notes"
                className="input"
                value={form.notes}
                onChange={(e) => setForm({ ...form, notes: e.target.value })}
                placeholder="e.g., Carousel ad running 68 days; landing page lacks 60-day guarantee we can beat."
              />
            </div>

            {error && <div className="callout callout-kill">{error}</div>}

            <div>
              <button id="btn-add-competitor" type="submit" className="btn btn-primary">
                <Plus size={15} /> Add Competitor to Vault
              </button>
            </div>
          </form>
        </section>

        <section className="panel">
          <div className="panel-header">
            <div>
              <h2 className="panel-title">Shavaan Emoji Scroll-Stopper Copy Rewriter</h2>
              <p className="panel-subtitle">
                Rewrite competitor ad copy with niche-relevant emojis and EU shipping trust signals (cited lifting ROAS from 1.5–2x to 3–4x).
              </p>
            </div>
          </div>

          <form onSubmit={handleRewrite} className="stack-sm">
            <div className="form-grid">
              <div className="field">
                <label>Your Branded Product</label>
                <input
                  className="input"
                  value={rewriter.product_name}
                  onChange={(e) => setRewriter({ ...rewriter, product_name: e.target.value })}
                />
              </div>
              <div className="field">
                <label>Niche Emoji Theme</label>
                <select
                  className="select"
                  value={rewriter.niche_theme}
                  onChange={(e) => setRewriter({ ...rewriter, niche_theme: e.target.value })}
                >
                  <option value="health">Health &amp; Back Relief</option>
                  <option value="sleep">Sleep &amp; Cooling</option>
                  <option value="fitness">Fitness &amp; Gym</option>
                  <option value="beauty">Skincare &amp; Beauty</option>
                  <option value="pets">Pets</option>
                  <option value="home">Home Innovation</option>
                </select>
              </div>
              <div className="field">
                <label>EU Target Geo</label>
                <select
                  className="select"
                  value={rewriter.target_geo}
                  onChange={(e) => setRewriter({ ...rewriter, target_geo: e.target.value })}
                >
                  {['GB', 'DE', 'FR', 'NL', 'ES', 'IT', 'SE', 'US'].map((c) => (
                    <option key={c} value={c}>
                      {c}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <div className="field">
              <label>Your Offer Hook</label>
              <input
                className="input"
                value={rewriter.offer_hook}
                onChange={(e) => setRewriter({ ...rewriter, offer_hook: e.target.value })}
              />
            </div>

            <div className="field">
              <label>Competitor Source Copy</label>
              <textarea
                className="textarea"
                value={rewriter.original_copy}
                onChange={(e) => setRewriter({ ...rewriter, original_copy: e.target.value })}
              />
            </div>

            <div>
              <button id="btn-rewrite-copy" type="submit" className="btn btn-primary" disabled={rewriting}>
                <Sparkles size={15} /> {rewriting ? 'Rewriting...' : 'Generate Emoji Ad Copy'}
              </button>
            </div>
          </form>

          {rewrittenResult && (
            <div className="stack-sm" style={{ marginTop: 16 }}>
              <div className="row-wrap" style={{ justifyContent: 'space-between' }}>
                <strong style={{ fontSize: 13 }}>Ready-to-Launch Meta Primary Text</strong>
                <button
                  type="button"
                  className="btn btn-secondary btn-sm"
                  onClick={() => copyText(rewrittenResult.primary_text)}
                >
                  <Copy size={13} /> Copy Primary Text
                </button>
              </div>
              <div className="code-block">{rewrittenResult.primary_text}</div>
              <div style={{ fontSize: 12.5 }}>
                <strong>Headline:</strong> {rewrittenResult.headline}
              </div>
              <div style={{ fontSize: 12.5, color: 'var(--ink-secondary)' }}>
                <strong>3 Video Hook Angles:</strong>
                <ul style={{ margin: '4px 0 0 18px', padding: 0 }}>
                  {rewrittenResult.hook_variations.map((h, i) => (
                    <li key={i}>{h}</li>
                  ))}
                </ul>
              </div>
            </div>
          )}
        </section>
      </div>

      <section className="panel">
        <div className="panel-header">
          <div>
            <h2 className="panel-title">Competitor Benchmarks &amp; 4SB Step 2 Creative Ammunition Matrix</h2>
            <p className="panel-subtitle">
              Launch with all 3 formats per product: <strong>4 Videos + Carousels + Static Images</strong> (Carousels frequently carry ROAS when videos dip).
            </p>
          </div>
        </div>

        {competitors.length === 0 ? (
          <div className="empty-state">No competitor benchmarks logged yet.</div>
        ) : (
          <div className="stack-md">
            {competitors.map((comp) => {
              const allItems = [
                ...(comp.creatives?.videos || []),
                ...(comp.creatives?.carousels || []),
                ...(comp.creatives?.statics || []),
              ];
              const doneCount = allItems.filter((i) => i.done).length;
              return (
                <div
                  key={comp.id}
                  style={{
                    border: '1px solid var(--border-hairline)',
                    borderRadius: 'var(--radius-sm)',
                    padding: '16px 18px',
                    background: '#fcfbf8',
                  }}
                >
                  <div className="row-wrap" style={{ justifyContent: 'space-between', marginBottom: 12 }}>
                    <div>
                      <div className="row-wrap" style={{ gap: 8 }}>
                        <strong style={{ fontSize: 15 }}>{comp.brand_name}</strong>
                        <span className="badge badge-neutral mono">{comp.target_geo}</span>
                        <span
                          className={`badge mono ${
                            comp.active_days >= 60 ? 'badge-scale' : comp.active_days >= 30 ? 'badge-info' : 'badge-hold'
                          }`}
                        >
                          {comp.active_days}d active ({comp.active_days >= 30 ? 'Profitable Signal' : 'Early'})
                        </span>
                        <span className="badge badge-neutral mono">
                          Creatives Ready: {doneCount}/{allItems.length}
                        </span>
                      </div>
                      <div style={{ fontSize: 12.5, color: 'var(--ink-secondary)', marginTop: 4 }}>
                        Sub-Niche: <strong>{comp.sub_niche}</strong> · Competitor Offer: {comp.offer_hook}
                      </div>
                      {comp.notes && (
                        <div style={{ fontSize: 12.5, color: 'var(--ink-muted)', marginTop: 3 }}>{comp.notes}</div>
                      )}
                    </div>
                    <div className="row-wrap" style={{ gap: 8 }}>
                      {comp.ad_library_url && (
                        <a href={comp.ad_library_url} target="_blank" rel="noreferrer" className="btn btn-secondary btn-sm">
                          Meta Ad Library <ExternalLink size={13} />
                        </a>
                      )}
                      <button type="button" className="btn btn-ghost btn-sm" onClick={() => handleDelete(comp.id)}>
                        <Trash2 size={14} />
                      </button>
                    </div>
                  </div>

                  <div className="grid-3" style={{ borderTop: '1px solid var(--border-hairline)', paddingTop: 12 }}>
                    {[
                      { key: 'videos', title: '4 Video Ads (Fiverr $5–$10/vid)' },
                      { key: 'carousels', title: 'Carousels (ROAS Stabilizers)' },
                      { key: 'statics', title: 'Static Images (Unbranded Lifestyle)' },
                    ].map((group) => (
                      <div key={group.key}>
                        <div style={{ fontSize: 11.5, fontWeight: 700, textTransform: 'uppercase', color: 'var(--ink-muted)', marginBottom: 6 }}>
                          {group.title}
                        </div>
                        {(comp.creatives?.[group.key] || []).map((item, idx) => (
                          <label key={idx} className="checklist-row" style={{ cursor: 'pointer' }}>
                            <input
                              type="checkbox"
                              checked={Boolean(item.done)}
                              onChange={() => toggleCreative(comp, group.key, idx)}
                              style={{ accentColor: 'var(--brand-emerald)' }}
                            />
                            <span style={{ textDecoration: item.done ? 'line-through' : 'none', color: item.done ? 'var(--ink-muted)' : 'var(--ink-primary)' }}>
                              {item.label}
                            </span>
                          </label>
                        ))}
                      </div>
                    ))}
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </section>
    </div>
  );
}
