"""Server-rendered SEO-complete customer-facing e-commerce storefront (/store and /store/p/{slug})."""

from __future__ import annotations

import html
import json
from typing import Any

STORE_CSS = """
:root {
  --bg: #f8f6f2;
  --surface: #ffffff;
  --subtle: #efebe3;
  --ink: #161a18;
  --muted: #58615d;
  --border: #e3ded4;
  --accent: #115e49;
  --accent-hover: #0c4838;
}
* { box-sizing: border-box; }
body {
  margin: 0;
  font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif;
  background: var(--bg);
  color: var(--ink);
  line-height: 1.55;
}
a { color: inherit; text-decoration: none; }
.announce {
  background: #161b19;
  color: #f4f2ec;
  font-size: 12.5px;
  text-align: center;
  padding: 9px 16px;
  letter-spacing: 0.01em;
}
.nav {
  background: var(--surface);
  border-bottom: 1px solid var(--border);
  position: sticky;
  top: 0;
  z-index: 30;
}
.nav-inner {
  max-width: 1180px;
  margin: 0 auto;
  padding: 14px 24px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
}
.logo {
  font-family: 'Fraunces', Georgia, serif;
  font-size: 22px;
  font-weight: 600;
  letter-spacing: -0.02em;
}
.nav-actions {
  display: flex;
  align-items: center;
  gap: 14px;
  font-size: 13.5px;
}
.pill-link {
  padding: 7px 13px;
  border-radius: 6px;
  border: 1px solid var(--border);
  background: var(--surface);
  font-weight: 600;
  cursor: pointer;
}
.pill-link:hover { background: var(--subtle); }
.cart-btn {
  background: var(--accent);
  color: #fff;
  border: none;
  padding: 8px 15px;
  border-radius: 6px;
  font-weight: 600;
  cursor: pointer;
}
.cart-btn:hover { background: var(--accent-hover); }
.wrap {
  max-width: 1180px;
  margin: 0 auto;
  padding: 36px 24px 72px;
}
.hero {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 14px;
  padding: 40px 36px;
  margin-bottom: 32px;
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: center;
  gap: 24px;
}
.hero h1 {
  font-family: 'Fraunces', Georgia, serif;
  font-size: 36px;
  line-height: 1.15;
  letter-spacing: -0.02em;
  margin: 0 0 10px;
}
.hero p {
  margin: 0;
  color: var(--muted);
  max-width: 620px;
  font-size: 15px;
}
.grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(310px, 1fr));
  gap: 22px;
}
.card {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 12px;
  overflow: hidden;
  display: flex;
  flex-direction: column;
  transition: transform 140ms ease, box-shadow 140ms ease;
}
.card:hover {
  transform: translateY(-2px);
  box-shadow: 0 10px 26px rgba(22, 26, 24, 0.07);
}
.card-visual {
  padding: 28px 24px;
  color: #fff;
  min-height: 168px;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
}
.card-body {
  padding: 20px 22px 22px;
  display: flex;
  flex-direction: column;
  flex: 1;
}
.price-row {
  display: flex;
  align-items: baseline;
  gap: 10px;
  margin: 12px 0;
  font-family: 'JetBrains Mono', monospace;
}
.price-now { font-size: 22px; font-weight: 700; }
.price-was { font-size: 14px; color: var(--muted); text-decoration: line-through; }
.badge {
  display: inline-block;
  font-size: 11.5px;
  font-weight: 700;
  padding: 3px 9px;
  border-radius: 4px;
  background: rgba(255,255,255,0.18);
  color: #fff;
  width: fit-content;
}
.badge-soft {
  background: #e6f2ee;
  color: #0e5a44;
}
.cta {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 100%;
  padding: 12px 18px;
  border-radius: 8px;
  border: none;
  background: var(--accent);
  color: #fff;
  font-size: 14.5px;
  font-weight: 700;
  cursor: pointer;
}
.cta:hover { background: var(--accent-hover); }
.pdp-grid {
  display: grid;
  grid-template-columns: minmax(0, 1.05fr) minmax(0, 1fr);
  gap: 36px;
  align-items: start;
}
.pdp-hero-box {
  border-radius: 14px;
  padding: 40px 32px;
  color: #fff;
  min-height: 360px;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
}
.bundle-opt {
  border: 1.5px solid var(--border);
  border-radius: 9px;
  padding: 13px 15px;
  display: flex;
  justify-content: space-between;
  align-items: center;
  cursor: pointer;
  background: var(--surface);
  margin-bottom: 10px;
}
.bundle-opt.selected {
  border-color: var(--accent);
  background: #f2f9f6;
}
.trust-strip {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 10px;
  margin-top: 18px;
  font-size: 12px;
  color: var(--muted);
  text-align: center;
}
.trust-cell {
  background: var(--subtle);
  padding: 10px 8px;
  border-radius: 7px;
  font-weight: 600;
}
.faq-item {
  border-bottom: 1px solid var(--border);
  padding: 14px 0;
}
.drawer-bg {
  position: fixed;
  inset: 0;
  background: rgba(16, 20, 18, 0.45);
  display: none;
  justify-content: flex-end;
  z-index: 60;
}
.drawer-bg.open { display: flex; }
.drawer {
  width: 390px;
  max-width: 92vw;
  background: var(--surface);
  height: 100%;
  padding: 24px;
  display: flex;
  flex-direction: column;
}
.footer {
  border-top: 1px solid var(--border);
  background: var(--surface);
  padding: 28px 24px;
  font-size: 12.5px;
  color: var(--muted);
  text-align: center;
}
@media (max-width: 820px) {
  .pdp-grid { grid-template-columns: 1fr; gap: 20px; }
  .hero { padding: 24px 18px; }
  .hero h1 { font-size: 26px; }
  .wrap { padding: 20px 14px 48px; }
  .nav-inner { padding: 12px 14px; flex-wrap: wrap; gap: 10px; }
  .logo { font-size: 19px; }
  .nav-actions { gap: 8px; font-size: 12.5px; }
  .pdp-hero-box { padding: 24px 20px; min-height: 240px; }
  .trust-strip { grid-template-columns: 1fr; }
  .grid { grid-template-columns: 1fr; }
}
"""

