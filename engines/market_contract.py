"""Which market number an engine used, and where it came from.

Approved books only, one book for both the spread and the total. The nflverse schedule line stays available as a named,
research-only fallback, because it carries no book and no timestamp.
"""
from __future__ import annotations

import math
from datetime import datetime, timezone

APPROVED_BOOKS = ("pinnacle", "fanduel", "draftkings", "betmgm")
STATUSES = ("APPROVED_BOOK", "APPROVED_BOOK_STALE", "SCHEDULE_CONSENSUS_FALLBACK", "MISSING")
STALE_HOURS = 24
TEAM_ALIASES = {"LAR": "LA", "WSH": "WAS", "JAC": "JAX"}


def _team(name):
    return TEAM_ALIASES.get(name, name)


def _time(raw) -> datetime | None:
    if isinstance(raw, datetime):
        return raw.astimezone(timezone.utc) if raw.tzinfo else None
    try:
        value = datetime.fromisoformat(str(raw).replace("Z", "+00:00"))
    except ValueError:
        return None
    return value.astimezone(timezone.utc) if value.tzinfo else None


def _number(raw) -> float | None:
    try:
        value = float(raw)
    except (TypeError, ValueError):
        return None
    return value if math.isfinite(value) else None


def _quote(book: str, markets: dict, home: str, away: str, as_of: datetime, kickoff: datetime | None):
    """(quote, None) or (None, reason)."""
    spread_market, total_market = markets.get("spread") or {}, markets.get("total") or {}
    spread, total = (m.get("books", {}).get(book) for m in (spread_market, total_market))
    if not spread or not total:
        return None, "SPREAD_OR_TOTAL_MISSING"
    line, points = _number(spread.get("line")), _number(total.get("line"))
    if line is None or points is None or points <= 0 or abs(line) >= points:
        return None, "LINE_INVALID"
    side = _team((spread_market.get("sides") or [None])[0])
    if side not in (home, away):
        return None, "SPREAD_SIDE_UNKNOWN"
    times = [_time(q.get("last_update")) for q in (spread, total)]
    if None in times:
        return None, "QUOTE_TIMESTAMP_INVALID"
    if kickoff is not None and max(times) >= kickoff:
        return None, "QUOTE_AFTER_KICKOFF"
    if max(times) > as_of:
        return None, "QUOTE_AFTER_AS_OF"
    return {"home_spread": line if side == home else -line, "total": points, "last_update_utc": min(times).isoformat(),
            "quote_age_hours": round((as_of - min(times)).total_seconds() / 3600, 2),
            "quote_origin": spread.get("source")}, None


def resolve(board: dict, *, as_of, kickoff=None) -> dict:
    """The labelled market input for one board. home_spread is negative when the home team is favored."""
    game = board.get("game") or {}
    home, away = _team(game.get("home")), _team(game.get("away"))
    when, kick = _time(as_of), _time(kickoff) if kickoff else None
    if when is None or (kickoff and kick is None):
        raise ValueError("market input needs timezone-aware forecast and kickoff times")
    markets = (board.get("books") or {}).get("markets") or {}
    seen = {b for k in ("spread", "total") for b in ((markets.get(k) or {}).get("books") or {})}
    fresh, stale, rejected = None, None, []
    for book in APPROVED_BOOKS:
        if book not in seen:
            continue
        quote, reason = _quote(book, markets, home, away, when, kick)
        if reason:
            rejected.append({"book": book, "reason": reason})
        elif quote["quote_age_hours"] <= STALE_HOURS:
            fresh = fresh or (book, quote)
        else:
            stale = stale or (book, quote)
    base = {"schema": "market-input/1", "approved_books": list(APPROVED_BOOKS), "as_of": when.isoformat(),
            "rejected": rejected, "ignored_unapproved": sorted(seen - set(APPROVED_BOOKS))}
    chosen = fresh or stale
    if chosen:
        book, quote = chosen
        status = "APPROVED_BOOK" if fresh else "APPROVED_BOOK_STALE"
        label = f"{book} spread and total" + ("" if fresh else f", {quote['quote_age_hours']:g} hours old")
    else:
        book, market = None, board.get("market") or {}
        hs, total = _number(market.get("home_spread")), _number(market.get("total"))
        if hs is None or total is None or total <= 0 or abs(hs) >= total:
            return base | {"source_status": "MISSING", "book": None, "label": "no usable spread and total",
                           "home_spread": None, "total": None, "implied": None, "last_update_utc": None,
                           "quote_age_hours": None, "quote_origin": None, "research_only": True, "confidence": "NONE"}
        status, label = "SCHEDULE_CONSENSUS_FALLBACK", "nflverse schedule consensus line (no book, no quote time)"
        quote = {"home_spread": hs, "total": total, "last_update_utc": None, "quote_age_hours": None,
                 "quote_origin": market.get("source")}
    hs, total = quote["home_spread"], quote["total"]
    ok = status == "APPROVED_BOOK"
    return base | quote | {"source_status": status, "book": book, "label": label,
                           "implied": {home: (total - hs) / 2, away: (total + hs) / 2},
                           "research_only": not ok, "confidence": "STANDARD" if ok else "DEGRADED"}
