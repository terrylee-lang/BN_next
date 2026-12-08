#!/usr/bin/env python3
"""Read Notion LINE push tables and sync AI-ready checkboxes (API-first with ego-browser fallback).

HARD SAFETY RULE:
- Never touch human confirmation checkboxes (`- [ ] HHMM`).
- Only inspect or check (`- [x]`) the AI-ready checkbox (`LINE 後台草稿已備妥（AI）`).
- Never log, print, or expose any Notion token value.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

from line_utils import normalize_line_url

WEEKDAY_PAGE_ID = "24169f17-0dad-80d9-99bb-f398dec70614"
HOLIDAY_PAGE_ID = "3fb69f17-0dad-8096-9219-fb1de487dcab"
NOTION_VERSION = "2022-06-28"
AI_TODO_TEXT = "LINE 後台草稿已備妥（AI）"
RESULT_MARKER = "__NOTION_SYNC_RESULT__:"

_SLOT_RE = re.compile(r"^\s*(\d{4})\b")
_ARTICLE_ID_RE = re.compile(r"/article/(\d+)")


class NotionApiError(Exception):
    def __init__(self, status: int, message: str) -> None:
        super().__init__(f"Notion API HTTP {status}: {message}")
        self.status = status


def resolve_token(no_token: bool = False) -> tuple[str | None, str]:
    """Resolve Notion integration token without ever exposing its value."""
    if no_token:
        return None, "disabled"

    for env_key in ("LINE_NOTION_TOKEN", "NOTION_TOKEN"):
        val = (os.environ.get(env_key) or "").strip()
        if val:
            return val, f"env:{env_key}"

    settings_path = Path.home() / ".claude" / "settings.local.json"
    if settings_path.is_file():
        try:
            data = json.loads(settings_path.read_text(encoding="utf-8"))
            env_map = data.get("env") or {}
            for env_key in ("LINE_NOTION_TOKEN", "NOTION_TOKEN"):
                val = str(env_map.get(env_key) or "").strip()
                if val:
                    return val, f"settings:{env_key}"
        except Exception:
            pass

    return None, "none"


def notion_request(
    method: str, path: str, token: str, payload: dict[str, Any] | None = None
) -> dict[str, Any]:
    url = f"https://api.notion.com/v1{path}"
    headers = {
        "Authorization": f"Bearer {token}",
        "Notion-Version": NOTION_VERSION,
        "Content-Type": "application/json",
    }
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = ""
        try:
            body = exc.read().decode("utf-8", errors="replace")
        except Exception:
            pass
        raise NotionApiError(exc.code, body[:300]) from exc


def fetch_all_children(block_id: str, token: str) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    cursor: str | None = None
    while True:
        qs = "?page_size=100"
        if cursor:
            qs += "&start_cursor=" + urllib.parse.quote(cursor)
        resp = notion_request("GET", f"/blocks/{block_id}/children{qs}", token)
        results.extend(resp.get("results") or [])
        if not resp.get("has_more"):
            break
        cursor = resp.get("next_cursor")
        if not cursor:
            break
    return results


def extract_rich_text(rt_list: list[dict[str, Any]]) -> tuple[str, str | None]:
    parts: list[str] = []
    first_href: str | None = None
    for item in rt_list or []:
        parts.append(item.get("plain_text") or "")
        href = item.get("href") or ((item.get("text") or {}).get("link") or {}).get("url")
        if href and not first_href:
            first_href = href
    return "".join(parts).strip(), first_href


def extract_page_title(page_obj: dict[str, Any]) -> str:
    props = page_obj.get("properties") or {}
    for prop in props.values():
        if isinstance(prop, dict) and prop.get("type") == "title":
            txt, _ = extract_rich_text(prop.get("title") or [])
            if txt:
                return txt
    return ""


def is_ai_todo(text: str) -> bool:
    return AI_TODO_TEXT in text or ("LINE" in text and "草稿" in text and "AI" in text)


def parse_api_slots(page_id: str, mode: str, token: str) -> tuple[str, list[dict[str, Any]]]:
    page_obj = notion_request("GET", f"/pages/{page_id}", token)
    page_title = extract_page_title(page_obj)
    top_blocks = fetch_all_children(page_id, token)

    slots: list[dict[str, Any]] = []
    current_slot: dict[str, Any] | None = None
    current_day: str | None = None
    in_section = mode == "holiday"

    for blk in top_blocks:
        btype = blk.get("type") or ""
        bdata = blk.get(btype) or {}

        if btype in ("heading_1", "heading_2", "heading_3"):
            htext, _ = extract_rich_text(bdata.get("rich_text") or [])
            if mode == "weekday":
                if "平日LINE推播表單" in htext:
                    in_section = True
                    continue
            else:
                if in_section and htext:
                    current_day = htext
                    current_slot = None
                    continue

        if not in_section:
            continue

        if btype in ("divider", "child_page"):
            break

        if btype == "paragraph":
            ptext, _ = extract_rich_text(bdata.get("rich_text") or [])
            if ptext.startswith("註：") or ptext.startswith("LINE後墜"):
                break

        if btype == "to_do":
            ttext, _ = extract_rich_text(bdata.get("rich_text") or [])
            checked = bool(bdata.get("checked"))
            bid = blk.get("id")
            m = _SLOT_RE.match(ttext)
            if m:
                current_slot = {
                    "day": current_day,
                    "slot": m.group(1),
                    "human_label": ttext,
                    "human_checked": checked,
                    "human_block_id": bid,
                    "ai_checked": False,
                    "ai_block_id": None,
                    "articles": [],
                }
                slots.append(current_slot)
                continue
            if current_slot is not None and is_ai_todo(ttext):
                current_slot["ai_checked"] = checked
                current_slot["ai_block_id"] = bid
                continue

        if btype == "table" and current_slot is not None:
            row_blocks = fetch_all_children(blk["id"], token)
            for row_idx, rblk in enumerate(row_blocks):
                if rblk.get("type") != "table_row":
                    continue
                cells = (rblk.get("table_row") or {}).get("cells") or []
                if len(cells) < 2:
                    continue
                col0_text, _ = extract_rich_text(cells[0])
                col1_text, col1_href = extract_rich_text(cells[1])
                if row_idx == 0 and "標題" in col0_text and "網址" in col1_text:
                    continue
                raw_url = (col1_href or col1_text or "").strip()
                if not col0_text or not raw_url:
                    continue
                norm_url = normalize_line_url(raw_url)
                am = _ARTICLE_ID_RE.search(norm_url)
                current_slot["articles"].append(
                    {
                        "id": am.group(1) if am else None,
                        "original_title": col0_text,
                        "url": norm_url,
                    }
                )

    for s in slots:
        s["ready"] = len(s["articles"]) == 3
        s["pending"] = s["ready"] and (not s["human_checked"]) and (not s["ai_checked"])

    return page_title, slots


def find_target_slot(
    slots: list[dict[str, Any]], target_slot: str, target_day: str | None
) -> dict[str, Any]:
    norm_slot = target_slot.strip().replace(":", "")
    matches = [
        s
        for s in slots
        if s["slot"] == norm_slot
        and (not target_day or (s.get("day") and target_day in s["day"]))
    ]
    if not matches:
        raise ValueError(
            f"Slot {norm_slot!r} (day={target_day!r}) not found on Notion page."
        )
    if len(matches) > 1:
        days = [s.get("day") for s in matches]
        raise ValueError(
            f"Multiple slots matched {norm_slot!r} ({days}); pass --day to disambiguate."
        )
    return matches[0]


def run_api_read(
    page_id: str, mode: str, slot_filter: str | None, token: str
) -> dict[str, Any]:
    page_title, slots = parse_api_slots(page_id, mode, token)
    if slot_filter:
        norm = slot_filter.strip().replace(":", "")
        slots = [s for s in slots if s["slot"] == norm]
    return {
        "source": "api",
        "mode": mode,
        "page_id": page_id,
        "page_title": page_title,
        "slots": slots,
    }


def run_api_check_ai(
    page_id: str,
    mode: str,
    target_slot: str,
    target_day: str | None,
    token: str,
) -> dict[str, Any]:
    _, slots = parse_api_slots(page_id, mode, token)
    matched = find_target_slot(slots, target_slot, target_day)

    if matched.get("ai_block_id"):
        ai_bid = matched["ai_block_id"]
        if matched.get("ai_checked"):
            return {
                "source": "api",
                "status": "ALREADY_CHECKED",
                "slot": matched["slot"],
                "day": matched.get("day"),
                "block_id": ai_bid,
            }
        patched = notion_request(
            "PATCH",
            f"/blocks/{ai_bid}",
            token,
            {"to_do": {"checked": True}},
        )
        if not bool((patched.get("to_do") or {}).get("checked")):
            raise RuntimeError(f"PATCH /blocks/{ai_bid} did not return checked=true")
        return {
            "source": "api",
            "status": "CHECKED",
            "slot": matched["slot"],
            "day": matched.get("day"),
            "block_id": ai_bid,
        }

    human_bid = matched.get("human_block_id")
    if not human_bid:
        raise RuntimeError(f"Missing human_block_id for slot {matched['slot']}")

    appended = notion_request(
        "PATCH",
        f"/blocks/{page_id}/children",
        token,
        {
            "after": human_bid,
            "children": [
                {
                    "object": "block",
                    "type": "to_do",
                    "to_do": {
                        "rich_text": [{"type": "text", "text": {"content": AI_TODO_TEXT}}],
                        "checked": True,
                    },
                }
            ],
        },
    )
    created = (appended.get("results") or [{}])[0]
    return {
        "source": "api",
        "status": "INSERTED_AND_CHECKED",
        "slot": matched["slot"],
        "day": matched.get("day"),
        "block_id": created.get("id"),
    }


JS_TEMPLATE = r"""
const CONFIG = __CONFIG_JSON__;

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

