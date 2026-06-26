"""
cogs/worldcup_cog.py  —  FIFA World Cup 2026 tracker (Image Edition + Pilmoji).

Renders Google dark-theme image cards for every view using Pillow + Pilmoji
(Twemoji sprites via raw.githubusercontent.com — no API key needed).

Commands (prefix a!)
────────────────────
  a!wc                — Hub with Overview / Matches / Table / Knockout / Stats / Players tabs
  a!wc live           — Live scores (text embed, auto-updating every 60 s)
  a!wc today          — Today's matches image
  a!wc group <A–L>    — Single group standings image
  a!wc groups         — All 12 groups paginated with ◀▶
  a!wc team <name>    — Team schedule image
  a!wc next [team]    — Next upcoming match embed
  a!wc stats          — Top scorers & assisters image
  a!wc about          — Tournament overview embed
"""

from __future__ import annotations

import asyncio
import io
import sys
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Optional
from urllib.request import Request, urlopen

import aiohttp
import discord
from discord.ext import commands

# ── Pillow + Pilmoji ──────────────────────────────────────────────────────────

try:
    from PIL import Image, ImageDraw, ImageFont
    PIL_OK = True
except ImportError:
    PIL_OK = False
    print("[worldcup_cog] Pillow not installed — image cards disabled.", file=sys.stderr)

try:
    from pilmoji import Pilmoji
    from pilmoji.source import BaseSource
    PILMOJI_OK = True
except ImportError:
    PILMOJI_OK = False
    print("[worldcup_cog] pilmoji not installed — emoji in images may show as boxes.", file=sys.stderr)

# ── Twemoji source (raw.githubusercontent.com — whitelisted) ──────────────────

if PILMOJI_OK:
    class _TwemojiSource(BaseSource):
        """
        Fetches Twemoji 72x72 PNGs from raw.githubusercontent.com.
        Results are cached in-process so each glyph is only downloaded once.
        """
        _cache: dict[str, Optional[bytes]] = {}

        @staticmethod
        def _url(emoji: str) -> str:
            cps = [f"{ord(c):x}" for c in emoji if ord(c) != 0xFE0F]
            return (
                "https://raw.githubusercontent.com/twitter/twemoji"
                "/master/assets/72x72/" + "-".join(cps) + ".png"
            )

        def get_emoji(self, emoji: str, /) -> Optional[io.BytesIO]:
            if emoji not in self._cache:
                try:
                    req  = Request(self._url(emoji), headers={"User-Agent": "Mozilla/5.0"})
                    data = urlopen(req, timeout=8).read()
                    self._cache[emoji] = data
                except Exception:
                    self._cache[emoji] = None
            raw = self._cache[emoji]
            return io.BytesIO(raw) if raw else None

        def get_discord_emoji(self, id: int, /) -> Optional[io.BytesIO]:
            return None

    _EMOJI_SOURCE = _TwemojiSource()
else:
    _EMOJI_SOURCE = None


def _ptext(img: "Image.Image", xy: tuple, text: str, fill, font,
           emoji_scale: float = 1.15, emoji_offset: tuple = (0, -2)):
    """
    Drop-in replacement for draw.text() that handles emoji via Pilmoji when
    available, falling back to plain Pillow text if Pilmoji is not installed.
    """
    if PILMOJI_OK and _EMOJI_SOURCE is not None:
        with Pilmoji(img, source=_EMOJI_SOURCE,
                     emoji_scale_factor=emoji_scale,
                     emoji_position_offset=emoji_offset) as p:
            p.text(xy, text, fill=fill, font=font)
    else:
        draw = ImageDraw.Draw(img)
        draw.text(xy, text, fill=fill, font=font)


# ── Fonts ─────────────────────────────────────────────────────────────────────

FONTS_DIR = Path("fonts")

def _font(name: str, size: int):
    p = FONTS_DIR / name
    if PIL_OK and p.exists():
        try:
            return ImageFont.truetype(str(p), size)
        except Exception:
            pass
    return ImageFont.load_default() if PIL_OK else None

# ── Google dark-theme colour palette ─────────────────────────────────────────

COL_BG       = (32,  33,  36, 255)
COL_SURFACE  = (41,  42,  45, 255)
COL_SURFACE2 = (48,  49,  52, 255)
COL_BORDER   = (60,  64,  67, 255)
COL_WHITE    = (232, 234, 237, 255)
COL_GREY     = (154, 160, 166, 255)
COL_BLUE     = ( 66, 133, 244, 255)
COL_GREEN    = ( 52, 168,  83, 255)
COL_RED      = (234,  67,  53, 255)
COL_YELLOW   = (251, 188,   4, 255)
COL_TEAL     = ( 24, 190, 172, 255)

# ── ESPN constants ────────────────────────────────────────────────────────────

ESPN_BASE    = "https://site.api.espn.com/apis/site/v2/sports/soccer/fifa.world"
ESPN_V2_BASE = "https://site.api.espn.com/apis/v2/sports/soccer/fifa.world"
HEADERS      = {"User-Agent": "Mozilla/5.0 (compatible; DiscordBot)"}

CACHE_LIVE    = 60
CACHE_DEFAULT = 300

LIVE_REFRESH_INTERVAL = 60
LIVE_MAX_IDLE_CHECKS  = 10

GROUPS = list("ABCDEFGHIJKL")

STATUS_EMOJI = {
    "STATUS_SCHEDULED":   "⏳",
    "STATUS_IN_PROGRESS": "🟢",
    "STATUS_HALFTIME":    "🟡",
    "STATUS_FINAL":       "✅",
    "STATUS_FULL_TIME":   "✅",
    "STATUS_POSTPONED":   "📅",
    "STATUS_CANCELED":    "❌",
    "STATUS_SUSPENDED":   "⏸️",
    "STATUS_DELAYED":     "⏸️",
    "STATUS_EXTRA_TIME":  "🟢",
    "STATUS_PENALTIES":   "🎯",
}

# Flag emoji for team names
FLAG_MAP = {
    "Argentina": "🇦🇷", "Australia": "🇦🇺", "Austria": "🇦🇹",
    "Belgium": "🇧🇪", "Bosnia and Herzegovina": "🇧🇦",
    "Brazil": "🇧🇷", "Cabo Verde": "🇨🇻", "Canada": "🇨🇦",
    "Colombia": "🇨🇴", "Congo DR": "🇨🇩", "DR Congo": "🇨🇩",
    "Croatia": "🇭🇷", "Curaçao": "🇨🇼", "Czechia": "🇨🇿",
    "Czech Republic": "🇨🇿", "Ecuador": "🇪🇨", "Egypt": "🇪🇬",
    "England": "🏴󠁧󠁢󠁥󠁮󠁧󠁿", "France": "🇫🇷", "Germany": "🇩🇪",
    "Ghana": "🇬🇭", "Haiti": "🇭🇹", "Iran": "🇮🇷", "Iraq": "🇮🇶",
    "Ivory Coast": "🇨🇮", "Japan": "🇯🇵", "Jordan": "🇯🇴",
    "South Korea": "🇰🇷", "Korea Republic": "🇰🇷",
    "Mexico": "🇲🇽", "Morocco": "🇲🇦", "Netherlands": "🇳🇱",
    "New Zealand": "🇳🇿", "Norway": "🇳🇴", "Panama": "🇵🇦",
    "Paraguay": "🇵🇾", "Poland": "🇵🇱", "Portugal": "🇵🇹",
    "Qatar": "🇶🇦", "Saudi Arabia": "🇸🇦", "Scotland": "🏴󠁧󠁢󠁳󠁣󠁴󠁿",
    "Senegal": "🇸🇳", "Serbia": "🇷🇸", "South Africa": "🇿🇦",
    "Spain": "🇪🇸", "Sweden": "🇸🇪", "Switzerland": "🇨🇭",
    "Tunisia": "🇹🇳", "Turkey": "🇹🇷", "Türkiye": "🇹🇷",
    "Ukraine": "🇺🇦", "United States": "🇺🇸", "USA": "🇺🇸",
    "Uruguay": "🇺🇾", "Uzbekistan": "🇺🇿", "Venezuela": "🇻🇪",
    "Wales": "🏴󠁧󠁢󠁷󠁬󠁳󠁿", "Algeria": "🇩🇿",
}

