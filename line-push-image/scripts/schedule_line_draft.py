#!/usr/bin/env python3
"""Create LINE OA Rich Messages and Broadcast Drafts deterministically via ego-browser.

HARD SAFETY RULE: This script ONLY saves Broadcast Drafts (`儲存草稿`).
It NEVER contains or clicks final Send (`傳送`) or Schedule Send (`預約傳送群發訊息`) buttons.
When a same-day slot's time has already passed (or `--send-now`), the draft is saved with
`立即傳送` instead of `預約傳送`; a human still reviews it and presses `傳送` manually.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from line_utils import (
    normalize_line_url,
    normalize_schedule_date,
    normalize_schedule_time,
    truncate_line_text,
)

MAX_IMAGE_BYTES = 1024 * 1024
RESULT_MARKER = "__LINE_DRAFT_RESULT__:"
# Taiwan has no DST: fixed UTC+8 is exact.
TAIPEI_TZ = timezone(timedelta(hours=8), "Asia/Taipei")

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

async function isLoginUrl(page) {
  const url = await page.url();
  return /account\.line\.biz|access\.line\.me|\/login\b/i.test(url);
}

async function waitUntilReadyOrLogin(page, account) {
  const deadline = Date.now() + 25000;
  while (Date.now() < deadline) {
    const url = await page.url();
    if (/account\.line\.biz|access\.line\.me|\/login\b/i.test(url)) {
      return { loggedIn: false, url };
    }
    const ready = await page.evaluate(() => {
      return Boolean(
        document.querySelector('a[href*="/richmessage/create"], h1, h2, table')
      );
    });
    if (ready && url.includes(`/account/${account}/`)) {
      return { loggedIn: true, url };
    }
    await sleep(400);
  }
  const finalUrl = await page.url();
  return {
    loggedIn: !/account\.line\.biz|access\.line\.me|\/login\b/i.test(finalUrl),
    url: finalUrl,
  };
}

async function tagUniqueElement(page, fn, arg, attrName) {
  const ok = await page.evaluate(
    ({ fnBody, payload, attr }) => {
      document.querySelectorAll(`[${attr}]`).forEach((el) => el.removeAttribute(attr));
      const matcher = new Function("payload", fnBody);
      const target = matcher(payload);
      if (!target) return false;
      target.setAttribute(attr, "1");
      return true;
    },
    { fnBody: fn, payload: arg, attr: attrName }
  );
  if (!ok) return null;
  return `[${attrName}="1"]`;
}

async function openDraftTabAndScrape(page, account) {
  const baseUrl = `https://manager.line.biz/account/${account}/broadcast`;
  await page.goto(baseUrl, { timeout: 30000 });
  await sleep(1000);

  const tabSel = await tagUniqueElement(
    page,
    `
      const candidates = [...document.querySelectorAll('a, button, [role="tab"]')];
      return candidates.find((el) => {
        const txt = (el.textContent || "").trim();
        return txt === "草稿" || txt.startsWith("草稿");
      }) || null;
    `,
    null,
    "data-ego-draft-tab"
  );
  if (tabSel) {
    await page.click(tabSel, { label: "open broadcast draft tab" });
    await sleep(1200);
  }

  return await page.evaluate(() => {
    const rows = [];
    const seenIds = new Set();
    const idRe = /^\d{6,15}$/;
    const hrefRe = /\/broadcast\/(?:edit\/)?(\d+)/;
    const rowNodes = document.querySelectorAll("tr, [role='row'], .list-group-item");
    for (const row of rowNodes) {
      const text = (row.innerText || row.textContent || "").replace(/\s+/g, " ").trim();
      const firstCellText = (row.querySelector("td, [role='cell']")?.textContent || "").trim();
      const firstLink = row.querySelector("a");
      const firstLinkText = (firstLink?.textContent || "").trim();
      const broadcastLink = row.querySelector('a[href*="/broadcast/"]');
      const rawHref = (broadcastLink || firstLink)?.getAttribute("href") || "";
      const absHref = (broadcastLink || firstLink)?.href || "";

      let id = null;
      if (idRe.test(firstLinkText)) {
        id = firstLinkText;
      } else if (idRe.test(firstCellText)) {
        id = firstCellText;
      } else {
        const m = absHref.match(hrefRe);
        if (m) id = m[1];
      }

      if (id && !seenIds.has(id)) {
        seenIds.add(id);
        const usableUrl = rawHref && rawHref !== "#" && !rawHref.startsWith("#") ? absHref : null;
        rows.push({ id, url: usableUrl, text });
      }
    }
    if (!rows.length) {
      for (const a of document.querySelectorAll('a[href*="/broadcast/"]')) {
        const href = a.href || "";
        const m = href.match(hrefRe);
        if (!m || seenIds.has(m[1])) continue;
        seenIds.add(m[1]);
        const container = a.closest("tr, li, div") || a;
        const text = (container.innerText || container.textContent || "").replace(/\s+/g, " ").trim();
        rows.push({ id: m[1], url: href, text });
      }
    }
    return rows;
  });
}

function findMatchingDraft(rows, scheduleDate, scheduleTime) {
  const altDate = scheduleDate.replace(/\//g, "-");
  return rows.find((r) => {
    const hasDate = r.text.includes(scheduleDate) || r.text.includes(altDate);
    const hasTime = r.text.includes(scheduleTime);
    return hasDate && hasTime;
  });
}

async function createRichMessage(page, account, slot) {
  const createUrl = `https://manager.line.biz/account/${account}/richmessage/create`;
  await page.goto(createUrl, { timeout: 30000 });
  await page.waitForSelector('input[name="title"]', { state: "visible", timeout: 15000 });
  await page.fill('input[name="title"]', slot.title);

  // 1) Select 3-grid square template (data-type="6")
  const changeBtnSel = await tagUniqueElement(
    page,
    `
      const btns = [...document.querySelectorAll("button")];
      return btns.find((b) => (b.textContent || "").trim() === "變更") || null;
    `,
    null,
    "data-ego-change-tpl"
  );
  if (!changeBtnSel) {
    throw new Error("Template change button '變更' not found on /richmessage/create");
  }
  await page.click(changeBtnSel, { label: "open template picker" });
  await page.waitForSelector('figure[data-type="6"]', { state: "visible", timeout: 10000 });
  await page.click('figure[data-type="6"]', { label: "pick 3-grid square layout" });

  const tplConfirmSel = await tagUniqueElement(
    page,
    `
      const isVis = (el) => {
        if (!el) return false;
        const st = getComputedStyle(el);
        return el.getClientRects().length > 0 && st.display !== "none" && st.visibility !== "hidden";
      };
      const fig = document.querySelector('figure[data-type="6"]');
      const scope = (fig && (fig.closest('.modal-content') || fig.closest('.modal, [role="dialog"]'))) || document;
      const btns = [...scope.querySelectorAll("button")].filter(
        (b) => (b.textContent || "").trim() === "選擇" && isVis(b)
      );
      return btns.find((b) => b.classList.contains("btn-primary")) || btns[0] || null;
    `,
    null,
    "data-ego-tpl-confirm"
  );
  if (!tplConfirmSel) {
    throw new Error("Template confirm button '選擇' not found in modal");
  }
  await page.click(tplConfirmSel, { label: "confirm 3-grid template" });

  await page.waitForFunction(
    () => !document.querySelector('figure[data-type="6"]'),
    undefined,
    { timeout: 10000 }
  );

  // 2) Upload 1040x1040 image
  const imgBtnSel = await tagUniqueElement(
    page,
    `
      const btns = [...document.querySelectorAll("button")];
      return btns.find((b) => (b.textContent || "").trim() === "選擇" && b.getClientRects().length > 0) || null;
    `,
    null,
    "data-ego-open-upload"
  );
  if (!imgBtnSel) {
    throw new Error("Image upload trigger button '選擇' not found");
  }
  await page.click(imgBtnSel, { label: "open image upload dialog" });
  await page.waitForSelector("#image", { state: "attached", timeout: 10000 });
  await page.setInputFiles("#image", [slot.imagePath]);

  await page.waitForFunction(
    () => !document.querySelector("#image"),
    undefined,
    { timeout: 20000 }
  );

  // 3) Fill Action A, B, C
  const actions = [
    { key: "A", url: slot.urlA, label: slot.labelA },
    { key: "B", url: slot.urlB, label: slot.labelB },
    { key: "C", url: slot.urlC, label: slot.labelC },
  ];
  for (const act of actions) {
    const selName = `select[name="linkType${act.key}"]`;
    await page.waitForSelector(selName, { state: "visible", timeout: 10000 });
    await page.selectOption(selName, "URL");
    const urlInput = `input[name="url${act.key}"]`;
    const labelInput = `textarea[name="label${act.key}"]`;
    await page.waitForSelector(urlInput, { state: "visible", timeout: 10000 });
    await page.fill(urlInput, act.url);
    await page.fill(labelInput, act.label);
  }

  // 4) Save Rich Message and capture ID
  const saveBtnSel = await tagUniqueElement(
    page,
    `
      const btns = [...document.querySelectorAll("button")];
      return btns.find((b) => (b.textContent || "").trim() === "儲存" && b.getClientRects().length > 0) || null;
    `,
    null,
    "data-ego-save-rm"
  );
  if (!saveBtnSel) {
    throw new Error("Save button '儲存' not found on /richmessage/create");
  }
  await page.click(saveBtnSel, { label: "save rich message" });

  await page.waitForFunction(
    (acct) => {
      const p = window.location.pathname.replace(/\/+$/, "");
      return p === `/account/${acct}/richmessage`;
    },
    account,
    { timeout: 25000 }
  );
  await page.waitForFunction(
    () => Boolean(document.querySelector('a[href*="/richmessage/edit/"]')),
    undefined,
    { timeout: 10000 }
  ).catch(() => {});
  await sleep(500);

  const richMessageId = await page.evaluate((targetTitle) => {
    const rmRe = /\/richmessage\/(?:edit\/)?(\d+)/;
    const rows = [...document.querySelectorAll("tr, [role='row']")];
    for (const row of rows) {
      const text = (row.textContent || "").trim();
      if (!text.includes(targetTitle.slice(0, 12))) continue;
      const link = row.querySelector('a[href*="/richmessage/"]');
      const m = link && link.href.match(rmRe);
      if (m) return m[1];
    }
    const firstLink = document.querySelector('a[href*="/richmessage/edit/"], a[href*="/richmessage/"]');
    const m = firstLink && firstLink.href.match(rmRe);
    return m ? m[1] : null;
  }, slot.title);

  if (!richMessageId) {
    throw new Error(`Saved Rich Message for "${slot.title}", but failed to extract richMessageId from list.`);
  }
  return richMessageId;
}

async function scrapeRichMessages(page) {
  await page.waitForFunction(
    () => Boolean(document.querySelector('a[href*="/richmessage/edit/"]')),
    undefined,
    { timeout: 8000 }
  ).catch(() => {});
  await sleep(400);
  return await page.evaluate(() => {
    const rmRe = /\/richmessage\/(?:edit\/)?(\d+)/;
    const out = [];
    const seen = new Set();
    for (const row of document.querySelectorAll("tr, [role='row']")) {
      const link = row.querySelector('a[href*="/richmessage/"]');
      const m = link && link.href.match(rmRe);
      if (!m || seen.has(m[1])) continue;
      seen.add(m[1]);
      const text = (row.innerText || row.textContent || "").replace(/\s+/g, " ").trim();
      out.push({ id: m[1], text });
    }
    return out;
  });
}

async function fillBroadcastScheduleAndAudience(page, slot) {
  await page.waitForSelector('input[name="radio"]', { state: "attached", timeout: 15000 });

  // Ensure 所有好友 (first recipientRange radio) is selected
  await page.evaluate(() => {
    const first = document.querySelectorAll('input[name="recipientRange"]')[0];
    if (first && !first.checked) {
      if (first.labels && first.labels[0]) first.labels[0].click();
      else first.click();
    }
  });

  if (slot.sendNow) {
    // 預約時間已過（當天）或指定 --send-now：選「立即傳送」（1st radio），不填日期時間；仍只按「儲存草稿」
    await page.evaluate(() => {
      const first = document.querySelectorAll('input[name="radio"]')[0];
      if (first && !first.checked) {
        if (first.labels && first.labels[0]) first.labels[0].click();
        first.click();
      }
    });
    await sleep(500);
    const sendMode = await page.evaluate(() => {
      const r = [...document.querySelectorAll('input[name="radio"]')].find((x) => x.checked);
      if (!r) return "";
      const lab = r.labels && r.labels[0] ? r.labels[0].textContent : r.parentElement ? r.parentElement.textContent : "";
      return (lab || "").replace(/\s+/g, "");
    });
    if (!sendMode.includes("立即")) {
      throw new Error(`SEND_NOW_CHECK_FAILED: checked delivery radio is '${sendMode}', not 立即傳送`);
    }
    return;
  }

  // Select 預約傳送 (2nd radio) via DOM/label click to avoid Bootstrap custom-control interception
  await page.evaluate(() => {
    const radios = document.querySelectorAll('input[name="radio"]');
    const second = radios[1];
    if (second && !second.checked) {
      if (second.labels && second.labels[0]) second.labels[0].click();
      second.click();
    }
  });
  await page.waitForFunction(
    () => {
      const dp = document.querySelector('input[name="datepicker"]');
      const tp = document.querySelector('input[name="timepicker"]');
      return Boolean(dp && tp && !dp.disabled && !tp.disabled);
    },
    undefined,
    { timeout: 10000 }
  ).catch(() => {});

  await page.fill('input[name="datepicker"]', slot.scheduleDate);
  await page.fill('input[name="timepicker"]', slot.scheduleTime);
  await page.evaluate(
    ({ dateVal, timeVal }) => {
      const dp = document.querySelector('input[name="datepicker"]');
      const tp = document.querySelector('input[name="timepicker"]');
      if (dp) {
        dp.value = dateVal;
        dp.dispatchEvent(new Event("input", { bubbles: true }));
        dp.dispatchEvent(new Event("change", { bubbles: true }));
        dp.dispatchEvent(new Event("blur", { bubbles: true }));
      }
      if (tp) {
        tp.value = timeVal;
        tp.dispatchEvent(new Event("input", { bubbles: true }));
        tp.dispatchEvent(new Event("change", { bubbles: true }));
        tp.dispatchEvent(new Event("blur", { bubbles: true }));
      }
    },
    { dateVal: slot.scheduleDate, timeVal: slot.scheduleTime }
  );
}

async function pickRichMessageAndSaveDraft(page, slot, richMessageId) {
  await page.waitForSelector('text="選擇圖文訊息"', { state: "visible", timeout: 10000 });
  await page.click('text="選擇圖文訊息"', { label: "open rich message picker" });

  // Wait for picker row matching richMessageId or title prefix
  await page.waitForFunction(
    ({ rmId, titlePrefix }) => {
      const isVis = (d) => d.getClientRects().length > 0 && getComputedStyle(d).display !== "none";
      const dialogs = [...document.querySelectorAll('.modal.show, .modal-content, [role="dialog"], .modal')].filter(isVis);
      for (const dlg of dialogs) {
        const items = [...dlg.querySelectorAll("tr, [role='row'], .list-group-item, li, .card, div")];
        for (const item of items) {
          const txt = item.textContent || "";
          const hasBtn = [...item.querySelectorAll("button")].some(
            (b) => (b.textContent || "").trim() === "選擇"
          );
          if (!hasBtn) continue;
          if ((rmId && txt.includes(rmId)) || (titlePrefix && txt.includes(titlePrefix))) {
            return true;
          }
        }
      }
      return false;
    },
    { rmId: String(richMessageId), titlePrefix: slot.title.slice(0, 14) },
    { timeout: 15000 }
  );

  const pickBtnSel = await tagUniqueElement(
    page,
    `
      const { rmId, titlePrefix } = payload;
      const isVis = (d) => d.getClientRects().length > 0 && getComputedStyle(d).display !== "none";
      const dialogs = [...document.querySelectorAll('.modal.show, .modal-content, [role="dialog"], .modal')].filter(isVis);
      for (const dlg of dialogs) {
        const rows = [...dlg.querySelectorAll("tr, [role='row'], .list-group-item, li")];
        for (const row of rows) {
          const txt = row.textContent || "";
          if ((rmId && txt.includes(rmId)) || (titlePrefix && txt.includes(titlePrefix))) {
            const btn = [...row.querySelectorAll("button")].find(
              (b) => (b.textContent || "").trim() === "選擇"
            );
            if (btn) return btn;
          }
        }
        // Fallback: check smallest element containing both text and 選擇 button
        const allBtns = [...dlg.querySelectorAll("button")].filter(
          (b) => (b.textContent || "").trim() === "選擇"
        );
        for (const btn of allBtns) {
          let cur = btn.parentElement;
          for (let i = 0; i < 4 && cur && cur !== dlg; i++) {
            const txt = cur.textContent || "";
            if ((rmId && txt.includes(rmId)) || (titlePrefix && txt.includes(titlePrefix))) {
              return btn;
            }
            cur = cur.parentElement;
          }
        }
      }
      return null;
    `,
    { rmId: String(richMessageId), titlePrefix: slot.title.slice(0, 14) },
    "data-ego-pick-rm"
  );

  if (!pickBtnSel) {
    throw new Error(`Could not locate '選擇' button for Rich Message ${richMessageId}`);
  }
  await page.click(pickBtnSel, { label: "select rich message" });
  await sleep(600);

  // HARD SAFETY RULE: Click ONLY 儲存草稿 (NEVER click 傳送 or 預約傳送群發訊息)
  const draftBtnSel = await tagUniqueElement(
    page,
    `
      const btns = [...document.querySelectorAll("button")];
      return btns.find((b) => (b.textContent || "").trim() === "儲存草稿" && b.getClientRects().length > 0) || null;
    `,
    null,
    "data-ego-save-draft"
  );
  if (!draftBtnSel) {
    throw new Error("Draft save button '儲存草稿' not found");
  }
  await page.click(draftBtnSel, { label: "save broadcast draft" });

  // Wait for save completion before navigating away
  await sleep(3200);
}

async function createBroadcastDraft(page, account, slot, richMessageId, existingDraftIds) {
  const createUrl = `https://manager.line.biz/account/${account}/broadcast/create`;
  await page.goto(createUrl, { timeout: 30000 });
  await fillBroadcastScheduleAndAudience(page, slot);

  // Attach Rich Message
  await page.click('button[aria-label="圖文訊息"]', { label: "add rich message block" });
  await pickRichMessageAndSaveDraft(page, slot, richMessageId);

  // Verify in 草稿 list and extract draftId & draftUrl (prefer newly created ID over pre-existing duplicates)
  const altDate = slot.scheduleDate.replace(/\//g, "-");
  const titlePrefix = slot.title.slice(0, 12);
  const sameSlot = (d) =>
    slot.sendNow
      ? d.text.includes(titlePrefix)
      : (d.text.includes(slot.scheduleDate) || d.text.includes(altDate)) &&
        d.text.includes(slot.scheduleTime);
  let match = null;
  for (let attempt = 0; attempt < 2; attempt++) {
    const drafts = await openDraftTabAndScrape(page, account);
    const newDrafts = drafts.filter((d) => !existingDraftIds.includes(d.id));
    match =
      newDrafts.find(sameSlot) ||
      newDrafts[0] ||
      (slot.sendNow ? null : findMatchingDraft(drafts, slot.scheduleDate, slot.scheduleTime));
    if (match) break;
    await sleep(1500);
  }
  if (!match) {
    throw new Error(
      `Saved draft for ${slot.scheduleDate} ${slot.scheduleTime}, but could not verify it in 草稿 tab.`
    );
  }
  return {
    draftId: match.id,
    draftUrl: `https://manager.line.biz/account/${account}/broadcast/edit/${match.id}`,
    draftText: match.text,
  };
}

async function updateBroadcastDraftInPlace(page, account, slot, richMessageId, targetDraftId) {
  const editUrl = `https://manager.line.biz/account/${account}/broadcast/edit/${targetDraftId}`;
  await page.goto(editUrl, { timeout: 30000 });
  await fillBroadcastScheduleAndAudience(page, slot);

  // Clear existing attached Rich Message if present
  const clearBtnSel = await tagUniqueElement(
    page,
    `
      const isVis = (el) => {
        if (!el) return false;
        const st = getComputedStyle(el);
        return el.getClientRects().length > 0 && st.display !== "none" && st.visibility !== "hidden";
      };
      const closes = [...document.querySelectorAll("button.position-absolute.close")].filter(isVis);
      return (
        closes.find((b) => Boolean(b.querySelector(".la-times-square"))) ||
        closes[0] ||
        null
      );
    `,
    null,
    "data-ego-clear-rm"
  );
  if (clearBtnSel) {
    // Use DOM click because a hover/preview overlay <div> intercepts coordinate clicks on .position-absolute.close
    await page.evaluate((sel) => {
      const btn = document.querySelector(sel);
      if (btn) btn.click();
    }, clearBtnSel);
    await sleep(600);
  }

  // Ensure the Rich Message picker trigger is visible; if not, clear the block via toolbar .la-times and re-add
  let pickerVisible = await page.evaluate(() => {
    const els = [...document.querySelectorAll("a, button, span, div")];
    return els.some(
      (el) =>
        (el.textContent || "").trim() === "選擇圖文訊息" &&
        el.getClientRects().length > 0 &&
        getComputedStyle(el).display !== "none"
    );
  });
  if (!pickerVisible) {
    await page.evaluate(() => {
      const btn = [...document.querySelectorAll("button")].find(
        (b) => Boolean(b.querySelector(".la-times")) && b.getClientRects().length > 0
      );
      if (btn) btn.click();
    });
    await sleep(400);
    await page.click('button[aria-label="圖文訊息"]', { label: "switch to rich message block" });
  }

  await pickRichMessageAndSaveDraft(page, slot, richMessageId);

  // Verify updated draft in 草稿 list
  const altDate = slot.scheduleDate.replace(/\//g, "-");
  const titlePrefix = slot.title.slice(0, 12);
  let match = null;
  for (let attempt = 0; attempt < 2; attempt++) {
    const drafts = await openDraftTabAndScrape(page, account);
    match = drafts.find(
      (d) =>
        String(d.id) === String(targetDraftId) &&
        (slot.sendNow ||
          ((d.text.includes(slot.scheduleDate) || d.text.includes(altDate)) &&
            d.text.includes(slot.scheduleTime))) &&
        d.text.includes(titlePrefix)
    );
    if (match) break;
    await sleep(1500);
  }
  if (!match) {
    throw new Error(
      `Updated draft ${targetDraftId} for ${slot.scheduleDate} ${slot.scheduleTime}, but could not verify updated title in 草稿 tab.`
    );
  }
  return { draftId: String(targetDraftId), draftUrl: editUrl, draftText: match.text };
}

(async () => {
  const { task, page } = await resolveTaskAndPage(CONFIG.spaceId, CONFIG.spaceName);
  const account = CONFIG.account;

  await page.goto(`https://manager.line.biz/account/${account}/richmessage`, {
    timeout: 30000,
  });
  const check = await waitUntilReadyOrLogin(page, account);
  if (!check.loggedIn) {
    await task.handOff();
    console.log(
      "__LINE_DRAFT_RESULT__:" +
        JSON.stringify({
          status: "NEEDS_LOGIN",
          taskSpaceId: task.spaceId,
          url: check.url,
        })
    );
    return;
  }

  const forceRm = Boolean(CONFIG.forceNewRm || CONFIG.updateExisting);
  const existingRichMessages = forceRm ? [] : await scrapeRichMessages(page);
  const existingDrafts = await openDraftTabAndScrape(page, account);
  const results = [];

  for (const slot of CONFIG.slots) {
    // 立即傳送模式：同時段的舊預約草稿（時間已過）必須就地改成立即傳送，不可跳過；
    // 立即傳送草稿在清單上沒有預約時間，改以圖文訊息標題比對前次建立的立即傳送草稿（只用於跳過，不自動覆寫）
    let dup = findMatchingDraft(existingDrafts, slot.scheduleDate, slot.scheduleTime);
    const staleScheduledDraft = Boolean(slot.sendNow && dup);
    if (slot.sendNow && !dup) {
      const titlePrefix = slot.title.slice(0, 12);
      dup = existingDrafts.find((d) => d.text.includes(titlePrefix)) || null;
    }
    const titleOnlyMatch = Boolean(slot.sendNow && dup && !staleScheduledDraft);
    const rmMatch = !forceRm
      ? existingRichMessages.find(
          (rm) =>
            rm.text.includes(slot.title.slice(0, 14)) &&
            rm.text.includes(slot.labelB.slice(0, 14)) &&
            rm.text.includes(slot.labelC.slice(0, 14))
        )
      : null;

    if (dup) {
      if (!staleScheduledDraft && !CONFIG.updateExisting && !CONFIG.forceNewDraft && !CONFIG.forceNewRm && rmMatch) {
        results.push({
          filename: slot.filename,
          scheduleDate: slot.scheduleDate,
          scheduleTime: slot.scheduleTime,
          status: "SKIPPED_DUPLICATE",
          sendNow: Boolean(slot.sendNow),
          richMessageId: rmMatch.id,
          richMessageReused: true,
          draftId: dup.id,
          draftUrl: `https://manager.line.biz/account/${account}/broadcast/edit/${dup.id}`,
          replacedDraftId: null,
        });
        continue;
      }

      if (!CONFIG.forceNewDraft && (!titleOnlyMatch || CONFIG.updateExisting)) {
        const richMessageId = await createRichMessage(page, account, slot);
        const { draftId, draftUrl, draftText } = await updateBroadcastDraftInPlace(
          page,
          account,
          slot,
          richMessageId,
          dup.id
        );
        const idx = existingDrafts.findIndex((d) => String(d.id) === String(dup.id));
        if (idx !== -1) existingDrafts[idx].text = draftText || existingDrafts[idx].text;
        results.push({
          filename: slot.filename,
          scheduleDate: slot.scheduleDate,
          scheduleTime: slot.scheduleTime,
          status: "UPDATED_DRAFT",
          sendNow: Boolean(slot.sendNow),
          richMessageId,
          richMessageReused: false,
          draftId,
          draftUrl,
          replacedDraftId: null,
        });
        continue;
      }
    }

    let richMessageId = null;
    let richMessageReused = false;
    if (rmMatch) {
      richMessageId = rmMatch.id;
      richMessageReused = true;
    } else {
      richMessageId = await createRichMessage(page, account, slot);
    }

    const existingDraftIds = existingDrafts.map((d) => d.id);
    const { draftId, draftUrl, draftText } = await createBroadcastDraft(
      page,
      account,
      slot,
      richMessageId,
      existingDraftIds
    );
    existingDrafts.push({ id: draftId, url: draftUrl, text: draftText || "" });
    results.push({
      filename: slot.filename,
      scheduleDate: slot.scheduleDate,
      scheduleTime: slot.scheduleTime,
      status: "CREATED_DRAFT",
      sendNow: Boolean(slot.sendNow),
      richMessageId,
      richMessageReused,
      draftId,
      draftUrl,
      replacedDraftId: dup ? dup.id : null,
    });
  }

  // Final landing page before handOff:
  // Single slot -> land directly on /broadcast/edit/<draftId>; Batch -> stay on 草稿 list page.
  if (CONFIG.slots.length === 1 && results[0] && results[0].draftId) {
    const editUrl = `https://manager.line.biz/account/${account}/broadcast/edit/${results[0].draftId}`;
    await page.goto(editUrl, { timeout: 30000 });
    await sleep(800);
  } else {
    await openDraftTabAndScrape(page, account);
  }

  await task.handOff();
  console.log(
    "__LINE_DRAFT_RESULT__:" +
      JSON.stringify({
        status: "OK",
        taskSpaceId: task.spaceId,
        results,
      })
  );
})();
"""


