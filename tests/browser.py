"""Headless offline regression test. The browser only talks to localhost."""

import os
import logging
import sys
import tempfile
import threading
import time
from pathlib import Path

from playwright.sync_api import sync_playwright
from waitress import create_server
from werkzeug.middleware.dispatcher import DispatcherMiddleware
from werkzeug.exceptions import NotFound

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "talerhoernchen"))
from app import create_app
from test_dkb_csv import ORIGINAL, BUY

logging.getLogger("waitress.queue").setLevel(logging.ERROR)
screens = os.environ.get("SCREENSHOTS")


def capture(page, name):
    page.evaluate("document.fonts.ready")
    icons = page.evaluate(
        """[...document.querySelectorAll('use')].filter(u=>!document.querySelector(u.getAttribute('href'))).map(u=>u.getAttribute('href'))"""
    )
    assert not icons, (name, icons)
    if screens:
        page.wait_for_timeout(120)
        page.screenshot(path=f"{screens}/{name}.png", full_page=False)
    overflow = page.evaluate("document.documentElement.scrollWidth - window.innerWidth")
    assert overflow <= 1, (name, overflow)


def click(page, action, key=None):
    target = f'[data-act="{action}"]'
    if key is not None:
        target += f'[data-key="{key}"]'
    page.locator(target).first.click()


def test_views(page, url):
    page.goto(url + "demo/")
    page.wait_for_selector(".forecast")
    for width in [1380, 390, 320, 900]:
        page.set_viewport_size({"width": width, "height": 940})
        for tab in [
            "home",
            "budget",
            "fixed",
            "saving",
            "entries",
            "settings",
            "rules",
            "top",
            "forecast",
        ]:
            if tab == "rules":
                click(page, "go", "rules")
            elif tab in ("top", "forecast"):
                click(page, "go", "home")
                click(page, "go", tab)
            else:
                click(page, "go", tab)
            assert not page.locator("#toast").is_visible(), page.locator("#toast").text_content()
            capture(page, f"{tab}-{width}")
    page.set_viewport_size({"width": 1440, "height": 1000})
    click(page, "go", "home")
    capture(page, "desktop")
    click(page, "go", "settings")
    click(page, "go", "rules")
    page.locator('#merchantRows button:has-text("REWE")').first.click()
    capture(page, "desktop-rules")
    click(page, "go", "home")
    page.set_viewport_size({"width": 390, "height": 820})
    capture(page, "mobile")
    click(page, "go", "settings")
    click(page, "go", "rules")
    if page.locator("#editor").is_visible():
        page.locator("#editor [data-act=pickMerchant]").click()
    page.locator("#ruleSearch").fill("REWE")
    page.locator("#merchantRows button").first.click()
    click(page, "preview")
    page.wait_for_selector("#preview b")
    capture(page, "rule-form")
    page.select_option("#rule [name=category]", label="Drogerie")
    page.click("#rule button[type=submit]")
    page.wait_for_selector('#rule [value="Drogerie"][selected]', state="attached")
    click(page, "go", "entries")
    page.locator("#query").fill("REWE")
    page.wait_for_selector(".booking .tag:text('Drogerie')")
    click(page, "bookingEdit")
    page.select_option("#edit [name=cat]", value="Einkäufe")
    page.click("#edit button[type=submit]")
    page.wait_for_selector(".booking .tag:text('Einkäufe')")
    click(page, "go", "saving")
    click(page, "goSavings", "goal")
    page.wait_for_timeout(220)
    capture(page, "goals")
    page.locator(".savingGroup.picked [data-act=goalDetail]").first.click()
    click(page, "move")
    page.fill("#movement [name=amount]", "7,50")
    page.click("#movement button[type=submit]")
    page.wait_for_selector('.savingGroup.picked:has-text("1.507,50")')
    click(page, "goSavings", "stats")
    page.select_option("#historyLength", value="36")
    assert page.locator(".column").count() == 36
    capture(page, "stats")
    click(page, "go", "fixed")
    page.locator("[data-act=approveSeries]").first.click()
    page.wait_for_selector("text=Keine offenen Vorschläge.")
    click(page, "go", "home")
    click(page, "go", "top")
    page.locator("[name=fixed]").select_option("off")
    assert page.locator(".rank").first.locator("b").first.inner_text() == "REWE"
    click(page, "demo")
    click(page, "walk")
    for n in range(1, 6):
        capture(page, f"step{n}")
        if n == 4:
            click(page, "reserveFrom")
            assert page.locator("#goal [name=target]").input_value() == "45,00"
            page.click("#goal button[type=submit]")
            page.wait_for_selector("#goal", state="hidden")
        if n < 5:
            click(page, "step", str(n + 1))
    page.click("#budget button[type=submit]")
    page.wait_for_selector(".forecast")
    click(page, "go", "entries")
    click(page, "csv")
    page.wait_for_selector("#dialog:has-text('persönlichen Tresor')")
    assert not page.locator("input[type=file]").count()
    click(page, "close")


