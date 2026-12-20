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
async function demoCheckout(){
  const cart = getCart();
  if(!cart.length) return;
  const msg = document.getElementById('checkout-msg');
  msg.textContent = 'Creating secure Stripe Checkout session...';
  const params = new URLSearchParams(window.location.search);
  const first = cart[0];
  try{
    const res = await fetch('/api/checkout/create-session', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({
        listing_slug: first.slug,
        quantity: first.qty || 1,
        utm_source: params.get('utm_source') || '',
        utm_campaign: params.get('utm_campaign') || '',
        utm_content: params.get('utm_content') || '',
        fbclid: params.get('fbclid') || ''
      })
    });
    const data = await res.json();
    if(data.ok && data.checkout_url){
      if(typeof fbq === 'function'){
        fbq('track', 'InitiateCheckout', {value: first.price * (first.qty || 1), currency: data.currency || 'EUR'});
      }
      window.location.href = data.checkout_url;
      return;
    }
    msg.textContent = data.error || data.detail || 'Stripe Checkout is not connected yet — add STRIPE_SECRET_KEY in Vercel to accept live payments.';
  }catch(e){
    msg.textContent = 'Checkout error: ' + (e.message || 'Please try again.');
  }
}
renderCart();
</script>
"""


def _meta_pixel_script(pixel_id: str) -> str:
    pid = html.escape((pixel_id or "").strip())
    if not pid:
        return ""
    return f"""
  <script>
    !function(f,b,e,v,n,t,s){{if(f.fbq)return;n=f.fbq=function(){{n.callMethod?
    n.callMethod.apply(n,arguments):n.queue.push(arguments)}};if(!f._fbq)f._fbq=n;
    n.push=n;n.loaded=!0;n.version='2.0';n.queue=[];t=b.createElement(e);t.async=!0;
    t.src=v;s=b.getElementsByTagName(e)[0];s.parentNode.insertBefore(t,s)}}(window,
    document,'script','https://connect.facebook.net/en_US/fbevents.js');
    fbq('init', '{pid}');
    fbq('track', 'PageView');
  </script>
"""


PRODUCT_STUDIO_IMAGES = {
    "orthocore-dual-density-lumbar-kit-gb": "/products/orthocore-dual-density-lumbar-kit-gb.jpg",
    "thermcalm-bamboo-cooling-sleep-throw-de": "/products/thermcalm-bamboo-cooling-sleep-throw-de.jpg",
    "aerogrip-magnetic-gym-bottle-pro-fr": "/products/aerogrip-magnetic-gym-bottle-pro-fr.jpg",
    "ergokneel-birch-posture-chair-de": "/products/ergokneel-birch-posture-chair-de.jpg",
    "aerobreathe-magnetic-nasal-relief-kit-de": "/products/aerobreathe-magnetic-nasal-relief-kit-de.jpg",
    "spinawell-organic-acupressure-mat-set-de": "/products/spinawell-organic-acupressure-mat-set-de.jpg",
}

PRODUCT_GALLERY_MAP = {
    "orthocore-dual-density-lumbar-kit-gb": [
        ("/products/orthocore/lifestyle-3x4.jpg", "OrthoCore Dual-Density Lumbar Kit mounted on ergonomic mesh office chair"),
        ("/products/orthocore/infographic-3x4.jpg", "OrthoCore Dual-Density Lumbar Kit benefits and 60-day UK trial"),
        ("/products/orthocore/compare-3x4.jpg", "OrthoCore vs generic foam lumbar cushion comparison"),
        ("/products/orthocore/offer-92-3x4.jpg", "OrthoCore 22% off launch offer with VAT included"),
    ],
}


def _resolve_product_image(slug: str, kit: dict[str, Any] | None = None, fallback: str = "") -> str:
    if slug in PRODUCT_STUDIO_IMAGES:
        return PRODUCT_STUDIO_IMAGES[slug]
    if kit and kit.get("product_image_url"):
        return str(kit["product_image_url"])
    return fallback


def _shell_html(
    title: str,
    description: str,
    body_html: str,
    json_ld: dict[str, Any] | None = None,
    pixel_id: str = "",
    hide_nav_chrome: bool = False,
    og_image: str = "",
    canonical_url: str = "",
) -> str:
    schema_tag = (
        f'<script type="application/ld+json">{json.dumps(json_ld)}</script>' if json_ld else ""
    )
    pixel_tag = _meta_pixel_script(pixel_id)
    og_img_tag = f'\n  <meta property="og:image" content="{html.escape(og_image)}" />\n  <meta name="twitter:card" content="summary_large_image" />\n  <meta name="twitter:image" content="{html.escape(og_image)}" />' if og_image else ""
    canonical_tag = f'\n  <link rel="canonical" href="{html.escape(canonical_url)}" />' if canonical_url else ""
    header_html = (
        """
  <header class="nav">
    <div class="nav-inner">
      <a href="/store" class="logo">NordHaus Wellness</a>
      <div class="nav-actions">
        <span style="font-size:12.5px;color:#0e5a44;font-weight:700;">✓ 60-Day Home Trial · Secure Checkout</span>
      </div>
    </div>
  </header>"""
        if hide_nav_chrome
        else """
  <header class="nav">
    <div class="nav-inner">
      <a href="/store" class="logo">NordHaus Wellness</a>
      <div class="nav-actions">
        <a href="/" class="pill-link">← Seller Dashboard</a>
        <button type="button" class="cart-btn" onclick="toggleCart(true)">Cart (<span id="cart-count">0</span>)</button>
      </div>
    </div>
  </header>"""
    )
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{html.escape(title)}</title>
  <meta name="description" content="{html.escape(description)}" />
  <meta name="robots" content="index, follow" />
  <meta property="og:title" content="{html.escape(title)}" />
  <meta property="og:description" content="{html.escape(description)}" />
  <meta property="og:type" content="website" />{og_img_tag}{canonical_tag}
  <link rel="icon" type="image/svg+xml" href="/api/brand/logo.svg" />
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,600&family=JetBrains+Mono:wght@500;700&family=Plus+Jakarta+Sans:wght@400;600;700&display=swap" rel="stylesheet" />
  {schema_tag}
  {pixel_tag}
  <style>{STORE_CSS}</style>
</head>
<body>
  <div class="announce">EU &amp; UK Tracked Delivery · VAT Included at Checkout · 60-Day Comfort Guarantee</div>
  {header_html}
  {body_html}
  <footer class="footer">
    <strong>NordHaus Wellness EU</strong> · Powered by 4SB BrandOS Autonomous Storefront · EU GPSR Safety &amp; 60-Day Trial Protected.
  </footer>
  {CART_SCRIPT}
</body>
</html>"""