CART_SCRIPT = """
<div id="cart-drawer" class="drawer-bg" onclick="if(event.target===this)toggleCart(false)">
  <div class="drawer">
    <div style="display:flex;justify-content:space-between;align-items:center;border-bottom:1px solid var(--border);padding-bottom:14px;">
      <strong style="font-size:17px;">Your Cart</strong>
      <button type="button" class="pill-link" onclick="toggleCart(false)">Close</button>
    </div>
    <div id="cart-items" style="flex:1;overflow-y:auto;padding:16px 0;"></div>
    <div style="border-top:1px solid var(--border);padding-top:14px;">
      <div style="display:flex;justify-content:space-between;font-weight:700;font-size:16px;margin-bottom:12px;">
        <span>Total (VAT Included)</span>
        <span id="cart-total" style="font-family:'JetBrains Mono',monospace;">€0.00</span>
      </div>
      <button type="button" class="cta" onclick="demoCheckout()">Proceed to EU Checkout</button>
      <div id="checkout-msg" style="margin-top:10px;font-size:12.5px;color:#0e5a44;font-weight:600;"></div>
    </div>
  </div>
</div>
<script>
const CART_KEY = 'brandos_store_cart_v1';
function getCart(){ try{ return JSON.parse(localStorage.getItem(CART_KEY)||'[]'); }catch{ return []; } }
function saveCart(c){ localStorage.setItem(CART_KEY, JSON.stringify(c)); renderCart(); }
function addToCart(slug, name, tierName, price, symbol){
  const cart = getCart();
  const key = slug + '::' + tierName;
  const hit = cart.find(i => i.key === key);
  if(hit){ hit.qty += 1; } else { cart.push({key, slug, name, tierName, price: Number(price), symbol: symbol || '€', qty: 1}); }
  saveCart(cart);
  toggleCart(true);
}
function removeFromCart(idx){ const c = getCart(); c.splice(idx, 1); saveCart(c); }
function toggleCart(open){
  document.getElementById('cart-drawer').classList.toggle('open', open);
  if(open) renderCart();
}
function renderCart(){
  const cart = getCart();
  const count = cart.reduce((a, b) => a + b.qty, 0);
  const badge = document.getElementById('cart-count');
  if(badge) badge.textContent = count;
  const wrap = document.getElementById('cart-items');
  if(!wrap) return;
  if(!cart.length){
    wrap.innerHTML = '<div style="color:var(--muted);text-align:center;padding:32px 0;">Your cart is empty.</div>';
    document.getElementById('cart-total').textContent = '€0.00';
    return;
  }
  const sym = cart[0].symbol || '€';
  let total = 0;
  wrap.innerHTML = cart.map((item, idx) => {
    total += item.price * item.qty;
    return `<div style="display:flex;justify-content:space-between;align-items:flex-start;gap:10px;padding:10px 0;border-bottom:1px solid var(--border);">
      <div>
        <div style="font-weight:600;font-size:13.5px;">${item.name}</div>
        <div style="font-size:12px;color:var(--muted);">${item.tierName} × ${item.qty}</div>
      </div>
      <div style="text-align:right;">
        <div style="font-family:'JetBrains Mono',monospace;font-weight:600;">${item.symbol}${(item.price*item.qty).toFixed(2)}</div>
        <button type="button" onclick="removeFromCart(${idx})" style="border:none;background:none;color:#a82920;font-size:11.5px;cursor:pointer;padding:2px 0;">Remove</button>
      </div>
    </div>`;
  }).join('');
  document.getElementById('cart-total').textContent = sym + total.toFixed(2);
}
function demoCheckout(){
  const cart = getCart();
  if(!cart.length) return;
  document.getElementById('checkout-msg').textContent = 'Storefront preview checkout ready — export to Shopify CSV (in 4SB BrandOS → Storefront & Launch Kits) or connect Stripe/Shop Pay to accept live payments.';
}
renderCart();
</script>
"""