async function resolveTaskAndPage(spaceId, spaceName) {
  const entry =
    spaceId === null
      ? undefined
      : (await listTaskSpaces()).find((s) => s.id === spaceId);

  const task = !entry
    ? await taskSpace(spaceName)
    : entry.ownership === "user"
      ? await claimTaskSpace(spaceId)
      : entry.ownership === "agentDelegatedToUser"
        ? await takeOverTaskSpace(spaceId)
        : await taskSpace(spaceId);

  let pages = await task.pages();
  let page = pages[0];
  if (!page) {
    const tabs = await task.tabs();
    if (!tabs.length) {
      throw new Error("No tabs available in TaskSpace " + task.spaceId);
    }
    page = await task.adopt(tabs[0].page);
  }
  return { task, page };
}

async function waitForNotionLoadedOrLogin(page) {
  const deadline = Date.now() + 25000;
  while (Date.now() < deadline) {
    const state = await page.evaluate(() => {
      const bodyText = document.body ? document.body.innerText || "" : "";
      const hasEmailInput = Boolean(
        document.querySelector('input[type="email"], input[name="email"]')
      );
      const looksLikeLogin =
        hasEmailInput ||
        /Sign in to see this page|Log in to Notion|Continue with Google|Continue with Apple/i.test(
          bodyText
        );
      const blockCount = document.querySelectorAll("[data-block-id]").length;
      const hasNotionContent =
        Boolean(document.querySelector(".notion-page-content, .notion-scroller")) &&
        blockCount > 0;
      return {
        looksLikeLogin,
        hasNotionContent,
        blockCount,
        url: window.location.href,
      };
    });
    if (state.looksLikeLogin && !state.hasNotionContent) {
      return { state: "LOGIN", url: state.url };
    }
    if (state.hasNotionContent) {
      return { state: "READY", url: state.url };
    }
    await sleep(500);
  }
  const finalUrl = await page.url();
  return { state: "TIMEOUT", url: finalUrl };
}

