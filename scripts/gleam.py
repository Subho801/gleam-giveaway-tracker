import json
import os
import re
from datetime import datetime, timezone
from html import unescape
from urllib.parse import quote

import requests

PULLPUSH_URL = "https://api.pullpush.io/reddit/search/submission/"

STEAMGRIDDB_API_KEY = os.getenv("STEAMGRIDDB_API_KEY", "")
IGDB_CLIENT_ID = os.getenv("IGDB_CLIENT_ID", "")
IGDB_CLIENT_SECRET = os.getenv("IGDB_CLIENT_SECRET", "")

HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; SubhoGleamTracker/1.0)"
}

KEEP_WORDS = [
    "steam",
    "steam key",
    "steam keys",
    "game key",
    "game keys",
    "dlc",
    "(game)",
    "[steam]",
]

BLOCK_WORDS = [
    "gift card",
    "paypal",
    "amazon",
    "keyboard",
    "mouse",
    "headset",
    "monitor",
    "hardware",
    "robux",
    "v-bucks",
    "nitro",
    "uc gift",
    "pubg mobile",
]


def clean_text(text: str) -> str:
    return unescape(re.sub(r"\s+", " ", text or "")).strip()


def is_game_key(text: str) -> bool:
    t = text.lower()
    return any(w in t for w in KEEP_WORDS) and not any(w in t for w in BLOCK_WORDS)


def clean_game_title(title: str) -> str:
    title = re.sub(r"\[steam\]", "", title, flags=re.I)
    title = re.sub(r"\(game\)", "", title, flags=re.I)
    title = re.sub(r"\(steam\)", "", title, flags=re.I)
    title = re.sub(r"free\s*x?\d*\s*", "", title, flags=re.I)
    title = re.sub(r"steam\s*keys?", "", title, flags=re.I)
    title = re.sub(r"game\s*keys?", "", title, flags=re.I)
    title = re.sub(r"giveaway", "", title, flags=re.I)
    title = re.sub(r"[-–—|]+", " ", title)
    return clean_text(title)


def extract_gleam_link(text: str) -> str:
    match = re.search(r"https?://(?:www\.)?gleam\.io/[^\s\"'<)]+", text)
    return match.group(0) if match else ""


# ... keep get_steamgriddb_image(), get_igdb_token(), and get_igdb_image() unchanged ...


def fetch_submissions() -> list[dict]:
    params = {
        "subreddit": "FreeGameFindings",
        "size": 100,
        "sort": "desc",
        "sort_type": "created_utc",
    }
    try:
        res = requests.get(PULLPUSH_URL, params=params, headers=HEADERS, timeout=30)
        res.raise_for_status()
        return res.json().get("data", [])
    except Exception as e:
        print(f"Warning: failed to fetch submissions: {e}")
        return []


igdb_token = get_igdb_token()
posts = fetch_submissions()

items = []

for post in posts:
    title = clean_text(post.get("title", ""))
    selftext = post.get("selftext", "") or ""
    post_url = post.get("url", "") or ""
    permalink = post.get("permalink", "")
    reddit_url = f"https://www.reddit.com{permalink}" if permalink else ""

    combined = f"{title} {selftext} {post_url}".lower()

    if "gleam.io" not in combined:
        continue

    if not is_game_key(combined):
        continue

    gleam_url = extract_gleam_link(f"{post_url} {selftext}") or reddit_url
    game_title = clean_game_title(title)

    image = get_steamgriddb_image(game_title) or get_igdb_image(game_title, igdb_token)

    items.append(
        {
            "title": title,
            "gameTitle": game_title,
            "url": gleam_url,
            "redditUrl": reddit_url,
            "platform": "Steam" if "steam" in combined else "Game Key",
            "image": image,
            "source": "r/FreeGameFindings",
        }
    )

output = {
    "updatedAt": datetime.now(timezone.utc).isoformat(),
    "count": len(items),
    "items": items,
}

os.makedirs("data", exist_ok=True)
with open("data/gleam-giveaways.json", "w", encoding="utf-8") as f:
    json.dump(output, f, indent=2, ensure_ascii=False)

print(f"Saved {len(items)} Gleam game key giveaways")