def _shell_html(title: str, description: str, body_html: str, json_ld: dict[str, Any] | None = None) -> str:
    schema_tag = (
        f'<script type="application/ld+json">{json.dumps(json_ld)}</script>' if json_ld else ""
    )
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{html.escape(title)}</title>
  <meta name="description" content="{html.escape(description)}" />
  <meta property="og:title" content="{html.escape(title)}" />
  <meta property="og:description" content="{html.escape(description)}" />
  <meta property="og:type" content="website" />
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,600&family=JetBrains+Mono:wght@500;700&family=Plus+Jakarta+Sans:wght@400;600;700&display=swap" rel="stylesheet" />
  {schema_tag}
  <style>{STORE_CSS}</style>
</head>
<body>
  <div class="announce">EU &amp; UK Tracked Delivery · VAT Included at Checkout · 60-Day Comfort Guarantee</div>
  <header class="nav">
    <div class="nav-inner">
      <a href="/store" class="logo">NordHaus Wellness</a>
      <div class="nav-actions">
        <a href="/" class="pill-link">← Seller Dashboard</a>
        <button type="button" class="cart-btn" onclick="toggleCart(true)">Cart (<span id="cart-count">0</span>)</button>
      </div>
    </div>
  </header>
  {body_html}
  <footer class="footer">
    <strong>NordHaus Wellness EU</strong> · Powered by 4SB BrandOS Storefront · EU GPSR Safety &amp; 60-Day Trial Protected · Export directly to Shopify anytime.
  </footer>
  {CART_SCRIPT}