async function collectVirtualizedBlocks(page) {
  // Collect Notion DOM blocks across scroll positions to defeat virtualization
  const byId = new Map();
  const order = [];

  for (const frac of [0, 0.35, 0.7, 1.0]) {
    await page.evaluate((f) => {
      const scroller = document.querySelector(".notion-scroller") || document.scrollingElement;
      if (scroller) {
        const maxTop = Math.max(0, scroller.scrollHeight - scroller.clientHeight);
        scroller.scrollTop = Math.round(maxTop * f);
      }
    }, frac);
    await sleep(600);

    const chunk = await page.evaluate(() => {
      const titleEl = document.querySelector(".notion-page-block h1, h1");
      const pageTitle = titleEl ? (titleEl.innerText || "").trim() : document.title;
      const nodes = [...document.querySelectorAll("[data-block-id]")];
      const items = [];
      for (const el of nodes) {
        const id = el.getAttribute("data-block-id");
        if (!id) continue;
        const cls = el.className || "";
        if (cls.includes("notion-to_do-block")) {
          const inp = el.querySelector('input[type="checkbox"]');
          const roleCb = el.querySelector('[role="checkbox"]');
          const checked = Boolean(
            (inp && inp.checked) ||
              (roleCb && roleCb.getAttribute("aria-checked") === "true") ||
              el.innerHTML.includes("check.svg") ||
              el.querySelector("svg.check")
          );
          items.push({
            id,
            kind: "to_do",
            text: (el.innerText || "").replace(/\s+/g, " ").trim(),
            checked,
          });
        } else if (cls.includes("notion-table-block")) {
          const rows = [...el.querySelectorAll("tr, .notion-table-row, [role='row']")].map(
            (r) =>
              [...r.querySelectorAll("td, th, .notion-table-cell, [role='cell']")].map((c) => {
                const a = c.querySelector("a");
                return {
                  text: (c.innerText || "").replace(/\s+/g, " ").trim(),
                  href: a ? a.href : null,
                };
              })
          );
          items.push({ id, kind: "table", rows });
        } else if (
          cls.includes("notion-header-block") ||
          cls.includes("notion-sub_header-block") ||
          cls.includes("notion-sub_sub_header-block")
        ) {
          items.push({
            id,
            kind: "heading",
            text: (el.innerText || "").replace(/\s+/g, " ").trim(),
          });
        } else if (cls.includes("notion-divider-block")) {
          items.push({ id, kind: "divider", text: "" });
        } else if (cls.includes("notion-page-block") || cls.includes("notion-text-block")) {
          const txt = (el.innerText || "").replace(/\s+/g, " ").trim();
          if (txt.startsWith("註：") || txt.startsWith("LINE後墜") || txt.includes("假日LINE Plus")) {
            items.push({ id, kind: "marker", text: txt });
          }
        }
      }
      return { pageTitle, items };
    });

    for (const item of chunk.items) {
      if (!byId.has(item.id)) {
        byId.set(item.id, item);
        order.push(item.id);
      } else if (item.kind === "table" && item.rows.length > (byId.get(item.id).rows || []).length) {
        byId.set(item.id, item);
      }
    }
    if (frac === 0 && chunk.pageTitle) {
      byId.set("__page_title__", chunk.pageTitle);
    }
  }

  return {
    pageTitle: byId.get("__page_title__") || "",
    blocks: order.map((id) => byId.get(id)),
  };
}

