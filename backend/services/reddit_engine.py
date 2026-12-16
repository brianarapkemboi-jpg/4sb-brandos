"""Live Reddit Pain-Point Miner via Arctic Shift (zero API keys required)."""

from __future__ import annotations

import json
import re
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from typing import Any

USER_AGENT = "Ecom4SBBrandOS/1.0 (+https://localhost/ecom-4sb-system)"
ARCTIC_POSTS_URL = "https://arctic-shift.photon-reddit.com/api/posts/search"

DEMOGRAPHIC_PRESETS: dict[str, dict[str, Any]] = {
    "women_35_65": {
        "label": "Women 35-65 (Health, Sleep & Skincare)",
        "description": "High-spending demographic highlighted by Supply Handlers for relatable UGC & problem-solving products.",
        "subreddits": ["WomensHealth", "sleep", "30PlusSkinCare", "Menopause"],
        "default_query": "night sweats",
    },
    "desk_back_posture": {
        "label": "Desk Professionals 30-55 (Back & Posture)",
        "description": "Evergreen daily discomfort audience willing to pay $80-$150 for durable ergonomic relief.",
        "subreddits": ["backpain", "BuyItForLife", "Posture", "Ergonomics"],
        "default_query": "chair",
    },
    "expecting_parents": {
        "label": "Expecting & New Parents (Pregnancy & Baby)",
        "description": "Shavaan's example sub-niche (pregnant women due in next 2 months) with urgent buying timelines.",
        "subreddits": ["pregnant", "NewParents", "beyondthebump"],
        "default_query": "sleep",
    },
    "active_recovery": {
        "label": "Active 35+ & Athletes (Running, Gym & Joint Relief)",
        "description": "Functional innovation audience (Hyrox, strength training, knee/foot recovery).",
        "subreddits": ["running", "PlantarFasciitis", "homegym", "kneepain"],
        "default_query": "pain",
    },
    "pet_owners": {
        "label": "Premium Pet Owners (Dogs & Cats)",
        "description": "Emotionally driven high-LTV buyers with repeat email upsell opportunities.",
        "subreddits": ["DogAdvice", "CatAdvice", "dogs", "BuyItForLife"],
        "default_query": "anxiety",
    },
}

PAIN_KEYWORDS = [
    ("pain", 12),
    ("hurts", 10),
    ("ache", 10),
    ("struggling", 10),
    ("frustrated", 10),
    ("tired of", 12),
    ("cheap", 8),
    ("broke", 8),
    ("doesn't work", 12),
    ("didn't work", 12),
    ("tried everything", 16),
    ("desperate", 15),
    ("recommend", 12),
    ("recommendations", 12),
    ("worth it", 14),
    ("worth every penny", 16),
    ("willing to pay", 18),
    ("any advice", 8),
    ("what actually works", 16),
    ("buy it for life", 14),
    ("quality", 8),
]


def _score_pain_intent(title: str, body: str, upvotes: int, num_comments: int) -> tuple[int, list[str]]:
    text = f"{title} {body}".lower()
    score = 42
    signals: list[str] = []

    for phrase, weight in PAIN_KEYWORDS:
        if phrase in text:
            score += weight
            signals.append(phrase)

    if "?" in title:
        score += 8
        signals.append("active question")

    if upvotes >= 25:
        score += 8
    if num_comments >= 15:
        score += 10

    return min(99, score), signals[:5]


def _summarize_body(title: str, body: str) -> str:
    cleaned = re.sub(r"\s+", " ", (body or "")).strip()
    if not cleaned or cleaned in ("[removed]", "[deleted]"):
        return f"Community discussion around: {title}"
    if len(cleaned) > 260:
        return cleaned[:257].rsplit(" ", 1)[0] + "..."
    return cleaned


def _suggest_product_angle(title: str, demographic_label: str) -> str:
    low = title.lower()
    if any(w in low for w in ("sleep", "sweat", "pillow", "mattress", "hot")):
        return "Premium Temperature-Regulating Sleep Kit ($89-$129) + 60-day comfort guarantee"
    if any(w in low for w in ("back", "lumbar", "chair", "posture", "neck")):
        return "Dual-Density Orthopedic Support System ($84-$119) + Posture Reset Guide"
    if any(w in low for w in ("knee", "foot", "heel", "plantar", "shoe", "run")):
        return "Medical-Grade Recovery Brace / Insole Bundle ($79-$110) + Relatable 35+ UGC"
    if any(w in low for w in ("skin", "wrinkle", "dry", "acne", "rosacea")):
        return "Dermatologist-Positioned Home Care Device + Refill LTV Subscription ($95-$145)"
    if any(w in low for w in ("dog", "cat", "pet", "bark", "shed", "anxiety")):
        return "Calming / Durability-Tested Pet Essential ($69-$109) + Repeat Email Cross-Sells"
    return f"Problem-Solving Branded Bundle ($80-$135) tailored specifically for {demographic_label}"