</body>
</html>"""


def render_storefront_index(listings: list[dict[str, Any]]) -> str:
    cards_html = []
    for item in listings:
        kit = item.get("kit", {})
        sym = html.escape(str(item.get("currency_symbol", "€")))
        accent = html.escape(str(item.get("accent_color", "#115e49")))
        name = html.escape(str(item["product_name"]))
        sub = html.escape(str(item.get("sub_niche", "")))
        geo = html.escape(str(item.get("target_geo", "DE")))
        slug = html.escape(str(item["slug"]))
        price = float(item["selling_price"])
        compare = float(item["compare_at_price"])
        benefits = kit.get("benefits", [])[:2]
        bullets = "".join(f"<li style='margin-bottom:4px;'>{html.escape(b)}</li>" for b in benefits)

        cards_html.append(f"""
        <article class="card">
          <a href="/store/p/{slug}" class="card-visual" style="background: linear-gradient(145deg, {accent}, #161b19);">
            <span class="badge">{geo} Market · VAT Included</span>
            <div>
              <div style="font-size:12px;opacity:0.85;text-transform:uppercase;letter-spacing:0.06em;">{html.escape(item.get('keyword',''))}</div>
              <div style="font-family:'Fraunces',serif;font-size:22px;font-weight:600;margin-top:4px;line-height:1.2;">{name}</div>
            </div>
          </a>
          <div class="card-body">
            <div style="font-size:12.5px;color:var(--muted);margin-bottom:6px;">★★★★★ 4.8 (142 verified reviews) · {sub}</div>
            <ul style="margin:6px 0 12px 18px;padding:0;font-size:13px;color:var(--ink);flex:1;">{bullets}</ul>
            <div class="price-row">
              <span class="price-now">{sym}{price:.2f}</span>
              <span class="price-was">{sym}{compare:.2f}</span>
              <span class="badge badge-soft">60-Day Trial</span>
            </div>
            <a href="/store/p/{slug}" class="cta">View Product &amp; Bundles →</a>
          </div>
        </article>
        """)

    grid_content = (
        f'<div class="grid">{"".join(cards_html)}</div>'
        if cards_html
        else '<div style="text-align:center;padding:48px;background:#fff;border:1px solid var(--border);border-radius:12px;">No products published yet. Open <strong>Seller Dashboard → Storefront &amp; Launch Kits</strong> to publish your first product in 1 click.</div>'
    )

    body = f"""
    <main class="wrap">
      <section class="hero">
        <div>
          <span class="badge badge-soft" style="margin-bottom:12px;">Specialist European Wellness Brand</span>
          <h1>Everyday Relief, Engineered to Last.</h1>
          <p>Problem-solving essentials built for daily European living—VAT-inclusive checkout, tracked delivery, and a 60-day risk-free comfort guarantee.</p>
        </div>
        <div style="font-size:13px;color:var(--muted);">
          <div>✓ All EU VAT Included</div>
          <div>✓ 60-Day Money-Back Trial</div>
          <div>✓ Direct Brand Quality Control</div>
        </div>
      </section>
      {grid_content}
    </main>
    """
    return _shell_html(
        title="NordHaus Wellness EU — Specialist Evergreen Comfort & Recovery Store",
        description="Shop durable, problem-solving wellness & ergonomic essentials across Europe with VAT-inclusive pricing and a 60-day comfort guarantee.",
        body_html=body,
    )


def render_product_page(item: dict[str, Any]) -> str:
    kit = item.get("kit", {})
    seo = kit.get("seo", {})
    sym = html.escape(str(item.get("currency_symbol", "€")))
    accent = html.escape(str(item.get("accent_color", "#115e49")))
    name = html.escape(str(item["product_name"]))
    slug = html.escape(str(item["slug"]))
    tagline = html.escape(str(kit.get("tagline", "")))
    country = html.escape(str(kit.get("country_name", item.get("target_geo", "EU"))))
    bundles = kit.get("bundle_tiers", [])
    benefits = kit.get("benefits", [])
    faqs = kit.get("faqs", [])

    bundle_html = []
    for idx, b in enumerate(bundles):
        sel_cls = "selected" if idx == 1 else ""
        b_name = html.escape(str(b["name"]))
        b_badge = html.escape(str(b["badge"]))
        b_save = html.escape(str(b["savings_label"]))
        b_price = float(b["price"])
        b_comp = float(b["compare_at"])
        bundle_html.append(f"""
        <div class="bundle-opt {sel_cls}" data-tier="{b_name}" data-price="{b_price:.2f}" onclick="selectBundle(this)">
          <div>
            <div style="font-weight:700;font-size:14px;">{b_name} <span class="badge badge-soft" style="margin-left:6px;">{b_badge}</span></div>
            <div style="font-size:12px;color:#0e5a44;margin-top:2px;">{b_save}</div>
          </div>
          <div style="text-align:right;font-family:'JetBrains Mono',monospace;">
            <div style="font-weight:700;font-size:16px;">{sym}{b_price:.2f}</div>
            <div style="font-size:12px;color:var(--muted);text-decoration:line-through;">{sym}{b_comp:.2f}</div>
          </div>
        </div>
        """)

    default_b = bundles[1] if len(bundles) > 1 else (bundles[0] if bundles else {"name": "1× Standard", "price": item["selling_price"]})
    benefits_html = "".join(f"<li style='margin-bottom:8px;'>{html.escape(b)}</li>" for b in benefits)
    faq_html = "".join(
        f'<div class="faq-item"><div style="font-weight:700;margin-bottom:4px;">{html.escape(f["q"])}</div><div style="color:var(--muted);font-size:13.5px;">{html.escape(f["a"])}</div></div>'
        for f in faqs
    )

    body = f"""
    <main class="wrap">
      <div style="margin-bottom:18px;font-size:13px;color:var(--muted);">
        <a href="/store" style="color:var(--accent);font-weight:600;">← All Products</a> / {name}
      </div>
      <section class="pdp-grid">
        <div class="pdp-hero-box" style="background: linear-gradient(145deg, {accent}, #161b19);">
          <div>
            <span class="badge">{country} Edition · VAT Included</span>
            <h1 style="font-family:'Fraunces',serif;font-size:34px;margin:14px 0 8px;line-height:1.15;">{name}</h1>
            <p style="margin:0;opacity:0.9;font-size:15px;">{tagline}</p>
          </div>
          <div style="border-top:1px solid rgba(255,255,255,0.2);padding-top:16px;font-size:13px;display:flex;justify-content:space-between;flex-wrap:wrap;gap:10px;">
            <span>★★★★★ 4.8 / 5.0 (142 Reviews)</span>
            <span>Tracked {country} Delivery · 60-Day Trial</span>
          </div>
        </div>

        <div style="background:#fff;border:1px solid var(--border);border-radius:14px;padding:26px;">
          <div style="font-size:12px;font-weight:700;text-transform:uppercase;color:var(--accent);letter-spacing:0.06em;">Choose Your Bundle</div>
          <div style="margin:12px 0 16px;">{"".join(bundle_html)}</div>
          <button
            id="pdp-add-btn"
            type="button"
            class="cta"
            onclick="addSelectedBundle()"
          >Add to Cart — {sym}{float(default_b['price']):.2f} (VAT Included)</button>

          <div class="trust-strip">
            <div class="trust-cell">✓ {country} VAT Included</div>
            <div class="trust-cell">✓ 60-Day Comfort Trial</div>
            <div class="trust-cell">✓ Tracked Delivery</div>
          </div>

          <h2 style="font-family:'Fraunces',serif;font-size:20px;margin:24px 0 10px;">Why Buyers Switch to {name}</h2>
          <ul style="margin:0 0 0 18px;padding:0;font-size:14px;">{benefits_html}</ul>
        </div>
      </section>

      <section style="background:#fff;border:1px solid var(--border);border-radius:14px;padding:28px;margin-top:32px;">
        <h2 style="font-family:'Fraunces',serif;font-size:22px;margin:0 0 8px;">Frequently Asked Questions</h2>
        {faq_html}
      </section>
    </main>
    <script>
      let selectedTier = {json.dumps(str(default_b['name']))};
      let selectedPrice = {float(default_b['price']):.2f};
      const prodSlug = {json.dumps(str(item['slug']))};
      const prodName = {json.dumps(str(item['product_name']))};
      const prodSym = {json.dumps(str(item.get('currency_symbol', '€')))};
      function selectBundle(el){{
        document.querySelectorAll('.bundle-opt').forEach(b => b.classList.remove('selected'));
        el.classList.add('selected');
        selectedTier = el.getAttribute('data-tier');
        selectedPrice = Number(el.getAttribute('data-price'));
        document.getElementById('pdp-add-btn').textContent = 'Add to Cart — ' + prodSym + selectedPrice.toFixed(2) + ' (VAT Included)';
      }}
      function addSelectedBundle(){{
        addToCart(prodSlug, prodName, selectedTier, selectedPrice, prodSym);
      }}
    </script>
    """
    return _shell_html(
        title=seo.get("title_tag") or f"{item['product_name']} | NordHaus Wellness EU",
        description=seo.get("meta_description") or tagline,
        body_html=body,
        json_ld=seo.get("json_ld"),
    )
