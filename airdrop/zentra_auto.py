#!/usr/bin/env python3
"""Zentra quest helper.

No browser actions happen by default. Add --execute to open task links and
click available Claim XP / Verify buttons. Ledger actions requiring a Canton
wallet are not automated by this script.
"""
import argparse
import re
from playwright.sync_api import sync_playwright

CDP = "http://127.0.0.1:9222"
URL = "https://app.zentraone.xyz/quests"


def quest_state(pg):
    return pg.evaluate("""() => {
      const out = [];
      for (const el of document.querySelectorAll('article')) {
        const lines = (el.innerText || '').split('\\n');
        if (lines.length < 3) continue;
        const title = lines[0];
        const status = lines[2];
        const btns = [...el.querySelectorAll('button')]
            .filter(b => !b.disabled)
            .map(b => b.innerText.trim())
            .filter(t => /^(Open link|Claim XP|Verify)$/.test(t));
        if (title && (status === 'Open' || status === 'Completed'))
            out.push({title: title.slice(0, 60), status, btns});
      }
      return out;
    }""")


def act(pg, title, label):
    """Return a mouse point for Open link, or JS-click inert Claim/Verify buttons."""
    result = pg.evaluate("""([sym, label]) => {
      for (const el of document.querySelectorAll('article')) {
        if (!(el.innerText || '').includes(sym)) continue;
        const b = [...el.querySelectorAll('button')].find(b =>
          b.innerText.trim() === label && !b.disabled);
        if (!b) continue;
        if (label === 'Open link') {
          b.scrollIntoView({block: 'center'});
          const r = b.getBoundingClientRect();
          return {x: r.x + r.width / 2, y: r.y + r.height / 2};
        }
        b.click();
        return {clicked: true};
      }
      return null;
    }""", [title, label])
    if not result:
        return False
    if "x" in result:
        pg.mouse.click(result["x"], result["y"])
    return True


def open_link_and_return(pg, context, title):
    before_pages = list(context.pages)
    before_url = pg.url
    if not act(pg, title, "Open link"):
        return False
    pg.wait_for_timeout(2500)
    new_pages = [candidate for candidate in context.pages if candidate not in before_pages]
    for page in new_pages:
        try:
            page.wait_for_load_state("domcontentloaded", timeout=8000)
        except Exception:
            pass
        try:
            page.close()
        except Exception:
            pass
    if pg.url != before_url:
        pg.goto(URL, wait_until="domcontentloaded", timeout=60000)
        pg.wait_for_timeout(2500)
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true",
                        help="open available quest links and click Claim XP / Verify")
    args = parser.parse_args()
    if not args.execute:
        print("DRY RUN: no browser opened and no quests changed.")
        print("Planned: process open quest cards with Open link, Claim XP, or Verify buttons.")
        print("Canton ledger transactions are not included.")
        print("Review the script and add --execute to perform these actions.")
        return

    with sync_playwright() as p:
        browser = p.chromium.connect_over_cdp(CDP)
        context = browser.contexts[0]
        page = context.new_page()
        page.goto(URL, wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(6000)

        for round_ in range(3):
            cards = quest_state(page)
            open_cards = [card for card in cards if card["status"] == "Open" and card["btns"]]
            print(f"RONDE {round_ + 1}: {len(open_cards)} task terbuka")
            if not open_cards:
                break
            for card in open_cards:
                label = "Open link" if "Open link" in card["btns"] else card["btns"][0]
                if label == "Open link":
                    ok = open_link_and_return(page, context, card["title"])
                else:
                    ok = act(page, card["title"], label)
                    page.wait_for_timeout(1800)
                if ok:
                    print(f"KLIK: {card['title']} — {label}")
            page.reload(wait_until="domcontentloaded")
            page.wait_for_timeout(4000)

        cards = quest_state(page)
        done = [card["title"] for card in cards if card["status"] == "Completed"]
        todo = [card["title"] for card in cards if card["status"] == "Open"]
        text = page.inner_text("body")
        xp = re.search(r"([\d,]+)\s*\n?\s*Total XP", text)
        progress = re.search(r"(\d+ / \d+) completed", text)
        print(f"XP: {xp.group(1) if xp else '?'} | progress: {progress.group(1) if progress else '?'}")
        print("SELESAI:", done)
        print("SISA:", todo)
        print("Status dibaca ulang dari halaman; task yang butuh transaksi Canton tetap belum dikerjakan.")


if __name__ == "__main__":
    main()
