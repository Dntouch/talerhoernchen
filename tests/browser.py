"""Headless offline regression test. The browser only talks to localhost."""

import os
import logging
import sys
import tempfile
import threading
import time
from pathlib import Path
from unittest.mock import patch

from playwright.sync_api import sync_playwright
from waitress import create_server
from werkzeug.middleware.dispatcher import DispatcherMiddleware
from werkzeug.exceptions import NotFound

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "talerhoernchen"))
from app import create_app
from test_dkb_csv import ORIGINAL, BUY, INCOME, NOW
from test_vault import legacy, OLD, NEW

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
            "income",
        ]:
            if tab == "rules":
                click(page, "go", "rules")
            elif tab in ("top", "forecast", "income"):
                click(page, "go", "home")
                click(page, "go", tab)
            else:
                click(page, "go", tab)
            assert not page.locator("#toast").is_visible(), page.locator("#toast").text_content()
            capture(page, f"{tab}-{width}")
            if tab == "home":
                assert page.locator(".metric strong").all_inner_texts() == [
                    "910 €",
                    "5.500 €",
                    "370 €",
                    "620 €",
                ]
                assert "08:15" in page.locator(".balanceTile").inner_text()
                click(page, "balances")
                assert page.locator(".balanceList .today").count() == 1
                assert page.locator(".balanceList .aging").count() == 1
                assert page.locator(".balanceList .old").count() == 1
                assert "8.475" in page.locator(".totalAll").inner_text()
                capture(page, f"balances-{width}")
                click(page, "close")
                click(page, "bonusReview")
                assert page.locator("#bonusReview [name=kind]").input_value() == "christmas"
                assert "5.182" in page.locator("#bonusBase").inner_text()
                capture(page, f"bonus-{width}")
                click(page, "changeBonus")
                page.fill("#bonusAmount input", "700")
                assert "5.232" in page.locator("#bonusBase").inner_text()
                page.select_option("#bonusReview [name=kind]", "raise")
                assert page.locator("#bonusRaise [name=income]").input_value() == "6450,00"
                click(page, "close")
    page.set_viewport_size({"width": 1440, "height": 1150})
    click(page, "go", "home")
    capture(page, "desktop")
    click(page, "go", "income")
    capture(page, "income-desktop")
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
    click(page, "go", "income")
    page.wait_for_selector(".raiseCard:has-text('5.182')")
    click(page, "bonusReview")
    page.click("#bonusReview button[type=submit]")
    page.wait_for_selector(".bonusCard", state="detached")
    page.wait_for_selector(".incomeDetails [data-act=bookingEdit]:has-text('Weihnachtsgeld')")
    click(page, "go", "home")
    assert "910" in page.locator(".balanceTile").inner_text()
    click(page, "go", "forecast")
    click(page, "horizon", "365")
    page.wait_for_selector(".seasonal:has-text('750')")
    click(page, "go", "home")
    click(page, "go", "income")
    click(page, "incomeSpan", "12")
    assert page.locator(".incomeColumn").count() == 12
    click(page, "raiseReview")
    assert page.locator("#raiseReview [name=income]").input_value() == "5700,00"
    page.click("#raiseReview button[type=submit]")
    page.wait_for_selector(".raiseCard", state="detached")
    page.wait_for_selector(".incomeDetails:has-text('5.700')")
    click(page, "editIncome")
    page.check("#sourceEdit [name=custom]")
    page.fill("#sourceEdit [name=expected]", "5100")
    page.click("#sourceEdit button[type=submit]")
    page.wait_for_selector(".incomeSource:has-text('5.100')")
    page.locator(".incomeDetails [data-act=bookingEdit]:has-text('Gehalt')").first.click()
    assert page.locator("#edit [name=incomeExtraKind]").input_value() == "christmas"
    page.select_option("#edit [name=incomeExtraKind]", "special")
    page.fill("#edit [name=incomeExtra]", "100,00")
    page.click("#edit button[type=submit]")
    page.wait_for_selector(".incomeDetails :text('Sonderanteil aus Gehalt')")
    click(page, "go", "budget")
    click(page, "incomeSuggestion")
    assert page.locator("#budget [name=income]").input_value() == "5618,00"
    click(page, "go", "income")
    page.locator(".incomeDetails [data-act=bookingEdit]:has-text('Kindergeld')").first.click()
    page.select_option("#edit [name=incomeKind]", "refund")
    page.click("#edit button[type=submit]")
    page.wait_for_selector(".incomeDivider:has-text('Erstattungen')")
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
    assert not page.locator('[data-act="backup"]').count()
    time.sleep(1.05)
    # Even if the first state request fails, an authenticated session can back up and retry.
    page.route(
        "**/offline/api/state",
        lambda r: r.fulfill(status=400, json={"error": "Bitte die Eingaben prüfen."}),
        times=1,
    )
    page.fill("[name=password]", password)
    page.click("#unlock button[type=submit]")
    page.wait_for_selector("h1:has-text('Tresor entsperrt')")
    assert not page.locator("#toast").is_visible()
    assert not page.locator("#unlock").count()
    assert "EDEKA" not in page.content()
    assert page.locator('[data-act="lock"]').is_visible()
    capture(page, "overview-error")
    with page.expect_download() as downloaded:
        click(page, "backup")
    assert downloaded.value.path().read_bytes().startswith(b"Talerhoernchen")
    click(page, "retryOverview")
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


