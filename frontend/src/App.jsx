import React, { useState } from 'react';
import {
  Activity,
  BarChart3,
  Bot,
  Calculator,
  Compass,
  Menu,
  MessageSquareText,
  Radar,
  ShieldCheck,
  Store,
  Target,
  X,
} from 'lucide-react';
import OverviewCommand from './components/OverviewCommand';
import AutopilotView from './components/AutopilotView';
import EvergreenRadar from './components/EvergreenRadar';
import NicheTrendsLab from './components/NicheTrendsLab';
import PainPointMiner from './components/PainPointMiner';
import ProductUnitEconomics from './components/ProductUnitEconomics';
import CompetitorVault from './components/CompetitorVault';
import Meta4SBEngine from './components/Meta4SBEngine';
import IntelligenceSuite from './components/IntelligenceSuite';
import StorefrontHub from './components/StorefrontHub';

const NAV_ITEMS = [
  {
    id: 'overview',
    label: 'Command Overview',
    step: '',
    icon: Compass,
    title: '4SB BrandOS Command Center',
    desc: 'End-to-end Test-to-Brand European e-commerce system modeled on Shavaan Singh (4SB) & Supply Handlers.',
  },
  {
    id: 'autopilot',
    label: 'Autopilot Engine',
    step: 'AUTO',
    icon: Bot,
    title: 'Autonomous Commerce & Meta Ads Autopilot',
    desc: 'Hands-off daily discovery, CJ Dropshipping sourcing, /store + /lp publishing, ad/video factory, Meta ABO launch & 4SB auto-kill/scale.',
  },
  {
    id: 'radar',
    label: '90D Evergreen Radar',
    step: '00',
    icon: Radar,
    title: '90-Day Radar, Ad Graveyard & EU Country Gaps',
    desc: 'Cross-score 6+ month veterans, 1-year Ad Graveyard survivorship, auto-discovered products, and anchored 90D × 5Y trends.',
  },
  {
    id: 'trends',
    label: 'Trends & EU Niches',
    step: '01',
    icon: BarChart3,
    title: '5-Year Evergreen Trends & EU Markets',
    desc: 'Validate steady multi-year demand normalized against a fixed reference anchor across UK/Europe.',
  },
  {
    id: 'reddit',
    label: 'Reddit Pain Miner',
    step: '02',
    icon: MessageSquareText,
    title: 'Demographic Pain-Point Miner',
    desc: 'Mine real buyer frustrations from high-spending Reddit demographics without API keys or ad-spy tools.',
  },
  {
    id: 'products',
    label: 'EU Profit & Compliance',
    step: '03',
    icon: Calculator,
    title: 'True EU Profit Math, Hard Stops & Compliance Gate',
    desc: 'Account for EU VAT, €3/item parcel duty, payment fees, returns, GPSR Responsible Person, and EU MDR rules.',
  },
  {
    id: 'competitors',
    label: 'Competitor 4SB Vault',
    step: '04',
    icon: Target,
    title: 'Competitor “Market Standard” & Creative Vault',
    desc: 'Benchmark active Meta ads, rewrite copy with scroll-stopping emojis, and track 4 Videos + Carousels + Statics.',
  },
  {
    id: 'meta',
    label: 'Meta 4SB Kill / Scale',
    step: '05',
    icon: Activity,
    title: '4SB Meta Ads Architect & Kill / Scale Engine',
    desc: 'Design $50–$70/day ABO campaigns and upload Ads Manager CSV exports for automated Kill, Hold, Hidden-Winner & +25% Scale decisions.',
  },
  {
    id: 'ops',
    label: 'Validation & Ops',
    step: '06',
    icon: ShieldCheck,
    title: 'Weekly Top 3, Complaints, Kill Cards, Time Machine & Learning Loop',
    desc: 'Backtest picks 6 months back, turn bad competitor reviews into ad hooks, calibrate scoring weights, and manage Meta API v27.0 settings.',
  },
  {
    id: 'storefront',
    label: 'Storefront & Launch Kits',
    step: '07',
    icon: Store,
    title: 'Live E-Commerce Storefront, SEO, Ads, Sourcing & Sales Channels',
    desc: 'Publish winning products to your live customer store (/store), inspect full SEO + Ads + Supplier RFQ kits, or export directly to Shopify CSV.',
  },
];