def build_config(
    jobs_path: Path,
    img_dir: Path,
    account: str,
    space_id: int | None,
    force_new_rm: bool = False,
    force_new_draft: bool = False,
    update_existing: bool = False,
    force_send_now: bool = False,
    now: datetime | None = None,
) -> dict:
    now = now or datetime.now(TAIPEI_TZ)
    with open(jobs_path, "r", encoding="utf-8") as f:
        jobs = json.load(f)

    if not isinstance(jobs, list) or not jobs:
        raise ValueError("jobs.json must be a non-empty JSON array")

    slots_payload = []
    errors = []

    for idx, slot in enumerate(jobs, 1):
        fname = slot.get("filename")
        if not fname:
            errors.append(f"Slot #{idx}: missing 'filename'")
            continue

        img_path = (img_dir / fname).resolve()
        if not img_path.is_file():
            errors.append(f"Slot #{idx} ({fname}): image not found at {img_path}")
        else:
            size_bytes = img_path.stat().st_size
            if size_bytes >= MAX_IMAGE_BYTES:
                errors.append(
                    f"Slot #{idx} ({fname}): image size {size_bytes} bytes >= 1 MB limit"
                )

        try:
            sched_date = normalize_schedule_date(slot["schedule_date"])
        except Exception as exc:
            errors.append(f"Slot #{idx} ({fname}): {exc}")
            sched_date = ""

        try:
            sched_time = normalize_schedule_time(slot["schedule_time"])
        except Exception as exc:
            errors.append(f"Slot #{idx} ({fname}): {exc}")
            sched_time = ""

        # 傳送模式：當天時段已過 → 立即傳送（仍只存草稿）；過去日期一律拒絕，避免誤推舊時段
        send_now = False
        send_now_reason = ""
        if sched_date and sched_time:
            sched_dt = datetime.strptime(f"{sched_date} {sched_time}", "%Y/%m/%d %H:%M").replace(
                tzinfo=TAIPEI_TZ
            )
            if sched_dt.date() < now.date():
                errors.append(
                    f"Slot #{idx} ({fname}): schedule_date {sched_date} is before today "
                    f"({now:%Y/%m/%d}); refusing to build a draft for a past day"
                )
            elif force_send_now:
                send_now, send_now_reason = True, "--send-now"
            elif sched_dt <= now:
                send_now, send_now_reason = True, f"{sched_time} 已過，現在 {now:%H:%M}"

        cell_data = {}
        for key, prefix in (("a1", "A1｜"), ("a2", "A2｜"), ("a3", "A3｜")):
            cell = slot.get(key)
            if not isinstance(cell, dict):
                errors.append(f"Slot #{idx} ({fname}): missing '{key}'")
                continue
            orig_title = cell.get("original_title", "")
            raw_url = cell.get("url", "")
            if not isinstance(orig_title, str) or not orig_title.strip():
                errors.append(f"Slot #{idx} ({fname}) {key}: missing non-empty 'original_title'")
                continue
            try:
                norm_url = normalize_line_url(raw_url)
            except Exception as exc:
                errors.append(f"Slot #{idx} ({fname}) {key}: {exc}")
                continue
            cell_data[key] = {
                "original_title": truncate_line_text(orig_title, 100),
                "url": norm_url,
                "label": truncate_line_text(prefix + orig_title, 100),
            }

        if len(cell_data) == 3 and sched_date and sched_time:
            slots_payload.append(
                {
                    "filename": fname,
                    "imagePath": str(img_path),
                    "scheduleDate": sched_date,
                    "scheduleTime": sched_time,
                    "sendNow": send_now,
                    "sendNowReason": send_now_reason,
                    "title": cell_data["a1"]["original_title"],
                    "urlA": cell_data["a1"]["url"],
                    "labelA": cell_data["a1"]["label"],
                    "urlB": cell_data["a2"]["url"],
                    "labelB": cell_data["a2"]["label"],
                    "urlC": cell_data["a3"]["url"],
                    "labelC": cell_data["a3"]["label"],
                }
            )

    if errors:
        raise ValueError("\n".join(errors))

    first = slots_payload[0]
    space_name = (
        f"line-oa-{first['scheduleDate'].replace('/', '')}-{first['scheduleTime'].replace(':', '')}"
        if len(slots_payload) == 1
        else f"line-oa-batch-{len(slots_payload)}slots"
    )
    return {
        "account": account,
        "spaceId": space_id,
        "spaceName": space_name,
        "forceNewRm": force_new_rm,
        "forceNewDraft": force_new_draft,
        "updateExisting": update_existing,
        "slots": slots_payload,
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Schedule LINE OA Rich Messages + Broadcast Drafts via ego-browser."
    )
    parser.add_argument("--jobs", required=True, help="Path to jobs JSON file.")
    parser.add_argument("--img-dir", required=True, help="Directory containing rendered JPGs.")
    parser.add_argument("--account", default="@zcr6533k", help="LINE OA account ID.")
    parser.add_argument("--space-id", type=int, default=None, help="Existing Ego Lite TaskSpace ID.")
    parser.add_argument(
        "--force-new-rm",
        action="store_true",
        help="Always create a new Rich Message instead of reusing an identical existing one.",
    )
    parser.add_argument(
        "--force-new-draft",
        action="store_true",
        help="Create a new Broadcast Draft instead of updating an existing draft at the same schedule time.",
    )
    parser.add_argument(
        "--update-existing",
        action="store_true",
        help="Upload a new Rich Message (new JPG) and update the existing Broadcast Draft in place.",
    )
    parser.add_argument(
        "--send-now",
        action="store_true",
        help="Save drafts as 立即傳送 instead of 預約傳送 (auto-applied when a same-day slot time has passed). Still only 儲存草稿.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate payloads, UTM normalization, and image files without launching ego-browser.",
    )
    args = parser.parse_args()

    try:
        config = build_config(
            Path(args.jobs),
            Path(args.img_dir),
            args.account,
            args.space_id,
            args.force_new_rm,
            args.force_new_draft,
            args.update_existing,
            args.send_now,
        )
    except Exception as exc:
        print(f"VALIDATION_ERROR:\n{exc}", file=sys.stderr)
        sys.exit(1)

    print(f"Validated {len(config['slots'])} slot(s) for account {config['account']}:")
    for s in config["slots"]:
        mode = f"立即傳送（{s['sendNowReason']}）" if s["sendNow"] else "預約傳送"
        print(f"  - {s['scheduleDate']} {s['scheduleTime']} | {mode} | {s['filename']} | title={s['title']}")
        print(f"    A1: {s['labelA']} -> {s['urlA']}")
        print(f"    A2: {s['labelB']} -> {s['urlB']}")
        print(f"    A3: {s['labelC']} -> {s['urlC']}")

    if args.dry_run:
        print("DRY_RUN_OK")
        sys.exit(0)

    if not shutil.which("ego-browser"):
        print(
            "MISSING_EGO_BROWSER: 'ego-browser' CLI not found in PATH. "
            "Please install Ego Lite and the ego-browser skill/CLI first.",
            file=sys.stderr,
        )
        sys.exit(2)

    js_source = JS_TEMPLATE.replace("__CONFIG_JSON__", json.dumps(config, ensure_ascii=False))
    proc = subprocess.run(
        ["ego-browser", "nodejs"],
        input=js_source,
        text=True,
        capture_output=True,
    )

    if proc.stdout:
        print(proc.stdout.rstrip())
    if proc.stderr:
        print(proc.stderr.rstrip(), file=sys.stderr)

    combined_output = "\n".join(filter(None, [proc.stdout, proc.stderr]))
    result_payload = None
    for line in combined_output.splitlines():
        idx = line.find(RESULT_MARKER)
        if idx != -1:
            result_payload = json.loads(line[idx + len(RESULT_MARKER) :].strip())
            break

    if proc.returncode != 0 or result_payload is None:
        print(f"EGO_BROWSER_FAILED (exit={proc.returncode})", file=sys.stderr)
        sys.exit(proc.returncode or 1)

    status = result_payload.get("status")
    if status == "NEEDS_LOGIN":
        print(
            f"\nNEEDS_LOGIN: Please log in to LINE Official Account Manager in Ego Lite "
            f"(TaskSpace {result_payload.get('taskSpaceId')}), then re-run with "
            f"--space-id {result_payload.get('taskSpaceId')}",
            file=sys.stderr,
        )
        sys.exit(3)

    if status != "OK":
        print(f"UNEXPECTED_STATUS: {result_payload}", file=sys.stderr)
        sys.exit(1)

    print("\nSummary:")
    for r in result_payload.get("results", []):
        reused = " (reused)" if r.get("richMessageReused") else ""
        replaced = (
            f" | priorDraft={r.get('replacedDraftId')}"
            if r.get("replacedDraftId")
            else ""
        )
        mode = "立即傳送" if r.get("sendNow") else "預約傳送"
        print(
            f"  [{r['status']}] {r['scheduleDate']} {r['scheduleTime']} | {mode} | "
            f"RM={r.get('richMessageId')}{reused} | Draft={r.get('draftId')}{replaced} | {r.get('draftUrl')}"
        )
    if any(r.get("sendNow") for r in result_payload.get("results", [])):
        print(
            "\nSEND_NOW: 立即傳送草稿已存好（未送出）。請在後台核對後由人類手動按「傳送」。"
        )


if __name__ == "__main__":
    main()