def test_csv_history(page, url):
    page.goto(url + "history/")
    page.set_viewport_size({"width": 390, "height": 844})
    password = "Historischer Testexport"
    for field in ("password", "again"):
        page.fill("#unlock [name=" + field + "]", password)
    page.click("#unlock button[type=submit]")
    click(page, "csv")
    raw = ORIGINAL.replace(b"2026", b"2025").replace(b".12.26", b".12.25")
    raw = raw.replace(b"Gehalt;Eingang", b"Abrechnung;SALA")
    page.set_input_files(
        "#csvFile input[type=file]", {"name": "historie.csv", "mimeType": "text/csv", "buffer": raw}
    )
    page.click("#csvFile button[type=submit]")
    page.wait_for_selector("#csvReview .amber:has-text('22.12.2025')")
    page.click("#csvReview button[type=submit]")
    click(page, "step", "4")
    assert "18.12.2025 bis 22.12.2025" in page.locator("#app").inner_text()
    click(page, "exitSetup")
    click(page, "go", "entries")
    assert page.locator("[name=range]").input_value() == "all"
    assert "2 Buchungen · 18.12.2025 – 22.12.2025" in page.locator("#bookings").inner_text()
    assert "22.12.2025" in page.locator(".booking").first.inner_text()
    capture(page, "entries-history")
    page.select_option("[name=range]", "month")
    page.wait_for_selector("#bookings:has-text('Dezember 2026')")
    assert page.locator(".booking").count() == 0
    page.fill("#query", "Gehalt")
    assert "1 Buchung · 18.12.2025" in page.locator("#bookings .empty").inner_text()
    capture(page, "empty-month")
    click(page, "allMonths")
    assert page.locator("#query").input_value() == "Gehalt"
    assert page.locator(".booking .tag").inner_text() == "Gehalt"
    click(page, "go", "home")
    click(page, "go", "income")
    page.wait_for_selector(".incomeHint:has-text('Letztes erkanntes Gehalt am 18.12.2025')")
    assert not page.locator(".incomeSource").count()
    capture(page, "salary-history")
    click(page, "showEntries", "salary")
    assert page.locator("[name=type]").input_value() == "salary"
    assert page.locator("#query").input_value() == ""
    assert page.locator(".booking").count() == 1
    click(page, "lock")
    page.wait_for_selector("#unlock")
    # Session throttling applies to the second unlock as well.
    time.sleep(1.05)
    page.fill("#unlock [name=password]", password)
    page.click("#unlock button[type=submit]")
    click(page, "go", "entries")
    assert page.locator("[name=range]").input_value() == "all"
    assert page.locator(".booking").count() == 2
    click(page, "sync")
    page.locator("#dialog .row[data-act=csv]").first.click()
    current = ORIGINAL + b"".join(INCOME.replace(".12.26", f".{m}.26").encode() for m in (10, 11))
    page.set_input_files(
        "#csvFile input[type=file]", {"name": "aktuell.csv", "mimeType": "text/csv", "buffer": current}
    )
    page.click("#csvFile button[type=submit]")
    page.wait_for_selector("#csvReview")
    assert not page.locator("#csvReview .amber").count()
    page.click("#csvReview button[type=submit]")
    page.wait_for_selector("#bookings:has-text('6 Buchungen')")
    assert page.locator("[name=account] option").count() == 2  # one account plus "Alle Konten"
    page.select_option("[name=range]", "month")
    assert page.locator(".booking").count() == 2
    click(page, "go", "home")
    click(page, "go", "income")
    page.wait_for_selector(".incomeSource:has-text('Gehalt')")
    assert not page.locator("[data-act=showEntries][data-key=salary]").count()
    click(page, "lock")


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
    assert "23.12.2026" in page.locator(".balanceTile").inner_text()
    assert "Aktualisiert am" in page.locator(".balanceTile").inner_text()
    click(page, "balances")
    assert "CSV · Aktualisiert" in page.locator(".balanceList").inner_text()
    click(page, "close")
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
    zero = INCOME.replace("Gehalt", "Abschluss").replace("1.800,00", "0,00")
    select_file(
        ORIGINAL.replace(b"23.12.2026", b"24.12.2026")
        + BUY.replace("22.12", "24.12").encode()
        + zero.encode()
    )
    assert page.locator(".csvCounts b").all_inner_texts() == ["2", "2", "1"]
    assert page.locator("#csvReview [name=mode]").input_value() == "file"
    page.select_option("#csvReview [name=mode]", value="manual")
    page.fill("#csvBalance input", "1.999,01")
    page.click("#csvReview button[type=submit]")
    page.wait_for_selector("#bookings:has-text('4 Buchungen')")
    assert page.locator('button.booking:has-text("Abschluss")').count() == 1
    click(page, "go", "settings")
    page.wait_for_selector('button.row:has-text("1.999,01")')
    click(page, "csv")
    assert page.locator("#csvFile [name=bank] option").count() == 11
    page.select_option("#csvFile [name=bank]", value="ing")
    page.select_option("#csvFile [name=target]", value="new")
    select_file(
        (
            "Buchung;Valuta;Auftraggeber/Empfänger;Buchungstext;Verwendungszweck;Saldo;Währung;Betrag;Währung\n"
            "01.01.2025;01.01.2025;Blumenladen;Einkauf;Tulpen;150,00;EUR;-12,34;EUR"
        ).encode()
    )
    page.fill("#csvBalance input", "150,00")
    page.click("#csvReview button[type=submit]")
    click(page, "go", "settings")
    page.locator('button.row:has-text("ING-Girokonto")').click()
    page.locator('#account [data-act="csv"]').click()
    assert page.locator("#csvFile [name=bank]").input_value() == "ing"
    click(page, "close")
    # Import unmarked combined pay, leave the original balance untouched and
    # confirm a correction. Check the encrypted data after a full lock/unlock.
    click(page, "csv")
    page.select_option("#csvFile [name=target]", label="ING-Girokonto")
    select_file(
        (
            "Buchung;Valuta;Auftraggeber/Empfänger;Buchungstext;Verwendungszweck;Saldo;Währung;Betrag;Währung\n"
            + "".join(
                f"05.{m}.2026;05.{m}.2026;Studio;Eingang;Gehalt;;EUR;{pay},00;EUR\n"
                for m, pay in [(9, 3000), (10, 3000), (11, 3000), (12, 3900)]
            )
        ).encode()
    )
    assert page.locator("#csvReview [name=mode]").input_value() == "keep"
    page.click("#csvReview button[type=submit]")
    page.wait_for_selector("#dialog", state="hidden")
    click(page, "go", "home")
    if page.locator("[data-act=today]").count():
        click(page, "today")
    page.wait_for_selector(".balanceTile:has-text('Ältester Stand')")
    assert "2.149,01" in page.locator(".balanceTile").inner_text()
    click(page, "bonusReview")
    click(page, "changeBonus")
    page.fill("#bonusAmount input", "850,50")
    page.select_option("#bonusReview [name=kind]", "bonus")
    page.click("#bonusReview button[type=submit]")
    page.wait_for_selector("#dialog", state="hidden")
    click(page, "lock")
    page.wait_for_selector("#unlock")
    assert "REWE" not in page.content()
    page.fill("#unlock [name=password]", "CSV Test mit Umlauten äöü")
    page.click("#unlock button[type=submit]")
    page.wait_for_selector(".balanceTile:has-text('2.149,01')")
    assert not page.locator("[data-act=bonusReview]").count()
    click(page, "go", "entries")
    page.select_option("[name=range]", "all")
    assert page.locator('button.booking:has-text("Abschluss")').count() == 1
    page.locator('button.booking:has-text("Studio"):has-text("3.900")').first.click()
    assert page.locator("#edit [name=incomeExtraKind]").input_value() == "bonus"
    assert page.locator("#edit [name=incomeExtra]").input_value() == "850,50"
    click(page, "close")
    click(page, "lock")
    page.wait_for_selector("#unlock")