export default function App() {
  const [activeTab, setActiveTab] = useState('overview');
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [toast, setToast] = useState('');
  const [refreshKey, setRefreshKey] = useState(0);

  const currentNav = NAV_ITEMS.find((n) => n.id === activeTab) || NAV_ITEMS[0];

  function showNotify(message) {
    setToast(message);
    setTimeout(() => {
      setToast((curr) => (curr === message ? '' : curr));
    }, 3200);
  }

  function handleNavigate(tabId) {
    setActiveTab(tabId);
    setMobileMenuOpen(false);
  }

  return (
    <div className="app-shell">
      {mobileMenuOpen && <div className="sidebar-backdrop" onClick={() => setMobileMenuOpen(false)} />}

      <aside className={`sidebar ${mobileMenuOpen ? 'open' : ''}`}>
        <div className="brand-mark">
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
            <div>
              <p className="brand-title">4SB BrandOS</p>
              <p className="brand-subtitle">EU Test-to-Brand System v2</p>
            </div>
            {mobileMenuOpen && (
              <button
                type="button"
                className="btn btn-ghost btn-sm"
                style={{ color: '#fff' }}
                onClick={() => setMobileMenuOpen(false)}
              >
                <X size={18} />
              </button>
            )}
          </div>
        </div>

        <div className="nav-section-label">System Workflow</div>
        <nav className="nav-list" aria-label="Primary navigation">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            return (
              <button
                key={item.id}
                id={`nav-${item.id}`}
                type="button"
                className={`nav-item ${activeTab === item.id ? 'active' : ''}`}
                onClick={() => handleNavigate(item.id)}
              >
                <Icon size={16} />
                <span>{item.label}</span>
                {item.step && <span className="nav-step-num">{item.step}</span>}
              </button>
            );
          })}
        </nav>

        <div className="sidebar-footer">
          <strong>Live Customer Store</strong>
          <div style={{ marginTop: 6 }}>
            <a href="/store" style={{ color: '#7de0be', fontWeight: 600 }}>
              Open NordHaus Storefront (/store) →
            </a>
          </div>
        </div>
      </aside>

      <div className="main-workspace">
        <header className="topbar">
          <div className="topbar-left">
            <button
              type="button"
              className="mobile-menu-btn"
              onClick={() => setMobileMenuOpen(true)}
              aria-label="Open navigation menu"
            >
              <Menu size={18} />
            </button>
            <div>
              <h1 className="page-title">{currentNav.title}</h1>
              <p className="page-desc">{currentNav.desc}</p>
            </div>
          </div>

          <div className="topbar-right">
            <a href="/store" className="btn btn-secondary btn-sm">
              Open Live Store (/store)
            </a>
            <span className="rule-chip">Meta v27.0 · EU VAT + €3 Duty</span>
          </div>
        </header>

        <main className="content-container">
          {activeTab === 'overview' && (
            <OverviewCommand onNavigate={handleNavigate} refreshKey={refreshKey} />
          )}
          {activeTab === 'autopilot' && (
            <AutopilotView onNotify={showNotify} onDataChanged={() => setRefreshKey((k) => k + 1)} />
          )}
          {activeTab === 'radar' && (
            <EvergreenRadar onNotify={showNotify} onDataChanged={() => setRefreshKey((k) => k + 1)} />
          )}
          {activeTab === 'trends' && (
            <NicheTrendsLab onNotify={showNotify} onDataChanged={() => setRefreshKey((k) => k + 1)} />
          )}
          {activeTab === 'reddit' && (
            <PainPointMiner onNotify={showNotify} onDataChanged={() => setRefreshKey((k) => k + 1)} />
          )}
          {activeTab === 'products' && (
            <ProductUnitEconomics onNotify={showNotify} onDataChanged={() => setRefreshKey((k) => k + 1)} />
          )}
          {activeTab === 'competitors' && (
            <CompetitorVault onNotify={showNotify} onDataChanged={() => setRefreshKey((k) => k + 1)} />
          )}
          {activeTab === 'meta' && (
            <Meta4SBEngine onNotify={showNotify} onDataChanged={() => setRefreshKey((k) => k + 1)} />
          )}
          {activeTab === 'ops' && (
            <IntelligenceSuite onNotify={showNotify} onDataChanged={() => setRefreshKey((k) => k + 1)} />
          )}
          {activeTab === 'storefront' && <StorefrontHub onNotify={showNotify} />}
        </main>
      </div>

      {toast && (
        <div className="toast-bar" role="status">
          {toast}
        </div>
      )}
    </div>
  );
}
