#!/usr/bin/env python3
"""Fetch og:image cover photos or high-res in-article candidate images."""

import argparse
import html
import io
import json
import os
import re
import urllib.parse
import urllib.request
from PIL import Image

from line_utils import normalize_line_url

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36"
    )
}

OG_PATTERNS = [
    re.compile(r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)["\']', re.I),
    re.compile(r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+property=["\']og:image["\']', re.I),
]

ALBUM_PATTERN = re.compile(
    r'https://(?:image-cdn\.learnin\.tw|bnextmedia\.s3\.hicloud\.net\.tw)/[^\s"\'<>]+'
)


def fetch_bytes(url: str) -> bytes:
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return resp.read()


def extract_og_image(page_html: str) -> str:
    for pat in OG_PATTERNS:
        m = pat.search(page_html)
        if m:
            return html.unescape(m.group(1)).strip()
    raise ValueError("No og:image meta tag found")


def analyze_image_hints(im: Image.Image) -> list[str]:
    hints: list[str] = []
    w, h = im.size
    if w < 800:
        hints.append(f"low-res {w}x{h} -> consider --in-article")
    thumb = im.convert("RGB").resize((100, 100))
    pixels = list(thumb.getdata())
    bright_count = sum(
        1 for r, g, b in pixels if (0.299 * r + 0.587 * g + 0.114 * b) > 215
    )
    if pixels and (bright_count / len(pixels)) >= 0.35:
        hints.append("light/infographic -> check crop (try object_position or --in-article)")
    return hints


def save_as_jpeg(raw_bytes: bytes, out_path: str) -> tuple[int, int, list[str]]:
    with Image.open(io.BytesIO(raw_bytes)) as im:
        rgb = im.convert("RGB")
        w, h = rgb.size
        hints = analyze_image_hints(rgb)
        rgb.save(out_path, format="JPEG", quality=95)
    return w, h, hints


def fetch_from_jobs(jobs_path: str, out_dir: str, force: bool = False) -> None:
    os.makedirs(out_dir, exist_ok=True)
    with open(jobs_path, "r", encoding="utf-8") as f:
        jobs = json.load(f)

    seen = {}
    for slot in jobs:
        for cell_key in ("a1", "a2", "a3"):
            cell = slot[cell_key]
            aid = str(cell["id"])
            url = cell.get("url")
            if aid not in seen and url:
                seen[aid] = normalize_line_url(url)

    for aid, url in seen.items():
        out_path = os.path.join(out_dir, f"{aid}.jpg")
        if os.path.exists(out_path) and not force:
            print(f"[skip] {aid}.jpg already exists")
            continue
        page_html = fetch_bytes(url).decode("utf-8", errors="replace")
        og_url = extract_og_image(page_html)
        img_bytes = fetch_bytes(og_url)
        w, h, hints = save_as_jpeg(img_bytes, out_path)
        hint_str = f" [hint: {'; '.join(hints)}]" if hints else ""
        print(f"[ok] {aid}: {w}x{h} -> {out_path} ({og_url}){hint_str}")


def fetch_in_article(article_url: str, out_dir: str) -> None:
    os.makedirs(out_dir, exist_ok=True)
    normalized_url = normalize_line_url(article_url)
    page_html = fetch_bytes(normalized_url).decode("utf-8", errors="replace")

    by_base: dict[str, tuple[int, str]] = {}
    for m in ALBUM_PATTERN.finditer(page_html):
        u = html.unescape(m.group(0))
        if "/image/album/" not in u:
            continue
        parsed = urllib.parse.urlparse(u)
        base = parsed.path
        qs = urllib.parse.parse_qs(parsed.query)
        width = int(qs["w"][0]) if "w" in qs and qs["w"][0].isdigit() else 99999
        prev = by_base.get(base)
        if prev is None or width > prev[0]:
            by_base[base] = (width, u)

    for idx, (_, u) in enumerate(by_base.values()):
        out_path = os.path.join(out_dir, f"cand_{idx}.jpg")
        try:
            img_bytes = fetch_bytes(u)
            w, h, hints = save_as_jpeg(img_bytes, out_path)
            hint_str = f" [hint: {'; '.join(hints)}]" if hints else ""
            print(f"[{idx}] {w}x{h} -> {out_path} ({u}){hint_str}")
        except Exception as exc:
            print(f"[{idx}] ERR {u}: {exc}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Fetch LINE push article images.")
    parser.add_argument("--jobs", help="Path to jobs JSON file")
    parser.add_argument("--in-article", help="Article URL to list/download all album images")
    parser.add_argument("--out-dir", required=True, help="Output directory for downloaded JPGs")
    parser.add_argument("--force", action="store_true", help="Re-download existing files")
    args = parser.parse_args()

    if args.jobs:
        fetch_from_jobs(args.jobs, args.out_dir, force=args.force)
    elif args.in_article:
        fetch_in_article(args.in_article, args.out_dir)
    else:
        parser.error("Provide either --jobs or --in-article")


if __name__ == "__main__":
    main()