function parseBrowserBlocks(blocks, mode) {
  const slots = [];
  let currentSlot = null;
  let currentDay = null;
  let inSection = mode === "holiday";

  for (const b of blocks) {
    if (b.kind === "heading") {
      if (mode === "weekday") {
        if (b.text.includes("平日LINE推播表單")) {
          inSection = true;
          continue;
        }
      } else if (inSection && b.text) {
        currentDay = b.text;
        currentSlot = null;
        continue;
      }
    }

    if (!inSection) continue;
    if (b.kind === "divider" || b.kind === "marker") break;

    if (b.kind === "to_do") {
      const m = b.text.match(/^\s*(\d{4})\b/);
      if (m) {
        currentSlot = {
          day: currentDay,
          slot: m[1],
          human_label: b.text,
          human_checked: Boolean(b.checked),
          human_block_id: b.id,
          ai_checked: false,
          ai_block_id: null,
          articles: [],
        };
        slots.push(currentSlot);
        continue;
      }
      if (
        currentSlot &&
        (b.text.includes("LINE 後台草稿已備妥") ||
          (b.text.includes("LINE") && b.text.includes("草稿") && b.text.includes("AI")))
      ) {
        currentSlot.ai_checked = Boolean(b.checked);
        currentSlot.ai_block_id = b.id;
        continue;
      }
    }

    if (b.kind === "table" && currentSlot) {
      for (let i = 0; i < b.rows.length; i++) {
        const row = b.rows[i];
        if (!row || row.length < 2) continue;
        const t = (row[0].text || "").trim();
        const u = (row[1].href || row[1].text || "").trim();
        if (i === 0 && t.includes("標題") && (row[1].text || "").includes("網址")) continue;
        if (!t || !u) continue;
        currentSlot.articles.push({ original_title: t, url: u });
      }
    }
  }
  return slots;
}