def _flag(name: str) -> str:
    return FLAG_MAP.get(name, "")

# ── Simple TTL cache ──────────────────────────────────────────────────────────

class _Cache:
    def __init__(self):
        self._store: dict = {}

    def get(self, key: str, ttl: int):
        entry = self._store.get(key)
        if entry and time.monotonic() - entry[0] < ttl:
            return entry[1]
        return None

    def set(self, key: str, val):
        self._store[key] = (time.monotonic(), val)

_cache = _Cache()

async def _get(url: str, params: dict = None, ttl: int = CACHE_DEFAULT) -> dict:
    cache_key = url + str(sorted((params or {}).items()))
    cached = _cache.get(cache_key, ttl)
    if cached is not None:
        return cached
    async with aiohttp.ClientSession(headers=HEADERS) as session:
        async with session.get(
            url, params=params or {},
            timeout=aiohttp.ClientTimeout(total=10),
        ) as resp:
            if resp.status != 200:
                raise RuntimeError(f"ESPN API returned HTTP {resp.status}")
            data = await resp.json(content_type=None)
    _cache.set(cache_key, data)
    return data

# ── ESPN data helpers ─────────────────────────────────────────────────────────

def _competitors(competition: dict) -> tuple[dict, dict]:
    comps = competition.get("competitors", [])
    home  = next((c for c in comps if c.get("homeAway") == "home"), comps[0] if comps else {})
    away  = next((c for c in comps if c.get("homeAway") == "away"), comps[1] if len(comps) > 1 else {})
    return home, away

def _team_name(competitor: dict) -> str:
    return (
        competitor.get("team", {}).get("displayName")
        or competitor.get("team", {}).get("name")
        or "TBD"
    )

def _score(competitor: dict) -> str:
    score = competitor.get("score", "–")
    if isinstance(score, dict):
        return score.get("displayValue") or str(score.get("value", "–"))
    return str(score)

def _event_status(competition: dict) -> tuple[str, str]:
    status = competition.get("status", {})
    stype  = status.get("type", {})
    name   = stype.get("name", "STATUS_SCHEDULED")
    desc   = stype.get("shortDetail") or stype.get("description") or ""
    return name, desc

def _status_emoji(name: str) -> str:
    return STATUS_EMOJI.get(name, "❓")

def _kickoff_ts(event: dict) -> str:
    date_str = event.get("date", "")
    if not date_str:
        return "TBD"
    try:
        dt = datetime.fromisoformat(date_str.replace("Z", "+00:00"))
        return f"<t:{int(dt.timestamp())}:F>"
    except Exception:
        return date_str

def _kickoff_relative(event: dict) -> str:
    date_str = event.get("date", "")
    if not date_str:
        return ""
    try:
        dt = datetime.fromisoformat(date_str.replace("Z", "+00:00"))
        return f"<t:{int(dt.timestamp())}:R>"
    except Exception:
        return ""

def _kickoff_dt(event: dict) -> Optional[datetime]:
    date_str = event.get("date", "")
    if not date_str:
        return None
    try:
        return datetime.fromisoformat(date_str.replace("Z", "+00:00"))
    except Exception:
        return None

def _is_live(competition: dict) -> bool:
    name, _ = _event_status(competition)
    return name in ("STATUS_IN_PROGRESS", "STATUS_HALFTIME",
                    "STATUS_EXTRA_TIME", "STATUS_PENALTIES")

def _is_final(competition: dict) -> bool:
    name, _ = _event_status(competition)
    return name in ("STATUS_FINAL", "STATUS_FULL_TIME")

def _is_scheduled(competition: dict) -> bool:
    name, _ = _event_status(competition)
    return name == "STATUS_SCHEDULED"

def _match_line(event: dict) -> str:
    comp        = event.get("competitions", [{}])[0]
    home, away  = _competitors(comp)
    home_name   = _team_name(home)
    away_name   = _team_name(away)
    sname, desc = _event_status(comp)
    emoji       = _status_emoji(sname)
    kick        = _kickoff_ts(event)
    if _is_final(comp) or _is_live(comp):
        score = f"**{_score(home)} – {_score(away)}**"
    else:
        score = "vs"
    status_str = f"{emoji} {desc}" if desc else emoji
    return (
        f"{_flag(home_name)} {home_name}  {score}  {away_name} {_flag(away_name)}"
        f"  ·  {status_str}  ·  {kick}"
    )

# ── Standings helpers ─────────────────────────────────────────────────────────

def _extract_groups(data: dict) -> list[dict]:
    groups: list[dict] = []
    for child in data.get("children", []):
        name = child.get("name") or child.get("abbreviation") or "Group ?"
        standings_obj = child.get("standings", {})
        entries = standings_obj.get("entries", []) if isinstance(standings_obj, dict) else []
        if entries:
            groups.append({"name": name, "entries": entries})
    if groups:
        return groups
    flat = data.get("standings")
    if isinstance(flat, list) and flat:
        for s in flat:
            entries = s.get("entries")
            if not entries and isinstance(s.get("standings"), dict):
                entries = s["standings"].get("entries", [])
            if entries:
                groups.append({"name": s.get("name", "Group ?"), "entries": entries})
    return groups

def _stat(stats: list, name: str) -> int:
    for s in stats:
        if s.get("name") == name or s.get("shortDisplayName") == name:
            return int(s.get("value", 0) or 0)
    return 0

def _sorted_entries(standing: dict) -> list[dict]:
    entries = standing.get("entries", [])
    def _sort_key(entry: dict):
        note = entry.get("note") or {}
        rank = note.get("rank")
        if rank is not None:
            return rank
        stats = entry.get("stats", [])
        for s in stats:
            if s.get("name") == "points":
                return -float(s.get("value", 0) or 0)
        return 0
    return sorted(entries, key=_sort_key)

# ═══════════════════════════════════════════════════════════════════════════════
# ██  IMAGE RENDERING  ████████████████████████████████████████████████████████
# ═══════════════════════════════════════════════════════════════════════════════