def test_security(page, url):
    page.goto(url + "legacy/")
    page.wait_for_selector("h1:has-text('Tresor öffnen')")
    assert not page.locator('#unlock [name=again], [data-act="demo"]').count()
    page.fill("#unlock [name=password]", OLD)
    page.click("#unlock button[type=submit]")
    click(page, "exitSetup")
    click(page, "go", "settings")
    click(page, "security")
    page.wait_for_selector("#security:has-text('Format 2 ist verfügbar')")
    capture(page, "security")
    with page.expect_download() as downloaded:
        click(page, "backup")
    assert downloaded.value.path().read_bytes().startswith(b"Talerhoernchen\x01")
    page.set_viewport_size({"width": 390, "height": 840})
    capture(page, "security-mobile")
    page.select_option("#security [name=fileAction]", value="replace")
    with page.expect_download() as downloaded:
        page.click("#makeKey")
    keyfile = {
        "name": "Key.talerkey",
        "mimeType": "application/octet-stream",
        "buffer": downloaded.value.path().read_bytes(),
    }
    page.set_input_files("#newKey input", keyfile)
    page.check("#security [name=change]")
    page.fill("#security [name=newPassword]", NEW)
    page.fill("#security [name=again]", NEW)
    page.wait_for_selector("#pwLabel:has-text('Lokale Schätzung')", state="visible")
    page.wait_for_selector("#pwMeter:not([value='0'])")
    page.fill("#security [name=password]", OLD)
    # Vault rotation shares the one-second throttle with the preceding unlock.
    time.sleep(1.05)
    page.click("#security button[type=submit]")
    page.wait_for_selector("#unlock [name=keyfile]")
    page.reload()
    page.fill("#unlock [name=password]", NEW)
    page.set_input_files("#unlock [name=keyfile]", keyfile)
    page.click("#unlock button[type=submit]")
    page.wait_for_selector('.forecast:has-text("123,45")')
    assert "Stand unbekannt" in page.locator(".balanceTile").inner_text()
    click(page, "lock")


