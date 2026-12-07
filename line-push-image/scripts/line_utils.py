#!/usr/bin/env python3
"""Shared URL normalization, text truncation, and schedule formatting utilities for line-push-image."""

from __future__ import annotations

import re
import urllib.parse

LINE_UTM_PARAMS: tuple[tuple[str, str], ...] = (
    ("openExternalBrowser", "1"),
    ("utm_source", "line"),
    ("utm_medium", "message"),
)

_MD_LINK_RE = re.compile(r"^\[[^\]]*\]\(([^)]+)\)$")
_TIME_HHMM_RE = re.compile(r"^(\d{2}):?(\d{2})$")
_DATE_YMD_RE = re.compile(r"^(\d{4})[/-](\d{1,2})[/-](\d{1,2})$")


def normalize_line_url(raw_url: str) -> str:
    """Normalize a LINE push article URL.

    - Strips whitespace and optional Markdown `[text](url)` / `<url>` wrappers.
    - Unescapes Notion Markdown backslash escapes (`\\_`, `\\&`, `\\?`, `\\=`).
    - For `bnext.com.tw` URLs, deduplicates query keys and ensures
      `openExternalBrowser=1`, `utm_source=line`, `utm_medium=message` are set.
    """
    if not isinstance(raw_url, str):
        raise ValueError(f"Expected URL string, got {type(raw_url).__name__}")

    url = raw_url.strip()
    m = _MD_LINK_RE.match(url)
    if m:
        url = m.group(1).strip()
    if url.startswith("<") and url.endswith(">"):
        url = url[1:-1].strip()

    # Unescape common Notion Markdown escapes
    url = (
        url.replace(r"\_", "_")
        .replace(r"\&", "&")
        .replace(r"\?", "?")
        .replace(r"\=", "=")
    )

    parsed = urllib.parse.urlsplit(url)
    if not parsed.scheme or not parsed.netloc:
        raise ValueError(f"Invalid URL: {raw_url!r}")

    hostname = (parsed.hostname or "").lower()
    if hostname == "bnext.com.tw" or hostname.endswith(".bnext.com.tw"):
        utm_dict = dict(LINE_UTM_PARAMS)
        # Preserve existing non-UTM query parameters in original order (deduped)
        merged: list[tuple[str, str]] = []
        seen_keys: set[str] = set()
        for k, v in urllib.parse.parse_qsl(parsed.query, keep_blank_values=True):
            if k in seen_keys:
                continue
            seen_keys.add(k)
            if k in utm_dict:
                merged.append((k, utm_dict[k]))
            else:
                merged.append((k, v))
        for k, v in LINE_UTM_PARAMS:
            if k not in seen_keys:
                merged.append((k, v))
                seen_keys.add(k)
        new_query = urllib.parse.urlencode(merged, doseq=True)
        parsed = parsed._replace(query=new_query)

    return urllib.parse.urlunsplit(parsed)


def truncate_line_text(text: str, max_len: int = 100) -> str:
    """Collapse internal whitespace/newlines and truncate safely to `max_len` chars."""
    if not isinstance(text, str):
        raise ValueError(f"Expected text string, got {type(text).__name__}")
    cleaned = re.sub(r"\s+", " ", text).strip()
    if len(cleaned) <= max_len:
        return cleaned
    if max_len <= 1:
        return cleaned[:max_len]
    return cleaned[: max_len - 1] + "…"


def normalize_schedule_date(raw: str) -> str:
    """Validate and normalize date string (`YYYY/MM/DD` or `YYYY-MM-DD`) to `YYYY/MM/DD`."""
    if not isinstance(raw, str):
        raise ValueError(f"Invalid schedule_date: {raw!r}")
    m = _DATE_YMD_RE.match(raw.strip())
    if not m:
        raise ValueError(f"Invalid schedule_date format (expected YYYY/MM/DD): {raw!r}")
    year, month, day = int(m.group(1)), int(m.group(2)), int(m.group(3))
    if not (1 <= month <= 12 and 1 <= day <= 31):
        raise ValueError(f"Out-of-range schedule_date: {raw!r}")
    return f"{year:04d}/{month:02d}/{day:02d}"


def normalize_schedule_time(raw: str) -> str:
    """Validate and normalize time string (`HH:MM` or `HHMM`) to `HH:MM`."""
    if not isinstance(raw, str):
        raise ValueError(f"Invalid schedule_time: {raw!r}")
    m = _TIME_HHMM_RE.match(raw.strip())
    if not m:
        raise ValueError(f"Invalid schedule_time format (expected HH:MM or HHMM): {raw!r}")
    hour, minute = int(m.group(1)), int(m.group(2))
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        raise ValueError(f"Out-of-range schedule_time: {raw!r}")
    return f"{hour:02d}:{minute:02d}"
