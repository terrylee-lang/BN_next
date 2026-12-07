import argparse
import html
import json
import math
import os
import sys
import tempfile
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright

SKILL_DIR = Path(__file__).resolve().parent.parent
FONT_PATH = SKILL_DIR / "assets" / "NotoSansTC-Bold.otf"
TEMPLATE_PATH = SKILL_DIR / "templates" / "line_push.html"

DISALLOWED_BREAK_CHARS = ("，", ",", "、", "：", "；")
MAX_BYTES = 1024 * 1024


def validate_pre(jobs: list[dict], img_dir: Path) -> list[str]:
    errors: list[str] = []
    for idx, slot in enumerate(jobs, 1):
        fname = slot.get("filename") or f"slot_{idx}.jpg"
        if not slot.get("badge"):
            errors.append(f"MISSING_BADGE: {fname} missing 'badge'")
        for cell_name in ("a1", "a2", "a3"):
            cell = slot.get(cell_name)
            if not isinstance(cell, dict):
                errors.append(f"MISSING_CELL: {fname} missing '{cell_name}'")
                continue
            lines = cell.get("lines")
            if not isinstance(lines, list) or len(lines) != 2 or not all(isinstance(x, str) and x.strip() for x in lines):
                errors.append(f"INVALID_LINES: {fname} {cell_name} must have exactly 2 non-empty lines")
                continue
            l1 = lines[0].rstrip()
            if l1[-1] in DISALLOWED_BREAK_CHARS:
                errors.append(
                    f'PUNCTUATION: {fname} {cell_name} L1 ends with "{l1[-1]}" ("{l1}"). '
                    'Drop trailing commas/pause punctuation at line break; only "！" (or "？") may remain.'
                )
            img_name = cell.get("image") or f"{cell['id']}.jpg"
            img_path = Path(img_name) if os.path.isabs(img_name) else img_dir / img_name
            if not img_path.is_file():
                errors.append(f"MISSING_IMAGE: {fname} {cell_name} image not found: {img_path}")
    return errors


def resolve_img_path(cell: dict, img_dir: Path) -> Path:
    img_name = cell.get("image") or f"{cell['id']}.jpg"
    return Path(img_name) if os.path.isabs(img_name) else img_dir / img_name


def build_html(template_str: str, slot: dict, img_dir: Path) -> str:
    def img_uri(cell: dict) -> str:
        return "file://" + str(resolve_img_path(cell, img_dir).resolve())

    def img_style(cell: dict) -> str:
        if cell.get("style"):
            return str(cell["style"])
        pos = cell.get("object_position", "50% 35%")
        return f"object-position: {pos};"

    badge = slot["badge"]
    badge_color = slot.get("badge_color") or ("#F5A623" if "深夜" in badge else "#FF5500")

    a1, a2, a3 = slot["a1"], slot["a2"], slot["a3"]
    reps = {
        "__FONT_PATH__": str(FONT_PATH.resolve()),
        "__BADGE__": html.escape(badge),
        "__BADGE_COLOR__": html.escape(badge_color),
        "__IMG_A1__": img_uri(a1),
        "__STYLE_A1__": img_style(a1),
        "__A1_L1__": html.escape(a1["lines"][0].strip()),
        "__A1_L2__": html.escape(a1["lines"][1].strip()),
        "__IMG_A2__": img_uri(a2),
        "__STYLE_A2__": img_style(a2),
        "__A2_L1__": html.escape(a2["lines"][0].strip()),
        "__A2_L2__": html.escape(a2["lines"][1].strip()),
        "__IMG_A3__": img_uri(a3),
        "__STYLE_A3__": img_style(a3),
        "__A3_L1__": html.escape(a3["lines"][0].strip()),
        "__A3_L2__": html.escape(a3["lines"][1].strip()),
    }
    out = template_str
    for k, v in reps.items():
        out = out.replace(k, v)
    return out


def measure_overflows(page, fname: str) -> tuple[list[dict], list[str]]:
    rows = page.evaluate(
        """() => {
            const out = [];
            document.querySelectorAll('.cell').forEach(cell => {
                const cellName = cell.dataset.cell;
                const maxWidth = parseFloat(cell.dataset.maxwidth);
                const fontSize = parseFloat(cell.dataset.fontsize);
                cell.querySelectorAll('.line').forEach((line, idx) => {
                    out.push({
                        cell: cellName,
                        lineNum: idx + 1,
                        text: line.textContent,
                        width: line.getBoundingClientRect().width,
                        maxWidth: maxWidth,
                        fontSize: fontSize
                    });
                });
            });
            return out;
        }"""
    )
    errs: list[str] = []
    for r in rows:
        if r["width"] > r["maxWidth"] + 0.5:
            diff = r["width"] - r["maxWidth"]
            trim_chars = max(1, math.ceil(diff / r["fontSize"]))
            errs.append(
                f'OVERFLOW: {fname} {r["cell"]} L{r["lineNum"]} "{r["text"]}" '
                f'is {r["width"]:.1f}px > {r["maxWidth"]:.0f}px (+{diff:.1f}px, trim ~{trim_chars} chars)'
            )
    return rows, errs


def format_width_summary(rows: list[dict]) -> str:
    by_cell: dict[str, list[str]] = {"a1": [], "a2": [], "a3": []}
    for r in rows:
        cell_name = r["cell"]
        by_cell.setdefault(cell_name, []).append(
            f'L{r["lineNum"]}:{r["width"]:.0f}/{r["maxWidth"]:.0f}'
        )
    parts = [f"{c}[{', '.join(by_cell[c])}]" for c in ("a1", "a2", "a3") if by_cell.get(c)]
    return "  widths: " + " ".join(parts)