def test_bank_steps(page, url):
    # The backend remains offline. Simulate only the browser conversation.
    def show_bank_ui(route):
        response = route.fetch()
        route.fulfill(response=response, json={**response.json(), "fints": True})

    page.route("**/csv/api/info", show_bank_ui)
    responses = iter(
        [
            dict(stage="method", choices={"900": "TAN-Test", "901": "App"}),
            dict(stage="tan", challenge="<b>Testfreigabe</b>"),
            dict(stage="selection", accounts=["DEMO1234"]),
            dict(stage="done", count=0),
        ]
    )
    page.route("**/csv/api/status", lambda r: r.fulfill(json=next(responses)))
    replies = []

    def answer(route):
        replies.append(route.request.post_data_json)
        route.fulfill(json={"ok": True})

    page.route("**/csv/api/sync", answer)
    page.route("**/csv/api/select", answer)
    page.goto(url + "csv/")
    page.fill("#unlock [name=password]", "CSV Test mit Umlauten äöü")
    page.click("#unlock button[type=submit]")
    click(page, "sync")
    click(page, "bankSync")
    page.fill("#sync [name=pin]", "test")
    page.select_option("#sync [name=bank]", "sparkasse")
    assert not page.locator("#sync [name=pin]").input_value()
    assert page.locator("#sync button[type=submit]").is_disabled()
    page.select_option("#sync [name=route]", "10050000")
    assert page.locator("#sync [name=blz]").input_value() == "10050000"
    assert "banking-be3." in page.locator("#bankUrl").inner_text()
    capture(page, "fints-mobile")
    for key in ["login", "pin", "product"]:
        page.fill("#sync [name=" + key + "]", "test")
    page.click("#sync button[type=submit]")
    page.select_option("#bankStep [name=method]", "901")
    page.click("#bankStep button[type=submit]")
    page.fill("#bankStep [name=tan]", "123456")
    assert "<b>Testfreigabe</b>" in page.locator("#bankStep").inner_text()
    page.click("#bankStep button[type=submit]")
    page.select_option("#selectAccounts select", "budget")
    page.click("#selectAccounts button[type=submit]")
    page.wait_for_selector("#dialog", state="hidden")
    assert replies[0]["bank"] == "sparkasse"
    assert replies[1:] == [{"method": "901"}, {"tan": "123456"}, {"selected": {"DEMO1234": "budget"}}]
    click(page, "lock")


if __name__ == "__main__":
    with (
        tempfile.TemporaryDirectory() as folder,
        sync_playwright() as pw,
        patch("ledger.today", return_value=NOW),
    ):
        csv_root = Path(folder) / "csv"
        csv_root.mkdir()
        history_root = Path(folder) / "history"
        history_root.mkdir()
        old_root = Path(folder) / "legacy"
        old_root.mkdir()
        legacy(old_root / "konto.vault")
        # Simulate a Home Assistant update with the demo setting back at its default.
        installed = create_app(old_root, demo=True)

        def ingress(environ, start_response):
            return installed(dict(environ, REMOTE_ADDR="172.30.32.2"), start_response)

        app = DispatcherMiddleware(
            NotFound(),
            {
                "/demo": create_app(folder, True, True),
                "/offline": create_app(folder, False, True),
                "/csv": create_app(csv_root, False, True),
                "/history": create_app(history_root, False, True),
                "/legacy": ingress,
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
            test_csv_history(page, url)
            test_csv(page, url)
            test_security(page, url)
            test_bank_steps(page, url)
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