def _fetch_subreddit_posts(sub: str, query: str, limit: int) -> tuple[list[dict[str, Any]], str]:
    # Keep params minimal (subreddit + title + limit) to hit Arctic Shift's fast title index
    params = urllib.parse.urlencode(
        {
            "subreddit": sub,
            "title": query,
            "limit": limit,
        }
    )
    url = f"{ARCTIC_POSTS_URL}?{params}"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=8) as resp:
            payload = json.loads(resp.read().decode("utf-8", "replace"))
            return list(payload.get("data", [])), ""
    except Exception as exc:
        return [], f"r/{sub}: {exc}"


def _fetch_hn_forum_fallback(query: str, limit: int) -> list[dict[str, Any]]:
    params = urllib.parse.urlencode({"query": f"{query} recommend", "hitsPerPage": limit})
    url = f"https://hn.algolia.com/api/v1/search?{params}"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=6) as resp:
            hits = json.loads(resp.read().decode("utf-8", "replace")).get("hits", [])
            out = []
            for h in hits:
                title = str(h.get("title") or h.get("story_title") or "").strip()
                if not title:
                    continue
                oid = str(h.get("objectID") or "")
                out.append(
                    {
                        "id": f"hn_{oid}",
                        "subreddit": "Forum·HN",
                        "title": title,
                        "selftext": str(h.get("story_text") or ""),
                        "score": int(h.get("points") or 0),
                        "num_comments": int(h.get("num_comments") or 0),
                        "permalink": "",
                        "external_url": f"https://news.ycombinator.com/item?id={oid}" if oid else "https://news.ycombinator.com/",
                        "created_utc": int(h.get("created_at_i") or 0),
                    }
                )
            return out
    except Exception:
        return []


def search_reddit_pain_points(
    query: str,
    subreddit: str = "",
    demographic_key: str = "women_35_65",
    limit: int = 12,
) -> dict[str, Any]:
    """Query live Reddit posts via Arctic Shift fast index and rank commercial pain-point opportunities."""
    import time

    preset = DEMOGRAPHIC_PRESETS.get(demographic_key, DEMOGRAPHIC_PRESETS["women_35_65"])
    clean_query = query.strip() or preset["default_query"]

    target_subs = [subreddit.strip().lstrip("r/")] if subreddit.strip() else preset["subreddits"]
    per_sub_limit = max(6, min(10, limit))

    raw_posts: list[dict[str, Any]] = []
    errors: list[str] = []
    queried_subs: list[str] = []

    for idx, sub in enumerate(target_subs):
        if len(raw_posts) >= limit:
            break
        if idx > 0:
            time.sleep(0.25)
        queried_subs.append(sub)
        posts, err = _fetch_subreddit_posts(sub, clean_query, per_sub_limit)
        if err:
            errors.append(err)
        raw_posts.extend(posts)

    # Fallback to live HN forum discussions only if Arctic Shift returned 0 posts across all subreddits
    if not raw_posts:
        raw_posts = _fetch_hn_forum_fallback(clean_query, limit=min(8, limit))

    results: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for p in raw_posts:
        pid = str(p.get("id", ""))
        if pid in seen_ids:
            continue
        seen_ids.add(pid)

        title = str(p.get("title", "")).strip()
        if not title:
            continue
        body = str(p.get("selftext", "") or "")
        upvotes = int(p.get("score") or 0)
        comments = int(p.get("num_comments") or 0)
        sub_name = str(p.get("subreddit") or "")
        permalink = str(p.get("permalink") or "")
        created_utc = p.get("created_utc")
        created_iso = ""
        if isinstance(created_utc, (int, float)) and created_utc > 0:
            created_iso = datetime.fromtimestamp(created_utc, tz=timezone.utc).strftime("%Y-%m-%d")

        w_score, signals = _score_pain_intent(title, body, upvotes, comments)
        results.append(
            {
                "id": pid,
                "subreddit": sub_name,
                "demographic": preset["label"],
                "post_title": title,
                "pain_summary": _summarize_body(title, body),
                "willingness_score": w_score,
                "signals": signals,
                "product_angle": _suggest_product_angle(title, preset["label"]),
                "upvotes": upvotes,
                "comments_count": comments,
                "created_date": created_iso,
                "source_url": str(p.get("external_url") or "")
                or (f"https://www.reddit.com{permalink}" if permalink else f"https://www.reddit.com/r/{sub_name}/"),
            }
        )

    results.sort(key=lambda r: (r["willingness_score"], r["comments_count"], r["upvotes"]), reverse=True)

    return {
        "query": clean_query,
        "demographic_key": demographic_key,
        "demographic_label": preset["label"],
        "subreddits_queried": queried_subs,
        "total_found": len(results),
        "posts": results[:limit],
        "errors": errors,
    }


def list_demographic_presets() -> list[dict[str, Any]]:
    return [{"key": k, **v} for k, v in DEMOGRAPHIC_PRESETS.items()]