def render_storefront_index(listings: list[dict[str, Any]], pixel_id: str = "") -> str:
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

        img_url = _resolve_product_image(str(item["slug"]), kit)
        if img_url:
            visual_inner = f"""
          <a href="/store/p/{slug}" class="card-visual" style="background:#f8f6f2;padding:0;position:relative;overflow:hidden;min-height:260px;display:block;">
            <span class="badge" style="position:absolute;top:12px;left:12px;z-index:2;background:#115e49;color:#fff;">{geo} Market · VAT Included</span>
            <img src="{html.escape(img_url)}" alt="{name} — {html.escape(item.get('keyword',''))}" loading="lazy" style="width:100%;height:260px;object-fit:cover;display:block;" />
          </a>"""
        else:
            visual_inner = f"""
          <a href="/store/p/{slug}" class="card-visual" style="background: linear-gradient(145deg, {accent}, #161b19);">
            <span class="badge">{geo} Market · VAT Included</span>
            <div>
              <div style="font-size:12px;opacity:0.85;text-transform:uppercase;letter-spacing:0.06em;">{html.escape(item.get('keyword',''))}</div>
              <div style="font-family:'Fraunces',serif;font-size:22px;font-weight:600;margin-top:4px;line-height:1.2;">{name}</div>
            </div>
          </a>"""

        cards_html.append(f"""
        <article class="card">{visual_inner}
          <div class="card-body">
            <h2 style="font-family:'Fraunces',serif;font-size:19px;font-weight:600;margin:0 0 6px;line-height:1.25;">{name}</h2>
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
        pixel_id=pixel_id,
    )


def render_product_page(item: dict[str, Any], pixel_id: str = "") -> str:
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

    img_url = _resolve_product_image(str(item["slug"]), kit)
    gallery_items = PRODUCT_GALLERY_MAP.get(str(item["slug"]), [])
    hero_img_html = (
        f'<img src="{html.escape(img_url)}" alt="{name}" style="width:100%;max-height:360px;object-fit:contain;border-radius:12px;background:#f8f6f2;margin-top:16px;" />'
        if img_url
        else ""
    )
    gallery_html = ""
    if gallery_items:
        thumbs = "".join(
            f'<img src="{html.escape(u)}" alt="{html.escape(alt)}" loading="lazy" style="width:100%;border-radius:10px;border:1px solid var(--border);object-fit:cover;" />'
            for u, alt in gallery_items
        )
        gallery_html = f'<section style="margin-top:24px;"><h2 style="font-family:\'Fraunces\',serif;font-size:20px;margin:0 0 12px;">Product Details &amp; Real-World Fit</h2><div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:14px;">{thumbs}</div></section>'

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
            {hero_img_html}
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
      {gallery_html}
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
    ld = dict(seo.get("json_ld") or {})
    if ld and img_url:
        ld["image"] = img_url
    return _shell_html(
        title=seo.get("title_tag") or f"{item['product_name']} | NordHaus Wellness EU",
        description=seo.get("meta_description") or tagline,
        body_html=body,
        json_ld=ld or seo.get("json_ld"),
        pixel_id=pixel_id,
        og_image=img_url,
    )


def render_ad_landing_page(item: dict[str, Any], pixel_id: str = "", supplier_image_url: str = "") -> str:
    """Dedicated high-converting, distraction-free Homepage for Meta Ads traffic (/lp/{slug})."""
    kit = item.get("kit", {})
    seo = kit.get("seo", {})
    sym = html.escape(str(item.get("currency_symbol", "€")))
    accent = html.escape(str(item.get("accent_color", "#115e49")))
    name = html.escape(str(item["product_name"]))
    slug = html.escape(str(item["slug"]))
    keyword = html.escape(str(item.get("keyword", "")))
    tagline = html.escape(str(kit.get("tagline", "Engineered for lasting daily relief across Europe.")))
    country = html.escape(str(kit.get("country_name", item.get("target_geo", "EU"))))
    price = float(item.get("selling_price") or 99.0)
    compare = float(item.get("compare_at_price") or round(price * 1.3, 2))
    savings_pct = max(15, int(round((1 - (price / max(compare, price + 1))) * 100)))
    benefits = kit.get("benefits", [])
    faqs = kit.get("faqs", [])
    img_url = _resolve_product_image(str(item["slug"]), kit, fallback=supplier_image_url)

    media_html = (
        f'<img src="{html.escape(img_url)}" alt="{name}" style="width:100%;max-height:360px;object-fit:contain;border-radius:12px;background:#f8f6f2;padding:8px;margin-top:16px;" />'
        if img_url and img_url.startswith(("http", "/"))
        else f'<div style="margin-top:20px;padding:24px;border-radius:12px;background:rgba(255,255,255,0.12);border:1px solid rgba(255,255,255,0.2);font-size:13.5px;">✓ Verified EU Batch QC · Direct Brand Edition · Zero Cheap Marketplace Foam</div>'
    )

    benefits_html = "".join(f"<li style='margin-bottom:10px;font-size:14.5px;'>{html.escape(b)}</li>" for b in benefits)
    faq_html = "".join(
        f'<div class="faq-item"><div style="font-weight:700;margin-bottom:4px;">{html.escape(f["q"])}</div><div style="color:var(--muted);font-size:13.5px;">{html.escape(f["a"])}</div></div>'
        for f in faqs
    )

    body = f"""
    <main class="wrap" style="max-width:1040px;">
      <section class="pdp-grid" style="align-items:stretch;">
        <div class="pdp-hero-box" style="background: linear-gradient(145deg, {accent}, #121815); min-height: 440px;">
          <div>
            <span class="badge">LIMITED LAUNCH OFFER · SAVE {savings_pct}% TODAY</span>
            <h1 style="font-family:'Fraunces',serif;font-size:36px;margin:14px 0 10px;line-height:1.12;">{name}</h1>
            <p style="margin:0;opacity:0.92;font-size:15.5px;">{tagline}</p>
            {media_html}
          </div>
          <div style="border-top:1px solid rgba(255,255,255,0.22);padding-top:14px;margin-top:18px;font-size:13px;display:flex;justify-content:space-between;flex-wrap:wrap;gap:8px;">
            <span>★★★★★ 4.8 / 5.0 (4,800+ EU Buyers)</span>
            <span>Tracked {country} Delivery · VAT Included</span>
          </div>
        </div>

        <div style="background:#fff;border:1px solid var(--border);border-radius:14px;padding:28px;display:flex;flex-direction:column;justify-content:space-between;">
          <div>
            <div style="display:flex;align-items:baseline;gap:12px;margin-bottom:8px;">
              <span style="font-family:'JetBrains Mono',monospace;font-size:34px;font-weight:700;color:{accent};">{sym}{price:.2f}</span>
              <span style="font-family:'JetBrains Mono',monospace;font-size:17px;color:var(--muted);text-decoration:line-through;">{sym}{compare:.2f}</span>
              <span class="badge badge-soft">SAVE {savings_pct}%</span>
            </div>
            <div style="font-size:12.5px;color:#0e5a44;font-weight:700;margin-bottom:18px;">
              ✓ {country} VAT Included · No Hidden Customs Fees · 60-Day Home Trial
            </div>

            <div style="display:flex;gap:10px;align-items:center;margin-bottom:16px;">
              <label for="lp-qty" style="font-size:13px;font-weight:700;">Quantity:</label>
              <select id="lp-qty" style="padding:8px 12px;border:1px solid var(--border);border-radius:8px;font-weight:600;">
                <option value="1">1× Standard Kit ({sym}{price:.2f})</option>
                <option value="2">2× Household Bundle ({sym}{price*2:.2f})</option>
                <option value="3">3× Family Pack ({sym}{price*3:.2f})</option>
              </select>
            </div>

            <button id="lp-buy-btn" type="button" class="cta" style="font-size:16px;padding:15px 18px;" onclick="lpInstantCheckout()">
              Buy Now — Secure Instant Checkout →
            </button>
            <div id="lp-checkout-status" style="margin-top:10px;font-size:12.5px;color:#0e5a44;font-weight:600;"></div>

            <div class="trust-strip" style="margin-top:16px;">
              <div class="trust-cell">🔒 Stripe Encrypted</div>
              <div class="trust-cell">🚚 Fast Tracked EU</div>
              <div class="trust-cell">🛡️ 60-Day Guarantee</div>
            </div>

            <h2 style="font-family:'Fraunces',serif;font-size:19px;margin:22px 0 10px;">Why {name} Beats Generic {keyword.title()}s</h2>
            <ul style="margin:0 0 0 18px;padding:0;">{benefits_html}</ul>
          </div>
        </div>
      </section>

      <section style="background:#fff;border:1px solid var(--border);border-radius:14px;padding:28px;margin-top:26px;">
        <h2 style="font-family:'Fraunces',serif;font-size:22px;margin:0 0 14px;">Us vs. Cheap Generic Alternatives</h2>
        <div style="overflow-x:auto;">
          <table style="width:100%;border-collapse:collapse;font-size:14px;">
            <thead>
              <tr style="border-bottom:2px solid var(--border);text-align:left;">
                <th style="padding:10px;">Feature</th>
                <th style="padding:10px;color:{accent};">NordHaus {name}</th>
                <th style="padding:10px;color:var(--muted);">Cheap Marketplace Knockoffs</th>
              </tr>
            </thead>
            <tbody>
              <tr style="border-bottom:1px solid var(--border);"><td style="padding:10px;font-weight:600;">Build &amp; Longevity</td><td style="padding:10px;color:#0e5a44;font-weight:600;">✓ Daily-use grade · Holds shape</td><td style="padding:10px;color:var(--muted);">✗ Flattens or breaks in 2 weeks</td></tr>
              <tr style="border-bottom:1px solid var(--border);"><td style="padding:10px;font-weight:600;">European VAT &amp; Duties</td><td style="padding:10px;color:#0e5a44;font-weight:600;">✓ 100% Included upfront</td><td style="padding:10px;color:var(--muted);">✗ Surprise customs delays</td></tr>
              <tr><td style="padding:10px;font-weight:600;">Home Trial Guarantee</td><td style="padding:10px;color:#0e5a44;font-weight:600;">✓ 60-Day Risk-Free Trial</td><td style="padding:10px;color:var(--muted);">✗ Difficult international returns</td></tr>
            </tbody>
          </table>
        </div>
      </section>

      <section style="background:#fff;border:1px solid var(--border);border-radius:14px;padding:28px;margin-top:26px;">
        <h2 style="font-family:'Fraunces',serif;font-size:22px;margin:0 0 8px;">Questions Before You Order</h2>
        {faq_html}
      </section>
    </main>
    <script>
      if(typeof fbq === 'function'){{
        fbq('track', 'ViewContent', {{content_ids: [{json.dumps(slug)}], content_name: {json.dumps(str(item["product_name"]))}, value: {price:.2f}, currency: 'EUR'}});
      }}
      async function lpInstantCheckout(){{
        const btn = document.getElementById('lp-buy-btn');
        const status = document.getElementById('lp-checkout-status');
        const qty = Number(document.getElementById('lp-qty').value || 1);
        const params = new URLSearchParams(window.location.search);
        btn.disabled = true;
        btn.textContent = 'Opening Secure Checkout...';
        status.textContent = '';
        try {{
          const res = await fetch('/api/checkout/create-session', {{
            method: 'POST',
            headers: {{'Content-Type': 'application/json'}},
            body: JSON.stringify({{
              listing_slug: {json.dumps(slug)},
              quantity: qty,
              utm_source: params.get('utm_source') || 'direct_lp',
              utm_campaign: params.get('utm_campaign') || '',
              utm_content: params.get('utm_content') || '',
              fbclid: params.get('fbclid') || ''
            }})
          }});
          const data = await res.json();
          if(data.ok && data.checkout_url){{
            if(typeof fbq === 'function'){{
              fbq('track', 'InitiateCheckout', {{content_ids: [{json.dumps(slug)}], value: {price:.2f} * qty, currency: data.currency || 'EUR'}});
            }}
            window.location.href = data.checkout_url;
            return;
          }}
          status.textContent = data.error || data.detail || 'Add STRIPE_SECRET_KEY in Vercel to enable live Stripe Checkout.';
        }} catch(e) {{
          status.textContent = 'Checkout error: ' + (e.message || 'Please try again.');
        }} finally {{
          btn.disabled = false;
          btn.textContent = 'Buy Now — Secure Instant Checkout →';
        }}
      }}
    </script>
    """
    return _shell_html(
        title=f"{item['product_name']} — Official EU Offer ({savings_pct}% Off)",
        description=seo.get("meta_description") or tagline,
        body_html=body,
        json_ld=seo.get("json_ld"),
        pixel_id=pixel_id,
        hide_nav_chrome=True,
    )


def render_order_success_page(order: dict[str, Any] | None, order_number: str = "", pixel_id: str = "") -> str:
    ord_no = html.escape(str((order or {}).get("order_number") or order_number or "Confirmed"))
    prod = html.escape(str((order or {}).get("product_name") or "Your NordHaus Wellness Order"))
    total = float((order or {}).get("total_amount") or 0.0)
    currency = html.escape(str((order or {}).get("currency") or "EUR"))
    fulfillment = html.escape(str((order or {}).get("fulfillment_status") or "processing"))

    body = f"""
    <main class="wrap" style="max-width:720px;">
      <section style="background:#fff;border:1px solid var(--border);border-radius:14px;padding:36px;text-align:center;">
        <div style="font-size:44px;margin-bottom:8px;">✅</div>
        <h1 style="font-family:'Fraunces',serif;font-size:30px;margin:0 0 10px;">Order Confirmed!</h1>
        <p style="color:var(--muted);margin:0 0 22px;">Thank you for ordering from NordHaus Wellness EU. Your tracked dispatch is being prepared automatically.</p>
        <div style="background:var(--subtle);border-radius:10px;padding:18px;text-align:left;font-size:14px;margin-bottom:24px;">
          <div><strong>Order Number:</strong> <span style="font-family:'JetBrains Mono',monospace;">{ord_no}</span></div>
          <div style="margin-top:6px;"><strong>Item:</strong> {prod}</div>
          <div style="margin-top:6px;"><strong>Total Paid:</strong> {currency} {total:.2f} (VAT Included)</div>
          <div style="margin-top:6px;"><strong>Fulfillment Status:</strong> {fulfillment}</div>
        </div>
        <a href="/store" class="cta" style="max-width:280px;margin:0 auto;">Continue Shopping →</a>
      </section>
    </main>
    <script>
      if(typeof fbq === 'function'){{
        fbq('track', 'Purchase', {{value: {total:.2f}, currency: {json.dumps(currency)}}}, {{eventID: {json.dumps(ord_no)}}});
      }}
      localStorage.removeItem('brandos_store_cart_v1');
    </script>
    """
    return _shell_html(
        title=f"Order Confirmed ({ord_no}) | NordHaus Wellness EU",
        description="Thank you for your order.",
        body_html=body,
        pixel_id=pixel_id,
        hide_nav_chrome=True,
    )

