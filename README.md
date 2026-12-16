# 4SB BrandOS — Test-to-Brand E-Commerce Operating System

Full-stack web application implementing the end-to-end e-commerce methodology from **Shavaan Singh** (`@shavaan`, 4SB Meta Ads Strategy & Kaizen Sales Funnel) and **Supply Handlers** (`@supplyhandlers`, European Test-to-Brand & Private Sourcing Agent scaling).

## Core Modules

1. **5-Year Evergreen Trends & EU Market Validator (`Step 01`)**
   - Live 5-year multi-language demand validation across European & US markets (`GB`, `DE`, `FR`, `NL`, `ES`, `IT`, `SE`, `PL`, `US`).
   - Live localized Google Suggest sub-niche narrowing (*Market → Niche → Deep Sub-Niche*).
   - Live Google Trends regional daily trending RSS radar.
   - Direct Google Trends `multiTimeline.csv` upload parser with 5-year Consistency Score, Seasonality Index, YoY Growth %, and EU Advantage scoring.

2. **Live Reddit High-Spending Demographic Pain-Point Miner (`Step 02`)**
   - Queries live Reddit threads via Arctic Shift with **zero API keys required**.
   - High-spending demographic presets (Women 35–65, Desk Professionals 30–55, Expecting Parents, Active 35+ / Hyrox, Pet Owners).
   - Automatic buying-intent scoring and `$80–$150` branded product angle suggestions.

3. **Product Qualifier, Shavaan Pricing Formula & Sourcing Simulator (`Step 03`)**
   - Exact Shavaan formula: `Selling Price = (COGS + Shipping Buffer [$5–$10] + Marketing [$20]) × 2`.
   - Enforces `$50–$150` (`$80–$150` sweet spot), `>100` orders, `>4.5★`, verified buyer photos, and evergreen problem-solving criteria.
   - Simulates margin & break-even ROAS uplift when graduating from CJ/Zendrop testing to a **Private Sourcing Agent (Supply Handlers model)**.

4. **Competitor "Market Standard" & Creative Ammunition Vault (`Step 04`)**
   - Tracks Meta Ad Library competitors running `30–60+` active days (profitability signal).
   - Interactive 3-format 4SB creative checklist (**4 Videos + Carousels + Static Images**).
   - Built-in Shavaan emoji scroll-stopper ad copy rewriter.

5. **4SB Meta Ads Architect & Automated CSV Kill/Scale Engine (`Step 05`)**
   - Generates exact `$50–$70/day` ABO Campaign Blueprints (80% Cold across 3 ad sets @ `$20–$35/day`, max 4 creatives/ad set + 20% Master Retargeting for 30-day 25% VV, LPV, IG visits).
   - Uploads Meta Ads Manager CSV exports (or runs the built-in sample export) to automatically enforce:
     - 3–4 day learning window wait
     - Hard **KILL** on creatives spending `>$50` with `0` sales
     - **Hidden Creative Winner** alerts inside weak ad sets
     - Budget & creative-count guardrail warnings (`<$20/day`, `>$35/day`, `>4` creatives/ad set)
     - Safe **+25% (+20–30%)** scaling schedules every 2–3 days.

## Running Locally

```bash
# 1. Build frontend
cd frontend && npm install && npm run build

# 2. Run FastAPI + SQLite server (serves both /api/* and frontend/dist)
cd ../backend && uvicorn main:app --host 0.0.0.0 --port 8000

# 3. Run backend tests
python3 backend/tests/test_engines.py
```

## Deploying on Vercel + Supabase (Recommended)

1. In **Supabase**, open your project → **Connect** → **Transaction pooler** (port `6543`, IPv4-compatible for Vercel) and copy the `postgresql://...` URI (replacing `[YOUR-PASSWORD]`).
2. Import this repository in **Vercel** (uses `vercel.json` + `api/index.py` + root `requirements.txt` automatically).
3. Add environment variable `DATABASE_URL` with your Supabase Transaction Pooler URI (and optionally `META_AD_LIBRARY_TOKEN` whenever ready).
4. Deploy! Tables and initial starter data auto-initialize on the first request (or you can run `supabase/schema.sql` directly in the Supabase SQL Editor).
5. Verify `/api/health` returns `"database": "supabase_postgres"`, then open `/` (Seller Command Center) and `/store` (Live Customer Storefront).

