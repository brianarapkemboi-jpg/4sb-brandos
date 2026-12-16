import React, { useEffect, useState } from 'react';
import { BookmarkPlus, ExternalLink, MessageSquare, Search, Trash2 } from 'lucide-react';
import { api } from '../api';

export default function PainPointMiner({ onNotify, onDataChanged }) {
  const [presets, setPresets] = useState([]);
  const [selectedPreset, setSelectedPreset] = useState('women_35_65');
  const [query, setQuery] = useState('night sweats');
  const [subreddit, setSubreddit] = useState('');
  const [loading, setLoading] = useState(false);
  const [results, setResults] = useState(null);
  const [saved, setSaved] = useState([]);
  const [error, setError] = useState('');

  useEffect(() => {
    api.getRedditPresets().then(setPresets).catch(() => {});
    api.listPainPoints().then(setSaved).catch(() => {});
  }, []);

  function handleSelectPreset(preset) {
    setSelectedPreset(preset.key);
    setQuery(preset.default_query);
    setSubreddit('');
  }

  async function handleSearch(e) {
    if (e) e.preventDefault();
    setLoading(true);
    setError('');
    try {
      const res = await api.searchReddit({
        query,
        subreddit,
        demographic_key: selectedPreset,
        limit: 12,
      });
      setResults(res);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  async function handleSavePost(post) {
    try {
      await api.savePainPoint({
        demographic: post.demographic,
        subreddit: post.subreddit,
        post_title: post.post_title,
        pain_summary: post.pain_summary,
        willingness_score: post.willingness_score,
        product_angle: post.product_angle,
        source_url: post.source_url,
        upvotes: post.upvotes,
        comments_count: post.comments_count,
      });
      const updated = await api.listPainPoints();
      setSaved(updated);
      onDataChanged();
      onNotify(`Saved buyer pain point from r/${post.subreddit}`);
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleDeleteSaved(id) {
    try {
      await api.deletePainPoint(id);
      setSaved((prev) => prev.filter((p) => p.id !== id));
      onDataChanged();
      onNotify('Removed pain point');
    } catch (err) {
      setError(err.message);
    }
  }

  const scoreCls = (score) => (score >= 78 ? 'badge-scale' : score >= 60 ? 'badge-hold' : 'badge-neutral');

  return (
    <div className="stack-md">
      <section className="panel">
        <div className="panel-header">
          <div>
            <h2 className="panel-title">Live Reddit High-Spending Demographic Pain-Point Miner</h2>
            <p className="panel-subtitle">
              Supply Handlers method: skip ad-spy tools, pick a high-spending demographic, mine real Reddit frustrations, and engineer a $80–$150 branded solution.
            </p>
          </div>
        </div>

        <div className="row-wrap" style={{ marginBottom: 16 }}>
          {presets.map((p) => (
            <button
              key={p.key}
              type="button"
              className={`btn btn-sm ${selectedPreset === p.key ? 'btn-primary' : 'btn-secondary'}`}
              onClick={() => handleSelectPreset(p)}
            >
              {p.label}
            </button>
          ))}
        </div>

        <form onSubmit={handleSearch} className="form-grid" style={{ alignItems: 'end' }}>
          <div className="field" style={{ gridColumn: 'span 2' }}>
            <label htmlFor="input-reddit-query">Pain Keyword or Frustration Phrase</label>
            <input
              id="input-reddit-query"
              className="input"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="e.g., night sweats, lower back, pillow, knee pain, anxiety"
            />
          </div>
          <div className="field">
            <label htmlFor="input-reddit-sub">Optional Specific Subreddit</label>
            <input
              id="input-reddit-sub"
              className="input"
              value={subreddit}
              onChange={(e) => setSubreddit(e.target.value)}
              placeholder="Leave blank to search demographic preset"
            />
          </div>
          <div>
            <button id="btn-search-reddit" type="submit" className="btn btn-primary" style={{ width: '100%' }} disabled={loading}>
              <Search size={15} /> {loading ? 'Mining Live Reddit...' : 'Mine Live Pain Points'}
            </button>
          </div>
        </form>

        {error && (
          <div className="callout callout-kill" style={{ marginTop: 14 }}>
            {error}
          </div>
        )}

        {results && (
          <div style={{ marginTop: 20 }}>
            <div className="row-wrap" style={{ justifyContent: 'space-between', marginBottom: 12 }}>
              <div style={{ fontSize: 13, color: 'var(--ink-secondary)' }}>
                Found <strong>{results.total_found}</strong> live discussions across{' '}
                <span className="mono">{results.subreddits_queried.map((s) => `r/${s}`).join(', ')}</span>
              </div>
              {results.errors?.length > 0 && (
                <span className="badge badge-hold">{results.errors.length} subreddit timeout(s)</span>
              )}
            </div>

            {results.posts.length === 0 ? (
              results.errors?.length > 0 ? (
                <div className="callout callout-warn">
                  <strong>Upstream Reddit archive temporarily timed out</strong> ({results.errors.join(' · ')}). Click &ldquo;Mine Live Pain Points&rdquo; to retry or target a single subreddit above.
                </div>
              ) : (
                <div className="empty-state">
                  No posts matched that exact phrase. Try a broader pain keyword like &ldquo;pain&rdquo;, &ldquo;sleep&rdquo;, or &ldquo;recommend&rdquo;.
                </div>
              )
            ) : (
              <div className="stack-sm">
                {results.posts.map((post) => (
                  <div
                    key={post.id}
                    style={{
                      border: '1px solid var(--border-hairline)',
                      borderRadius: 'var(--radius-sm)',
                      padding: '15px 17px',
                      background: '#fcfbf8',
                    }}
                  >
                    <div className="row-wrap" style={{ justifyContent: 'space-between', alignItems: 'flex-start' }}>
                      <div style={{ flex: 1, minWidth: 240 }}>
                        <div className="row-wrap" style={{ gap: 8, marginBottom: 6 }}>
                          <span className="badge badge-info mono">r/{post.subreddit}</span>
                          <span className={`badge ${scoreCls(post.willingness_score)} mono`}>
                            Buying Intent {post.willingness_score}/100
                          </span>
                          <span style={{ fontSize: 12, color: 'var(--ink-muted)' }}>
                            ▲ {post.upvotes} · <MessageSquare size={12} style={{ verticalAlign: -1 }} /> {post.comments_count}
                            {post.created_date ? ` · ${post.created_date}` : ''}
                          </span>
                        </div>
                        <div style={{ fontWeight: 700, fontSize: 14.5 }}>{post.post_title}</div>
                        <p style={{ margin: '6px 0 8px', fontSize: 13, color: 'var(--ink-secondary)' }}>
                          {post.pain_summary}
                        </p>
                        <div style={{ fontSize: 12.5, color: 'var(--brand-emerald)', fontWeight: 600 }}>
                          Branded Product Angle: {post.product_angle}
                        </div>
                        {post.signals?.length > 0 && (
                          <div className="row-wrap" style={{ marginTop: 8, gap: 6 }}>
                            {post.signals.map((sig) => (
                              <span key={sig} className="badge badge-neutral">
                                signal: {sig}
                              </span>
                            ))}
                          </div>
                        )}
                      </div>
                      <div className="row-wrap" style={{ gap: 8 }}>
                        <a href={post.source_url} target="_blank" rel="noreferrer" className="btn btn-secondary btn-sm">
                          Thread <ExternalLink size={13} />
                        </a>
                        <button type="button" className="btn btn-primary btn-sm" onClick={() => handleSavePost(post)}>
                          <BookmarkPlus size={14} /> Save
                        </button>
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </section>

      <section className="panel">
        <div className="panel-header">
          <div>
            <h2 className="panel-title">Saved Buyer Pain-Point Vault ({saved.length})</h2>
            <p className="panel-subtitle">Use exact customer wording from these threads for your 4SB video hooks and landing page copy.</p>
          </div>
        </div>
        {saved.length === 0 ? (
          <div className="empty-state">No pain points saved yet.</div>
        ) : (
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Demographic &amp; Thread</th>
                  <th>Branded Product Angle</th>
                  <th className="num">Intent</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {saved.map((item) => (
                  <tr key={item.id}>
                    <td>
                      <div className="row-wrap" style={{ gap: 6, marginBottom: 4 }}>
                        <span className="badge badge-info mono">r/{item.subreddit}</span>
                        <span style={{ fontSize: 12, color: 'var(--ink-muted)' }}>{item.demographic}</span>
                      </div>
                      <div style={{ fontWeight: 600 }}>{item.post_title}</div>
                      <div style={{ fontSize: 12.5, color: 'var(--ink-secondary)', marginTop: 3 }}>{item.pain_summary}</div>
                    </td>
                    <td style={{ maxWidth: 320, color: 'var(--brand-emerald)', fontWeight: 500 }}>
                      {item.product_angle}
                    </td>
                    <td className="num">
                      <span className={`badge ${scoreCls(item.willingness_score)} mono`}>{item.willingness_score}</span>
                    </td>
                    <td>
                      <button
                        type="button"
                        className="btn btn-ghost btn-sm"
                        onClick={() => handleDeleteSaved(item.id)}
                        aria-label="Delete saved pain point"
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
    </div>
  );
}