def _img_bytes(img: "Image.Image") -> bytes:
    buf = io.BytesIO()
    img.convert("RGB").save(buf, format="PNG")
    buf.seek(0)
    return buf.read()

def _make_base(w: int, h: int) -> tuple["Image.Image", "ImageDraw.ImageDraw"]:
    img  = Image.new("RGBA", (w, h), COL_BG)
    draw = ImageDraw.Draw(img)
    return img, draw

def _header_bar(img: "Image.Image", w: int, title: str, subtitle: str = ""):
    draw = ImageDraw.Draw(img)
    draw.rectangle([0, 0, w, 72], fill=(28, 28, 31, 255))
    draw.rectangle([0, 0, 5, 72], fill=COL_BLUE)
    fT = _font("Poppins-SemiBold.ttf", 26)
    fS = _font("Poppins-Regular.ttf",  14)
    _ptext(img, (22, 10), title,    fill=COL_WHITE, font=fT, emoji_scale=1.1, emoji_offset=(0, 2))
    if subtitle:
        _ptext(img, (24, 44), subtitle, fill=COL_GREY,  font=fS, emoji_scale=0.9, emoji_offset=(0, 1))

def _divider(draw: "ImageDraw.ImageDraw", y: int, w: int, pad: int = 20):
    draw.line([(pad, y), (w - pad, y)], fill=COL_BORDER, width=1)

def _pill_rect(draw, x, y, text, col, font):
    """Draw a status pill; returns width consumed."""
    bbox = draw.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    pad = 6
    r   = (th + pad * 2) // 2
    draw.rounded_rectangle([x, y, x + tw + pad * 2, y + th + pad * 2], radius=r, fill=col)
    draw.text((x + pad, y + pad), text, font=font, fill=COL_WHITE)
    return tw + pad * 2

# ── Overview ──────────────────────────────────────────────────────────────────