def build_qa_sheet(slot: dict, img_dir: Path, rendered_path: Path, qa_dir: Path) -> Path:
    qa_dir.mkdir(parents=True, exist_ok=True)
    qa_path = qa_dir / f"{Path(slot['filename']).stem}_qa.jpg"
    canvas = Image.new("RGB", (1040, 1310), (17, 17, 17))
    draw = ImageDraw.Draw(canvas)
    try:
        label_font = ImageFont.truetype(str(FONT_PATH), 17)
    except Exception:
        label_font = ImageFont.load_default()

    col_w = 340
    box_h = 220
    gap = 10
    for i, cell_key in enumerate(("a1", "a2", "a3")):
        cell = slot[cell_key]
        x0 = i * (col_w + gap)
        pos = cell.get("object_position", "50% 35%")
        label = f"{cell_key.upper()} raw (pos: {pos})"
        draw.text((x0 + 8, 10), label, fill=(240, 240, 240), font=label_font)

        src_path = resolve_img_path(cell, img_dir)
        with Image.open(src_path) as raw_im:
            rgb = raw_im.convert("RGB")
            rgb.thumbnail((col_w, box_h), Image.Resampling.LANCZOS)
            rw, rh = rgb.size
            paste_x = x0 + (col_w - rw) // 2
            paste_y = 40 + (box_h - rh) // 2
            draw.rectangle([x0, 40, x0 + col_w - 1, 40 + box_h - 1], fill=(28, 28, 28))
            canvas.paste(rgb, (paste_x, paste_y))

    with Image.open(rendered_path) as out_im:
        canvas.paste(out_im.convert("RGB"), (0, 270))

    canvas.save(qa_path, format="JPEG", quality=88)
    return qa_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Render 1040x1040 LINE push images with strict lints.")
    parser.add_argument("--jobs", required=True, help="Path to jobs JSON file.")
    parser.add_argument("--img-dir", required=True, help="Directory containing <id>.jpg files.")
    parser.add_argument("--out-dir", required=True, help="Output directory for rendered JPGs.")
    parser.add_argument("--work-dir", help="Optional directory for intermediate HTML files (defaults to temp dir).")
    parser.add_argument("--qa-dir", help="Optional directory to save 1-image QA contact sheets.")
    parser.add_argument("--allow-overflow-preview", action="store_true", help="Keep outputs and exit 0 on lint/overflow.")
    args = parser.parse_args()

    if not FONT_PATH.is_file():
        print(f"MISSING_FONT: {FONT_PATH}", file=sys.stderr)
        sys.exit(2)
    if not TEMPLATE_PATH.is_file():
        print(f"MISSING_TEMPLATE: {TEMPLATE_PATH}", file=sys.stderr)
        sys.exit(2)

    with open(args.jobs, "r", encoding="utf-8") as f:
        jobs = json.load(f)

    img_dir = Path(args.img_dir)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    qa_dir = Path(args.qa_dir) if args.qa_dir else None

    pre_errors = validate_pre(jobs, img_dir)
    if pre_errors and not args.allow_overflow_preview:
        for e in pre_errors:
            print(e, file=sys.stderr)
        sys.exit(1)

    template_str = TEMPLATE_PATH.read_text(encoding="utf-8")
    all_errors = list(pre_errors)
    rendered_files: list[Path] = []

    temp_ctx = None
    if args.work_dir:
        html_dir = Path(args.work_dir)
        html_dir.mkdir(parents=True, exist_ok=True)
    else:
        temp_ctx = tempfile.TemporaryDirectory(prefix="line_push_html_")
        html_dir = Path(temp_ctx.name)

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page(viewport={"width": 1040, "height": 1040}, device_scale_factor=1)
            for idx, slot in enumerate(jobs, 1):
                fname = slot["filename"]
                html_path = html_dir / f"slot_{idx}.html"
                html_path.write_text(build_html(template_str, slot, img_dir), encoding="utf-8")

                page.goto("file://" + str(html_path.resolve()), wait_until="networkidle")
                page.evaluate("() => document.fonts.ready")
                font_loaded = page.evaluate('() => document.fonts.check("700 47px NotoSansTC-Bold")')
                if not font_loaded:
                    all_errors.append(f"FONT_LOAD_FAILED: {fname} NotoSansTC-Bold did not load")

                rows, overflows = measure_overflows(page, fname)
                all_errors.extend(overflows)

                out_path = out_dir / fname
                page.screenshot(path=str(out_path), type="jpeg", quality=92)
                rendered_files.append(out_path)
                size_bytes = out_path.stat().st_size
                if size_bytes >= MAX_BYTES:
                    all_errors.append(f"SIZE_EXCEEDED: {fname} is {size_bytes} bytes (>= 1 MB)")

                status = "OK" if not overflows and font_loaded else f"{len(overflows)} OVERFLOW(S)"
                print(f"Rendered {fname} | font_loaded={font_loaded} | {size_bytes / 1024:.1f} KB | {status}")
                print(format_width_summary(rows))

                if qa_dir and ((not overflows and font_loaded) or args.allow_overflow_preview):
                    qa_path = build_qa_sheet(slot, img_dir, out_path, qa_dir)
                    print(f"  qa_sheet: {qa_path}")
            browser.close()
    finally:
        if temp_ctx is not None:
            temp_ctx.cleanup()

    if all_errors and not args.allow_overflow_preview:
        for e in all_errors:
            print(e, file=sys.stderr)
        for fp in rendered_files:
            if fp.exists():
                fp.unlink()
        sys.exit(1)


if __name__ == "__main__":
    main()
