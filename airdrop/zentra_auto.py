#!/usr/bin/env python3
"""Zentra quest harian: klik "Open link" tiap task (social X cukup klik → auto done),
lalu klik Claim XP / Verify yang aktif. Task on-chain yang butuh transaksi ledger
akan tetap terbuka — wallet Canton tidak bisa dihubungkan di beta ("No Canton wallet
integration is configured for this environment yet").

Jalan di VPS lewat CDP (sesi Google tersimpan → login otomatis).
Pemakaian: xvfb-run -a /opt/airdrop/venv/bin/python /opt/airdrop/zentra_auto.py
"""
import time
from playwright.sync_api import sync_playwright

CDP = "http://127.0.0.1:9222"
URL = "https://app.zentraone.xyz/quests"


def quest_state(pg):
    """Daftar kartu quest: judul, status, tombol yang tersedia."""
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
    """Klik tombol `label` pada kartu `title` (mouse asli di bbox + offset iframe)."""
    c = pg.evaluate("""([sym, label]) => {
      for (const el of document.querySelectorAll('article')) {
        const t = el.innerText || '';
        if (t.includes(sym) && t.includes(label)) {
          const b = [...el.querySelectorAll('button')].find(b =>
              b.innerText.trim() === label && !b.disabled);
          if (b) { const r = b.getBoundingClientRect();
                   return {x: r.x + r.width / 2, y: r.y + r.height / 2}; }
        }
      }
      return null;
    }""", [title, label])
    if not c:
        return False
    pg.mouse.click(c["x"], c["y"] + 8)  # +8 = offset iframe
    return True


def main():
    with sync_playwright() as p:
        b = p.chromium.connect_over_cdp(CDP)
        ctx = b.contexts[0]
        pg = ctx.new_page()
        pg.goto(URL, wait_until="domcontentloaded", timeout=60000)
        pg.wait_for_timeout(6000)

        for round_ in range(3):
            cards = quest_state(pg)
            open_cards = [c for c in cards if c["status"] == "Open" and c["btns"]]
            print(f"RONDE {round_ + 1}: {len(open_cards)} task terbuka")
            if not open_cards:
                break
            for c in open_cards:
                label = "Open link" if "Open link" in c["btns"] else c["btns"][0]
                if label == "Open link":
                    # klik Open link (target _blank → tab baru; tutup dan balik)
                    with ctx.expect_page() as pop:
                        ok = act(pg, c["title"], label)
                    if ok:
                        try:
                            newpg = pop.value
                            newpg.wait_for_load_state("domcontentloaded", timeout=20000)
                            newpg.wait_for_timeout(2000)
                            newpg.close()
                        except Exception:
                            pass
                    pg.wait_for_timeout(1500)
                else:
                    act(pg, c["title"], label)
                pg.wait_for_timeout(2000)
            pg.reload(wait_until="domcontentloaded")
            pg.wait_for_timeout(5000)

        # laporan akhir
        cards = quest_state(pg)
        done = [c["title"] for c in cards if c["status"] == "Completed"]
        todo = [c["title"] for c in cards if c["status"] == "Open"]
        t = pg.inner_text("body")
        import re
        xp = re.search(r"([\\d,]+)\\s*\\n?\\s*Total XP", t)
        prog = re.search(r"(\\d+ / \\d+) completed", t)
        print(f"XP: {xp.group(1) if xp else '?'} | progress: {prog.group(1) if prog else '?'}")
        print("SELESAI:", done)
        print("SISA:", todo)


if __name__ == "__main__":
    main()
