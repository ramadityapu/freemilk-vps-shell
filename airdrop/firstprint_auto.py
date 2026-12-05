#!/usr/bin/env python3
"""Firstprint daily: claim streak + two 50-pt Trending predictions.

No browser actions happen by default. Add --execute only after reviewing the
markets and accepting that the script will submit two Down predictions.
Run on the VPS with the logged-in Chromium profile and CDP on port 9222.
"""
import argparse
import re
from playwright.sync_api import sync_playwright

CDP = "http://127.0.0.1:9222"
BASE = "https://firstprint.fun/app"
PTS = 50
OUTCOME = "Down"


def trending_markets(pg):
    return pg.evaluate("""() => [...document.querySelectorAll('section.feat')]
        .map(s => ({
            name: (s.querySelector('h2') || {}).innerText?.trim() || '',
            href: s.getAttribute('data-feat-href') || ''
        }))
        .filter(m => m.name && m.href)""")


def click_center(pg, locator):
    locator.scroll_into_view_if_needed()
    box = locator.bounding_box()
    if not box or box["width"] <= 0 or box["height"] <= 0:
        return False
    pg.mouse.click(box["x"] + box["width"] / 2,
                   box["y"] + box["height"] / 2)
    return True


def claim_streak(pg):
    pg.goto(BASE + "/", wait_until="domcontentloaded", timeout=60000)
    pg.wait_for_timeout(5000)
    pg.evaluate("""() => {
        const backdrop = document.querySelector('.modal-backdrop, #modal-root .backdrop');
        if (backdrop) backdrop.remove();
    }""")
    button = pg.evaluate("""() => {
        const buttons = [...document.querySelectorAll('button')];
        const e = buttons.find(b => b.getAttribute('data-action') === 'claim') ||
          buttons.find(b => /claim/i.test(b.innerText || '') &&
            /streak|\\+200|daily/i.test((b.getAttribute('aria-label') || '') + ' ' + (b.innerText || '')));
        if (!e || e.disabled) return null;
        e.scrollIntoView({block: 'center'});
        const r = e.getBoundingClientRect();
        return {x: r.x + r.width / 2, y: r.y + r.height / 2};
    }""")
    if not button:
        print("STREAK: no visible claim button; skipped (may already be claimed)")
        return False
    pg.mouse.click(button["x"], button["y"])
    pg.wait_for_timeout(3000)
    print("STREAK: claim button clicked; verify the streak status in the app")
    return True


def stake_input(pg):
    fields = pg.locator("input[type='text']:visible")
    for i in range(fields.count()):
        field = fields.nth(i)
        placeholder = (field.get_attribute("placeholder") or "").strip().lower()
        if "search" not in placeholder:
            return field
    return None


def predict(pg, market, outcome):
    name = market["name"]
    href = market["href"]
    url = f"{BASE}/{href.lstrip('/')}"
    pg.goto(url, wait_until="domcontentloaded", timeout=60000)
    pg.wait_for_timeout(6000)

    rung = None
    rungs = pg.locator(".rung")
    for i in range(rungs.count()):
        candidate = rungs.nth(i)
        label = candidate.inner_text().strip().splitlines()[0].strip()
        if label.casefold() == outcome.casefold():
            rung = candidate
            break
    if rung is None or not click_center(pg, rung):
        print(f"PREDICT {name}: outcome {outcome} not selectable")
        return False

    try:
        pg.wait_for_function("""() => [...document.querySelectorAll('input[type="text"]')]
            .some(i => i.getClientRects().length && !/search/i.test(i.placeholder || ''))""",
            timeout=10000)
    except Exception:
        print(f"PREDICT {name}: stake input did not appear after selecting {outcome}")
        return False

    field = stake_input(pg)
    if field is None:
        print(f"PREDICT {name}: visible stake input not found")
        return False
    field.fill(str(PTS))
    if field.input_value().strip() != str(PTS):
        print(f"PREDICT {name}: stake amount was not accepted")
        return False

    submit = pg.get_by_role(
        "button",
        name=re.compile(rf"Predict\s+{re.escape(outcome)}\s+for\s+{PTS}\s*pts", re.I),
    ).last
    if submit.count() == 0:
        print(f"PREDICT {name}: submit button not found")
        return False
    if not click_center(pg, submit):
        print(f"PREDICT {name}: submit button is not visible")
        return False
    pg.wait_for_timeout(2500)
    print(f"PREDICT {name} {outcome} {PTS} pts: submit clicked; verify in the app")
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true",
                        help="claim the streak and submit two 50-pt Down predictions")
    args = parser.parse_args()
    if not args.execute:
        print("DRY RUN: no browser opened and no actions submitted.")
        print(f"Planned: streak claim, then two {PTS}-pt {OUTCOME} predictions on the first two Trending markets.")
        print("Review the script and add --execute to perform these actions.")
        return

    with sync_playwright() as p:
        browser = p.chromium.connect_over_cdp(CDP)
        context = browser.contexts[0]
        page = context.new_page()
        claim_streak(page)
        page.goto(BASE + "/", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(5000)
        markets = trending_markets(page)[:2]
        print("TRENDING:", [market["name"] for market in markets])
        if len(markets) < 2:
            print("SELESAI: fewer than two Trending markets were found")
            return
        clicked = 0
        for market in markets:
            try:
                clicked += bool(predict(page, market, OUTCOME))
            except Exception as exc:
                print(f"PREDICT {market['name']} ERR: {str(exc)[:160]}")
        print(f"SELESAI: {clicked} prediction submit button(s) clicked; verify status in Firstprint")


if __name__ == "__main__":
    main()
