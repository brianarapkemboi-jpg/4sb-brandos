import React, { useEffect, useState } from 'react';
import {
  AlertOctagon,
  Bot,
  CheckCircle2,
  Clock,
  ExternalLink,
  Film,
  Package,
  Play,
  RefreshCw,
  Settings,
  ShoppingBag,
  Sparkles,
  Zap,
} from 'lucide-react';
import { api } from '../api';

export default function AutopilotView({ onNotify, onDataChanged }) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [busyAction, setBusyAction] = useState('');
  const [subTab, setSubTab] = useState('overview');
  const [form, setForm] = useState(null);
  const [cjKeyword, setCjKeyword] = useState('');
  const [cjGeo, setCjGeo] = useState('DE');

  async function loadStatus() {
    setLoading(true);
    try {
      const res = await api.getAutopilotStatus();
      setData(res);
      setForm({
        enabled: Boolean(res.config.enabled),
        mode: res.config.mode || 'full_auto',
        kill_switch: Boolean(res.config.kill_switch),
        daily_spend_cap: res.config.daily_spend_cap ?? 70,
        monthly_spend_cap: res.config.monthly_spend_cap ?? 1500,
        min_qualification_score: res.config.min_qualification_score ?? 80,
        max_active_products: res.config.max_active_products ?? 3,
        store_base_url: res.config.store_base_url || 'https://4sb-brandos.vercel.app',
        meta_ad_account_id: res.config.meta_ad_account_id || '',
        meta_page_id: res.config.meta_page_id || '',
        meta_instagram_actor_id: res.config.meta_instagram_actor_id || '',
        meta_pixel_id: res.config.meta_pixel_id || '',
        auto_source_cj: Boolean(res.config.auto_source_cj),
        auto_publish_store: Boolean(res.config.auto_publish_store),
        auto_generate_creatives: Boolean(res.config.auto_generate_creatives),
        auto_launch_meta: Boolean(res.config.auto_launch_meta),
        auto_optimize_meta: Boolean(res.config.auto_optimize_meta),
        auto_fulfill_cj: Boolean(res.config.auto_fulfill_cj),
      });
    } catch (err) {
      onNotify?.(`Failed to load autopilot: ${err.message}`);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadStatus();
  }, []);

  async function handleSaveConfig(e) {
    e.preventDefault();
    setBusyAction('save');
    try {
      await api.patchAutopilotConfig({
        ...form,
        daily_spend_cap: Number(form.daily_spend_cap),
        monthly_spend_cap: Number(form.monthly_spend_cap),
        min_qualification_score: Number(form.min_qualification_score),
        max_active_products: Number(form.max_active_products),
      });
      onNotify?.('Autopilot settings & guardrails saved.');
      await loadStatus();
    } catch (err) {
      onNotify?.(`Save failed: ${err.message}`);
    } finally {
      setBusyAction('');
    }
  }

  async function handleRunCycle(cycle) {
    setBusyAction(`run-${cycle}`);
    try {
      const res = await api.runAutopilotCycle(cycle);
      onNotify?.(`Autonomous cycle (${cycle}) completed.`);
      await loadStatus();
      onDataChanged?.();
      return res;
    } catch (err) {
      onNotify?.(`Cycle failed: ${err.message}`);
    } finally {
      setBusyAction('');
    }
  }

  async function handleKillSwitch() {
    if (!window.confirm('Trigger Emergency Kill Switch? This disables Autopilot and pauses all live managed Meta campaigns immediately.')) {
      return;
    }
    setBusyAction('kill');
    try {
      const res = await api.triggerKillSwitch();
      onNotify?.(`Kill Switch activated. Paused ${res.paused_campaigns || 0} campaign(s).`);
      await loadStatus();
    } catch (err) {
      onNotify?.(`Kill Switch error: ${err.message}`);
    } finally {
      setBusyAction('');
    }
  }

  async function handleGenerateCreatives(slug) {
    setBusyAction(`gen-${slug}`);
    try {
      const res = await api.generateCreatives(slug);
      onNotify?.(`Generated ${res.count} ad creatives (PNG + Carousel + Video Scripts) for ${slug}.`);
      await loadStatus();
      setSubTab('creatives');
    } catch (err) {
      onNotify?.(`Creative generation failed: ${err.message}`);
    } finally {
      setBusyAction('');
    }
  }

  async function handleRenderVideo(creativeId) {
    setBusyAction(`vid-${creativeId}`);
    try {
      const res = await api.renderVideoCreative(creativeId, 'auto');
      if (!res.ok) {
        onNotify?.(res.error || 'Add FAL_KEY and/or SHOTSTACK_API_KEY in Vercel to render 9:16 MP4 videos.');
      } else {
        onNotify?.(`Queued 9:16 MP4 video render via ${res.provider} (stage: ${res.stage}).`);
      }
      await loadStatus();
    } catch (err) {
      onNotify?.(`Video render failed: ${err.message}`);
    } finally {
      setBusyAction('');
    }
  }

  async function handleSyncVideoRenders() {
    setBusyAction('sync-renders');
    try {
      const res = await api.syncVideoRenders();
      onNotify?.(`Checked ${res.checked} render(s): ${res.advanced} advanced, ${res.completed} completed.`);
      await loadStatus();
    } catch (err) {
      onNotify?.(`Sync failed: ${err.message}`);
    } finally {
      setBusyAction('');
    }
  }

  async function handleSearchCj(e) {
    e.preventDefault();
    if (!cjKeyword.trim()) return;
    setBusyAction('cj-search');
    try {
      const res = await api.searchCjSuppliers({ keyword: cjKeyword.trim(), target_geo: cjGeo });
      if (!res.connected) {
        onNotify?.(res.error || 'Add CJ_API_KEY in Vercel to enable live CJ Dropshipping searches.');
      } else {
        onNotify?.(`Found ${res.matches?.length || 0} CJ supplier match(es) for "${cjKeyword}".`);
      }
      await loadStatus();
    } catch (err) {
      onNotify?.(`CJ search failed: ${err.message}`);
    } finally {
      setBusyAction('');
    }
  }

  if (loading || !data || !form) {
    return <div className="card">Loading Autonomous Command Center...</div>;
  }

  const { config, readiness, listings, runs, actions, sourcing_matches, creatives, meta_campaigns, orders } = data;
  const isKilled = Boolean(config.kill_switch);
  const isLive = Boolean(config.enabled) && !isKilled;

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>
      {/* Master Status & Controls */}
      <div className="card" style={{ borderLeft: `4px solid ${isKilled ? '#b91c1c' : isLive ? '#115e49' : '#b45309'}` }}>
        <div style={{ display: 'flex', flexWrap: 'wrap', justifyContent: 'space-between', alignItems: 'center', gap: 16 }}>
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: 10, flexWrap: 'wrap' }}>
              <Bot size={22} />
              <h2 style={{ margin: 0, fontSize: 20 }}>4SB Autonomous Commerce Autopilot</h2>
              <span
                className="rule-chip"
                style={{
                  background: isKilled ? '#fee2e2' : isLive ? '#d1fae5' : '#fef3c7',
                  color: isKilled ? '#991b1b' : isLive ? '#065f46' : '#92400e',
                  fontWeight: 700,
                }}
              >
                {isKilled ? 'KILL SWITCH ACTIVE' : isLive ? `${config.mode.toUpperCase()} · ARMED` : 'PAUSED'}
              </span>
            </div>
            <p style={{ margin: '6px 0 0', color: 'var(--muted)', fontSize: 13.5 }}>
              Runs independently on Vercel Schedules: Discovery &amp; CJ Sourcing (06:00 UTC) → Ad/Video Factory &amp; Meta Launch (08:00 UTC) → 4SB Auto-Kill/Scale Optimizer (every 4h). Hard daily cap: <strong>${Number(config.daily_spend_cap).toFixed(0)}/day</strong>.
            </p>
          </div>

          <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap' }}>
            <button
              type="button"
              className="btn btn-primary"
              disabled={Boolean(busyAction)}
              onClick={() => handleRunCycle('full')}
            >
              <Play size={15} /> {busyAction === 'run-full' ? 'Running Full Cycle...' : 'Run Full Cycle Now'}
            </button>
            <button
              type="button"
              className="btn btn-secondary"
              disabled={Boolean(busyAction)}
              onClick={loadStatus}
            >
              <RefreshCw size={15} /> Refresh
            </button>
            <button
              type="button"
              className="btn"
              style={{ background: '#b91c1c', color: '#fff', border: 'none' }}
              disabled={Boolean(busyAction)}
              onClick={handleKillSwitch}
            >
              <AlertOctagon size={15} /> {busyAction === 'kill' ? 'Pausing...' : 'Emergency Kill Switch'}
            </button>
          </div>
        </div>
      </div>

      {/* Integration Readiness Grid */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: 14 }}>
        {[
          {
            title: 'Supabase PostgreSQL',
            ok: readiness.database.connected,
            detail: readiness.database.backend,
            missing: [],
          },
          {
            title: 'Meta Marketing API v27',
            ok: readiness.meta_marketing_api.connected,
            detail: readiness.meta_marketing_api.connected
              ? `Account ${readiness.meta_marketing_api.ad_account_id}`
              : 'Set Token + Account/Page IDs',
            missing: readiness.meta_marketing_api.missing || [],
          },
          {
            title: 'Stripe Checkout + CAPI',
            ok: readiness.stripe_checkout.checkout_configured,
            detail: readiness.stripe_checkout.webhook_configured ? 'Checkout + Webhook ready' : 'Add STRIPE_SECRET_KEY',
            missing: readiness.stripe_checkout.checkout_configured ? [] : ['STRIPE_SECRET_KEY', 'STRIPE_WEBHOOK_SECRET'],
          },
          {
            title: 'CJ Dropshipping API',
            ok: readiness.cj_dropshipping.connected,
            detail: readiness.cj_dropshipping.connected ? 'Live sourcing & fulfillment' : 'Add CJ_API_KEY in Vercel',
            missing: readiness.cj_dropshipping.missing || [],
          },
          {
            title: 'Video Ads (fal.ai + Shotstack)',
            ok: Boolean(readiness.creative_factory.option_a_ready),
            detail: [
              readiness.creative_factory.fal_ai_video ? 'fal.ai B-Roll ✓' : 'fal.ai (add FAL_KEY)',
              readiness.creative_factory.shotstack_assembly ? 'Shotstack Voice+Captions ✓' : 'Shotstack (10 free credits)',
              'PNG Ads ✓',
            ].join(' · '),
            missing: readiness.creative_factory.option_a_missing || [],
          },
          {
            title: 'Vercel Schedules',
            ok: readiness.vercel_schedules.cron_secret_set,
            detail: readiness.vercel_schedules.cron_secret_set ? '3 autonomous jobs armed' : 'CRON_SECRET pending',
            missing: [],
          },
        ].map((item) => (
          <div key={item.title} className="card" style={{ padding: 16 }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 6 }}>
              <strong style={{ fontSize: 13.5 }}>{item.title}</strong>
              <span
                style={{
                  fontSize: 11,
                  fontWeight: 700,
                  padding: '2px 8px',
                  borderRadius: 999,
                  background: item.ok ? '#d1fae5' : '#fef3c7',
                  color: item.ok ? '#065f46' : '#92400e',
                }}
              >
                {item.ok ? 'CONNECTED' : 'NEEDS KEY'}
              </span>
            </div>
            <div style={{ fontSize: 12, color: 'var(--muted)' }}>{item.detail}</div>
            {item.missing.length > 0 && (
              <div style={{ marginTop: 6, fontSize: 11, fontFamily: 'JetBrains Mono, monospace', color: '#92400e' }}>
                Env: {item.missing.join(', ')}
              </div>
            )}
          </div>
        ))}
      </div>

      {/* Sub-navigation */}
      <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
        {[
          { id: 'overview', label: `Store, LPs & Sourcing (${listings.length})`, icon: Package },
          { id: 'creatives', label: `Ad & Video Factory (${creatives.length})`, icon: Film },
          { id: 'campaigns', label: `Meta Campaigns & Orders (${meta_campaigns.length} / ${orders.length})`, icon: ShoppingBag },
          { id: 'settings', label: 'Guardrails & Meta Account IDs', icon: Settings },
          { id: 'logs', label: `Audit Log (${actions.length})`, icon: Clock },
        ].map((t) => {
          const Icon = t.icon;
          return (
            <button
              key={t.id}
              type="button"
              className={`btn btn-sm ${subTab === t.id ? 'btn-primary' : 'btn-secondary'}`}
              onClick={() => setSubTab(t.id)}
            >
              <Icon size={14} /> {t.label}
            </button>
          );
        })}
      </div>

      {/* SUBTAB 1: Store, Ad Landing Pages & CJ Sourcing */}
      {subTab === 'overview' && (
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(360px, 1fr))', gap: 18 }}>
          <div className="card">
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 12 }}>
              <h3 style={{ margin: 0 }}>Published Products &amp; Ad Landing Pages (/lp)</h3>
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                disabled={Boolean(busyAction)}
                onClick={() => handleRunCycle('discovery')}
              >
                <Zap size={13} /> Run Discovery &amp; Publish
              </button>
            </div>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
              {listings.map((item) => (
                <div
                  key={item.slug}
                  style={{
                    border: '1px solid var(--border)',
                    borderRadius: 10,
                    padding: 12,
                    display: 'flex',
                    flexDirection: 'column',
                    gap: 8,
                  }}
                >
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8 }}>
                    <div>
                      <strong>{item.product_name}</strong>
                      <div style={{ fontSize: 12, color: 'var(--muted)' }}>
                        {item.target_geo} · {item.currency_symbol}{Number(item.selling_price).toFixed(2)} · slug: <code>{item.slug}</code>
                      </div>
                    </div>
                    <button
                      type="button"
                      className="btn btn-secondary btn-sm"
                      disabled={Boolean(busyAction)}
                      onClick={() => handleGenerateCreatives(item.slug)}
                    >
                      <Sparkles size={13} /> {busyAction === `gen-${item.slug}` ? 'Generating...' : 'Generate Ads'}
                    </button>
                  </div>
                  <div style={{ display: 'flex', gap: 12, fontSize: 12.5, flexWrap: 'wrap' }}>
                    <a href={item.landing_page_url} target="_blank" rel="noreferrer" style={{ color: '#0e5a44', fontWeight: 700 }}>
                      Open Ad Landing Page ({item.landing_page_url}) <ExternalLink size={12} style={{ verticalAlign: 'middle' }} />
                    </a>
                    <a href={item.store_url} target="_blank" rel="noreferrer" style={{ color: 'var(--muted)', fontWeight: 600 }}>
                      Store Product Page ({item.store_url})
                    </a>
                  </div>
                </div>
              ))}
            </div>
          </div>

          <div className="card">
            <h3 style={{ margin: '0 0 10px' }}>CJ Dropshipping Auto-Sourcing</h3>
            <form onSubmit={handleSearchCj} style={{ display: 'flex', gap: 8, marginBottom: 14, flexWrap: 'wrap' }}>
              <input
                type="text"
                value={cjKeyword}
                onChange={(e) => setCjKeyword(e.target.value)}
                placeholder="Search CJ catalog (e.g. lumbar pillow, nasal strip)"
                style={{ flex: 1, minWidth: 180 }}
              />
              <select value={cjGeo} onChange={(e) => setCjGeo(e.target.value)} style={{ width: 80 }}>
                {['DE', 'GB', 'NL', 'FR', 'ES', 'IT', 'SE', 'PL', 'US'].map((g) => (
                  <option key={g} value={g}>{g}</option>
                ))}
              </select>
              <button type="submit" className="btn btn-primary btn-sm" disabled={Boolean(busyAction)}>
                {busyAction === 'cj-search' ? 'Searching...' : 'Search CJ'}
              </button>
            </form>

            {sourcing_matches.length === 0 ? (
              <p style={{ fontSize: 13, color: 'var(--muted)' }}>
                No CJ supplier SKUs cached yet. Add <code>CJ_API_KEY</code> in Vercel Environment Variables and click <strong>Run Discovery &amp; Publish</strong> or search above to auto-pull real supplier prices, photos, variant IDs (VID), and EU freight costs.
              </p>
            ) : (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
                {sourcing_matches.slice(0, 8).map((m) => (
                  <div key={m.id} style={{ border: '1px solid var(--border)', borderRadius: 8, padding: 10, display: 'flex', gap: 10, alignItems: 'center' }}>
                    {m.product_image_url && (
                      <img src={m.product_image_url} alt={m.supplier_product_name} style={{ width: 52, height: 52, objectFit: 'cover', borderRadius: 6 }} />
                    )}
                    <div style={{ flex: 1, fontSize: 12.5 }}>
                      <div style={{ fontWeight: 700 }}>{m.supplier_product_name}</div>
                      <div style={{ color: 'var(--muted)' }}>
                        COGS: <strong>${Number(m.cj_unit_price).toFixed(2)}</strong> · Shipping ({m.target_geo}): <strong>${Number(m.shipping_cost).toFixed(2)}</strong> ({m.shipping_days}) · VID: <code>{m.cj_vid || 'n/a'}</code>
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {/* SUBTAB 2: Ad & Video Creative Factory */}
      {subTab === 'creatives' && (
        <div className="card">
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 14, flexWrap: 'wrap', gap: 10 }}>
            <div>
              <h3 style={{ margin: 0 }}>Generated 4SB Ad Creatives &amp; Pay-As-You-Go Video Ads (fal.ai + Shotstack)</h3>
              <p style={{ margin: '4px 0 0', fontSize: 13, color: 'var(--muted)' }}>
                Auto-rendered 1080×1080 PNG static ads + automated 9:16 MP4 video ads via <code>FAL_KEY</code> (AI product B-roll) &amp; <code>SHOTSTACK_API_KEY</code> (AI voiceover + synced word-highlight captions).
              </p>
            </div>
            <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                disabled={Boolean(busyAction)}
                onClick={handleSyncVideoRenders}
              >
                <RefreshCw size={14} /> {busyAction === 'sync-renders' ? 'Syncing...' : 'Sync Video Renders'}
              </button>
              <button
                type="button"
                className="btn btn-primary btn-sm"
                disabled={Boolean(busyAction)}
                onClick={() => handleRunCycle('launch')}
              >
                <Sparkles size={14} /> Generate Creatives &amp; Push to Meta
              </button>
            </div>
          </div>

          {creatives.length === 0 ? (
            <p style={{ color: 'var(--muted)', fontSize: 13.5 }}>
              No creatives generated yet. Click <strong>Run Full Cycle Now</strong> or <strong>Generate Ads</strong> on any published product.
            </p>
          ) : (
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(300px, 1fr))', gap: 16 }}>
              {creatives.map((c) => {
                const isVideoType = c.creative_type === 'motion_video' || c.creative_type === 'ugc_video';
                const hasMp4 = Boolean(c.media_url && String(c.media_url).toLowerCase().includes('.mp4'));
                const renderStage = c.video_script?.render_meta?.stage || '';
                return (
                <div key={c.id} style={{ border: '1px solid var(--border)', borderRadius: 12, overflow: 'hidden', background: '#fff', display: 'flex', flexDirection: 'column' }}>
                  {!isVideoType ? (
                    <a href={c.preview_png_url} target="_blank" rel="noreferrer">
                      <img
                        src={c.preview_png_url}
                        alt={c.angle_name}
                        style={{ width: '100%', height: 220, objectFit: 'cover', display: 'block', borderBottom: '1px solid var(--border)' }}
                      />
                    </a>
                  ) : hasMp4 ? (
                    <div style={{ background: '#0b0f0d', borderBottom: '1px solid var(--border)' }}>
                      <video
                        src={c.media_url}
                        controls
                        playsInline
                        style={{ width: '100%', maxHeight: 300, display: 'block', background: '#000' }}
                      />
                      <div style={{ padding: '6px 12px', fontSize: 11.5, color: '#7de0be', display: 'flex', justifyContent: 'space-between' }}>
                        <span>✓ 9:16 MP4 Ready ({c.render_provider})</span>
                        <a href={c.media_url} target="_blank" rel="noreferrer" style={{ color: '#fff', textDecoration: 'underline' }}>Open MP4</a>
                      </div>
                    </div>
                  ) : (
                    <div style={{ padding: 14, background: '#111815', color: '#fff', minHeight: 160, display: 'flex', flexDirection: 'column', justifyContent: 'space-between', gap: 10 }}>
                      <div>
                        <div style={{ fontSize: 11, textTransform: 'uppercase', letterSpacing: '0.06em', color: '#7de0be', fontWeight: 700 }}>
                          {c.creative_type} · {c.render_provider}{renderStage ? ` · ${renderStage}` : ''}
                        </div>
                        <div style={{ fontWeight: 700, fontSize: 15, marginTop: 6 }}>{c.hook}</div>
                        {(c.video_script?.scenes || []).length > 0 && (
                          <div style={{ marginTop: 10, fontSize: 11.5, opacity: 0.9 }}>
                            {c.video_script.scenes.map((s, idx) => (
                              <div key={idx} style={{ marginBottom: 4 }}>
                                <strong>{s.time}:</strong> {s.on_screen_text}
                              </div>
                            ))}
                          </div>
                        )}
                      </div>
                      <button
                        type="button"
                        className="btn btn-primary btn-sm"
                        style={{ alignSelf: 'flex-start' }}
                        disabled={Boolean(busyAction) || c.status === 'rendering'}
                        onClick={() => handleRenderVideo(c.id)}
                      >
                        <Film size={13} />{' '}
                        {c.status === 'rendering'
                          ? `Rendering (${renderStage || c.render_provider})...`
                          : busyAction === `vid-${c.id}`
                            ? 'Dispatching...'
                            : 'Render 9:16 Video (fal.ai + Shotstack)'}
                      </button>
                    </div>
                  )}
                  <div style={{ padding: 12, fontSize: 12.5, flex: 1 }}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', gap: 6, marginBottom: 4 }}>
                      <strong>{c.angle_name}</strong>
                      <span className="rule-chip">{c.status}</span>
                    </div>
                    <div style={{ color: 'var(--muted)', marginBottom: 6 }}>{c.product_name} ({c.target_geo})</div>
                    <div style={{ fontWeight: 600, marginBottom: 4 }}>{c.headline}</div>
                    <div style={{ whiteSpace: 'pre-line', color: '#374151', fontSize: 12 }}>{c.primary_text}</div>
                  </div>
                </div>
                );
              })}
            </div>
          )}
        </div>
      )}

      {/* SUBTAB 3: Meta Campaigns & Customer Orders */}
      {subTab === 'campaigns' && (
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(380px, 1fr))', gap: 18 }}>
          <div className="card">
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 12 }}>
              <h3 style={{ margin: 0 }}>Managed Meta Ads Campaigns</h3>
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                disabled={Boolean(busyAction)}
                onClick={() => handleRunCycle('optimize')}
              >
                <Zap size={13} /> Sync &amp; Optimize Now
              </button>
            </div>
            {meta_campaigns.length === 0 ? (
              <p style={{ fontSize: 13, color: 'var(--muted)' }}>
                No Meta campaigns queued yet. Run a full autonomous cycle to build drafts or launch live campaigns once your Meta Ads token &amp; Account ID are connected.
              </p>
            ) : (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
                {meta_campaigns.map((camp) => (
                  <div key={camp.id} style={{ border: '1px solid var(--border)', borderRadius: 10, padding: 12, fontSize: 13 }}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                      <strong>{camp.product_name} ({camp.target_geo})</strong>
                      <span className="rule-chip">{camp.status}</span>
                    </div>
                    <div style={{ color: 'var(--muted)', fontSize: 12, marginTop: 4 }}>
                      Budget: <strong>${Number(camp.daily_budget).toFixed(0)}/day</strong> · Spend: <strong>${Number(camp.spend_total).toFixed(2)}</strong> · Revenue: <strong>${Number(camp.revenue_total).toFixed(2)}</strong> · ROAS: <strong>{Number(camp.roas).toFixed(2)}x</strong>
                    </div>
                    <div style={{ fontSize: 12, marginTop: 6 }}>
                      LP: <a href={camp.landing_page_url} target="_blank" rel="noreferrer" style={{ color: '#0e5a44' }}>{camp.landing_page_url}</a>
                    </div>
                    {camp.raw?.pending_reason && camp.status === 'draft' && (
                      <div style={{ fontSize: 11.5, color: '#92400e', marginTop: 4 }}>
                        Waiting for credentials: {camp.raw.pending_reason}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="card">
            <h3 style={{ margin: '0 0 12px' }}>Live Customer Orders (Stripe → Meta CAPI → CJ Fulfillment)</h3>
            {orders.length === 0 ? (
              <p style={{ fontSize: 13, color: 'var(--muted)' }}>
                No customer orders yet. Once <code>STRIPE_SECRET_KEY</code> and <code>STRIPE_WEBHOOK_SECRET</code> (pointing to <code>/api/webhooks/stripe</code>) are set, every paid checkout automatically logs here, fires a Meta CAPI <code>Purchase</code> event, and dispatches fulfillment to CJ Dropshipping.
              </p>
            ) : (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
                {orders.map((ord) => (
                  <div key={ord.id} style={{ border: '1px solid var(--border)', borderRadius: 10, padding: 12, fontSize: 12.5 }}>
                    <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                      <strong>{ord.order_number} · {ord.product_name}</strong>
                      <span className="rule-chip">{ord.payment_status}</span>
                    </div>
                    <div style={{ color: 'var(--muted)', marginTop: 4 }}>
                      {ord.currency} {Number(ord.total_amount).toFixed(2)} × {ord.quantity} · Fulfillment: <strong>{ord.fulfillment_status}</strong> {ord.cj_order_id ? `(CJ #${ord.cj_order_id})` : ''} · CAPI: {ord.capi_sent ? '✓ Sent' : 'Pending'}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {/* SUBTAB 4: Guardrails & Meta Account Settings */}
      {subTab === 'settings' && (
        <form onSubmit={handleSaveConfig} className="card" style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
          <h3 style={{ margin: 0 }}>Autopilot Guardrails, Spend Caps &amp; Meta Account IDs</h3>

          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: 14 }}>
            <label style={{ display: 'flex', flexDirection: 'column', gap: 4, fontSize: 13 }}>
              <span>Autonomy Mode</span>
              <select value={form.mode} onChange={(e) => setForm({ ...form, mode: e.target.value })}>
                <option value="full_auto">Full Hands-Off Auto (Live Launch &amp; Optimize)</option>
                <option value="semi_auto">Semi-Auto (Create Campaigns PAUSED for Review)</option>
              </select>
            </label>
            <label style={{ display: 'flex', flexDirection: 'column', gap: 4, fontSize: 13 }}>
              <span>Hard Daily Spend Cap ($)</span>
              <input type="number" min="10" step="5" value={form.daily_spend_cap} onChange={(e) => setForm({ ...form, daily_spend_cap: e.target.value })} />
            </label>
            <label style={{ display: 'flex', flexDirection: 'column', gap: 4, fontSize: 13 }}>
              <span>Hard Monthly Spend Cap ($)</span>
              <input type="number" min="50" step="50" value={form.monthly_spend_cap} onChange={(e) => setForm({ ...form, monthly_spend_cap: e.target.value })} />
            </label>
            <label style={{ display: 'flex', flexDirection: 'column', gap: 4, fontSize: 13 }}>
              <span>Min Passing Qualification Score</span>
              <input type="number" min="40" max="100" value={form.min_qualification_score} onChange={(e) => setForm({ ...form, min_qualification_score: e.target.value })} />
            </label>
            <label style={{ display: 'flex', flexDirection: 'column', gap: 4, fontSize: 13 }}>
              <span>Max Active Auto-Launched Products</span>
              <input type="number" min="1" max="20" value={form.max_active_products} onChange={(e) => setForm({ ...form, max_active_products: e.target.value })} />
            </label>
            <label style={{ display: 'flex', flexDirection: 'column', gap: 4, fontSize: 13 }}>
              <span>Public Customer Store Base URL</span>
              <input type="text" value={form.store_base_url} onChange={(e) => setForm({ ...form, store_base_url: e.target.value })} />
            </label>
          </div>

          <h4 style={{ margin: '8px 0 0' }}>Meta Ads Account Identifiers (Non-Secret IDs; keep META_ACCESS_TOKEN in Vercel Env Vars)</h4>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: 14 }}>
            <label style={{ display: 'flex', flexDirection: 'column', gap: 4, fontSize: 13 }}>
              <span>Meta Ad Account ID (e.g. act_123456789)</span>
              <input type="text" value={form.meta_ad_account_id} onChange={(e) => setForm({ ...form, meta_ad_account_id: e.target.value })} placeholder="act_..." />
            </label>
            <label style={{ display: 'flex', flexDirection: 'column', gap: 4, fontSize: 13 }}>
              <span>Facebook Page ID</span>
              <input type="text" value={form.meta_page_id} onChange={(e) => setForm({ ...form, meta_page_id: e.target.value })} placeholder="1029384756..." />
            </label>
            <label style={{ display: 'flex', flexDirection: 'column', gap: 4, fontSize: 13 }}>
              <span>Meta Pixel ID (for Pixel + CAPI)</span>
              <input type="text" value={form.meta_pixel_id} onChange={(e) => setForm({ ...form, meta_pixel_id: e.target.value })} placeholder="987654321..." />
            </label>
            <label style={{ display: 'flex', flexDirection: 'column', gap: 4, fontSize: 13 }}>
              <span>Instagram Actor ID (optional)</span>
              <input type="text" value={form.meta_instagram_actor_id} onChange={(e) => setForm({ ...form, meta_instagram_actor_id: e.target.value })} placeholder="178414..." />
            </label>
          </div>

          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: 10 }}>
            {[
              ['enabled', 'Master Autopilot Enabled'],
              ['kill_switch', 'Emergency Kill Switch (Uncheck to Re-Arm)'],
              ['auto_source_cj', 'Auto-Source via CJ Dropshipping API'],
              ['auto_publish_store', 'Auto-Publish Passing Products to /store & /lp'],
              ['auto_generate_creatives', 'Auto-Generate Ads & Video Packs'],
              ['auto_launch_meta', 'Auto-Launch Meta ABO Campaigns'],
              ['auto_optimize_meta', 'Auto-Kill (>$50/0 Sales) & +25% Scale'],
              ['auto_fulfill_cj', 'Auto-Fulfill Paid Stripe Orders via CJ'],
            ].map(([key, label]) => (
              <label key={key} style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 13, cursor: 'pointer' }}>
                <input
                  type="checkbox"
                  checked={Boolean(form[key])}
                  onChange={(e) => setForm({ ...form, [key]: e.target.checked })}
                />
                <span>{label}</span>
              </label>
            ))}
          </div>

          <div>
            <button type="submit" className="btn btn-primary" disabled={busyAction === 'save'}>
              <CheckCircle2 size={15} /> {busyAction === 'save' ? 'Saving...' : 'Save Autopilot Configuration'}
            </button>
          </div>
        </form>
      )}

      {/* SUBTAB 5: Autonomous Audit Log */}
      {subTab === 'logs' && (
        <div className="card">
          <h3 style={{ margin: '0 0 12px' }}>Autonomous Runs &amp; Decision Audit Trail</h3>
          {actions.length === 0 && runs.length === 0 ? (
            <p style={{ fontSize: 13, color: 'var(--muted)' }}>No autonomous runs yet. Click <strong>Run Full Cycle Now</strong> above to test.</p>
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
              {actions.map((a) => (
                <div key={a.id} style={{ border: '1px solid var(--border)', borderRadius: 8, padding: 10, fontSize: 12.5 }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', gap: 8 }}>
                    <strong>{a.action_type} → <code>{a.target_ref}</code></strong>
                    <span className="rule-chip">{a.status}</span>
                  </div>
                  <div style={{ color: 'var(--muted)', fontSize: 11.5, marginTop: 4 }}>
                    {a.created_at} · {JSON.stringify(a.details)}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