def build_overview_image() -> bytes:
    W, H = 900, 530
    img, draw = _make_base(W, H)

    _header_bar(img, W,
                "⚽  FIFA World Cup 2026™",
                "June 11 – July 19, 2026  •  USA 🇺🇸  Mexico 🇲🇽  Canada 🇨🇦")

    fB  = _font("Poppins-Bold.ttf",     28)
    fM  = _font("Poppins-SemiBold.ttf", 15)
    fR  = _font("Poppins-Regular.ttf",  14)
    fSm = _font("Poppins-Regular.ttf",  12)
    fLbl= _font("Poppins-Regular.ttf",  13)

    # Stat boxes
    stat_items = [("48", "Teams"), ("104", "Matches"), ("12", "Groups"), ("16", "Stadiums")]
    box_w, sx, sy = 190, 20, 90
    for val, label in stat_items:
        draw.rounded_rectangle([sx, sy, sx + box_w, sy + 82], radius=10, fill=COL_SURFACE)
        draw.rounded_rectangle([sx, sy, sx + box_w, sy + 82], radius=10, outline=COL_BORDER, width=1)
        vbb = draw.textbbox((0, 0), val, font=fB)
        draw.text((sx + (box_w - (vbb[2]-vbb[0])) // 2, sy + 10), val, font=fB, fill=COL_BLUE)
        lbb = draw.textbbox((0, 0), label, font=fR)
        draw.text((sx + (box_w - (lbb[2]-lbb[0])) // 2, sy + 52), label, font=fR, fill=COL_GREY)
        sx += box_w + 10

    _divider(draw, 190, W)

    # Info rows
    iy = 202
    rows = [
        ("🏆  Defending Champion",  "🇦🇷  Argentina"),
        ("🏟️  Final Venue",          "MetLife Stadium · New Jersey, USA"),
        ("📅  Group Stage",          "June 11 – June 27, 2026"),
        ("⚔️  Round of 32",          "June 29 – July 3, 2026"),
        ("🥇  Final",                "July 19, 2026"),
        ("👕  Format",               "12 Groups → R32 → QF → SF → Final"),
    ]
    for label, value in rows:
        _ptext(img, (30,  iy), label, fill=COL_GREY,  font=fM, emoji_scale=1.0, emoji_offset=(0, 1))
        _ptext(img, (310, iy), value, fill=COL_WHITE, font=fM, emoji_scale=1.0, emoji_offset=(0, 1))
        iy += 32

    _divider(draw, iy + 6, W)
    iy += 20

    # New this year
    _ptext(img, (30, iy), "✨  New This Year", fill=COL_YELLOW, font=fM, emoji_scale=1.0)
    iy += 28
    news = [
        "• First ever 48-team World Cup",
        "• Brand-new Round of 32 knockout format",
        "• First WC Final halftime show  (Shakira · Madonna · BTS)",
        "• Mandatory hydration breaks each half",
    ]
    for n in news:
        draw.text((38, iy), n, font=fR, fill=COL_WHITE)
        iy += 24

    # Footer
    draw.rectangle([0, H - 28, W, H], fill=(20, 20, 23, 255))
    draw.text((20, H - 20), "Powered by ESPN  •  a!wc [matches|table|knockout|stats|players]",
              font=fSm, fill=COL_GREY)

    return _img_bytes(img)

# ── Matches ───────────────────────────────────────────────────────────────────

def build_matches_image(events: list[dict], date_label: str) -> bytes:
    ROW_H  = 48
    HEADER = 78
    FOOTER = 30
    W      = 900
    H      = min(HEADER + max(len(events), 1) * ROW_H + 24 + FOOTER, 1200)

    img, draw = _make_base(W, H)
    _header_bar(img, W, f"⚽  Matches — {date_label}", "Live & scheduled  •  All times UTC")

    fM  = _font("Poppins-SemiBold.ttf", 15)
    fR  = _font("Poppins-Regular.ttf",  13)
    fSm = _font("Poppins-Regular.ttf",  11)

    cy = HEADER + 6
    draw.text((30,  cy), "Home",       font=fSm, fill=COL_GREY)
    draw.text((310, cy), "Score/KO",   font=fSm, fill=COL_GREY)
    draw.text((470, cy), "Away",       font=fSm, fill=COL_GREY)
    draw.text((720, cy), "Status",     font=fSm, fill=COL_GREY)
    cy += 18
    _divider(draw, cy, W, 18)
    cy += 6

    if not events:
        _ptext(img, (W // 2 - 100, cy + 30), "No matches today. 🌙",
               fill=COL_GREY, font=fM)
    else:
        for i, e in enumerate(events):
            comp        = e.get("competitions", [{}])[0]
            home, away  = _competitors(comp)
            home_name   = _team_name(home)
            away_name   = _team_name(away)
            sname, desc = _event_status(comp)

            row_bg = COL_SURFACE if i % 2 == 0 else COL_BG
            if _is_live(comp):
                row_bg = (38, 58, 36, 255)

            draw.rectangle([16, cy, W - 16, cy + ROW_H - 2], fill=row_bg)

            # Home
            _ptext(img, (28, cy + 14),
                   f"{_flag(home_name)} {home_name[:20]}",
                   fill=COL_WHITE, font=fR, emoji_scale=1.05, emoji_offset=(0, -1))

            # Score / kickoff
            if _is_final(comp) or _is_live(comp):
                sc_txt = f"{_score(home)}  –  {_score(away)}"
                sc_col = COL_GREEN if _is_live(comp) else COL_WHITE
            else:
                dt = _kickoff_dt(e)
                sc_txt = dt.strftime("%H:%M") if dt else "TBD"
                sc_col = COL_GREY
            draw.text((310, cy + 14), sc_txt, font=fM, fill=sc_col)

            # Away
            _ptext(img, (470, cy + 14),
                   f"{_flag(away_name)} {away_name[:20]}",
                   fill=COL_WHITE, font=fR, emoji_scale=1.05, emoji_offset=(0, -1))

            # Status pill (plain text, no emoji needed here)
            if _is_live(comp):
                pill_col, pill_txt = (52, 120, 52, 255), desc or "LIVE"
            elif _is_final(comp):
                pill_col, pill_txt = (60, 60, 65, 255), "FT"
            else:
                pill_col, pill_txt = (50, 70, 100, 255), (desc[:12] if desc else "Scheduled")
            _pill_rect(draw, 720, cy + 12, pill_txt, pill_col, fSm)

            cy += ROW_H
            if cy + ROW_H > H - FOOTER - 10:
                draw.text((30, cy + 6), "… more matches below", font=fSm, fill=COL_GREY)
                break

    draw.rectangle([0, H - FOOTER, W, H], fill=(20, 20, 23, 255))
    draw.text((20, H - 20), "Powered by ESPN", font=fSm, fill=COL_GREY)
    return _img_bytes(img)

# ── Table / standings ─────────────────────────────────────────────────────────

def build_table_image(groups: list[dict], page: int = 0, per_page: int = 3) -> bytes:
    chunk      = groups[page * per_page:(page + 1) * per_page]
    GROUP_H    = 32 + 4 * 36 + 18
    W          = 900
    page_count = max(1, (len(groups) + per_page - 1) // per_page)
    H          = 76 + len(chunk) * GROUP_H + 32

    img, draw = _make_base(W, H)
    _header_bar(img, W, "📊  Group Stage — Standings",
                f"Page {page + 1}/{page_count}  •  Groups A–L")

    fH  = _font("Poppins-SemiBold.ttf", 14)
    fM  = _font("Poppins-Medium.ttf",   13)
    fR  = _font("Poppins-Regular.ttf",  12)
    fSm = _font("Poppins-Regular.ttf",  11)

    cy = 84

    for standing in chunk:
        name    = standing.get("name", "Group ?")
        letter  = name.split()[-1].upper()
        entries = _sorted_entries(standing)

        # Group header bar
        draw.rounded_rectangle([18, cy, W - 18, cy + 28], radius=6, fill=COL_SURFACE2)
        draw.text((30, cy + 6), f"Group {letter}", font=fH, fill=COL_BLUE)

        # Column headers
        for lbl, cx in [("Team",430),("P",430),("W",480),("D",530),
                         ("L",578),("GF",616),("GA",655),("GD",698),("Pts",748)]:
            pass  # overwritten below properly
        col_headers = [("Team", 68), ("P", 430), ("W", 478), ("D", 528),
                       ("L", 576), ("GF", 614), ("GA", 652), ("GD", 696), ("Pts", 746)]
        for lbl, cx in col_headers:
            draw.text((cx, cy + 7), lbl, font=fSm, fill=COL_GREY)
        cy += 32

        for rank, entry in enumerate(entries[:4], 1):
            team  = entry.get("team", {})
            tname = team.get("displayName") or team.get("name") or "?"
            stats = entry.get("stats", [])
            p   = _stat(stats, "gamesPlayed")
            w   = _stat(stats, "wins")
            d   = _stat(stats, "ties")
            lo  = _stat(stats, "losses")
            gf  = _stat(stats, "pointsFor")
            ga  = _stat(stats, "pointsAgainst")
            pts = _stat(stats, "points")
            gd  = gf - ga

            row_bg = COL_SURFACE if rank % 2 == 1 else COL_BG
            draw.rectangle([18, cy, W - 18, cy + 34], fill=row_bg)
            if rank <= 2:
                draw.rectangle([18, cy, 22, cy + 34], fill=COL_GREEN)

            draw.text((28, cy + 9), str(rank), font=fM, fill=COL_GREY)
            _ptext(img, (54, cy + 9),
                   f"{_flag(tname)} {tname[:24]}",
                   fill=COL_WHITE, font=fM, emoji_scale=1.0, emoji_offset=(0, 0))

            for val, cx in [(p,430),(w,478),(d,528),(lo,576),(gf,614),(ga,652)]:
                draw.text((cx, cy + 9), str(val), font=fR, fill=COL_GREY)

            gd_col = COL_GREEN if gd > 0 else (COL_RED if gd < 0 else COL_GREY)
            draw.text((696, cy + 9), f"{gd:+d}", font=fR,  fill=gd_col)
            draw.text((746, cy + 9), str(pts),   font=fH,  fill=COL_WHITE)
            cy += 36

        cy += 14

    draw.rectangle([0, H - 28, W, H], fill=(20, 20, 23, 255))
    draw.text((20, H - 20), "🟩 = qualifies for Round of 32  •  Powered by ESPN",
              font=fSm, fill=COL_GREY)
    return _img_bytes(img)

# ── Knockout ──────────────────────────────────────────────────────────────────

def build_knockout_image(events: list[dict]) -> bytes:
    W, H = 900, 520
    img, draw = _make_base(W, H)
    _header_bar(img, W, "⚔️  Knockout Stage", "Round of 32 · QF · SF · Final")

    fM  = _font("Poppins-Medium.ttf",  14)
    fR  = _font("Poppins-Regular.ttf", 13)
    fSm = _font("Poppins-Regular.ttf", 11)

    if not events:
        _ptext(img, (W // 2 - 180, H // 2 - 24),
               "⏳  Knockout stage hasn't started yet.",
               fill=COL_GREY, font=fM)
        draw.text((W // 2 - 210, H // 2 + 10),
                  "Check back after Group Stage ends on June 27!",
                  font=fR, fill=COL_GREY)
        for i, r in enumerate(["R32", "R16", "QF", "SF", "F"]):
            bx = 60 + i * 166
            by = 140 + i * 18
            draw.rounded_rectangle([bx, by, bx + 130, H - 60 - i * 18],
                                   radius=6, outline=(60, 64, 67, 180), width=1)
            draw.text((bx + 42, by + 8), r, font=fM, fill=COL_BORDER)
    else:
        by_round: dict[str, list] = {}
        for e in events:
            comp  = e.get("competitions", [{}])[0]
            notes = comp.get("notes", [])
            label = notes[0].get("headline", "Knockout") if notes else "Knockout"
            by_round.setdefault(label, []).append(e)

        cy = 88
        ROW_H = 44
        for rname, revs in list(by_round.items())[:8]:
            draw.text((30, cy), rname, font=fM, fill=COL_BLUE)
            cy += 22
            for e in revs[:6]:
                comp       = e.get("competitions", [{}])[0]
                home, away = _competitors(comp)
                hn, an     = _team_name(home), _team_name(away)
                live       = _is_live(comp)
                final      = _is_final(comp)
                draw.rectangle([20, cy, W - 20, cy + ROW_H - 2], fill=COL_SURFACE)
                _ptext(img, (28, cy + 12), f"{_flag(hn)} {hn[:22]}",
                       fill=COL_WHITE, font=fR, emoji_scale=1.0)
                if final or live:
                    sc  = f"{_score(home)} – {_score(away)}"
                    scol = COL_GREEN if live else COL_WHITE
                else:
                    dt = _kickoff_dt(e)
                    sc  = dt.strftime("%b %d") if dt else "TBD"
                    scol = COL_GREY
                draw.text((370, cy + 12), sc, font=fM, fill=scol)
                _ptext(img, (470, cy + 12), f"{_flag(an)} {an[:22]}",
                       fill=COL_WHITE, font=fR, emoji_scale=1.0)
                cy += ROW_H
                if cy > H - 60:
                    break
            cy += 10
            if cy > H - 60:
                break

    draw.rectangle([0, H - 28, W, H], fill=(20, 20, 23, 255))
    draw.text((20, H - 20), "Powered by ESPN", font=fSm, fill=COL_GREY)
    return _img_bytes(img)

# ── Stats ─────────────────────────────────────────────────────────────────────

def build_stats_image(scorers: list[dict], assisters: list[dict]) -> bytes:
    ROWS = max(len(scorers), len(assisters), 1)
    W    = 900
    H    = min(76 + 40 + ROWS * 46 + 50 + 30, 900)

    img, draw = _make_base(W, H)
    _header_bar(img, W, "📈  Stat Leaders — World Cup 2026", "Goals · Assists")

    fH  = _font("Poppins-SemiBold.ttf", 15)
    fM  = _font("Poppins-Medium.ttf",   14)
    fSm = _font("Poppins-Regular.ttf",  11)
    fBig= _font("Poppins-Bold.ttf",     20)

    half = (W - 60) // 2
    cx1, cx2 = 20, 20 + half + 20

    cy = 84
    draw.rounded_rectangle([cx1, cy, cx1 + half, cy + 30], radius=6, fill=COL_SURFACE2)
    draw.rounded_rectangle([cx2, cy, cx2 + half, cy + 30], radius=6, fill=COL_SURFACE2)
    _ptext(img, (cx1 + 14, cy + 5), "⚽  Top Scorers",  fill=COL_WHITE, font=fH, emoji_scale=1.0)
    _ptext(img, (cx2 + 14, cy + 5), "🎯  Top Assisters", fill=COL_WHITE, font=fH, emoji_scale=1.0)
    cy += 38

    rank_cols = [COL_YELLOW, (192, 192, 192, 255), (205, 127, 50, 255)]
    max_rows  = min(ROWS, (H - cy - 60) // 46)

    for i in range(max_rows):
        row_bg = COL_SURFACE if i % 2 == 0 else COL_BG

        # Scorers panel
        draw.rectangle([cx1, cy, cx1 + half, cy + 42], fill=row_bg)
        if i < len(scorers):
            s     = scorers[i]
            name  = s.get("athlete", {}).get("displayName", "Unknown")
            nat   = s.get("team", {}).get("displayName", "")
            val   = str(s.get("value", s.get("displayValue", "?")))
            rc    = rank_cols[i] if i < 3 else COL_GREY
            draw.text((cx1 + 10, cy + 12), str(i + 1), font=fH, fill=rc)
            _ptext(img, (cx1 + 36, cy + 12),
                   f"{_flag(nat)} {name[:22]}",
                   fill=COL_WHITE, font=fM, emoji_scale=1.0)
            draw.text((cx1 + half - 38, cy + 8), val, font=fBig, fill=COL_BLUE)

        # Assisters panel
        draw.rectangle([cx2, cy, cx2 + half, cy + 42], fill=row_bg)
        if i < len(assisters):
            a     = assisters[i]
            name  = a.get("athlete", {}).get("displayName", "Unknown")
            nat   = a.get("team", {}).get("displayName", "")
            val   = str(a.get("value", a.get("displayValue", "?")))
            rc    = rank_cols[i] if i < 3 else COL_GREY
            draw.text((cx2 + 10, cy + 12), str(i + 1), font=fH, fill=rc)
            _ptext(img, (cx2 + 36, cy + 12),
                   f"{_flag(nat)} {name[:22]}",
                   fill=COL_WHITE, font=fM, emoji_scale=1.0)
            draw.text((cx2 + half - 38, cy + 8), val, font=fBig, fill=COL_TEAL)

        cy += 46

    draw.rectangle([0, H - 28, W, H], fill=(20, 20, 23, 255))
    draw.text((20, H - 20), "Stats from ESPN  •  Updated during matches",
              font=fSm, fill=COL_GREY)
    return _img_bytes(img)

# ── Players ───────────────────────────────────────────────────────────────────

def build_players_image(players: list[dict]) -> bytes:
    PER_ROW = 3
    ROWS    = max((len(players) + PER_ROW - 1) // PER_ROW, 1)
    ROW_H   = 82
    W       = 900
    H       = min(76 + 40 + ROWS * ROW_H + 30, 1100)

    img, draw = _make_base(W, H)
    _header_bar(img, W, "👤  Players — World Cup 2026", "Use a!wc team <name> for full squads")

    fM  = _font("Poppins-Medium.ttf",  13)
    fSm = _font("Poppins-Regular.ttf", 11)

    if not players:
        draw.text((W // 2 - 220, H // 2 - 12),
                  "Use  a!wc team <country>  to see a team's full schedule.",
                  font=fM, fill=COL_GREY)
        draw.rectangle([0, H - 28, W, H], fill=(20, 20, 23, 255))
        draw.text((20, H - 20), "Example: a!wc team France", font=fSm, fill=COL_GREY)
        return _img_bytes(img)

    card_w = (W - 40 - (PER_ROW - 1) * 10) // PER_ROW
    cy     = 84

    for i, p in enumerate(players):
        col = i % PER_ROW
        row = i // PER_ROW
        cx  = 20 + col * (card_w + 10)
        ry  = cy + row * ROW_H
        if ry + ROW_H > H - 40:
            break
        draw.rounded_rectangle([cx, ry, cx + card_w, ry + ROW_H - 4],
                               radius=8, fill=COL_SURFACE, outline=COL_BORDER, width=1)
        name   = p.get("displayName", p.get("fullName", "?"))
        pos    = p.get("position", {}).get("abbreviation", "")
        jersey = p.get("jersey", "")
        nat    = p.get("citizenship", "")
        _ptext(img, (cx + 10, ry + 8),  f"{_flag(nat)} #{jersey}", fill=COL_GREY,  font=fSm, emoji_scale=0.95)
        draw.text((cx + 10, ry + 28), name[:22],  font=fM, fill=COL_WHITE)
        draw.text((cx + 10, ry + 52), pos,         font=fSm, fill=COL_TEAL)

    draw.rectangle([0, H - 28, W, H], fill=(20, 20, 23, 255))
    draw.text((20, H - 20), "Roster via ESPN  •  a!wc team <name> for full squad",
              font=fSm, fill=COL_GREY)
    return _img_bytes(img)

# ── Live embed (text, auto-editable) ─────────────────────────────────────────

def _build_live_embed(live_events: list[dict], *, stopped: bool = False) -> discord.Embed:
    if not live_events:
        embed = discord.Embed(
            title="⚽ World Cup 2026 — Live Scores",
            description="No matches are live right now.\nUse `a!wc today` to see today's schedule.",
            color=discord.Color.greyple(),
        )
    else:
        lines = [_match_line(e) for e in live_events]
        embed = discord.Embed(
            title="🟢 World Cup 2026 — Live Now",
            description="\n".join(lines),
            color=discord.Color.green(),
        )
    footer = (
        "Auto-updates stopped  •  Run a!wc live again  •  Powered by ESPN"
        if stopped else
        f"Auto-updating every {LIVE_REFRESH_INTERVAL}s  •  Powered by ESPN"
    )
    embed.set_footer(text=footer)
    return embed

async def _fetch_live_events() -> list[dict]:
    data   = await _get(f"{ESPN_BASE}/scoreboard", ttl=CACHE_LIVE)
    events = data.get("events", [])
    return [e for e in events if _is_live(e.get("competitions", [{}])[0])]

# ── Stats fetcher ─────────────────────────────────────────────────────────────

async def _fetch_stat_leaders(stat: str) -> list[dict]:
    try:
        url  = "https://site.api.espn.com/apis/site/v2/sports/soccer/fifa.world/leaders"
        data = await _get(url, ttl=CACHE_DEFAULT)
        for cat in data.get("categories", []):
            if stat.lower() in cat.get("name", "").lower() or \
               stat.lower() in cat.get("displayName", "").lower():
                return cat.get("leaders", [])
        cats = data.get("categories", [])
        if cats:
            return cats[0].get("leaders", [])
    except Exception:
        pass
    return []

# ═══════════════════════════════════════════════════════════════════════════════
# ██  DISCORD UI  ██████████████████████████████████████████████████████████████
# ═══════════════════════════════════════════════════════════════════════════════

class WCNavView(discord.ui.View):
    """Google-style tab bar: Overview · Matches · Table · Knockout · Stats · Players"""

    TAB_OVERVIEW = "overview"
    TAB_MATCHES  = "matches"
    TAB_TABLE    = "table"
    TAB_KNOCKOUT = "knockout"
    TAB_STATS    = "stats"
    TAB_PLAYERS  = "players"

    def __init__(self, cog: "WorldCupCog", active: str = "overview"):
        super().__init__(timeout=600)
        self.cog    = cog
        self.active = active
        self._sync_styles()

    def _sync_styles(self):
        _map = {
            self.btn_overview: self.TAB_OVERVIEW,
            self.btn_matches:  self.TAB_MATCHES,
            self.btn_table:    self.TAB_TABLE,
            self.btn_knockout: self.TAB_KNOCKOUT,
            self.btn_stats:    self.TAB_STATS,
            self.btn_players:  self.TAB_PLAYERS,
        }
        for btn, tab in _map.items():
            btn.style = discord.ButtonStyle.primary if tab == self.active \
                        else discord.ButtonStyle.secondary

    async def _switch(self, interaction: discord.Interaction, tab: str):
        await interaction.response.defer()
        self.active = tab
        self._sync_styles()
        file, embed = await self.cog.build_tab(tab)
        await interaction.message.edit(attachments=[file], embed=embed, view=self)

    @discord.ui.button(label="Overview",  row=0)
    async def btn_overview(self, interaction: discord.Interaction, _):
        await self._switch(interaction, self.TAB_OVERVIEW)

    @discord.ui.button(label="Matches",   row=0)
    async def btn_matches(self, interaction: discord.Interaction, _):
        await self._switch(interaction, self.TAB_MATCHES)

    @discord.ui.button(label="Table",     row=0)
    async def btn_table(self, interaction: discord.Interaction, _):
        await self._switch(interaction, self.TAB_TABLE)

    @discord.ui.button(label="Knockout",  row=0)
    async def btn_knockout(self, interaction: discord.Interaction, _):
        await self._switch(interaction, self.TAB_KNOCKOUT)

    @discord.ui.button(label="Stats",     row=1)
    async def btn_stats(self, interaction: discord.Interaction, _):
        await self._switch(interaction, self.TAB_STATS)

    @discord.ui.button(label="Players",   row=1)
    async def btn_players(self, interaction: discord.Interaction, _):
        await self._switch(interaction, self.TAB_PLAYERS)


class GroupsImagePaginator(discord.ui.View):
    def __init__(self, groups: list[dict], per_page: int = 3):
        super().__init__(timeout=300)
        self.groups   = groups
        self.per_page = per_page
        self.page     = 0
        self.total    = (len(groups) + per_page - 1) // per_page
        self._sync()

    def _sync(self):
        self.prev_btn.disabled = self.page == 0
        self.next_btn.disabled = self.page >= self.total - 1

    def _make_file(self) -> discord.File:
        data = build_table_image(self.groups, self.page, self.per_page)
        return discord.File(io.BytesIO(data), filename="table.png")

    @discord.ui.button(label="◀", style=discord.ButtonStyle.secondary)
    async def prev_btn(self, interaction: discord.Interaction, _):
        await interaction.response.defer()
        self.page -= 1
        self._sync()
        f = self._make_file()
        embed = discord.Embed(color=0x202124)
        embed.set_image(url="attachment://table.png")
        await interaction.message.edit(attachments=[f], embed=embed, view=self)

    @discord.ui.button(label="▶", style=discord.ButtonStyle.secondary)
    async def next_btn(self, interaction: discord.Interaction, _):
        await interaction.response.defer()
        self.page += 1
        self._sync()
        f = self._make_file()
        embed = discord.Embed(color=0x202124)
        embed.set_image(url="attachment://table.png")
        await interaction.message.edit(attachments=[f], embed=embed, view=self)


# ═══════════════════════════════════════════════════════════════════════════════
# ██  COG  ████████████████████████████████████████████████████████████████████
# ═══════════════════════════════════════════════════════════════════════════════

class WorldCupCog(commands.Cog):

    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self._live_tasks: dict[int, asyncio.Task] = {}

    def cog_unload(self):
        for task in self._live_tasks.values():
            task.cancel()
        self._live_tasks.clear()

    # ── Tab builder ───────────────────────────────────────────────────────────

    async def build_tab(self, tab: str) -> tuple[discord.File, discord.Embed]:
        loop = asyncio.get_event_loop()

        if tab == WCNavView.TAB_OVERVIEW:
            data  = await loop.run_in_executor(None, build_overview_image)
            fname = "overview.png"

        elif tab == WCNavView.TAB_MATCHES:
            try:
                raw    = await _get(f"{ESPN_BASE}/scoreboard", ttl=CACHE_LIVE)
                events = raw.get("events", [])
            except Exception:
                events = []
            date_label = datetime.now(timezone.utc).strftime("%B %d, %Y")
            data  = await loop.run_in_executor(None, build_matches_image, events, date_label)
            fname = "matches.png"

        elif tab == WCNavView.TAB_TABLE:
            try:
                raw    = await _get(f"{ESPN_V2_BASE}/standings")
                groups = _extract_groups(raw)
                groups.sort(key=lambda s: s.get("name", "ZZ"))
            except Exception:
                groups = []
            data  = await loop.run_in_executor(None, build_table_image, groups, 0, 3)
            fname = "table.png"

        elif tab == WCNavView.TAB_KNOCKOUT:
            try:
                raw    = await _get(f"{ESPN_BASE}/scoreboard", ttl=CACHE_LIVE)
                events = raw.get("events", [])
                ko     = [e for e in events
                          if "group" not in (
                              e.get("competitions", [{}])[0]
                               .get("notes", [{}])[:1][0].get("headline", "").lower()
                              if e.get("competitions", [{}])[0].get("notes") else ""
                          )]
            except Exception:
                ko = []
            data  = await loop.run_in_executor(None, build_knockout_image, ko)
            fname = "knockout.png"

        elif tab == WCNavView.TAB_STATS:
            scorers   = await _fetch_stat_leaders("scoring")
            assisters = await _fetch_stat_leaders("assists")
            data  = await loop.run_in_executor(None, build_stats_image,
                                               scorers[:10], assisters[:10])
            fname = "stats.png"

        elif tab == WCNavView.TAB_PLAYERS:
            data  = await loop.run_in_executor(None, build_players_image, [])
            fname = "players.png"

        else:
            data  = await loop.run_in_executor(None, build_overview_image)
            fname = "overview.png"

        file  = discord.File(io.BytesIO(data), filename=fname)
        embed = discord.Embed(color=0x202124)
        embed.set_image(url=f"attachment://{fname}")
        embed.set_footer(text="⚽ World Cup 2026  •  Powered by ESPN")
        return file, embed

    # ── a!wc (hub) ────────────────────────────────────────────────────────────

    @commands.group(name="wc", aliases=["worldcup", "wc2026"], invoke_without_command=True)
    async def wc(self, ctx: commands.Context):
        """FIFA World Cup 2026 hub with tab navigation."""
        async with ctx.typing():
            view       = WCNavView(self)
            file, embed = await self.build_tab(WCNavView.TAB_OVERVIEW)
        await ctx.reply(file=file, embed=embed, view=view, mention_author=False)

    # ── a!wc live ─────────────────────────────────────────────────────────────

    @wc.command(name="live")
    async def wc_live(self, ctx: commands.Context):
        """Live scores, auto-updating every 60 s."""
        old = self._live_tasks.get(ctx.channel.id)
        if old and not old.done():
            old.cancel()
        async with ctx.typing():
            try:
                live = await _fetch_live_events()
            except Exception as exc:
                await ctx.reply(f"❌ ESPN API error: {exc}", mention_author=False)
                return
        embed   = _build_live_embed(live)
        message = await ctx.reply(embed=embed, mention_author=False)
        task    = asyncio.create_task(self._live_update_loop(message, ctx.channel.id))
        self._live_tasks[ctx.channel.id] = task

    async def _live_update_loop(self, message: discord.Message, channel_id: int):
        idle = 0
        try:
            while True:
                await asyncio.sleep(LIVE_REFRESH_INTERVAL)
                try:
                    live = await _fetch_live_events()
                except Exception:
                    continue
                idle = idle + 1 if not live else 0
                stopped = idle >= LIVE_MAX_IDLE_CHECKS
                try:
                    await message.edit(embed=_build_live_embed(live, stopped=stopped))
                except (discord.NotFound, discord.Forbidden):
                    return
                if stopped:
                    return
        except asyncio.CancelledError:
            raise
        finally:
            if self._live_tasks.get(channel_id) is asyncio.current_task():
                del self._live_tasks[channel_id]

    # ── a!wc today ────────────────────────────────────────────────────────────

    @wc.command(name="today")
    async def wc_today(self, ctx: commands.Context):
        """All matches today — image card."""
        async with ctx.typing():
            try:
                raw    = await _get(f"{ESPN_BASE}/scoreboard", ttl=CACHE_LIVE)
                events = raw.get("events", [])
            except Exception as exc:
                await ctx.reply(f"❌ ESPN API error: {exc}", mention_author=False)
                return
            date_label = datetime.now(timezone.utc).strftime("%B %d, %Y")
            loop = asyncio.get_event_loop()
            data = await loop.run_in_executor(None, build_matches_image, events, date_label)
        file  = discord.File(io.BytesIO(data), filename="matches.png")
        embed = discord.Embed(color=0x202124)
        embed.set_image(url="attachment://matches.png")
        embed.set_footer(text="Times in UTC  •  Powered by ESPN")
        await ctx.reply(file=file, embed=embed, mention_author=False)

    # ── a!wc group ────────────────────────────────────────────────────────────

    @wc.command(name="group")
    async def wc_group(self, ctx: commands.Context, group_letter: str):
        """Single group standings image. Example: a!wc group B"""
        group_letter = group_letter.upper()
        if group_letter not in GROUPS:
            await ctx.reply("❌ Choose a group from A–L.", mention_author=False)
            return
        async with ctx.typing():
            try:
                raw = await _get(f"{ESPN_V2_BASE}/standings")
            except Exception as exc:
                await ctx.reply(f"❌ ESPN API error: {exc}", mention_author=False)
                return
        standings = _extract_groups(raw)
        target    = next((s for s in standings if s.get("name", "").upper().endswith(group_letter)), None)
        if not target:
            await ctx.reply(f"❌ Group {group_letter} not available yet.", mention_author=False)
            return
        loop = asyncio.get_event_loop()
        data = await loop.run_in_executor(None, build_table_image, [target], 0, 1)
        file  = discord.File(io.BytesIO(data), filename="group.png")
        embed = discord.Embed(color=0x202124)
        embed.set_image(url="attachment://group.png")
        embed.set_footer(text=f"Group {group_letter}  •  Powered by ESPN")
        await ctx.reply(file=file, embed=embed, mention_author=False)

    # ── a!wc groups ───────────────────────────────────────────────────────────

    @wc.command(name="groups")
    async def wc_groups(self, ctx: commands.Context, per_page: int = 3):
        """All 12 groups paginated. Example: a!wc groups"""
        per_page = max(1, min(per_page, 6))
        async with ctx.typing():
            try:
                raw = await _get(f"{ESPN_V2_BASE}/standings")
            except Exception as exc:
                await ctx.reply(f"❌ ESPN API error: {exc}", mention_author=False)
                return
        groups = _extract_groups(raw)
        if not groups:
            await ctx.reply("❌ No standings data yet.", mention_author=False)
            return
        groups.sort(key=lambda s: s.get("name", "ZZ"))
        view = GroupsImagePaginator(groups, per_page)
        loop = asyncio.get_event_loop()
        data = await loop.run_in_executor(None, build_table_image, groups, 0, per_page)
        file  = discord.File(io.BytesIO(data), filename="table.png")
        embed = discord.Embed(color=0x202124)
        embed.set_image(url="attachment://table.png")
        await ctx.reply(file=file, embed=embed, view=view, mention_author=False)

    # ── a!wc stats ────────────────────────────────────────────────────────────

    @wc.command(name="stats")
    async def wc_stats(self, ctx: commands.Context):
        """Top scorers & assisters — image card."""
        async with ctx.typing():
            scorers   = await _fetch_stat_leaders("scoring")
            assisters = await _fetch_stat_leaders("assists")
            loop = asyncio.get_event_loop()
            data = await loop.run_in_executor(None, build_stats_image,
                                              scorers[:10], assisters[:10])
        file  = discord.File(io.BytesIO(data), filename="stats.png")
        embed = discord.Embed(color=0x202124)
        embed.set_image(url="attachment://stats.png")
        embed.set_footer(text="World Cup 2026 Stat Leaders  •  Powered by ESPN")
        await ctx.reply(file=file, embed=embed, mention_author=False)

    # ── a!wc team ─────────────────────────────────────────────────────────────

    @wc.command(name="team")
    async def wc_team(self, ctx: commands.Context, *, team_name: str):
        """Team schedule image. Example: a!wc team France"""
        async with ctx.typing():
            try:
                td = await _get(f"{ESPN_BASE}/teams", ttl=3600)
                teams = (td.get("sports", [{}])[0]
                           .get("leagues", [{}])[0]
                           .get("teams", []))
                nl = team_name.lower()
                matched = [t["team"] for t in teams
                           if nl in t["team"].get("displayName","").lower()
                           or nl in t["team"].get("name","").lower()
                           or nl in t["team"].get("abbreviation","").lower()]
                if not matched:
                    await ctx.reply(
                        f"❌ No team found matching `{team_name}`.\n"
                        "Try the full English name, e.g. `South Korea`, `United States`.",
                        mention_author=False)
                    return
                team      = matched[0]
                team_id   = team.get("id")
                canon     = team.get("displayName", team_name)
                sd        = await _get(f"{ESPN_BASE}/teams/{team_id}/schedule")
                events    = sd.get("events", [])
            except Exception as exc:
                await ctx.reply(f"❌ ESPN API error: {exc}", mention_author=False)
                return
        if not events:
            await ctx.reply(f"❌ No fixtures found for **{canon}**.", mention_author=False)
            return
        label = f"{_flag(canon)} {canon} Schedule"
        loop  = asyncio.get_event_loop()
        data  = await loop.run_in_executor(None, build_matches_image, events, label)
        file  = discord.File(io.BytesIO(data), filename="team.png")
        embed = discord.Embed(color=discord.Color.gold())
        embed.set_image(url="attachment://team.png")
        embed.set_footer(text=f"{canon}  •  Powered by ESPN")
        await ctx.reply(file=file, embed=embed, mention_author=False)

    # ── a!wc next ─────────────────────────────────────────────────────────────

    @wc.command(name="next")
    async def wc_next(self, ctx: commands.Context, *, team_name: str = None):
        """Next upcoming match. Example: a!wc next Germany"""
        async with ctx.typing():
            try:
                upcoming = []
                today    = datetime.now(timezone.utc)
                for offset in range(14):
                    day  = today + timedelta(days=offset)
                    raw  = await _get(f"{ESPN_BASE}/scoreboard",
                                      params={"dates": day.strftime("%Y%m%d")})
                    for e in raw.get("events", []):
                        if _is_scheduled(e.get("competitions", [{}])[0]):
                            upcoming.append(e)
                    if upcoming:
                        break
                if team_name and upcoming:
                    nl = team_name.lower()
                    upcoming = [e for e in upcoming if any(
                        nl in _team_name(c).lower()
                        for c in e.get("competitions", [{}])[0].get("competitors", [])
                    )]
            except Exception as exc:
                await ctx.reply(f"❌ ESPN API error: {exc}", mention_author=False)
                return

        if not upcoming:
            label = f"**{team_name}**" if team_name else "the World Cup"
            await ctx.reply(f"📭 No upcoming fixtures found for {label}.", mention_author=False)
            return

        e    = upcoming[0]
        comp = e.get("competitions", [{}])[0]
        home, away = _competitors(comp)
        hn, an     = _team_name(home), _team_name(away)
        notes      = comp.get("notes", [])
        stage      = notes[0].get("headline", "Group Stage") if notes else "Group Stage"
        venue      = comp.get("venue", {}).get("fullName", "TBD")
        embed = discord.Embed(
            title=f"⏭️ {_flag(hn)} {hn}  vs  {an} {_flag(an)}",
            color=discord.Color.blurple(),
        )
        embed.add_field(name="Kickoff", value=f"{_kickoff_ts(e)}\n{_kickoff_relative(e)}", inline=True)
        embed.add_field(name="Stage",   value=stage,  inline=True)
        embed.add_field(name="Venue",   value=venue,  inline=True)
        embed.set_footer(text="Use a!wc live once the match starts  •  Powered by ESPN")
        await ctx.reply(embed=embed, mention_author=False)

    # ── a!wc about ────────────────────────────────────────────────────────────

    @wc.command(name="about")
    async def wc_about(self, ctx: commands.Context):
        """Tournament overview and full command list."""
        embed = discord.Embed(
            title="🏆 FIFA World Cup 2026",
            description=(
                "The biggest World Cup ever — 48 teams, 104 matches, 16 stadiums "
                "across **USA 🇺🇸**, **Mexico 🇲🇽**, and **Canada 🇨🇦**."
            ),
            color=discord.Color.gold(),
        )
        embed.add_field(name="📅 Dates",     value="June 11 – July 19, 2026",             inline=True)
        embed.add_field(name="🏟️ Venues",    value="16 stadiums · 3 countries",            inline=True)
        embed.add_field(name="👕 Teams",     value="48 teams · 12 groups (A–L)",           inline=True)
        embed.add_field(name="⚽ Matches",   value="104 total (72 group + 32 knockout)",   inline=True)
        embed.add_field(name="🥇 Defending", value="🇦🇷 Argentina",                       inline=True)
        embed.add_field(name="🏟️ Final",     value="MetLife Stadium, New Jersey 🇺🇸",     inline=True)
        embed.add_field(
            name="📱 Commands",
            value=(
                "`a!wc` — Hub (Overview / Matches / Table / Knockout / Stats / Players)\n"
                "`a!wc today` · `a!wc live` · `a!wc stats`\n"
                "`a!wc group F` · `a!wc groups` · `a!wc team France`\n"
                "`a!wc next [team]` · `a!wc about`"
            ),
            inline=False,
        )
        embed.set_footer(text="Powered by ESPN  •  No API key required")
        await ctx.reply(embed=embed, mention_author=False)

    # ── Error handler ─────────────────────────────────────────────────────────

    async def cog_command_error(self, ctx: commands.Context, error: commands.CommandError):
        if isinstance(error, commands.MissingRequiredArgument):
            await ctx.reply(f"❌ Missing: `{error.param.name}`", mention_author=False)
        elif isinstance(error, commands.BadArgument):
            await ctx.reply(f"❌ {error}", mention_author=False)
        else:
            raise error


async def setup(bot: commands.Bot):
    await bot.add_cog(WorldCupCog(bot))