def test_offline(page, url):
    page.goto(url + "offline/")
    password = "Beispiel mit Umlauten ö 27!"
    page.fill("[name=password]", password)
    page.fill("[name=again]", password)
    page.click("#unlock button[type=submit]")
    click(page, "account")
    page.fill("[name=balance]", "2.000,00")
    page.click("#account button[type=submit]")
    page.wait_for_selector('[data-act=step][data-key="4"]')
    click(page, "exitSetup")
    click(page, "newBooking")
    page.fill("#new [name=name]", "EDEKA <test>")
    page.fill("#new [name=amount]", "13,75")
    page.click("#new button[type=submit]")
    page.wait_for_selector('.forecast:has-text("1.986,25")')
    click(page, "lock")
    page.wait_for_selector("#unlock")
    assert "EDEKA" not in page.content()
    time.sleep(1.05)
    page.fill("[name=password]", "Falsches Passwort")
    page.click("#unlock button[type=submit]")
    page.wait_for_selector('#toast:has-text("Passwort falsch")')
    time.sleep(1.05)
    page.fill("[name=password]", password)
    page.click("#unlock button[type=submit]")
    page.wait_for_selector('.forecast:has-text("1.986,25")')
    click(page, "go", "entries")
    assert page.locator(".booking .tag").inner_text() == "Lebensmittel"
    click(page, "go", "saving")
    click(page, "goalAdd", "reserve")
    page.fill("#goal [name=name]", "Kfz-Versicherung")
    page.fill("#goal [name=target]", "720")
    page.fill("#goal [name=due]", "2027-07-01")
    page.click("#goal button[type=submit]")
    page.wait_for_selector('.savingGroup.picked:has-text("Kfz-Versicherung")')
    click(page, "goSavings", "plan")
    click(page, "goalAdd", "plan")
    page.fill("#goal [name=name]", "Sparen Lea")
    page.fill("#goal [name=rate]", "100")
    page.select_option("#goal [name=account]", value="external")
    page.click("#goal button[type=submit]")
    page.wait_for_selector('.savingGroup.picked:has-text("Sparen Lea")')
    page.locator(".savingGroup.picked [data-act=goalDetail]").first.click()
    page.wait_for_selector('#dialog:has-text("Externes Konto")')


def test_csv(page, url):
    page.goto(url + "csv/")
    page.set_viewport_size({"width": 390, "height": 844})
    for field in ("password", "again"):
        page.fill("#unlock [name=" + field + "]", "CSV Test mit Umlauten äöü")
    page.click("#unlock button[type=submit]")

    def select_file(data):
        page.set_input_files(
            "#csvFile input[type=file]", {"name": "test.csv", "mimeType": "text/csv", "buffer": data}
        )
        page.click("#csvFile button[type=submit]")
        page.wait_for_selector("#csvReview")

    click(page, "csv")
    select_file(ORIGINAL)
    assert page.locator(".csvCounts b").all_inner_texts() == ["2", "0", "1"]
    assert page.locator("#csvReview [name=mode]").input_value() == "file"
    capture(page, "csv-mobile")
    page.set_viewport_size({"width": 320, "height": 740})
    page.click("#csvReview summary")
    assert page.locator("#csvReview .row").count() == 2
    capture(page, "csv-320")
    page.set_viewport_size({"width": 1380, "height": 970})
    capture(page, "csv-desktop")
    page.click("#csvReview button[type=submit]")
    page.wait_for_selector('[data-act=step][data-key="4"]')
    click(page, "exitSetup")
    page.wait_for_selector('.forecast:has-text("2.035,71")')
    click(page, "sync")
    page.wait_for_selector("#dialog:has-text('Letzter CSV-Import')")
    capture(page, "csv-update")
    page.locator("#dialog .row[data-act=csv]").first.click()
    assert page.locator("#csvFile [name=target]").input_value()
    select_file(ORIGINAL)
    assert page.locator(".csvCounts b").all_inner_texts() == ["0", "2", "1"]
    page.click("#csvReview button[type=submit]")
    click(page, "go", "entries")
    click(page, "csv")
    select_file(ORIGINAL.replace(b"23.12.2026", b"24.12.2026") + BUY.replace("22.12", "24.12").encode())
    assert page.locator(".csvCounts b").all_inner_texts() == ["1", "2", "1"]
    assert page.locator("#csvReview [name=mode]").input_value() == "file"
    page.select_option("#csvReview [name=mode]", value="manual")
    page.fill("#csvBalance input", "1.999,01")
    page.click("#csvReview button[type=submit]")
    page.wait_for_selector("#bookings:has-text('3 Buchungen')")
    click(page, "go", "settings")
    page.wait_for_selector('button.row:has-text("1.999,01")')
    click(page, "lock")
    page.wait_for_selector("#unlock")
    assert "REWE" not in page.content()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder, sync_playwright() as pw:
        csv_root = Path(folder) / "csv"
        csv_root.mkdir()
        app = DispatcherMiddleware(
            NotFound(),
            {
                "/demo": create_app(folder, True, True),
                "/offline": create_app(folder, False, True),
                "/csv": create_app(csv_root, False, True),
            },
        )
        server = create_server(app, host="127.0.0.1", port=0)
        threading.Thread(target=server.run, daemon=True).start()
        url = f"http://127.0.0.1:{server.effective_port}/"
        browser = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM") or None)
        page = browser.new_page(locale="de-DE")
        page.set_default_timeout(5000)
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("response", lambda r: errors.append(r.url) if r.status == 404 else None)
        page.on(
            "console",
            lambda e: errors.append(e.text)
            if e.type == "error" and "status of 400" not in e.text
            else None,
        )
        page.route("**/*", lambda r: r.continue_() if r.request.url.startswith(url) else r.abort())
        try:
            test_views(page, url)
            test_offline(page, url)
            test_csv(page, url)
            assert not errors, errors
            print("Browser OK")
        except Exception:
            print(errors[:5])
            print(page.locator("body").inner_text()[:750])
            capture(page, "failure")
            raise
        finally:
            browser.close()
            server.close()