(async () => {
  const { task, page } = await resolveTaskAndPage(CONFIG.spaceId, CONFIG.spaceName);
  const cleanId = CONFIG.pageId.replace(/-/g, "");
  await page.goto(`https://www.notion.so/${cleanId}`, { timeout: 30000 });

  const readiness = await waitForNotionLoadedOrLogin(page);
  if (readiness.state === "LOGIN") {
    await task.handOff();
    console.log(
      "__NOTION_SYNC_RESULT__:" +
        JSON.stringify({
          status: "NEEDS_NOTION_LOGIN",
          taskSpaceId: task.spaceId,
          url: readiness.url,
        })
    );
    return;
  }
  if (readiness.state !== "READY") {
    throw new Error("Timed out waiting for Notion page content: " + readiness.url);
  }

  const { pageTitle, blocks } = await collectVirtualizedBlocks(page);
  const slots = parseBrowserBlocks(blocks, CONFIG.mode);

  if (CONFIG.action === "read") {
    const out = {
      status: "OK",
      taskSpaceId: task.spaceId,
      pageTitle,
      slots,
    };
    if (!CONFIG.keepOpen) {
      await task.finish({ keep: [] });
    }
    console.log("__NOTION_SYNC_RESULT__:" + JSON.stringify(out));
    return;
  }

  // action === "check-ai"
  const normSlot = String(CONFIG.targetSlot).trim().replace(/:/g, "");
  const matches = slots.filter(
    (s) => s.slot === normSlot && (!CONFIG.targetDay || (s.day && s.day.includes(CONFIG.targetDay)))
  );
  if (!matches.length) {
    throw new Error(`Slot ${normSlot} not found on Notion page.`);
  }
  if (matches.length > 1) {
    throw new Error(`Multiple slots matched ${normSlot}; pass --day to disambiguate.`);
  }
  const matched = matches[0];
  if (!matched.ai_block_id) {
    throw new Error(
      `AI checkbox 'LINE 後台草稿已備妥（AI）' not found under ${normSlot}. Add it or use API mode.`
    );
  }
  if (matched.ai_checked) {
    if (!CONFIG.keepOpen) await task.finish({ keep: [] });
    console.log(
      "__NOTION_SYNC_RESULT__:" +
        JSON.stringify({
          status: "ALREADY_CHECKED",
          taskSpaceId: task.spaceId,
          slot: matched.slot,
          day: matched.day,
          block_id: matched.ai_block_id,
        })
    );
    return;
  }

  // Click ONLY the AI block's checkbox (never the human slot block)
  await page.evaluate((blockId) => {
    const blk = document.querySelector(`[data-block-id="${blockId}"]`);
    if (blk) blk.scrollIntoView({ block: "center" });
  }, matched.ai_block_id);
  await sleep(400);

  const clicked = await page.evaluate((blockId) => {
    const blk = document.querySelector(`[data-block-id="${blockId}"]`);
    if (!blk) return false;
    const target =
      blk.querySelector('input[type="checkbox"]') ||
      blk.querySelector('[role="checkbox"]') ||
      blk.querySelector(".pseudoHover");
    if (!target) return false;
    target.click();
    return true;
  }, matched.ai_block_id);
  if (!clicked) {
    throw new Error(`Could not locate clickable checkbox inside block ${matched.ai_block_id}`);
  }
  await sleep(1200);

  const verified = await page.evaluate((blockId) => {
    const blk = document.querySelector(`[data-block-id="${blockId}"]`);
    if (!blk) return false;
    const inp = blk.querySelector('input[type="checkbox"]');
    const roleCb = blk.querySelector('[role="checkbox"]');
    return Boolean(
      (inp && inp.checked) ||
        (roleCb && roleCb.getAttribute("aria-checked") === "true") ||
        blk.innerHTML.includes("check.svg") ||
        blk.querySelector("svg.check")
    );
  }, matched.ai_block_id);

  if (!verified) {
    throw new Error(`Clicked AI checkbox ${matched.ai_block_id}, but checked state did not stick.`);
  }
  if (!CONFIG.keepOpen) await task.finish({ keep: [] });
  console.log(
    "__NOTION_SYNC_RESULT__:" +
      JSON.stringify({
        status: "CHECKED",
        taskSpaceId: task.spaceId,
        slot: matched.slot,
        day: matched.day,
        block_id: matched.ai_block_id,
      })
  );
})();
"""


def run_browser_action(
    action: str,
    page_id: str,
    mode: str,
    slot_filter: str | None,
    target_day: str | None,
    space_id: int | None,
) -> dict[str, Any]:
    if not shutil.which("ego-browser"):
        print(
            "MISSING_EGO_BROWSER: 'ego-browser' CLI not found in PATH and Notion API unavailable.",
            file=sys.stderr,
        )
        sys.exit(2)

    config = {
        "action": action,
        "pageId": page_id,
        "mode": mode,
        "targetSlot": slot_filter,
        "targetDay": target_day,
        "spaceId": space_id,
        "spaceName": f"notion-line-{mode}",
        "keepOpen": space_id is not None,
    }
    js_source = JS_TEMPLATE.replace("__CONFIG_JSON__", json.dumps(config, ensure_ascii=False))
    proc = subprocess.run(
        ["ego-browser", "nodejs"],
        input=js_source,
        text=True,
        capture_output=True,
    )

    combined = "\n".join(filter(None, [proc.stdout, proc.stderr]))
    payload = None
    for line in combined.splitlines():
        idx = line.find(RESULT_MARKER)
        if idx != -1:
            payload = json.loads(line[idx + len(RESULT_MARKER) :].strip())
            break

    if payload and payload.get("status") == "NEEDS_NOTION_LOGIN":
        print(
            f"NEEDS_NOTION_LOGIN: Please log in to Notion in Ego Lite "
            f"(TaskSpace {payload.get('taskSpaceId')}), then re-run with "
            f"--space-id {payload.get('taskSpaceId')}",
            file=sys.stderr,
        )
        print(json.dumps(payload, ensure_ascii=False))
        sys.exit(3)

    if proc.returncode != 0 or payload is None:
        if proc.stderr:
            print(proc.stderr.rstrip(), file=sys.stderr)
        print(f"EGO_BROWSER_NOTION_FAILED (exit={proc.returncode})", file=sys.stderr)
        sys.exit(proc.returncode or 1)

    if action == "read":
        slots = payload.get("slots") or []
        for s in slots:
            normalized_articles = []
            for art in s.get("articles") or []:
                norm_url = normalize_line_url(art["url"])
                am = _ARTICLE_ID_RE.search(norm_url)
                normalized_articles.append(
                    {
                        "id": am.group(1) if am else None,
                        "original_title": art["original_title"],
                        "url": norm_url,
                    }
                )
            s["articles"] = normalized_articles
            s["ready"] = len(normalized_articles) == 3
            s["pending"] = s["ready"] and (not s["human_checked"]) and (not s["ai_checked"])
        if slot_filter:
            norm = slot_filter.strip().replace(":", "")
            slots = [s for s in slots if s["slot"] == norm]
        return {
            "source": "browser",
            "mode": mode,
            "page_id": page_id,
            "page_title": payload.get("pageTitle") or "",
            "slots": slots,
        }

    return {
        "source": "browser",
        "status": payload.get("status"),
        "slot": payload.get("slot"),
        "day": payload.get("day"),
        "block_id": payload.get("block_id"),
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Read Notion LINE tables and check AI checkboxes (API-first + ego-browser fallback)."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    for cmd in ("read", "check-ai"):
        p = sub.add_parser(cmd)
        p.add_argument("--mode", choices=("weekday", "holiday"), default="weekday")
        p.add_argument("--page-id", default=None, help="Override Notion page UUID.")
        p.add_argument("--slot", required=(cmd == "check-ai"), default=None, help="Target slot e.g. 1800.")
        p.add_argument("--day", default=None, help="Optional day heading filter for holiday mode (e.g. 週六).")
        p.add_argument("--source", choices=("auto", "api", "browser"), default="auto")
        p.add_argument("--space-id", type=int, default=None, help="Existing Ego Lite TaskSpace ID.")
        p.add_argument("--no-token", action="store_true", help="Ignore env/settings Notion tokens (for fallback test).")

    args = parser.parse_args()
    page_id = args.page_id or (WEEKDAY_PAGE_ID if args.mode == "weekday" else HOLIDAY_PAGE_ID)

    token, token_origin = resolve_token(no_token=args.no_token)

    use_api = args.source == "api" or (args.source == "auto" and token is not None)
    if args.source == "api" and not token:
        print(
            "NO_NOTION_TOKEN: Set LINE_NOTION_TOKEN or NOTION_TOKEN, or omit --source api to allow ego-browser fallback.",
            file=sys.stderr,
        )
        sys.exit(2)

    if use_api:
        try:
            if args.command == "read":
                res = run_api_read(page_id, args.mode, args.slot, token)  # type: ignore[arg-type]
            else:
                res = run_api_check_ai(page_id, args.mode, args.slot, args.day, token)  # type: ignore[arg-type]
            print(json.dumps(res, ensure_ascii=False, indent=2))
            return
        except NotionApiError as exc:
            if args.source == "api" or exc.status not in (401, 403, 404):
                print(str(exc), file=sys.stderr)
                sys.exit(1)
            print(
                f"[fallback] Notion API unavailable ({token_origin}, HTTP {exc.status}); "
                "falling back to ego-browser...",
                file=sys.stderr,
            )
    elif args.source == "auto":
        print(
            "[fallback] No LINE_NOTION_TOKEN or NOTION_TOKEN configured; falling back to ego-browser...",
            file=sys.stderr,
        )

    res = run_browser_action(
        action=args.command,
        page_id=page_id,
        mode=args.mode,
        slot_filter=args.slot,
        target_day=args.day,
        space_id=args.space_id,
    )
    print(json.dumps(res, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
