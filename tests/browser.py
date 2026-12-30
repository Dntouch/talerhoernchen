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
import demo
import ledger
import reconciliation
from merchants import CATEGORIES, LOGOS
from test_dkb_csv import ORIGINAL, BUY, INCOME, LOAN, NOW
from test_saving_tips import household as tip_household
import test_ha_calendar as ha_fixture
from test_vault import legacy, OLD, NEW
from vault import Vault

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


def check_reserve_suggestion(page):
    click(page, "reserveFrom")
    rate = page.locator("#goal [name=rate]")
    auto = page.locator("#goal [name=autoRate]")
    estimate = page.locator("#rateEstimate")
    assert auto.is_checked() and rate.input_value() == "22,50"
    assert "2 Monate" in estimate.inner_text()
    capture(page, "reserve-suggestion")

    page.select_option("#goal [name=period]", "year")
    page.fill("#goal [name=due]", "2027-09-01")
    page.fill("#goal [name=target]", "660,69")
    assert "9 Monate" in estimate.inner_text() and rate.input_value() == "73,41"
    page.fill("#goal [name=opening]", "60,68")
    assert rate.input_value() == "66,67"
    rate.fill("70")
    page.fill("#goal [name=due]", "2027-06-01")
    assert not auto.is_checked() and rate.input_value() == "70"
    assert "100,01" in estimate.inner_text()
    auto.check()
    assert rate.input_value() == "100,01"
    page.fill("#goal [name=due]", "2026-12-01")
    assert rate.input_value() == "50,01"  # Next annual payment is in December 2027.
    page.select_option("#goal [name=period]", "quarter")
    assert rate.input_value() == "200,01"
    page.fill("#goal [name=due]", "2026-12-28")
    assert rate.input_value() == "600,01"
    page.fill("#goal [name=opening]", "660,69")
    assert rate.input_value() == "0,00" and "gedeckt" in estimate.inner_text()
    page.select_option("#goal [name=kind]", "plan")
    assert not estimate.is_visible()
    click(page, "close")


def savings_demo(folder):
    app = create_app(folder, True, True)
    data = ledger.empty()
    ledger.add_account(data, "Giro", "budget", 500000)
    ledger.add_account(data, "Tagesgeld", "reserve", 100000)
    data["setup"] = True
    data["budgets"]["2026-12"] = dict(income=100000, housing=80000, fixed=12500, limits={})
    app.extensions["active"].vault.data = data
    return app


def test_savings(page, url):
    page.goto(url + "savings/")
    page.set_viewport_size({"width": 1380, "height": 940})
    click(page, "go", "saving")
    rate = page.locator("#goal [name=rate]")
    auto = page.locator("#goal [name=autoRate]")
    due = page.locator("#goal [name=due]")
    click(page, "goalAdd", "goal")
    page.fill("#goal [name=name]", "Badarmaturen")
    page.fill("#goal [name=target]", "300")
    assert not auto.is_visible()
    due.fill("2027-03-31")
    assert auto.is_checked() and rate.input_value() == "100,00"
    assert "100 €" in page.locator("#goalPreview").inner_text()
    page.select_option("#goal [name=account]", "external")
    assert "150 €" in page.locator("#goalPreview").inner_text()
    capture(page, "goal-suggestion")
    page.fill("#goal [name=opening]", "60,01")
    assert rate.input_value() == "80,00"
    rate.fill("50")
    assert not auto.is_checked() and "89,99" in page.locator("#goalPreview.atRisk").inner_text()
    due.fill("2027-06-01")
    assert rate.input_value() == "50" and not page.locator("#goalPreview.atRisk").count()
    auto.check()
    assert rate.input_value() == "40,00"
    due.fill("2026-12-01")
    assert rate.input_value() == "239,99" and "vorbei" in page.locator("#goalPreview").inner_text()
    click(page, "close")

    for name in ("Rad", "Reise", "Garten"):
        click(page, "goalAdd", "goal")
        page.fill("#goal [name=name]", name)
        page.fill("#goal [name=target]", "100")
        due.fill("2027-04-01")
        assert auto.is_checked() and rate.input_value() == "25,00"
        assert not page.locator("#shareGrowth").is_visible()
        page.select_option("#goal [name=account]", label="Tagesgeld")
        assert page.locator("#goal [name=share]").is_checked()
        with page.expect_request("**/api/goal") as request:
            page.click("#goal button[type=submit]")
        assert request.value.post_data_json["rate"] == 0 and request.value.post_data_json["share"]
        page.wait_for_selector("#goal", state="hidden")

    click(page, "go", "settings")
    page.locator('[data-act=account]:has-text("Tagesgeld")').click()
    page.fill("#account [name=balance]", "1060")
    page.click("#account button[type=submit]")
    page.wait_for_selector("#account", state="hidden")
    page.set_viewport_size({"width": 390, "height": 900})
    click(page, "go", "saving")
    click(page, "goSavings", "goal")
    summary = page.locator(".goalAccount")
    assert "+60 € von +75 €" in summary.inner_text()
    assert "80,01" in summary.inner_text()
    assert page.locator(".savingGroup.picked .pill.red").count() == 3
    for width in (1380, 390, 320):
        page.set_viewport_size({"width": width, "height": 900})
        capture(page, f"shared-goals-{width}")
    page.locator('[data-act=goalDetail]:has-text("Rad")').click()
    detail = page.locator("#dialog")
    assert "20 € von 25 €" in detail.inner_text()
    assert "Anteil am Kontozuwachs" in detail.inner_text()
    assert "26,67" in detail.inner_text() and "5,01" in detail.inner_text()
    capture(page, "goal-outlook")
    click(page, "goalEdit")
    assert auto.is_checked() and rate.input_value() == "25,00"
    due.fill("2027-05-01")
    assert rate.input_value() == "20,00"
    assert "20 €" in page.locator("#goalPreview").inner_text()
    assert not page.locator("#goalPreview.atRisk").count()
    page.click("#goal button[type=submit]")
    page.wait_for_selector("#goal", state="hidden")
    assert not page.locator(".savingGroup.picked .pill.red").count()
    page.locator('[data-act=goalDetail]:has-text("Rad")').click()
    assert "Rate erreicht" in detail.inner_text() and "20 € von 20 €" in detail.inner_text()
    click(page, "close")
    click(page, "go", "settings")
    page.locator('[data-act=account]:has-text("Tagesgeld")').click()
    page.fill("#account [name=balance]", "1070")
    page.click("#account button[type=submit]")
    page.wait_for_selector("#account", state="hidden")
    click(page, "go", "saving")
    click(page, "goSavings", "goal")
    assert "Monatsziel erreicht" in summary.inner_text()
    assert page.locator('.goalStatus:has-text("Rate erreicht")').count() == 3


def test_savings_in_budget(page, url):
    page.goto(url + "saving-plan/")
    page.set_viewport_size({"width": 1380, "height": 940})
    click(page, "go", "saving")
    click(page, "goalAdd", "plan")
    page.fill("#goal [name=name]", "Reisekasse")
    page.fill("#goal [name=rate]", "35,50")
    assert not page.locator("#shareGrowth").is_visible()
    assert "automatisch" in page.locator("#virtualHint").inner_text()
    page.click("#goal button[type=submit]")
    page.wait_for_selector("#goal", state="hidden")
    click(page, "goalDetail")
    assert not page.locator('#dialog [data-act="move"]').count()
    assert "Automatisch zurückgelegt" in page.locator("#dialog").inner_text()
    assert "35,50 € von 35,50 €" in page.locator("#dialog").inner_text()
    click(page, "close")

    # A fully paid plan still belongs in the budget at its full monthly rate.
    for tab, selector in (("home", ".plan"), ("budget", "#budget")):
        click(page, "go", tab)
        row = page.locator(selector + ' [data-key="plan"] small')
        assert "Reisekasse" in row.inner_text() and "35,50 €" in row.inner_text()
        assert "39,50 €" in page.locator(".allocation, #budgetSummary").inner_text()
    click(page, "budgetGoal", "plan")
    for kind, title in (("reserve", "Auto"), ("goal", "Rad")):
        click(page, "goalAdd", kind)
        page.fill("#goal [name=name]", title)
        page.fill("#goal [name=target]", "100")
        # A previous annual due date rolls forward for a reserve.
        page.fill("#goal [name=due]", "2026-04-01" if kind == "reserve" else "2027-04-01")
        assert page.locator("#goal [name=rate]").input_value() == "25,00"
        if kind == "reserve":
            page.fill("#goal [name=rate]", "10")
            assert "zur Fälligkeit 60 €" in page.locator("#goalPreview").inner_text()
            page.check("#goal [name=autoRate]")
        page.select_option("#goal [name=account]", label="Tagesgeld")
        assert page.locator("#shareGrowth").is_visible()
        assert page.locator("#goal [name=share]").is_checked()
        page.click("#goal button[type=submit]")
        page.wait_for_selector("#goal", state="hidden")

    click(page, "go", "settings")
    page.locator('[data-act=account]:has-text("Tagesgeld")').click()
    page.fill("#account [name=balance]", "1040")
    page.click("#account button[type=submit]")
    page.wait_for_selector("#account", state="hidden")
    page.set_viewport_size({"width": 320, "height": 900})
    click(page, "go", "home")
    assert "25 €" in page.locator('.miniGoals .row:has-text("Rad")').inner_text()
    assert "15 €" in page.locator('.miniGoals .row:has-text("Auto")').inner_text()
    for tab, selector in (("home", ".plan"), ("budget", "#budget")):
        click(page, "go", tab)
        assert "Auto" in page.locator(selector + ' [data-key="reserve"] small').inner_text()
        assert "Rad" in page.locator(selector + ' [data-key="goal"] small').inner_text()
        assert "-10,50 €" in page.locator(".allocation, #budgetSummary").inner_text()
        capture(page, "saving-plan-" + tab)
    click(page, "budgetGoal", "reserve")
    group = page.locator(".savingGroup.picked")
    assert "+15 € von +25 €" in group.locator(".goalAccount").inner_text()
    assert "Rücklage gefährdet" in group.locator(".goalStatus").inner_text()
    group.locator("[data-act=goalDetail]").click()
    detail = page.locator("#dialog")
    assert "Anteil am Kontozuwachs" in detail.inner_text()
    assert "28,34 €" in detail.inner_text() and "10,50 €" in detail.inner_text()
    assert "vorbei" not in detail.inner_text()
    capture(page, "reserve-outlook")
    click(page, "goalEdit")
    assert page.locator("#goal [name=share]").is_checked()
    page.fill("#goal [name=due]", "2027-08-01")
    assert not page.locator("#goalPreview.atRisk").count()
    page.click("#goal button[type=submit]")
    page.wait_for_selector("#goal", state="hidden")
    assert "Rate erreicht" in group.locator(".goalStatus").inner_text()
    click(page, "go", "budget")
    assert "12,50 €" in page.locator('#budget [data-key="reserve"] small').inner_text()
    assert "2 €" in page.locator("#budgetSummary strong").inner_text()
    # The linked account already received more than its revised rate.
    page.fill("#budget [name=income]", "1010")
    page.click("#budget button[type=submit]")
    page.wait_for_selector(".plan")
    click(page, "budgetGoal", "reserve")
    click(page, "goalAdd", "reserve")
    page.fill("#goal [name=name]", "Notgroschen")
    page.fill("#goal [name=target]", "8")
    page.fill("#goal [name=due]", "2027-04-01")
    page.fill("#goal [name=day]", "31")
    page.click("#goal button[type=submit]")
    page.wait_for_selector("#goal", state="hidden")
    reserve = group.locator('[data-act=goalDetail]:has-text("Notgroschen")')
    assert "Automatisch am 31.12.2026" in reserve.inner_text()
    capture(page, "virtual-reserve")
    reserve.click()
    assert not detail.locator('[data-act="move"]').count()
    assert "automatisch 2 €" in detail.inner_text()
    click(page, "deleteGoal")
    click(page, "confirm")
    page.wait_for_selector("#dialog", state="hidden")
    assert not reserve.count()


def check_logo_format(page):
    files = sorted({logo["file"] for logo in LOGOS.values()})
    page.evaluate(
        """async files => {
            const canvas = document.createElement('canvas')
            canvas.width = canvas.height = 128
            const ctx = canvas.getContext('2d', {willReadFrequently: true})
            for (const file of files) {
                const img = new Image()
                img.src = 'static/logos/' + file
                await img.decode()
                ctx.clearRect(0, 0, 128, 128)
                ctx.drawImage(img, 0, 0)
                const pixels = new Uint32Array(ctx.getImageData(0, 0, 128, 128).data.buffer)
                let visible = false
                for (let i = 0; i < pixels.length; i++) {
                    if (pixels[i] === 0xffffffff) continue
                    const x = i % 128, y = Math.floor(i / 128)
                    if (x < 8 || x >= 120 || y < 8 || y >= 120) throw Error(file + ': margin')
                    visible = true
                }
                if (!visible) throw Error(file + ': blank')
            }
        }""",
        files,
    )


def test_fixed_filters(page, url):
    page.goto(url + "fixed-filter/")
    page.wait_for_selector(".forecast")
    click(page, "go", "fixed")
    search = page.get_by_role("searchbox", name="Fixkosten durchsuchen")
    frequency = page.locator("#fixedFilters select")
    results = page.locator("#fixedResults")
    count = page.locator("#fixedCount")
    original = count.inner_text()
    frequency.select_option("quarter")
    assert "Sportverein" in results.inner_text() and "Spotify" not in results.inner_text()
    search.fill("PREMIUM spotify")
    assert "Keine Serien für diese Auswahl" in results.inner_text()
    frequency.select_option("month")
    assert "Spotify" in results.inner_text() and count.inner_text().startswith("1 von ")
    search.fill("Nordlicht")
    assert "Nordlicht Studio" in results.inner_text() and "Spotify" not in results.inner_text()
    page.click("#clearFixed")
    assert count.inner_text() == original and not search.input_value() and not frequency.input_value()

    for width in (1380, 390, 320):
        page.set_viewport_size({"width": width, "height": 860})
        search.fill("Leasing Nord")
        frequency.select_option("month")
        assert count.inner_text().startswith("1 von ") and "Autohaus Nord" in results.inner_text()
        capture(page, f"fixed-filter-{width}")
        click(page, "seriesEnd")
        page.select_option("#seriesEnd [name=mode]", "date")
        page.fill("#seriesEnd [name=endDate]", "2027-01-07")
        capture(page, f"fixed-end-{width}")
        if width != 320:
            click(page, "close")

    def save_end():
        page.click("#seriesEnd [type=submit]")
        page.wait_for_selector("#dialog", state="hidden")

    save_end()
    assert "Endet am 7.1.2027" in results.inner_text()
    click(page, "seriesEnd")
    page.select_option("#seriesEnd [name=mode]", "now")
    assert not page.locator("#seriesEnd [name=endDate]").is_visible()
    save_end()
    assert "Autohaus Nord" not in results.inner_text() and count.inner_text().startswith("0 von ")
    page.click("#clearFixed")
    assert "Autohaus Nord" not in results.inner_text() and "Spotify" in results.inner_text()
    page.reload()
    page.wait_for_selector(".forecast")
    click(page, "go", "fixed")
    assert "Autohaus Nord" not in results.inner_text()
    click(page, "go", "entries")
    page.fill("#query", "Autohaus Nord")
    click(page, "bookingEdit")
    assert "Beendet am" in page.locator("#dialog").inner_text()
    click(page, "seriesEnd")
    assert page.locator("#seriesEnd [name=mode]").input_value() == "resume"
    save_end()
    click(page, "go", "fixed")
    assert "Autohaus Nord" in results.inner_text() and original == count.inner_text()


def test_views(page, url):
    page.goto(url + "demo/")
    page.wait_for_selector(".forecast")
    check_logo_format(page)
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
            if tab == "budget":
                click(page, "costDetails", "housing")
                assert page.locator(".costSummary strong").inner_text() == "1.600 €"
                items = page.locator("#dialog [data-act=costBookings]")
                assert items.count() == 3
                assert "Hausverwaltung Lindenhof" in items.first.inner_text()
                capture(page, f"housing-{width}")
                items.first.click()
                assert page.locator("#dialog .booking").count() == 13
                page.locator("#dialog [data-act=costDetails]").click()
                assert items.count() == 3
                click(page, "close")
                click(page, "costDetails", "fixed")
                assert items.count() == 4  # Spotify and Netflix now belong to Freizeit & Alltag.
                assert "Vodafone" in page.locator("#dialog").inner_text()
                assert "Stadtwerke" not in page.locator("#dialog").inner_text()
                capture(page, f"fixed-costs-{width}")
                click(page, "close")
                click(page, "limitDetails", "Lebensmittel & Drogerie")
                assert page.locator(".costSummary strong").inner_text() == "680 €"
                assert page.locator("#dialog .booking").count() == 9
                capture(page, f"limit-{width}")
                click(page, "close")
            if tab == "entries":
                for name, icon in (
                    ("Bäckerei Kruse", "bakery"),
                    ("Familienkasse", "arbeitsagentur"),
                    ("REWE", "rewe"),
                ):
                    booking = page.locator(f'.booking:has-text("{name}")').first
                    mark = booking.locator(f'img.brand[src="static/logos/{icon}.png"]')
                    assert mark.is_visible()
                    mark.evaluate("img => img.decode()")
                    assert mark.evaluate("img => img.naturalWidth === 128 && img.naturalHeight === 128")
            if tab == "home":
                card = page.locator(".payday")
                assert "Frei verfügbar für 5 Tage" in card.inner_text()
                assert card.locator("strong").inner_text() == "770 €"
                assert "40 € Fixkosten abgezogen" in card.inner_text()
                assert "100 € fürs Sparen abgezogen" in card.inner_text()
                assert page.locator(".metric strong").all_inner_texts() == [
                    "910 €",
                    "5.500 €",
                    "370 €",
                    "400 €",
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
    click(page, "editLogo")
    page.set_input_files("#file", Path(__file__).resolve().parents[1] / "talerhoernchen" / "icon.png")
    uploaded = page.locator('#logoPreview img[src^="data:image/png;base64,"]')
    uploaded.evaluate("img => img.decode()")
    assert uploaded.evaluate("img => img.naturalWidth === 128 && img.naturalHeight === 128")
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
    categories = page.evaluate("list => list.sort((a, b) => a.localeCompare(b, 'de-DE'))", CATEGORIES)
    assert page.locator("#rule [name=category] option").all_text_contents() == [
        "Keine Kategorie vorgeben",
        *categories,
    ]
    page.select_option("#rule [name=category]", label="Drogerie")
    page.click("#rule button[type=submit]")
    page.wait_for_selector('#rule [value="Drogerie"][selected]', state="attached")
    click(page, "go", "entries")
    page.locator("#query").fill("REWE")
    page.wait_for_selector(".booking .tag:text('Drogerie')")
    assert page.locator(".filter [name=category] option").all_text_contents() == [
        "Alle Kategorien",
        *categories,
    ]
    accounts = page.locator(".filter [name=account] option").all_text_contents()
    assert accounts == ["Alle Konten", *sorted(accounts[1:])]
    click(page, "newBooking")
    assert page.locator("#new [name=category] option").all_text_contents() == [
        "Automatisch erkennen",
        *categories,
    ]
    click(page, "close")
    click(page, "bookingEdit")
    choices = page.locator("#edit [name=cat] option").all_text_contents()
    assert choices == ["Automatisch · Drogerie", "Ohne Kategorie", *categories, "Neue Kategorie …"]
    assert page.locator("#edit [name=cat]").input_value() == "*"
    goals = page.locator("#edit [name=goal] option").all_text_contents()[2:]
    assert goals and goals == sorted(goals)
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
    click(page, "goSavings", "reserve")
    page.locator('[data-act=goalDetail]:has-text("Kfz-Versicherung")').click()
    click(page, "goalEdit")
    # Five previous deposits reduce the target. December's deposit covers this month's rate.
    assert page.locator("#goal [name=rate]").input_value() == "60,00"
    assert "eingezahlt" in page.locator("#rateEstimate").inner_text()
    click(page, "close")
    click(page, "go", "fixed")
    page.locator("[data-act=approveSeries]").first.click()
    page.wait_for_selector("text=Keine offenen Vorschläge.")
    check_reserve_suggestion(page)
    click(page, "go", "home")
    click(page, "go", "top")
    assert page.locator(".filter [name=cat] option").all_text_contents()[1:] == categories
    page.locator("[name=fixed]").select_option("off")
    assert page.locator(".rank").first.locator("b").first.inner_text() == "REWE"
    click(page, "demo")
    click(page, "walk")
    for n in range(1, 6):
        capture(page, f"step{n}")
        if n == 4:
            click(page, "reserveFrom")
            assert page.locator("#goal [name=target]").input_value() == "45,00"
            assert page.locator("#goal [name=rate]").input_value() == "22,50"
            with page.expect_request("**/api/goal") as request:
                page.click("#goal button[type=submit]")
            assert request.value.post_data_json["rate"] == 0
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
    click(page, "addLimit")
    assert page.locator("#limit [name=category] option").all_text_contents() == [
        name for name in categories if name not in ("Einkommen", "Umbuchung", "Mobilität")
    ]
    click(page, "close")
    click(page, "incomeSuggestion")
    assert page.locator("#budget [name=income]").input_value() == "5618,00"
    click(page, "addLimit")
    page.select_option("#limit [name=category]", "Drogerie")
    page.fill("#limit [name=amount]", "120")
    page.click("#limit button[type=submit]")
    click(page, "limitDetails", "Drogerie")
    assert page.locator("#dialog .booking").count() == 5
    click(page, "close")
    click(page, "limitDetails", "Lebensmittel & Drogerie")
    assert page.locator("#dialog .booking").count() == 3
    click(page, "close")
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


def logo_demo(folder):
    app = create_app(folder, True, True)
    data = ledger.empty()
    account = ledger.add_account(data, "Giro", "budget", 40000)
    other = ledger.add_account(data, "Reserve", "reserve", 10000)
    ledger.ingest(data, account, 40000, [
        ("2026-10-11", "PayPal", "PP*Kleiner Laden", -100, ""),
        ("2026-12-11", "PayPal", "PP*KLEINER.LADEN", -100, ""),
        ("2026-12-12", "PayPal", "PP*Shop Apotheke", -100, ""),
        ("2026-12-13", "Bäckerei Sonnenschein", "Girokartenumsatz", -100, ""),
        ("2026-12-14", "Bäckerei Sonnenschein", "Brötchen", -100, ""),
        ("2026-12-15", "Fahrradladen", "", -100, ""),
        ("2026-12-16", "Umbuchung", "", -100, ""),
    ])
    ledger.edit(data, next(reversed(data["entries"])), dict(category="Umbuchung"))
    ledger.ingest(data, other, 10000, [("2026-12-17", "Kleiner Laden", "Gutschrift", 100, "")])
    data["setup"] = True
    app.extensions["active"].vault.data = data
    return app


def test_missing_logos(page, url):
    page.goto(url + "logos/")
    click(page, "go", "settings")
    click(page, "go", "rules")
    click(page, "ruleTab", "missing")
    rows = page.locator("#merchantRows button")
    assert rows.locator("b").all_text_contents() == [
        "Kleiner Laden", "Bäckerei Sonnenschein", "Fahrradladen",
    ]
    assert rows.locator(".pill").all_text_contents() == ["3 Buchungen", "2 Buchungen", "1 Buchung"]
    assert "17.12.2026" in rows.first.inner_text()
    for width in (1380, 900, 390, 320):
        page.set_viewport_size({"width": width, "height": 940})
        capture(page, f"missing-logos-{width}")
    page.fill("#ruleSearch", "kleiner")
    assert rows.count() == 1
    rows.first.click()
    assert page.locator("#rule [name=kind]").input_value() == "shop"
    assert page.locator("#rule [name=retro]").is_checked()
    page.select_option("#rule [name=logo]", "tchibo")
    click(page, "preview")
    page.wait_for_selector("#preview b:text('3 Treffer')")
    page.click("#rule button[type=submit]")
    page.wait_for_selector("#merchantRows .empty")
    page.fill("#ruleSearch", "")
    assert rows.count() == 2
    assert "Ohne Logo 2" in page.locator(".directory .tabs").inner_text()
    page.reload()
    click(page, "go", "entries")
    page.locator("#query").fill("PayPal")
    page.wait_for_selector('.booking [data-logo="tchibo"]')
    assert page.locator('.booking [data-logo="shopapotheke"]').count() == 1


def payee_demo(folder):
    app = logo_demo(folder)
    data = app.extensions["active"].vault.data
    account = next(iter(data["accounts"]))
    purpose = "Privater Buchungstext"
    long_purpose = "Vertraulich REF " + "x" * 170
    added = []
    ledger.ingest(data, account, 40000, [
        ("2026-12-18", "Atelier Öl & Farbe", "Auftrag 123", -4321, "Referenz", "DE00123456789012345678"),
        ("2026-12-18", "Arbeitgeber", "Gehalt", 50000, ""),
        ("2026-12-18", purpose, purpose, -300, ""),
        ("2026-12-18", long_purpose[:160], long_purpose, -350, ""),
        ("2026-12-18", "Unbekannt", "", -400, ""),
        ("2026-12-18", "Privat\nZweite Zeile", "", -500, ""),
        ("2026-12-18", "Firma DE00 1234 5678 9012 3456 78", "", -600, ""),
        ("2026-12-18", "Shop 12,34 EUR", "", -700, ""),
        ("2026-12-18", "Max Muster", "", -800, ""),
        ("2026-12-19", "1039 Beispielmarkt/Neustadt", "Privat", -900, ""),
        ("2026-12-19", "1083 Beispielmarkt/Neustadt GIR 12345678", "Privat", -900, ""),
        ("2026-12-19", "Beispielmarkt Privat", "", -900, ""),
        ("2026-12-19", "PayPal Europe", "Ihr Einkauf bei Marktinsel, Bestellnummer 98541", -900, ""),
        ("2026-12-19", "Fahrradladen/12345678", "", -900, ""),
        ("2026-12-19", "Beispielmarkt/Marktstr. 14-18", "", -900, ""),
    ], added=added)
    ledger.edit(data, added[0]["id"], dict(note="Private Notiz"))
    ledger.save_rule(data, dict(
        name="Stadtmarkt", retro=True,
        conditions=[dict(field="name", value="Beispielmarkt"), dict(field="shop", value="Marktinsel")],
    ))
    return app


def test_payee_export(page, url):
    page.goto(url + "payees/")
    click(page, "go", "settings")
    click(page, "go", "rules")
    assert not page.locator("#exportPayees").count()
    click(page, "ruleTab", "missing")
    page.wait_for_load_state("networkidle")
    requests = []
    record = requests.append
    page.on("request", record)
    page.click("#exportPayees")
    dialog = page.locator("#payeeExport")
    submit = dialog.locator("button[type=submit]")
    assert submit.is_disabled()
    issue = dialog.get_by_role("link", name="neues GitHub-Issue")
    assert issue.is_visible()
    assert "Issue und Anhang sind öffentlich" in dialog.inner_text()
    names = dialog.locator(".logoSuggestion .checkbox")
    assert names.all_text_contents() == [
        "Atelier Öl & Farbe", "Bäckerei Sonnenschein", "Fahrradladen", "KLEINER.LADEN", "Max Muster",
        "Stadtmarkt",
    ]
    assert dialog.locator(".logoSuggestion .line b").all_text_contents() == [
        "Kleiner Laden", "1039 Beispielmarkt/Neustadt", "1083 Beispielmarkt/Neustadt",
        "Beispielmarkt Privat", "Beispielmarkt/Marktstr.", "Marktinsel",
    ]
    dialog.get_by_label("Stadtmarkt").check()
    dialog.get_by_label("Schreibweise Beispielmarkt Privat entfernen").click()
    hint = dialog.locator(".logoSuggestion").last.locator("input[type=text]")
    hint.fill("DE00 1234 5678 9012 3456 78")
    submit.click()
    page.wait_for_selector("#dialog .error")
    hint.fill("Beispiel AG, beispiel.de")
    dialog.get_by_label("Alle auswählen").click()
    dialog.get_by_label("Max Muster").uncheck()
    assert dialog.locator("output").inner_text() == "5 von 6"
    for width in (1380, 320):
        page.set_viewport_size({"width": width, "height": 740})
        capture(page, f"payee-export-{width}")
    with page.expect_download() as downloaded:
        submit.click()
    page.remove_listener("request", record)
    assert not [r.url for r in requests if not r.url.startswith("blob:")]
    assert downloaded.value.suggested_filename == "Talerhoernchen-Logowuensche.txt"
    assert downloaded.value.path().read_text(encoding="utf-8") == (
        "Atelier Öl & Farbe\n\nBäckerei Sonnenschein\n\nFahrradladen\n\n"
        "KLEINER.LADEN\n  Auch als · Kleiner Laden\n\nStadtmarkt\n"
        "  Auch als · 1039 Beispielmarkt/Neustadt\n  Auch als · 1083 Beispielmarkt/Neustadt\n"
        "  Auch als · Beispielmarkt/Marktstr.\n  Auch als · Marktinsel\n"
        "  Marke, Ort oder Domain · Beispiel AG, beispiel.de\n"
    )
    assert issue.is_visible()
    issue_url = "https://github.com/Dntouch/talerhoernchen/issues/new"
    assert issue.get_attribute("href") == issue_url

    # A popup's first request must be intercepted on the browser context.
    def mock_github(route):
        route.fulfill(content_type="text/html", body="<title>GitHub</title>")

    page.context.route(issue_url, mock_github)
    try:
        with page.expect_popup() as opened:
            issue.click()
        tab = opened.value
        assert tab.url == issue_url
        assert tab.evaluate("window.opener === null && document.referrer === ''")
        tab.close()
    finally:
        page.context.unroute(issue_url, mock_github)
    assert dialog.locator("output").inner_text() == "5 von 6"
    click(page, "close")
    page.fill("#ruleSearch", "Private Notiz")
    page.click("#exportPayees")
    assert names.all_text_contents() == ["Atelier Öl & Farbe"]
    assert submit.is_disabled()
    click(page, "close")
    page.fill("#ruleSearch", "Arbeitgeber")
    page.click("#exportPayees")
    assert "Keine passenden Empfänger" in page.locator("#dialog").inner_text()
    assert not submit.count()
    click(page, "close")
    page.fill("#ruleSearch", "Kein Treffer")
    assert page.locator("#exportPayees").is_disabled()


def payday_demo(folder, *, pending=False, dip=False):
    app = create_app(folder, True, True)
    data = ledger.empty()
    balance = 242500 if dip else 303000
    account = ledger.add_account(data, "Giro", "budget", balance)
    rows = [
        (f"2026-{m:02}-{day}", "Studio", "Gehalt", 300000, "")
        for m, day in ((10, 27), (11, 27), (9, 27) if pending else (12, 22))
    ]
    for m in (10, 11, 12):
        rows.append((f"2026-{m}-10", "Werkstatt", "Gehalt", 120000, ""))
        rows.append((f"2026-{m}-15", "Familienkasse", "Kindergeld", 51800, ""))
        rows.append((f"2026-{m}-02", "Hausverwaltung", "Miete", -235000, ""))
    rows.append(("2026-12-27", "Kino", "Kino", -40000, ""))
    ledger.ingest(data, account, balance, rows)
    ledger.edit(data, next(reversed(data["entries"])), dict(category="Freizeit"))
    if dip:
        entries = ledger.overview(data, NOW)["entries"]
        for shop in ("Hausverwaltung", "Werkstatt", "Studio"):
            key = next(row["id"] for row in entries if row["shop"] == shop)
            ledger.edit(data, key, dict(period="month"))
    ledger.record_balance(data["accounts"][account], balance, "demo", NOW.isoformat(), "")
    ledger.change(
        data,
        "budget",
        dict(month="2026-12", income=300000, housing=100000, fixed=50000, limits={"Freizeit": 60000}),
        NOW,
    )
    app.extensions["active"].vault.data = data
    return app


def comparison_demo(folder):
    app = create_app(folder, True, True)
    data = ledger.empty()
    account = ledger.add_account(data, "Giro", "budget", 15000)
    data["setup"] = True
    data["budgets"]["2026-12"] = dict(income=100000, housing=0, fixed=0, limits={"Sport": 30000})
    rows = [(f"{year}-{month:02}-01", f"Laden {year}-{month}", "", -1000 * month, "")
            for year in (2025, 2026) for month in range(1, 13)]
    ledger.ingest(data, account, 15000, rows)
    for key in data["entries"]:
        ledger.edit(data, key, dict(category="Sport"))
    app.extensions["active"].vault.data = data
    return app


def test_forecast_comparison(page, url):
    page.goto(url + "comparison/")
    page.set_viewport_size({"width": 320, "height": 900})
    assert "180 €" in page.locator(".day .allowanceSteps").inner_text()
    assert "150 € verfügbar" in page.locator(".day .allowance").inner_text()
    assert "-30 €" in page.locator(".day .coverageGap").inner_text()
    click(page, "go", "forecast")
    page.locator("#forecastReplay > summary").click()
    page.locator(".referenceTests summary").click()
    assert "11 Monate" in page.locator(".referenceTests").inner_text()
    assert page.locator(".referenceTests .modelLine b").all_inner_texts()[-1] == "0 €"
    latest = page.locator(".replayRows .accuracyRow").first
    latest.locator("summary").click()
    assert "November 2025 · 110 € · Genau getroffen" in latest.inner_text()
    assert "Median der letzten drei Monate · 90 €" in latest.inner_text()


def test_forecast_model(page, url):
    page.goto(url + "forecast-model/")
    page.set_viewport_size({"width": 390, "height": 844})
    dialog = page.locator("#dialog")
    page.locator(".variableLink").click()
    assert dialog.locator(".costSummary strong").all_inner_texts() == ["370 €", "232,15 €"]
    assert "137,85 € weniger" in dialog.inner_text()
    group = dialog.locator(".variableGroup").first
    group.locator("summary").first.click()
    assert "170 €" in group.locator(".budgetMath").inner_text()
    assert "133,48 €" in group.locator(".estimateMath").inner_text()
    group.locator(".estimateMath summary").first.click()
    assert "Vorjahresmonate" in group.inner_text()
    group.locator(".recentSpending summary").click()
    assert "Dezember 2026" in group.locator(".recentSpending").inner_text()
    assert dialog.evaluate("el => el.scrollWidth <= el.clientWidth + 1")
    click(page, "close")
    click(page, "go", "entries")
    page.fill("#query", "Amazon")
    click(page, "bookingEdit")
    page.check("#edit [name=oneOff]")
    page.click("#edit button[type=submit]")
    page.wait_for_selector("#dialog", state="hidden")
    page.select_option(".filter [name=type]", "oneOff")
    assert page.locator("#bookings .booking").count() == 1
    assert "Sonderausgabe" in page.locator("#bookings").inner_text()
    click(page, "go", "home")
    click(page, "go", "forecast")
    assert page.locator(".frugalBand, .spendingBand").count() == 2
    assert page.locator(".forecast > .forecastScenarios .balance b").inner_text() == page.locator(".forecastGrid .big").inner_text()
    page.locator(".dayHint").click()
    assert page.locator("#forecastDay .forecastScenarios b").count() == 4
    page.locator(".dayEstimate").click()
    assert "27.12.2026" in dialog.inner_text()
    assert dialog.locator(".costSummary strong").first.inner_text() == "74 €"
    click(page, "close")
    click(page, "horizon", "365")
    page.locator(".variableLink").click()
    assert "27.12.2027" in dialog.inner_text()
    assert dialog.evaluate("""el => {
        const cents = text => Math.round(Number(text.replace(/[^0-9,]/g, '').replace(',', '.')) * 100)
        const sums = [0, 0]
        for (const row of el.querySelectorAll('.variableGroup > summary')) {
            row.querySelectorAll('b').forEach((b, i) => { sums[i] += cents(b.innerText) })
        }
        return [...el.querySelectorAll('.costSummary strong')].every((b, i) => sums[i] === cents(b.innerText))
    }""")
    click(page, "close")
    model = page.locator("#forecastModel")
    assert "Selbstkalibriert" in model.locator(".learningStatus").inner_text()
    model.locator(".householdMethods summary").click()
    assert "Letzte 3 Monate" in model.locator(".methodWindows").inner_text()
    model.locator("#forecastReplay > summary").click()
    assert model.locator(".replayRows .accuracyRow").count() == 9
    assert "Kurzfristprognose" in model.locator(".replayGrid").inner_text()
    latest = model.locator(".replayRows .accuracyRow").first
    latest.locator("summary").click()
    assert latest.locator(".categoryError").count() > 1
    assert "Gebucht" in latest.locator(".categoryError").first.inner_text()
    assert "zu hoch" in latest.inner_text() or "zu niedrig" in latest.inner_text()
    model.get_by_text("Berechnung nach Kategorien", exact=True).click()
    model.locator("select").select_option("2027-01")
    model.locator(".modelGroup > summary").filter(has_text="Mobilität").click()
    assert "Tanken" in model.inner_text()
    assert "Größerer Kauf" in model.inner_text()
    model.locator(".methodScores summary").filter(has_text="Tanken").click()
    assert "mittlere Abweichung" in model.inner_text()
    model.get_by_text("Wie entstehen die Szenarien?", exact=True).click()
    assert "Mehr ausgegeben als geschätzt" in model.inner_text()
    assert "Rücktest der Alltagsausgaben" in model.locator(".modelLine").filter(has_text="30 Tage · Rücktest").inner_text()
    model.locator("summary").filter(has_text="ausgenommen").click()
    model.locator("#forecastAccuracy summary").click()
    assert "Sonderausgabe" in model.inner_text() and "90 Tage" in model.inner_text()
    for width in (320, 1380):
        page.set_viewport_size({"width": width, "height": 900})
        model.locator("#forecastReplay").evaluate("(el) => el.scrollIntoView()")
        capture(page, f"forecast-model-{width}")
    model.locator("button").filter(has_text="Amazon").first.click()
    assert page.locator("#edit [name=oneOff]").is_checked()
    page.uncheck("#edit [name=oneOff]")
    page.click("#edit button[type=submit]")
    page.wait_for_selector("#dialog", state="hidden")
    assert "ausgenommen" not in model.inner_text()
    click(page, "go", "entries")
    click(page, "newBooking")
    page.fill("#new [name=name]", "Waschmaschine")
    page.fill("#new [name=amount]", "700")
    page.select_option("#new [name=direction]", "in")
    assert not page.locator("#new [name=oneOff]").is_visible()
    page.select_option("#new [name=direction]", "out")
    page.check("#new [name=oneOff]")
    page.click("#new button[type=submit]")
    page.wait_for_selector("#dialog", state="hidden")
    page.fill("#query", "Waschmaschine")
    assert "Sonderausgabe" in page.locator("#bookings").inner_text()


def reservations_demo(folder):
    app = create_app(folder, True, True)
    data = ledger.empty()
    ledger.add_account(data, "Giro", "budget", 55000)
    data["setup"] = True
    data["budgets"]["2026-12"] = dict(income=200000, housing=0, fixed=0, limits={})
    ledger.change(data, "goal", dict(name="Notgroschen", kind="plan", rate=15000, day=30), demo.DAY)
    ledger.change(data, "goal", dict(name="Depot", kind="plan", rate=5000, account="external", day=29), demo.DAY)
    app.extensions["active"].vault.data = data
    return app


def test_forecast_reservations(page, url):
    page.goto(url + "reservations/")
    page.wait_for_selector(".forecast")
    toggle = page.get_by_role("checkbox", name="Linie nach Reservierungen anzeigen")
    line = page.locator(".plot .availableLine")
    amount = page.locator(".availableToggle b")
    plot = page.locator(".forecast .plot")
    assert toggle.is_checked() and line.is_visible()
    assert amount.inner_text() == "350 €" and plot.locator(".last").inner_text() == "500 €"
    # The opening balance already excludes the earmark on the purple line.
    # The transfer to the separate account changes both lines only once.
    path = line.get_attribute("d").removeprefix("M").split(" L")
    assert len(path) == 6 and path[0].split(",")[1] == path[1].split(",")[1]
    assert float(path[2].split(",")[1]) < float(path[3].split(",")[1])
    assert float(path[-1].split(",")[1]) == 118
    toggle.uncheck()
    assert not line.count()
    click(page, "go", "forecast")
    assert not toggle.is_checked()
    toggle.check()
    for width in (1380, 390, 320):
        page.set_viewport_size({"width": width, "height": 900})
        assert amount.inner_text() == "350 €"
        capture(page, f"reservations-{width}")
        plot.press("Home")
        assert amount.inner_text() == "400 €"
        assert "Nach Reservierungen 400 €" in plot.get_attribute("aria-valuetext")
        plot.press("ArrowRight")
        plot.press("ArrowRight")
        assert "Depot" in page.locator("#forecastDay").inner_text()
        assert page.locator(".dayReservations b").all_inner_texts() == ["-150 €", "350 €"]
        assert page.locator(".dayCursor .availablePoint:visible").count() == 1
        capture(page, f"reservations-day-{width}")
        plot.press("Escape")
    click(page, "horizon", "90")
    assert amount.inner_text() == "-50 €" and plot.locator(".last").inner_text() == "400 €"
    assert plot.locator(".zeroLine").count() and not plot.locator(".firstMinus").count()
    assert not page.locator(".forecast .pill.red").count()
    plot.press("End")
    toggle.uncheck()
    assert not plot.locator(".zeroLine").count()
    assert plot.get_attribute("aria-valuenow") == "91" and page.locator("#forecastDay").is_visible()
    toggle.check()
    assert plot.locator(".zeroLine").count() and amount.inner_text() == "-50 €"
    capture(page, "reservations-negative")


def test_forecast_minus(page, url):
    page.goto(url + "drop/")
    warning = page.locator(".forecast .pill.red")
    assert "Konto am 07.01. erstmals im Minus" in warning.inner_text()
    click(page, "go", "forecast")
    # Rent makes the estimate negative earlier. The budget line spends
    # the remaining €200 across the 31 days until the next payday.
    assert page.locator(".forecastGrid .big").inner_text() == "1.075 €"
    assert not page.locator(".availableToggle, .availableLine").count()
    assert page.locator(".axis .negative").inner_text() == "07.01."
    assert page.locator(".plot .firstMinus.red").count() == 1
    assert page.locator(".plot .zeroLine").count() == 1
    lines = page.locator(".plot polyline")
    colors = lines.evaluate_all("lines => lines.map(line => line.getAttribute('stroke'))")
    assert colors == ["#047653", "#b32723", "#047653"]
    zero = page.locator(".zeroLine").get_attribute("y1")
    red = lines.nth(1).get_attribute("points").split()
    assert red[0].split(",")[1] == red[-1].split(",")[1] == zero
    assert all(float(point.split(",")[1]) > float(zero) for point in red[1:-1])
    assert "02.01." in page.locator(".forecast > .forecastScenarios .scenarioRisk").inner_text()
    assert "675 €" in page.locator(".forecast > .forecastScenarios .estimateBalance").inner_text()
    assert "-2,42 €" in page.locator(".minusDetails").inner_text()
    assert "Tiefstand am 09.01." in page.locator(".forecastGrid").inner_text()
    assert "06.01." in page.locator(".budgetWarning").inner_text()
    assert page.locator(".plot .budgetLine").count() == 1
    for width in (1380, 320):
        page.set_viewport_size({"width": width, "height": 940})
        capture(page, f"forecast-dip-{width}")
    click(page, "horizon", "month")
    assert not warning.count()
    assert not page.locator(".zeroLine, .firstMinus, .minusDetails, .budgetLine, .budgetWarning").count()
    assert page.locator(".forecastBudget b").inner_text() == "103,23 €"
    # A salary held for next month is already part of the total reservation.
    click(page, "horizon", "90")
    plot = page.locator(".forecast .plot")
    plot.click(position={"x": plot.bounding_box()["width"] * (18 + 664 * 32 / 91) / 700, "y": 10})
    assert "Gehalt für Februar" in page.locator(".dayReservations").inner_text()
    assert page.locator(".availableToggle b").inner_text() == "1.055 €"
    click(page, "horizon", "365")
    assert "07.01." in warning.inner_text()
    assert "26.01." in page.locator(".forecastBudget").inner_text()
    assert page.locator(".forecastBudget b").inner_text() == "-400 €"


def test_future_forecast(page, url):
    page.goto(url + "drop/")
    page.wait_for_selector(".forecast .last")
    plot = page.locator(".forecast .plot")
    closing = plot.locator(".last").inner_text()
    click(page, "budgetStep", "1")
    page.wait_for_selector(".forecastSummary")
    assert "Monatsvergleich" not in page.locator("#main").inner_text()
    assert plot.locator(".first").inner_text() == closing == "1.075 €"
    assert plot.locator(".last").inner_text() == "2.325 €"
    assert "675 €" in page.locator(".forecastSummary").inner_text()
    assert "27.1.2027 – 25.2.2027" in page.locator(".forecast").inner_text()
    assert "24.02." in page.locator(".budgetWarning").inner_text()
    assert "-32,48 €" in page.locator(".forecastBudget").inner_text()
    assert "4.200 €" in page.locator(".legend").inner_text()
    assert page.locator(".plannedEvents .row").count() == 3
    for width in (320, 980, 1380):
        page.set_viewport_size({"width": width, "height": 900})
        capture(page, f"next-period-{width}")
        # A taller plan or payments list must not spread out the categories.
        assert page.locator(".day").evaluate("""card => {
            const bounds = node => node.getBoundingClientRect()
            const heading = card.querySelector('.allowanceHeading')
            const first = card.querySelector('.meter .grow')
            const last = card.querySelector('.meter:last-child .grow')
            return bounds(first).top - bounds(heading).bottom < 32 &&
                   bounds(card).bottom - bounds(last).bottom < 48
        }""")
    plot.press("Home")
    assert "27.1.2027" in plot.get_attribute("aria-valuetext")
    assert page.locator(".dayAmounts strong").all_inner_texts() == ["4.055 €", "580 €"]
    assert "Studio" in page.locator("#forecastDay").inner_text()
    plot.press("End")
    assert "25.2.2027" in plot.get_attribute("aria-valuetext")
    assert page.locator(".nextDay").is_disabled()
    plot.press("Escape")
    click(page, "go", "forecast")
    assert page.locator(".seg .chosen").get_attribute("data-key") == "preview"
    assert page.locator(".forecastGrid .big").inner_text() == "2.325 €"
    assert page.locator(".plannedEvents .row").count() == 3
    assert "für heute" not in page.locator("#forecastModel > p").first.inner_text()
    page.locator(".legend .variableLink").click()
    assert "600 €" in page.locator(".variableDetails .costSummary").inner_text()
    click(page, "close")
    click(page, "horizon", "period")
    assert plot.locator(".last").inner_text() == closing
    click(page, "go", "home")
    click(page, "budgetStep", "1")
    page.wait_for_selector('.forecast .first:has-text("2.325")')
    click(page, "today")
    page.wait_for_selector(".metrics")
    assert plot.locator(".last").inner_text() == closing
    click(page, "budgetStep", "-1")
    page.wait_for_selector('.forecast:has-text("Monatsvergleich")')
    assert not plot.count()

    page.goto(url + "savings-period/")
    click(page, "budgetStep", "1")
    page.wait_for_selector(".forecastSummary")
    assert "Unbestätigtes Gehalt" in page.locator(".forecast").inner_text()
    assert "450 €" in page.locator(".plan").inner_text()
    assert "9,99 € reserviert" in page.locator(".day").inner_text()
    assert page.locator(".availableToggle b").inner_text() == "1.870,03 €"

    page.goto(url + "two-accounts/")
    click(page, "go", "forecast")
    click(page, "horizon", "preview")
    assert plot.locator(".last").inner_text() == "550 €"
    page.locator("#accountRows .row").filter(has_text="Zweites Girokonto").click()
    detail = page.locator("#dialog")
    assert "-70 €" in detail.inner_text() and "-190 €" in detail.inner_text()
    assert detail.inner_text().count("Vermieter") == 1
    click(page, "close")

    # This household has enough scheduled payments to stretch both adjacent cards.
    click(page, "go", "home")
    click(page, "budgetStep", "1")
    page.wait_for_selector(".homegrid .plannedEvents")
    assert page.locator(".homegrid").evaluate("""grid => {
        const payments = grid.querySelector('.plannedEvents')
        return ['.plan', '.day'].every(selector => {
            const card = grid.querySelector(selector)
            const gap = card.getBoundingClientRect().bottom - card.lastElementChild.getBoundingClientRect().bottom
            return card.offsetHeight < payments.offsetHeight && gap <= parseFloat(getComputedStyle(card).paddingBottom) + 2
        })
    }""")

    page.goto(url + "reservations/")
    click(page, "budgetStep", "1")
    page.wait_for_selector(".forecastSummary")
    assert plot.locator(".first").inner_text() == "500 €"
    assert plot.locator(".last").inner_text() == "450 €"
    assert page.locator(".availableToggle b").inner_text() == "150 €"
    for _ in range(11):
        with page.expect_response("**/api/state"):
            click(page, "budgetStep", "1")
    page.wait_for_selector('.forecast:has-text("reicht bis zum 27.12.2027")')
    assert not plot.count()

    page.goto(url + "pending/")
    click(page, "budgetStep", "1")
    page.wait_for_selector('.forecast:has-text("Gehalt steht noch aus")')
    assert not plot.count()


def test_forecast_days(page, url):
    page.goto(url + "drop/")
    page.set_viewport_size({"width": 390, "height": 840})
    plot = page.get_by_role("slider", name="Tag der Kontoprognose")
    panel = page.locator("#forecastDay")
    amounts = panel.locator(".dayAmounts strong")
    page.locator(".firstMinus").click()
    assert plot.get_attribute("aria-valuenow") == "12"
    for _ in range(5):
        plot.press("ArrowLeft")
    assert amounts.all_inner_texts() == ["29,84 €", "154,84 €"]
    assert "Hausverwaltung" in panel.inner_text() and "Werkstatt" not in panel.inner_text()
    assert "-6,45 €" in panel.locator(".dayEstimate").inner_text()
    page.get_by_role("button", name="Nächster Tag").click()
    assert amounts.all_inner_texts() == ["23,39 €", "148,39 €"]
    assert "keine Buchungen" in panel.inner_text() and "Hausverwaltung" not in panel.inner_text()
    page.get_by_role("button", name="Vorheriger Tag").click()
    assert "Hausverwaltung" in panel.inner_text()
    page.locator(".closeDay").click()
    assert not panel.is_visible()
    click(page, "go", "forecast")
    for width in (1380, 320):
        page.set_viewport_size({"width": width, "height": 900})
        # Select by horizontal position between axis labels, away from the line.
        box = plot.bounding_box()
        plot.click(position={"x": box["width"] * (18 + 664 * 15 / 31) / 700, "y": 10})
        assert amounts.all_inner_texts() == ["1.178,23 €", "103,23 €"]
        assert "Werkstatt" in panel.inner_text() and "+1.200 €" in panel.inner_text()
        assert not page.locator(".minusDetails").is_visible()
        capture(page, f"day-details-{width}")
        plot.press("Escape")
        assert page.locator(".minusDetails").is_visible()
    page.locator(".axis .negative").click()
    assert "-2,42 €" in panel.inner_text()
    click(page, "horizon", "365")
    assert not panel.is_visible()
    plot.press("End")
    assert page.locator(".nextDay").is_disabled()
    assert amounts.all_inner_texts() == ["17.805,65 €", "580,65 €"]
    assert "Studio" in panel.inner_text()
    plot.press("ArrowLeft")
    assert plot.get_attribute("aria-valuenow") == "365"
    plot.press("Home")
    assert page.locator(".prevDay").is_disabled()
    assert amounts.all_inner_texts() == ["2.418,55 €", "193,55 €"]


def test_payday(page, url):
    page.goto(url + "pending/")
    forecast = page.locator('.metric[data-key="forecast"]')
    assert "Gehalt ausstehend" in forecast.inner_text()
    assert "Puffer" not in forecast.inner_text()
    forecast.click()
    assert page.locator(".seg .chosen").inner_text() == "Monatsende"
    assert "31.12.2026" in page.locator(".forecastGrid").inner_text()
    page.locator(".dayHint").click()
    assert "Gehalt ausstehend" in page.locator("#forecastDay").inner_text()

    page.goto(url + "payday/")
    page.wait_for_selector(".day")
    for width in (1380, 320):
        page.set_viewport_size({"width": width, "height": 940})
        assert page.locator(".metric strong").all_inner_texts() == ["3.030 €", "3.000 €", "200 €", "2.830 €"]
        assert "26.01." in forecast.inner_text()
        assert "1.930 € über dem Puffer" in forecast.inner_text()
        assert page.locator(".forecast .last").inner_text() == "2.830 €"
        assert page.locator(".forecast .pill").inner_text() == "1.930 € über dem Puffer"
        assert "Alltagsbudget laut Schätzung ab 06.01. überschritten" in page.locator(".budgetWarning").inner_text()
        assert not page.locator(".plot.withMinus").count()
        forecast.click()
        assert page.locator(".seg .chosen").inner_text() == "Zeitraumende"
        assert "Prognose für den 26.1.2027" in page.locator(".forecastGrid").inner_text()
        assert page.locator(".forecastGrid .big").inner_text() == "2.830 €"
        capture(page, f"payday-forecast-{width}")
        click(page, "horizon", "month")
        assert "Prognose für den 31.12.2026" in page.locator(".forecastGrid").inner_text()
        assert page.locator(".forecast .pill").inner_text() == "2.097,74 € über dem Puffer"
        assert "Gehalt für Januar" not in page.locator(".forecastGrid").inner_text()
        click(page, "horizon", "period")
        assert page.locator(".forecast .last").inner_text() == "2.830 €"
        click(page, "go", "home")
        assert "6,45 € pro Tag" in page.locator(".day").inner_text()
        assert "200 € verfügbar" in page.locator(".day").inner_text()
        dates = "22.12.2026 – 26.1.2027"
        assert dates in page.locator(".day").inner_text()
        assert dates in page.locator(".allocation").inner_text()
        assert "2.350 € offen" in page.locator(".fixed").inner_text()
        card = page.locator(".payday")
        assert "Bis zum nächsten Hauptgehalt" in card.inner_text()
        assert card.locator("strong").inner_text() == "2.398 €"
        assert "27.1.2027" in card.inner_text() and "Frei verfügbar für 31 Tage" in card.inner_text()
        assert "518 € Kindergeld und 1.200 € Gehalt eingerechnet" in card.inner_text()
        assert "2.350 € Fixkosten abgezogen" in card.inner_text()
        assert "680 €" not in card.inner_text()
        assert "48,57 € pro Tag" in card.inner_text()
        capture(page, f"payday-{width}")
        card.click()
        assert page.locator("#dialog .row b").all_inner_texts() == [
            "3.030 €", "-2.350 €", "1.200 €", "518 €"
        ]
        assert "Weiteres Gehalt" in page.locator("#dialog").inner_text()
        assert "680 € schon heute verfügbar" in page.locator("#dialog").inner_text()
        assert "15.1.2027" in page.locator("#dialog").inner_text()
        assert "Automatisch erkannt" in page.locator("#dialog").inner_text()
        capture(page, f"payday-calculation-{width}")
        click(page, "paydaySettings")
        assert page.locator('#paydaySettings [value="auto"]').is_checked()
        capture(page, f"payday-settings-{width}")
        click(page, "close")
        click(page, "allowanceDetails")
        amounts = page.locator("#dialog .allowanceSteps b, #dialog .row b").all_inner_texts()
        assert amounts == ["600 €", "-400 €", "200 €", "2.398 €"], amounts
        assert "6,45 € pro Tag" in page.locator("#dialog .costSummary").inner_text()
        capture(page, f"payday-details-{width}")
        click(page, "close")
        click(page, "go", "budget")
        assert dates in page.locator(".budgetPeriod").inner_text()
        assert "400 € von 600 € ausgegeben" in page.locator(".budgetPeriod").inner_text()
        capture(page, f"payday-budget-{width}")
        click(page, "limitDetails", "Freizeit")
        assert dates in page.locator("#dialog .costSummary").inner_text()
        assert "400 €" in page.locator("#dialog .costSummary").inner_text()
        click(page, "close")
        click(page, "go", "home")
    assert page.locator(".rank").count() == 1
    click(page, "topSelect", "Kino")
    assert "400 €" in page.locator("#rankDetail").inner_text()
    click(page, "go", "budget")
    with page.expect_request("**/api/budget") as request:
        page.click("#budget button[type=submit]")
    assert request.value.post_data_json["month"] == "2027-01"
    assert request.value.post_data_json["limits"] == {"Freizeit": 60000}
    page.wait_for_selector(".day")
    page.click(".day [data-act=bucket]")
    assert page.locator("[name=range]").input_value() == "payday"
    assert page.locator("#bookings .booking").count() == 1
    click(page, "resetFilter")
    page.select_option("[name=range]", "month")
    page.select_option("[name=range]", label="Ausgabenzeitraum")
    period = page.locator("#paydayRange")
    summary = page.locator("#bookings .smalltitle")
    rows = page.locator("#bookings .booking")
    assert "Seit dem letzten Hauptgehalt · Studio" in period.inner_text()
    assert "22.12.2026" in period.inner_text() and "27.12.2026" in period.inner_text()
    assert rows.count() == 2 and "Summe 2.600 €" in summary.inner_text()
    if screens:
        page.wait_for_selector("#toast", state="hidden")
    for width in (1380, 390, 320):
        page.set_viewport_size({"width": width, "height": 940})
        capture(page, f"payday-entries-{width}")
    page.select_option("[name=type]", "expense")
    assert rows.count() == 1 and "Summe -400 €" in summary.inner_text()
    assert "22.12.2026" in period.inner_text()
    click(page, "paydaySettings")
    page.get_by_role("radio", name="Werkstatt").check()
    page.click("#paydaySettings button[type=submit]")
    page.wait_for_selector("#paydayRange:has-text('Werkstatt')")
    assert "10.12.2026" in period.inner_text() and rows.count() == 1
    page.select_option("[name=type]", "")
    assert rows.count() == 4 and "Summe 4.318 €" in summary.inner_text()
    page.reload()
    page.wait_for_selector(".payday:has-text('10.1.2027')")
    assert card.locator("strong").inner_text() == "680 €"
    assert "10.12.2026 – 9.1.2027" in page.locator(".day").inner_text()
    assert "09.01." in forecast.inner_text() and "über dem Puffer" not in forecast.inner_text()
    assert "Fehlbetrag im Plan" in page.locator(".allocation").inner_text()
    assert "-388 €" in page.locator(".allocation").inner_text()
    assert "14,28 € pro Tag" in page.locator(".day").inner_text()
    click(page, "go", "settings")
    click(page, "paydaySettings")
    assert page.get_by_role("radio", name="Werkstatt").is_checked()
    page.get_by_role("radio", name="Vom 1. bis zum 1.").check()
    page.click("#paydaySettings button[type=submit]")
    page.wait_for_selector("#dialog", state="hidden")
    click(page, "go", "home")
    assert "Bis zum Monatsende" in card.inner_text() and "5 Tage" in card.inner_text()
    assert card.locator("strong").inner_text() == "3.030 €"
    assert "1.12.2026 – 31.12.2026" in page.locator(".day").inner_text()
    assert "Monatsende" in forecast.inner_text() and "1.930 € über dem Puffer" in forecast.inner_text()
    forecast.click()
    assert page.locator(".seg .chosen").inner_text() == "Monatsende"
    assert not page.locator('[data-act="horizon"][data-key="period"]').count()
    click(page, "go", "home")
    assert "40 € pro Tag" in page.locator(".day").inner_text()
    card.click()
    assert "1.1.2027" in page.locator("#dialog").inner_text()
    click(page, "showEntries", "payday")
    assert page.locator("[name=range]").input_value() == "payday"
    assert "Seit Monatsbeginn" in period.inner_text() and "1.12.2026" in period.inner_text()
    assert rows.count() == 5 and "Summe 1.968 €" in summary.inner_text()
    click(page, "paydaySettings")
    page.get_by_role("radio", name="Jeweils nächstes Gehalt").check()
    page.click("#paydaySettings button[type=submit]")
    page.wait_for_selector("#paydayRange:has-text('Seit dem letzten Gehalt')")
    assert "22.12.2026" in period.inner_text() and rows.count() == 2
    click(page, "go", "home")
    page.wait_for_selector(".payday:has-text('10.1.2027')")
    assert "Bis zum nächsten Gehalt" in card.inner_text()
    assert "367,74 €" in page.locator(".day").inner_text()
    assert "32,26 € über Plan" in page.locator(".day").inner_text()
    click(page, "go", "budget")
    assert "anteilig" in page.locator(".budgetPeriod").inner_text()
    assert "32,26 € über Plan" in page.locator(".budgetPeriod.alert").inner_text()
    assert page.locator("#limitRows input").input_value() == "600,00"
    if screens:
        page.wait_for_selector("#toast", state="hidden")
    capture(page, "payday-split")
    with page.expect_request("**/api/budget") as request:
        page.click("#budget button[type=submit]")
    assert request.value.post_data_json["limits"] == {"Freizeit": 60000}
    page.wait_for_selector(".day")
    click(page, "budgetStep", "-1")
    page.wait_for_selector(".switchBack")
    assert not page.locator(".payday").count()
    assert "10.12.2026 – 21.12.2026" in page.locator(".day").inner_text()
    click(page, "showEntries", "budget")
    assert page.locator("[name=from]").input_value() == "2026-12-10"
    assert page.locator("[name=to]").input_value() == "2026-12-21"
    assert page.locator("#bookings .booking").count() == 2
    click(page, "go", "home")
    click(page, "today")
    page.wait_for_selector(".payday")
    click(page, "go", "forecast")
    assert "Prognose für den 9.1.2027" in page.locator(".forecastGrid").inner_text()
    assert "bereits überschritten" in page.locator(".budgetWarning").inner_text()
    assert not page.locator(".budgetLine").count()
    assert "Gehalt für Januar 2027" not in page.locator(".forecastGrid").inner_text()
    click(page, "go", "home")
    click(page, "go", "income")
    click(page, "editIncome")
    assert page.get_by_label("Budgetmonat für das Gehalt").input_value() == "auto"
    capture(page, "payday-source")
    page.select_option("#sourceEdit [name=salaryMonth]", "current")
    page.click("#sourceEdit button[type=submit]")
    page.wait_for_selector(".incomeSource:has-text('Eingangsmonat')")
    page.reload()
    page.wait_for_selector(".day")
    assert page.locator(".metric strong").all_inner_texts()[2] == "0 €"
    assert "0 € pro Tag" in page.locator(".day").inner_text()
    assert "Gehalt für Januar" not in page.locator(".day").inner_text()


def test_budget_history(page, url):
    page.goto(url + "demo/")
    page.set_viewport_size({"width": 1380, "height": 990})
    click(page, "budgetHistory")
    root = page.locator("#budgetHistory")
    figures = root.locator(".historyFigures strong")
    assert figures.all_inner_texts() == ["5.100 €", "4.590 €", "-510 €"]
    assert root.locator(".historyColumn").count() == 6
    root.locator('[data-count="12"]').click()
    assert root.locator(".historyColumn").count() == 12
    root.locator('[data-offset="-2"]').click()
    assert figures.all_inner_texts() == ["4.810 €", "4.873 €", "+63 €"]
    capture(page, "budget-history")
    root.locator('[data-offset="-1"]').click()
    root.locator('[data-scope="expense:Lebensmittel & Drogerie"]').click()
    assert figures.all_inner_texts() == ["850 €", "862 €", "+12 €"]
    assert "Lidl" in root.locator(".historyIncrease").inner_text()
    last = root.locator(".historyBooking").first
    assert "Lidl" in last.inner_text() and "Davon 12 € über Plan" in last.inner_text()
    last.locator("summary").click()
    assert "Kartenzahlung" in last.inner_text()
    for width in (320, 390, 1380):
        page.set_viewport_size({"width": width, "height": 844})
        root.locator('[data-count="6"]').click()
        assert root.locator('[aria-pressed=true].historyColumn').get_attribute("data-offset") == "-1"
        assert page.locator("#dialog").evaluate("el => el.scrollWidth <= el.clientWidth")
        capture(page, f"budget-category-{width}")
        root.locator('[data-count="12"]').click()
    root.locator("select").select_option("expenses")
    assert figures.all_inner_texts() == ["4.050 €", "4.037 €", "-13 €"]
    root.locator("select").select_option("saving:plan")
    assert "Kinderkonto" in root.inner_text()
    click(page, "close")
    click(page, "go", "budget")
    page.fill("#budget [name=income]", "5510")
    click(page, "costDetails", "housing")
    page.locator("#dialog [data-act=budgetHistory]").click()
    assert root.locator("select").input_value() == "expense:housing"
    click(page, "close")
    assert page.locator("#budget [name=income]").input_value() == "5510"
    click(page, "budgetStep", "1")
    page.wait_for_selector(".draftHint")
    assert "Grundbeträge aus Dezember 2026" in page.locator(".draftHint").inner_text()
    click(page, "budgetHistory")
    assert "27.12.2026" in root.locator(".historySummary").inner_text()
    click(page, "close")

    page.goto(url + "insurance/")
    page.set_viewport_size({"width": 390, "height": 900})
    click(page, "budgetHistory")
    root.locator('[data-scope="expense:Mobilität"]').click()
    assert figures.all_inner_texts() == ["1.000 €", "1.020 €", "+20 €"]
    assert "200 € Grundbetrag + 800 €" in root.inner_text()
    assert root.locator(".historyBooking .negative").count() == 1
    assert "Davon 20 € über Plan" in root.locator('.historyBooking:has-text("Werkstatt")').inner_text()
    assert root.locator('.historyBooking:has-text("automatisch eingeplant")').count() == 2
    capture(page, "budget-insurance")
    root.locator('[data-offset="-1"]').click()
    assert figures.all_inner_texts() == ["–", "90 €", "–"]
    assert "fehlt ein gespeicherter Monatsplan" in root.inner_text()
    assert not root.locator(".historyBooking .negative").count()
    click(page, "close")
    click(page, "budgetStep", "1")
    page.wait_for_selector(".draftHint")
    assert "200 €" in page.locator('.plan [data-key="Mobilität"]').inner_text()
    assert "Kfz" not in page.locator(".plan").inner_text()
    click(page, "budgetStep", "-1")
    page.wait_for_selector('.plan [data-key="Mobilität"]:has-text("Kfz")')
    click(page, "go", "budget")
    field = page.locator('#budget [name="Mobilität"]')
    assert field.input_value() == "1000,00"
    field.fill("750")
    page.click("#budget button[type=submit]")
    page.wait_for_selector(".plan")
    click(page, "budgetHistory")
    root.locator('[data-scope="expense:Mobilität"]').click()
    assert figures.all_inner_texts() == ["750 €", "1.020 €", "+270 €"]
    assert "Davon 50 € über Plan" in root.locator('.historyBooking:has-text("Kfz-Versicherung B")').inner_text()
    assert "220 € über Plan" in root.locator('.historyBooking:has-text("Werkstatt")').inner_text()
    click(page, "close")


def insurance_demo(folder):
    app = create_app(folder, True, True)
    data = ledger.empty()
    account = ledger.add_account(data, "Giro", "budget", 300000)
    for day, name, amount, period in (
        ("2026-11-18", "Tankstelle", -9000, ""),
        ("2026-12-05", "Kfz-Versicherung A", -45000, "year"),
        ("2026-12-10", "Werkstatt", -22000, ""),
        ("2026-12-18", "Kfz-Versicherung B", -35000, "quarter"),
    ):
        ledger.ingest(data, account, 300000, [(day, name, "", amount, "")])
        fields = dict(category="Mobilität")
        if period:
            fields["period"] = period
        ledger.edit(data, next(reversed(data["entries"])), fields)
    ledger.change(data, "budget", dict(
        month="2026-12", income=300000, housing=0, fixed=0, limits={"Mobilität": 20000},
    ), NOW)
    app.extensions["active"].vault.data = data
    return app


def test_budget_colors(page, url):
    page.goto(url + "colors/")
    page.wait_for_selector(".day .meter")

    def check(category, tone):
        row = page.locator(f'.day .meter[data-key="{category}"]')
        for part in ("dot", "remaining", "bar"):
            assert row.locator(f".{part}.{tone}").count() == 1, (category, part, tone)
        width = row.locator(".bar > span").evaluate("el => el.getBoundingClientRect().width")
        assert (width == 0) == (tone in ("muted", "red"))

    check("Lebensmittel & Drogerie", "orange")  # Exactly 20% left.
    check("Mobilität", "orange")
    check("Freizeit & Alltag", "green")
    click(page, "go", "budget")
    page.fill('#limitRows [name="Lebensmittel & Drogerie"]', "680,01")
    page.fill('#limitRows [name="Mobilität"]', "370")
    page.fill('#limitRows [name="Freizeit & Alltag"]', "379,99")
    page.click("#budget button[type=submit]")
    page.wait_for_selector(".day .meter")
    check("Lebensmittel & Drogerie", "orange")  # One cent left.
    check("Mobilität", "muted")  # Exactly at the limit.
    check("Freizeit & Alltag", "red")  # One cent over.


def test_cost_assignment(page, url):
    page.goto(url + "budget/")
    page.set_viewport_size({"width": 390, "height": 844})
    click(page, "go", "budget")
    click(page, "addLimit")
    page.select_option("#limit [name=category]", "Drogerie")
    page.fill("#limit [name=amount]", "120")
    page.click("#limit button[type=submit]")
    click(page, "delLimit", "Mobilität")
    page.fill("#budget [name=income]", "5200")
    page.fill("#budget [name=Drogerie]", "123,45")
    click(page, "costDetails", "housing")
    change = page.get_by_role("button", name="Zuordnung ändern für Stadtwerke")
    change.click()
    assert page.locator("#assignment select").input_value() == "auto"
    page.select_option("#assignment select", "fixed")
    for width in (1380, 320, 390):
        page.set_viewport_size({"width": width, "height": 844})
        capture(page, f"assignment-{width}")
    click(page, "cancelAssignment")
    assert page.locator(".costSummary strong").inner_text() == "1.600 €"
    change.click()
    page.select_option("#assignment select", "fixed")
    page.click("#assignment button[type=submit]")
    page.wait_for_selector("#dialog .costSummary:has-text('1.385')")
    assert page.locator("#budget [name=housing]").input_value() == "1385,00"
    assert page.locator("#budget [name=fixed]").input_value() == "840,00"
    page.locator("#dialog [data-act=costDetails]").click()
    assert "Manuell zugeordnet" in page.locator("#dialog").inner_text()
    assert page.locator(".costSummary strong").inner_text() == "840 €"
    click(page, "close")
    click(page, "limitDetails", "Drogerie")
    page.locator("#dialog .booking").first.click()
    page.select_option("#edit [name=cat]", "Freizeit")
    page.click("#edit button[type=submit]")
    page.wait_for_selector("#dialog .costSummary:has-text('0 €')")
    assert page.locator("#dialog .booking").count() == 0
    click(page, "close")
    assert page.locator("#budget [name=income]").input_value() == "5200"
    assert page.locator("#budget [name=Drogerie]").input_value() == "123,45"
    assert page.locator("#budget [name=Mobilität]").count() == 0
    page.reload()
    click(page, "costDetails", "fixed")
    assert "Im Monatsplan" not in page.locator(".costSummary").inner_text()
    assert page.locator(".costSummary strong").inner_text() == "840 €"
    change.click()
    assert page.locator("#assignment select").input_value() == "fixed"
    page.select_option("#assignment select", "auto")
    page.click("#assignment button[type=submit]")
    page.wait_for_selector("#dialog .costSummary strong:has-text('625')")
    assert page.locator("#dialog [data-act=costBookings]").count() == 4
    page.get_by_role("button", name="Zuordnung ändern für Vodafone").click()
    click(page, "editCostBooking")
    assert "Vodafone" in page.locator("#edit").inner_text()
    page.select_option("#edit [name=cat]", "Energie")
    page.click("#edit button[type=submit]")
    page.wait_for_selector("#dialog .costSummary strong:has-text('1.640')")
    page.get_by_role("button", name="Zuordnung ändern für Vodafone").click()
    page.select_option("#assignment select", "variable")
    assert "Beendet die Wiederholung" in page.locator("#assignment").inner_text()
    page.click("#assignment button[type=submit]")
    page.wait_for_selector("#dialog .note:has-text('variablen Ausgaben')")
    assert page.locator("#dialog .costSummary strong").inner_text() == "1.600 €"
    click(page, "close")


def old_budget_app(folder):
    root = Path(folder) / "old-budget"
    root.mkdir()
    data = demo.example()
    data["categoryAssignments"] = {"Mobilität": {"recurring": "Mobilität"}}
    for row in data["entries"].values():
        if row["name"] == "Autohaus Nord":
            row["category"] = "Mobilität"
        elif row["name"] == "Wasserverband":
            row["costGroup"] = "Freizeit & Alltag"
    data["budgets"] = {"2025-12": dict(data["budgets"]["2025-12"], housing=168000)}
    del data["budgetSavings"]
    Vault(root / "konto.vault").open(OLD, data)
    return create_app(root, False, True)


def test_budget_update(page, url):
    page.goto(url + "old-budget/")
    page.set_viewport_size({"width": 390, "height": 844})
    page.fill("#unlock [name=password]", OLD)
    page.click("#unlock button[type=submit]")
    click(page, "budgetUpdate")
    form = page.locator("#budgetUpdate")
    car = form.get_by_role("checkbox", name="Autohaus Nord")
    water = form.get_by_role("checkbox", name="Wasserverband")
    assert car.is_checked() and not water.is_checked()
    assert "800 €" in form.locator(".costSummary").inner_text()
    car.uncheck()
    assert "800 € → 450 €" in form.locator(".costSummary").inner_text()
    car.check()
    for width in (320, 390, 1380):
        page.set_viewport_size({"width": width, "height": 844})
        capture(page, f"budget-update-{width}")
    water.check()
    assert "500 € → 535 €" in form.locator(".costSummary").inner_text()
    form.locator("button[type=submit]").click()
    page.wait_for_selector("#dialog", state="hidden")
    assert not page.locator('[data-act="budgetUpdate"]').count()
    click(page, "go", "budget")
    assert page.locator("#budget [name=housing]").input_value() == "1645,00"
    assert page.locator("#budget [name=fixed]").input_value() == "275,00"
    assert page.locator("#budget [name=Mobilität]").input_value() == "800,00"
    click(page, "lock")


def annual_demo(folder, *, inherited=False):
    app = create_app(folder, True, True)
    data = ledger.empty()
    account = ledger.add_account(data, "Giro", "budget", 100000)
    for day, name, category, amount in (
        ("2025-11-25", "Kfz-Vormonat", "Mobilität", -12500),
        ("2025-12-29", "Kfz-Beitrag", "Mobilität", -30000),
        ("2025-12-31", "Haftpflicht Versicherung Musterstraße 12 bis 16" if inherited else "Haftpflicht",
         "Versicherungen", -4567 if inherited else -5000),
        ("2026-12-07", "Sportverein", "Sport", -6000),
    ):
        ledger.ingest(data, account, 100000, [(day, name, "Beitrag", amount, "")])
        ledger.edit(data, next(reversed(data["entries"])), dict(category=category, period="year"))
    ledger.change(data, "budget", dict(
        month="2026-11" if inherited else "2026-12", income=100000, housing=0, fixed=5000,
        limits={"Mobilität": 20000, "Sport": 10000}
    ), NOW)
    app.extensions["active"].vault.data = data
    return app


def test_automatic_budget(page, url):
    page.goto(url + "rollover/")
    page.wait_for_selector(".plan")
    assert "Automatisch aus November 2026 übernommen" in page.locator(".plan .draftHint").inner_text()
    assert "500 €" in page.locator('.plan [data-key="Mobilität"]').inner_text()
    bill = page.locator('.plan [data-key="fixed"] small.spread')
    for width in (1380, 980, 390, 320):
        page.set_viewport_size({"width": width, "height": 844})
        bill.evaluate("el => el.scrollIntoView({block:'center'})")
        capture(page, f"plan-bill-{width}")
        assert bill.evaluate("""el => {
            const [name, amount] = el.children
            const price = amount.getBoundingClientRect()
            return price.height <= parseFloat(getComputedStyle(amount).lineHeight) + 1 &&
              price.right <= el.getBoundingClientRect().right + 1 &&
              name.getBoundingClientRect().right < price.left
        }""")
    click(page, "budgetHistory")
    root = page.locator("#budgetHistory")
    root.locator('[data-scope="expense:Mobilität"]').click()
    assert "Monatsplan automatisch übernommen" in root.inner_text()
    assert root.locator(".historyFigures strong").first.inner_text() == "500 €"
    click(page, "close")
    page.locator('.plan .draftHint button').click()
    field = page.locator('#budget [name="Mobilität"]')
    assert field.input_value() == "500,00"
    field.fill("527")
    page.click("#budget button[type=submit]")
    page.wait_for_selector(".plan")
    page.reload()
    page.wait_for_selector(".plan")
    assert not page.locator(".plan .draftHint").count()
    assert "527 €" in page.locator('.plan [data-key="Mobilität"]').inner_text()
    click(page, "budgetStep", "1")
    page.wait_for_selector(".plan .draftHint")
    assert "Entwurf" in page.locator(".plan .draftHint").inner_text()
    assert "227 €" in page.locator('.plan [data-key="Mobilität"]').inner_text()


def test_annual_bills(page, url):
    page.goto(url + "annual/")
    page.wait_for_selector(".plan")
    mobility = page.locator('.plan [data-key="Mobilität"]')
    assert "500 €" in mobility.inner_text() and "Kfz-Beitrag" in mobility.inner_text()
    assert "Kfz-Vormonat" not in mobility.inner_text()
    assert "offen" in mobility.inner_text()
    assert "gebucht" in page.locator('.plan [data-key="Sport"]').inner_text()
    assert "100 €" in page.locator('.plan [data-key="fixed"]').inner_text()
    mobility.click()
    assert "Jährlich" in page.locator("#dialog .periodCost").inner_text()
    assert "29.12.2026" in page.locator("#dialog .periodCost").inner_text()
    click(page, "close")
    click(page, "costDetails", "fixed")
    assert "Haftpflicht" in page.locator("#dialog .periodCost").inner_text()
    click(page, "close")
    click(page, "go", "budget")
    field = page.locator('#budget [name="Mobilität"]')
    assert field.input_value() == "500,00"
    assert page.locator("#budget [name=fixed]").input_value() == "100,00"
    assert page.locator("#budget [name=Sport]").input_value() == "160,00"
    assert "240 €" in page.locator("#budgetSummary").inner_text()
    assert "200 €" in page.locator('#budget [data-key="Mobilität"] .periodBase').inner_text()
    click(page, "limitDetails", "Sport")
    assert page.locator('#dialog .booking:has-text("Sportverein")').count() == 1
    assert not page.locator("#dialog .periodCost").count()
    click(page, "close")
    for width in (1380, 320, 390):
        page.set_viewport_size({"width": width, "height": 844})
        capture(page, f"annual-budget-{width}")
    field.fill("510")
    assert "210 €" in page.locator('#budget [data-key="Mobilität"] .periodBase').inner_text()
    with page.expect_request("**/api/budget") as request:
        page.click("#budget button[type=submit]")
    assert request.value.post_data_json["limits"] == {"Mobilität": 21000, "Sport": 10000}
    assert request.value.post_data_json["fixed"] == 5000
    page.wait_for_selector('.plan [data-key="Mobilität"]:has-text("510")')
    click(page, "budgetStep", "1")
    page.wait_for_selector('.plan [data-key="Mobilität"]:has-text("210")')
    assert "Kfz-Beitrag" not in mobility.inner_text()
    assert "Haftpflicht" not in page.locator(".plan").inner_text()
    click(page, "budgetStep", "-1")
    page.wait_for_selector('.plan [data-key="Mobilität"]:has-text("510")')
    click(page, "go", "forecast")
    late = page.locator('.row:has-text("Kfz-Vormonat")')
    assert "Überfällig seit 25.11.2026" in late.inner_text()
    assert "-125 €" in late.inner_text()


def regular_limit_demo(folder):
    app = create_app(folder, True, True)
    data = ledger.empty()
    account = ledger.add_account(data, "Giro", "budget", 300000)
    for day, name, amount, period in (
        ("2025-12-29", "Fahrzeug A", -25000, "year"),
        ("2026-09-30", "Fahrzeug B", -40000, "quarter"),
        ("2026-11-18", "Tankstelle", -2300, ""),
        ("2026-12-04", "Monatskarte", -5800, "month"),
        ("2026-12-09", "Leasingrate", -32050, "month"),
    ):
        ledger.ingest(data, account, 300000, [(day, name, "", amount, "")])
        fields = dict(category="Mobilität")
        if period:
            fields["period"] = period
        ledger.edit(data, next(reversed(data["entries"])), fields)
    data["categoryAssignments"] = {"Mobilität": {"recurring": "Mobilität"}}
    data["budgetUpdate"] = {}
    data["setup"] = True
    for month in ("2026-11", "2026-12"):
        data["budgets"][month] = dict(income=300000, housing=0, fixed=0, limits={"Mobilität": 0, "Sport": 7000})
    app.extensions["active"].vault.data = data
    return app


def test_regular_limit(page, url):
    page.goto(url + "regular-limit/")
    page.wait_for_selector(".plan")
    mobility = page.locator('.plan [data-key="Mobilität"]')
    field = page.locator('#budget [name="Mobilität"]')
    base = page.locator('#budget [data-key="Mobilität"] .periodBase')
    assert "650 €" in mobility.inner_text()
    assert "650 € reserviert" in page.locator('.day .meter[data-key="Mobilität"]').inner_text()
    click(page, "allowanceDetails")
    page.locator("#dialog .pendingPayments summary").click()
    assert "Fahrzeug A" in page.locator("#dialog .pendingPayments").inner_text()
    assert "Fahrzeug B" in page.locator("#dialog .pendingPayments").inner_text()
    click(page, "close")
    click(page, "go", "budget")
    assert field.input_value() == "1028,50"
    assert "bisher 0 €" in page.locator('#limitRows [data-act="limitDetails"][data-key="Mobilität"]').inner_text()
    assert base.inner_text() == "Grundbetrag 0 €"
    assert "1.098,50 €" in page.locator("#budgetSummary").inner_text()
    # No amount can be moved in the saved plan. The open draft must still
    # count both monthly payments exactly once on either assignment.
    for assignment in ("", "Mobilität"):
        click(page, "categoryBudget")
        page.select_option("#categoryBudget [name=category]", "Mobilität")
        page.select_option("#categoryBudget [name=recurring]", assignment)
        page.click("#categoryBudget button[type=submit]")
        page.wait_for_selector("#dialog", state="hidden")
        assert field.input_value() == "1028,50"
        assert page.locator("#budget [name=fixed]").input_value() == "0,00"
        assert base.inner_text() == "Grundbetrag 0 €"
        assert "1.098,50 €" in page.locator("#budgetSummary").inner_text()
    field.fill("1070")
    assert base.inner_text() == "Grundbetrag 41,50 €"
    assert "1.140 €" in page.locator("#budgetSummary").inner_text()
    click(page, "limitDetails", "Mobilität")
    assert "378,50 €" in page.locator("#dialog .smalltitle").first.inner_text()
    assert page.locator("#dialog .costItem").count() == 2
    assert "58 €" in page.locator('#dialog .costItem:has-text("Monatskarte")').inner_text()
    assert "320,50 €" in page.locator('#dialog .costItem:has-text("Leasingrate")').inner_text()
    assert page.locator("#dialog .periodCost").count() == 2
    for width in (1380, 320, 390):
        page.set_viewport_size({"width": width, "height": 844})
        capture(page, f"regular-limit-{width}")
    assert "1.028,50 € einsetzen" in page.locator('#dialog [data-act="useCost"]').inner_text()
    click(page, "useCost", "Mobilität")
    assert field.input_value() == "1028,50"
    assert base.inner_text() == "Grundbetrag 0 €"
    click(page, "go", "home")
    assert "650 €" in mobility.inner_text()
    click(page, "go", "budget")
    field.fill("1070")
    with page.expect_request("**/api/budget") as request:
        page.click("#budget button[type=submit]")
    assert request.value.post_data_json["limits"]["Mobilität"] == 42000
    page.wait_for_selector(".plan")
    assert "1.070 €" in mobility.inner_text()
    click(page, "go", "budget")
    assert field.input_value() == "1070,00"
    page.click("#budget button[type=submit]")
    page.wait_for_selector(".plan")
    assert "1.070 €" in mobility.inner_text()
    click(page, "budgetStep", "1")
    page.wait_for_selector(".draftHint")
    assert "378,50 €" in mobility.inner_text()
    click(page, "go", "budget")
    assert field.input_value() == "378,50"
    assert page.locator('#budget [name="Sport"]').input_value() == "70,00"
    assert base.inner_text() == "Grundbetrag 0 €"
    field.fill("0")
    click(page, "delLimit", "Sport")
    assert field.input_value() == "0,00"
    page.click("#budget button[type=submit]")
    page.wait_for_selector(".plan")
    click(page, "go", "budget")
    assert field.input_value() == "0,00"
    click(page, "budgetStep", "-1")
    page.wait_for_selector("#limitRows .periodBase:has-text('41,50')")
    assert field.input_value() == "1070,00"
    field.fill("600")
    assert base.inner_text() == "428,50 € unter den fälligen Zahlungen"
    page.click("#budget button[type=submit]")
    page.wait_for_selector(".plan")
    assert "600 €" in mobility.inner_text()
    click(page, "go", "budget")
    assert field.input_value() == "600,00"
    assert "670 €" in page.locator("#budgetSummary").inner_text()
    click(page, "budgetStep", "-1")
    page.wait_for_selector("#limitRows .periodBase", state="detached")
    assert field.input_value() == "0,00"


def long_period_demo(folder):
    app = create_app(folder, True, True)
    data = ledger.empty()
    account = ledger.add_account(data, "Giro", "budget", 274001)
    ledger.ingest(data, account, 274001, [
        (f"2026-{m:02}-{day}", "Studio", "Gehalt", 300000, "")
        for m, day in ((8, 28), (9, 28), (10, 28), (11, 27), (12, 23))
    ])
    for day in ("2026-11-25", "2026-12-26"):
        ledger.ingest(data, account, 274001, [(day, "Auto-Abo", "", -999, "")])
        fields = dict(category="Mobilität")
        if day == "2026-11-25":
            fields["period"] = "month"
        ledger.edit(data, next(reversed(data["entries"])), fields)
    ledger.record_balance(data["accounts"][account], 274001, "demo", NOW.isoformat(), "")
    data["categoryAssignments"] = {"Mobilität": {"recurring": "Mobilität"}}
    data["budgetUpdate"] = {}
    ledger.change(data, "budget", dict(month="2027-01", income=300000, housing=238002, fixed=0,
                                       limits={"Mobilität": 999}, regularLimits={"Mobilität": 999}), NOW)
    app.extensions["active"].vault.data = data
    return app


def savings_period_demo(folder):
    app = long_period_demo(folder)
    data = app.extensions["active"].vault.data
    account = next(iter(data["accounts"]))
    ledger.ingest(data, account, 274001, [("2026-12-03", "Leasing", "", -5000, "")])
    ledger.edit(data, next(reversed(data["entries"])), dict(period="month", category="Versicherungen"))
    data["budgets"]["2027-01"]["fixed"] = 5000
    ledger.change(data, "goal", dict(kind="goal", target=120000, name="Badarmaturen", due="2027-03-31"), demo.DAY)
    return app


def test_savings_period(page, url):
    page.goto(url + "savings-period/")
    page.set_viewport_size({"width": 320, "height": 860})
    page.wait_for_selector(".forecast")
    click(page, "go", "fixed")
    assert "23.12.2026 – 27.1.2027" in page.locator("#main").inner_text()
    lease = page.locator('.recurring:has-text("Leasing")')
    assert "Gebucht" not in lease.inner_text() and "Offen 03.01." in lease.inner_text()
    both = page.locator('.recurring:has-text("Auto-Abo")')
    assert "Gebucht am 26.12." in both.inner_text() and "Offen 25.01." in both.inner_text()
    capture(page, "period-fixed")
    click(page, "go", "saving")
    click(page, "goSavings", "goal")
    click(page, "goalDetail")
    detail = page.locator("#dialog")
    assert "23.12.2026 – 27.1.2027" in detail.inner_text()
    detail.locator(".savingsCalculation summary").click()
    amounts = detail.locator(".savingsCalculation").inner_text()
    assert "Ausgleich des Startminus" in amounts and "-250 €" in amounts
    assert "300 €" in amounts and "-400 €" in amounts and "100 €" in amounts
    capture(page, "period-savings")
    click(page, "close")


def test_long_period(page, url):
    page.goto(url + "long-period/")
    page.set_viewport_size({"width": 390, "height": 844})
    meter = page.locator('.day .meter[data-key="Mobilität"]')
    field = page.locator('#budget [name="Mobilität"]')
    assert meter.locator(".remaining.muted").inner_text() == "0 € frei"
    assert "9,99 € gebucht" in meter.inner_text() and "9,99 € reserviert" in meter.inner_text()
    assert meter.locator(".bar > i").evaluate("el => el.style.width") == "50%"
    meter.click()
    item = page.locator("#dialog .costItem")
    assert "26.12. gebucht" in item.inner_text() and "25.01. offen" in item.inner_text()
    assert "19,98 €" in item.inner_text()
    click(page, "close")
    for amount in ("19,98", "29,98", "12,00", "0,00"):
        click(page, "go", "budget")
        if amount == "19,98":
            assert field.input_value() == amount
            summary = page.locator("#budgetSummary")
            assert "Ausgleich des Startminus" in summary.inner_text()
            assert "-250 €" in summary.inner_text() and "zurückgerechnet" in summary.inner_text()
            assert summary.locator("strong").inner_text() == "350 €"
            field.fill("620")
            assert "Fehlbetrag im Plan" in summary.inner_text()
        field.fill(amount)
        page.click("#budget button[type=submit]")
        page.wait_for_selector(".day .meter")
        click(page, "go", "budget")
        assert field.input_value() == amount
        click(page, "go", "home")
    click(page, "budgetStep", "1")
    page.wait_for_selector(".draftHint")
    assert "9,99 €" in page.locator('.plan [data-key="Mobilität"]').inner_text()


def automatic_rates_demo(folder):
    app = create_app(folder, True, True)
    data = ledger.empty()
    account = ledger.add_account(data, "Giro", "budget", 100000)
    for day, name, category, amount, period in (
        ("2026-11-29", "Leasingrate", "Mobilität", -35000, "month"),
        ("2026-12-25", "Training", "Sport", -1000, "week"),
    ):
        ledger.ingest(data, account, 100000, [(day, name, "Beitrag", amount, "")])
        ledger.edit(data, next(reversed(data["entries"])), dict(category=category, period=period))
    ledger.change(data, "budget", dict(
        month="2026-12", income=100000, housing=0, fixed=0, limits={"Mobilität": 20000, "Sport": 5000}
    ), NOW)
    app.extensions["active"].vault.data = data
    return app


def test_automatic_rates(page, url):
    page.goto(url + "rates/")
    page.wait_for_selector(".plan")
    mobility = page.locator('.plan [data-key="Mobilität"]')
    assert "550 €" in mobility.inner_text() and "Leasingrate" in mobility.inner_text()
    assert "offen" in mobility.inner_text()
    assert "60 €" in page.locator('.plan [data-key="Sport"]').inner_text()
    mobility.click()
    assert "29.12. offen" in page.locator("#dialog .costItem").inner_text()
    click(page, "close")
    for fixed in ("0,00", "50,00"):
        click(page, "go", "budget")
        assert page.locator("#budget [name=Mobilität]").input_value() == "550,00"
        assert page.locator("#budget [name=Sport]").input_value() == "60,00"
        assert page.locator("#budget [name=fixed]").input_value() == fixed
        page.fill("#budget [name=fixed]", "50")
        assert "340 €" in page.locator("#budgetSummary .big").inner_text()
        page.click("#budget button[type=submit]")
        page.wait_for_selector(".plan")
        assert "550 €" in mobility.inner_text()
        assert "50 €" in page.locator('.plan [data-key="fixed"]').inner_text()
    click(page, "budgetStep", "1")
    page.wait_for_selector('.plan [data-key="Sport"]:has-text("100")')
    click(page, "limitDetails", "Sport")
    assert "50 €" in page.locator("#dialog .costItem").inner_text()
    assert page.locator("#dialog .costItem").inner_text().count("offen") == 5
    capture(page, "automatic-weekly-limit")
    click(page, "close")


def test_recurring_mobility(page, url):
    page.goto(url + "mobility/")
    page.set_viewport_size({"width": 390, "height": 844})
    click(page, "go", "budget")
    click(page, "costDetails", "fixed")
    pencil = page.get_by_role("button", name="Zuordnung ändern für Autohaus Nord")
    pencil.click()
    click(page, "editCostBooking")
    page.select_option("#edit [name=cat]", "Mobilität")
    page.click("#edit button[type=submit]")
    page.wait_for_selector("#dialog .costItem:has-text('Mobilität')")
    click(page, "close")
    assert page.locator("#budget [name=fixed]").input_value() == "275,00"
    assert page.locator("#budget [name=Mobilität]").input_value() == "800,00"
    assert "450 €" in page.locator('#budget [data-key="Mobilität"] .periodBase').inner_text()
    # The demo starts 1,240 euros in the red. Moving the car payment must
    # leave the original plan difference of 400 less that opening deficit.
    assert "-840 €" in page.locator("#budgetSummary .big").inner_text()
    click(page, "limitDetails", "Mobilität")
    assert "Automatisch im Zeitraum" in page.locator("#dialog").inner_text()
    assert "350 €" in page.locator("#dialog .costItem").inner_text()
    click(page, "close")
    page.fill("#budget [name=Mobilität]", "")
    click(page, "categoryBudget")
    page.select_option("#categoryBudget [name=category]", "Mobilität")
    target = page.locator("#categoryBudget [name=recurring]")
    target.select_option("Mobilität")
    assert not target.evaluate("el => el.validity.valid")
    assert "vervollständigen" in page.locator("#transferHint").inner_text()
    target.select_option("")
    assert target.evaluate("el => el.validity.valid")
    click(page, "close")
    page.fill("#budget [name=fixed]", "721,03")
    page.fill("#budget [name=Mobilität]", "851,95")
    page.fill("#budget [name=income]", "5712")
    before = page.locator("#budgetSummary .big").inner_text()
    click(page, "categoryBudget")
    page.select_option("#categoryBudget [name=category]", "Mobilität")
    assert target.input_value() == ""
    assert target.locator("option").all_text_contents()[1:] == page.locator(
        "#categoryBudget [name=single] option"
    ).all_text_contents()[1:]
    target.select_option("Mobilität")
    assert "350 €" in page.locator("#transferHint").inner_text()
    for width in (1380, 320, 390):
        page.set_viewport_size({"width": width, "height": 844})
        capture(page, f"recurring-mobility-{width}")
    page.click("#categoryBudget button[type=submit]")
    page.wait_for_selector("#dialog", state="hidden")
    assert page.locator("#budget [name=fixed]").input_value() == "721,03"
    assert page.locator("#budget [name=Mobilität]").input_value() == "851,95"
    assert page.locator("#budget [name=income]").input_value() == "5712"
    assert page.locator("#budgetSummary .big").inner_text() == before
    click(page, "costDetails", "fixed")
    assert not pencil.count()
    click(page, "close")
    click(page, "limitDetails", "Mobilität")
    assert page.locator(".costSummary strong").inner_text() == "720 €"
    assert page.locator("#dialog .booking:has-text('Autohaus Nord')").count() == 1
    capture(page, "mobility-limit")
    pencil.click()
    assert "Automatisch · Mobilität" in page.locator("#assignment option:checked").inner_text()
    page.select_option("#assignment select", "fixed")
    page.click("#assignment button[type=submit]")
    page.locator("#dialog .note [data-act=costDetails]").click()
    assert page.locator("#budget [name=fixed]").input_value() == "1071,03"
    assert page.locator("#budget [name=Mobilität]").input_value() == "501,95"
    pencil.click()
    page.select_option("#assignment select", label="Mobilität")
    page.click("#assignment button[type=submit]")
    page.locator("#dialog .note [data-act=costDetails]").click()
    assert "Manuell zugeordnet" in page.locator("#dialog .costItem").inner_text()
    pencil.click()
    assert page.locator("#assignment option:checked").inner_text() == "Mobilität"
    click(page, "close")
    assert page.locator("#budgetSummary .big").inner_text() == before
    page.reload()
    click(page, "go", "budget")
    # Only the actual transfer is saved until the user applies the draft.
    assert page.locator("#budget [name=fixed]").input_value() == "275,00"
    assert page.locator("#budget [name=Mobilität]").input_value() == "800,00"
    assert page.locator("#budget [name=income]").input_value() == "5500,00"
    page.click("#budget button[type=submit]")
    page.wait_for_selector(".forecast")
    click(page, "go", "budget")
    assert page.locator("#budget [name=fixed]").input_value() == "275,00"
    assert page.locator("#budget [name=Mobilität]").input_value() == "800,00"
    click(page, "go", "settings")
    click(page, "categoryBudget")
    page.select_option("#categoryBudget [name=category]", "Mobilität")
    assert target.input_value() == "Mobilität"
    assert page.locator("#categoryBudget [name=single]").input_value() == ""
    page.select_option("#categoryBudget [name=category]", "Telefon & Internet")
    target.select_option("Mobilität")
    assert "75 €" in page.locator("#transferHint").inner_text()
    page.click("#categoryBudget button[type=submit]")
    page.wait_for_selector("#dialog", state="hidden")
    click(page, "go", "budget")
    assert page.locator("#budget [name=fixed]").input_value() == "200,00"
    assert page.locator("#budget [name=Mobilität]").input_value() == "875,00"
    click(page, "go", "home")
    click(page, "go", "forecast")
    click(page, "horizon", "30")
    assert "Mobilität" in page.locator("#main .row:has-text('Autohaus Nord')").inner_text()
    capture(page, "mobility-forecast")


def test_category_scope(page, url):
    page.goto(url + "demo/")
    page.set_viewport_size({"width": 390, "height": 844})
    click(page, "go", "entries")
    page.fill("#query", "PayPal")
    click(page, "bookingEdit")
    assert page.locator(".categoryScope").is_hidden()
    page.select_option("#edit [name=cat]", "Freizeit")
    scope = page.locator(".categoryScope")
    assert scope.get_by_label("Nur diese Buchung").is_checked()
    scope.get_by_label("Diese und künftige Buchungen", exact=True).check()
    page.select_option("#edit [name=cat]", "")
    assert page.locator(".categoryScope").is_hidden()
    page.select_option("#edit [name=cat]", "+")
    assert scope.get_by_label("Nur diese Buchung").is_checked()
    page.fill("#edit [name=custom]", "Onlinekäufe")
    scope.get_by_label("Alle bisherigen und künftigen Buchungen").check()
    hint = page.locator(".categoryScope small").inner_text()
    assert "Ausgaben an „PayPal“" in hint and "mehrere Händler" in hint
    capture(page, "category-scope")
    page.click("#edit button[type=submit]")
    page.wait_for_selector("#dialog", state="hidden")
    page.select_option(".filter [name=range]", "all")
    tags = page.locator(".booking .tag")
    assert tags.all_inner_texts() == ["Onlinekäufe"] * 13

    # New payments use the rule automatically. A subsequent change keeps manual exceptions.
    for category in ("", "Digitales"):
        click(page, "newBooking")
        page.fill("#new [name=name]", "PayPal")
        page.fill("#new [name=amount]", "10")
        if category:
            page.select_option("#new [name=category]", category)
            scope.get_by_label("Alle bisherigen und künftigen Buchungen").check()
            page.select_option("#new [name=direction]", "in")
            assert "Eingänge von „PayPal“" in page.locator(".categoryScope small").inner_text()
            page.select_option("#new [name=direction]", "out")
        page.click("#new button[type=submit]")
        page.wait_for_selector("#dialog", state="hidden")
        if not category:
            assert tags.all_inner_texts() == ["Onlinekäufe"] * 14
    assert tags.all_inner_texts().count("Digitales") == 14
    assert tags.all_inner_texts().count("Onlinekäufe") == 1
    click(page, "bookingEdit")
    click(page, "merchantRule")
    assert page.locator("#rule [name=retro]").is_checked()
    assert page.locator("#rule [name=category]").input_value() == "Digitales"


def test_assignment_purpose(page, url):
    page.goto(url + "contracts/")
    page.set_viewport_size({"width": 390, "height": 844})
    click(page, "go", "entries")
    page.fill("#query", "Stadtwerke Test")
    purpose = page.locator("[name=assignmentPurpose]")
    matches = page.locator("#assignmentPreview")
    for ref in ("100", "200", "100"):
        click(page, "newBooking")
        page.fill("#new [name=name]", "Stadtwerke Test")
        page.fill("#new [name=amount]", "82")
        page.fill("#new [name=purpose]", "VK " + ref + " Abschlag")
        page.click("#new button[type=submit]")
        page.wait_for_selector("#dialog", state="hidden")
    click(page, "bookingEdit")
    page.select_option("#edit [name=cat]", "Mobilität")
    page.fill("#edit [name=note]", "Ladesäule")
    assert purpose.is_hidden()
    page.check(".noteScope [value=all]")
    assert "Notiz" in page.locator("#assignmentFilter").inner_text()
    purpose.fill("VK 200")
    click(page, "previewAssignment")
    page.wait_for_selector("#assignmentPreview .negative")
    page.click("#edit button[type=submit]")
    page.wait_for_selector("#edit + .error")
    purpose.fill("VK 100")
    page.check(".categoryScope [value=all]")
    assert "Kategorie und Notiz" in page.locator("#assignmentFilter").inner_text()
    click(page, "previewAssignment")
    page.wait_for_selector("#assignmentPreview b:text('2 Treffer')")
    assert "VK 200" not in matches.inner_text()
    for width in (320, 390):
        page.set_viewport_size({"width": width, "height": 844})
        page.locator("#assignmentFilter").scroll_into_view_if_needed()
        capture(page, f"assignment-purpose-{width}")
    purpose.fill("VK")
    assert not matches.inner_text()
    purpose.fill("VK 100")
    page.click("#edit button[type=submit]")
    page.wait_for_selector("#dialog", state="hidden")
    assert page.locator(".booking .bookingNote:text('Ladesäule')").count() == 2
    assert page.locator(".booking .tag").all_inner_texts() == ["Mobilität", "Wohnen", "Mobilität"]

    click(page, "newBooking")
    page.fill("#new [name=name]", "Stadtwerke Test")
    page.fill("#new [name=amount]", "95")
    page.fill("#new [name=purpose]", "VK 200 Abrechnung")
    page.fill("#new [name=note]", "Hausstrom")
    page.check(".noteScope [value=all]")
    purpose.fill("VK 200")
    click(page, "previewAssignment")
    page.wait_for_selector("#assignmentPreview b:text('1 Treffer')")
    page.click("#new button[type=submit]")
    page.wait_for_selector("#dialog", state="hidden")
    for ref, text in (("100", "Ladesäule"), ("200", "Hausstrom")):
        page.fill("#query", "VK " + ref)
        assert page.locator(f".booking .bookingNote:text('{text}')").count() == 2
    click(page, "bookingEdit")
    page.get_by_role("button", name="Notizregel bearbeiten").click()
    assert page.locator("#conditions [name=kind]").last.input_value() == "purpose"
    assert page.locator("#conditions [name=val]").last.input_value() == "VK 200"


def test_notes_and_categories(page, url):
    page.goto(url + "notes/")
    page.set_viewport_size({"width": 390, "height": 844})
    click(page, "go", "entries")
    page.fill("#query", "Amazon")
    assert page.locator(".booking").count() == 2
    click(page, "bookingEdit")
    assert page.locator(".noteScope").is_hidden()
    page.select_option("#edit [name=cat]", "Freizeit")
    page.fill("#edit [name=note]", "Neue Wohnung\nKüche & Bad")
    scope = page.locator(".noteScope")
    assert scope.get_by_label("Nur diese Buchung").is_checked()
    scope.get_by_label("Alle bisherigen und künftigen Buchungen").check()
    assert page.locator(".categoryScope").get_by_label("Nur diese Buchung").is_checked()
    capture(page, "booking-note")
    page.click("#edit button[type=submit]")
    page.wait_for_selector("#dialog", state="hidden")
    page.fill("#query", "wohnung küche")
    tags = page.locator(".booking .tag")
    assert tags.all_inner_texts() == ["Freizeit", "Einkäufe"]
    assert page.locator(".bookingNote").count() == 2
    capture(page, "noted-entries")
    page.locator(".booking").last.click()
    assert page.locator("[name=autoNote]").is_checked()
    page.fill("#edit [name=note]", "")
    assert not page.locator("[name=autoNote]").is_checked()
    page.click("#edit button[type=submit]")
    page.wait_for_selector("#dialog", state="hidden")
    assert tags.all_inner_texts() == ["Freizeit"]
    page.fill("#query", "Amazon")
    page.select_option(".filter [name=type]", "unnoted")
    assert tags.all_inner_texts() == ["Einkäufe"]
    click(page, "bookingEdit")
    page.check("[name=autoNote]")
    assert page.locator("#edit [name=note]").input_value() == "Neue Wohnung\nKüche & Bad"
    page.click("#edit button[type=submit]")
    page.wait_for_selector("#dialog", state="hidden")
    page.select_option(".filter [name=type]", "noted")
    assert tags.all_inner_texts() == ["Freizeit", "Einkäufe"]
    click(page, "bookingEdit")
    page.get_by_role("button", name="Notizregel bearbeiten").click()
    assert page.locator("#rule [name=note]").input_value() == "Neue Wohnung\nKüche & Bad"
    page.fill("#rule [name=note]", "Einrichtung")
    page.click("#rule button[type=submit]")
    page.wait_for_selector(".bookingNote:has-text('Einrichtung')", state="attached")

    click(page, "go", "budget")
    page.fill("#budget [name=income]", "5200")
    click(page, "categoryBudget")
    page.select_option("#categoryBudget [name=category]", "Einkäufe")
    assert "Freizeit & Alltag" in page.locator("[name=single] option:checked").inner_text()
    page.select_option("[name=single]", "housing")
    for width in (1380, 320, 390):
        page.set_viewport_size({"width": width, "height": 844})
        capture(page, f"category-budget-{width}")
    page.click("#categoryBudget button[type=submit]")
    page.wait_for_selector("#dialog", state="hidden")
    assert page.locator("#budget [name=income]").input_value() == "5200"
    click(page, "costDetails", "housing")
    assert page.locator(".costSummary strong").inner_text() == "1.600 €"
    assert "1.739" in page.locator(".costSummary").inner_text()
    assert "Amazon" in page.locator("[data-act=editSingleCost]").inner_text()
    capture(page, "category-housing")
    click(page, "editSingleCost")
    assert page.locator("#edit [name=note]").input_value() == "Einrichtung"
    click(page, "close")
    click(page, "go", "settings")
    click(page, "categoryBudget")
    page.locator("#dialog [data-act=categoryBudget]").click()
    assert page.locator("[name=single]").input_value() == "housing"
    page.select_option("[name=single]", "")
    page.click("#categoryBudget button[type=submit]")
    page.wait_for_selector("#dialog", state="hidden")
    click(page, "go", "budget")
    click(page, "limitDetails", "Freizeit & Alltag")
    assert page.locator("#dialog .booking:has-text('Amazon')").count() == 2
    click(page, "close")
    click(page, "categoryBudget")
    page.select_option("#categoryBudget [name=category]", "Telefon & Internet")
    page.select_option("[name=recurring]", "housing")
    page.click("#categoryBudget button[type=submit]")
    page.wait_for_selector("#dialog", state="hidden")
    click(page, "costDetails", "housing")
    assert "Vodafone" in page.locator("#dialog").inner_text()
    click(page, "close")


def check_vault_help(page):
    settings = page.locator("#unlock select, #security select").all()
    selected = [field.input_value() for field in settings]
    for topic, explanation in (
        ("AES", "Advanced Encryption Standard"),
        ("Argon2id", "Mebibyte"),
        ("Schlüsseldatei", "Sicherungen"),
    ):
        question = page.locator(".vaultHelp summary", has_text=topic)
        answer = page.locator(".vaultHelp p", has_text=explanation)
        assert not answer.is_visible()
        question.press("Enter")
        assert answer.is_visible()
        if topic == "AES":
            assert page.locator(".vaultHelp p", has_text="ChaCha20-Poly1305").is_visible()
        question.click()
        assert not answer.is_visible()
    assert [field.input_value() for field in settings] == selected


def test_offline(page, url):
    page.goto(url + "offline/")
    page.click("#unlock .securityOptions > summary")
    assert page.locator('#unlock input[type=password][autocomplete="new-password"]').count() == 2
    check_vault_help(page)
    password = "Beispiel mit Umlauten ö 27!"
    page.fill("[name=password]", password)
    page.fill("[name=again]", password)
    page.click("#unlock button[type=submit]")
    click(page, "account")
    page.fill("[name=balance]", "2.000,00")
    page.click("#account button[type=submit]")
    page.wait_for_selector('[data-act=step][data-key="4"]')
    click(page, "exitSetup")
    click(page, "go", "forecast")
    assert "Erste Schritte" in page.locator(".learningStatus").inner_text()
    click(page, "go", "home")
    click(page, "newBooking")
    page.fill("#new [name=name]", "EDEKA <test>")
    text = "Obst & Gemüse\n</textarea><b>Text</b>"
    page.fill("#new [name=note]", text)
    page.fill("#new [name=amount]", "13,75")
    page.click("#new button[type=submit]")
    page.wait_for_selector('.forecast:has-text("1.986,25")')
    click(page, "lock")
    page.wait_for_selector("#unlock")
    assert "EDEKA" not in page.content()
    assert "Gemüse" not in page.content()
    time.sleep(1.05)
    field = page.locator("#unlock [name=password]")
    submit = page.locator("#unlock button[type=submit]")
    pending = []
    page.route("**/offline/api/unlock", pending.append, times=1)
    field.fill("Falsches Passwort")
    height = submit.bounding_box()["height"]
    with page.expect_request("**/offline/api/unlock"):
        field.press("Enter")
    assert submit.inner_text() == "Tresor wird geöffnet …"
    assert submit.is_disabled() and field.is_disabled()
    assert submit.bounding_box()["height"] == height
    capture(page, "unlock-pending")
    pending[0].continue_()
    page.wait_for_selector('#toast:has-text("Passwort falsch")')
    assert submit.is_enabled() and submit.inner_text() == "Entsperren"
    assert field.is_editable() and not field.input_value()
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
    assert not page.locator(".bookingNote b").count()
    click(page, "bookingEdit")
    assert page.locator("#edit [name=note]").input_value() == text
    page.select_option("#edit [name=cat]", "+")
    page.fill("#edit [name=custom]", "Ärzte")
    page.click("#edit button[type=submit]")
    page.wait_for_selector(".booking .tag:text('Ärzte')")
    click(page, "bookingEdit")
    assert page.locator("#edit [name=cat]").input_value() == "Ärzte"
    assert page.locator("#edit [name=cat] option").all_text_contents()[2:4] == ["Ärzte", "Digitales"]
    click(page, "close")
    click(page, "go", "saving")
    click(page, "goalAdd", "reserve")
    page.fill("#goal [name=name]", "Kfz-Versicherung")
    page.fill("#goal [name=target]", "720")
    page.fill("#goal [name=due]", "2027-07-01")
    assert page.locator("#goal [name=rate]").input_value() == "102,86"
    page.fill("#goal [name=rate]", "110")
    page.click("#goal button[type=submit]")
    page.wait_for_selector('.savingGroup.picked:has-text("Kfz-Versicherung")')
    page.locator(".savingGroup.picked [data-act=goalDetail]").first.click()
    click(page, "goalEdit")
    assert page.locator("#goal [name=rate]").input_value() == "110,00"
    assert not page.locator("#goal [name=autoRate]").is_checked()
    click(page, "close")
    click(page, "goSavings", "plan")
    click(page, "goalAdd", "plan")
    page.fill("#goal [name=name]", "Sparen Lea")
    page.fill("#goal [name=rate]", "100")
    page.select_option("#goal [name=account]", value="external")
    page.click("#goal button[type=submit]")
    page.wait_for_selector('.savingGroup.picked:has-text("Sparen Lea")')
    page.locator(".savingGroup.picked [data-act=goalDetail]").first.click()
    page.wait_for_selector('#dialog:has-text("Externes Konto")')
    click(page, "close")
    click(page, "go", "budget")
    click(page, "costDetails", "housing")
    assert "Keine wöchentlichen" in page.locator("#dialog").inner_text()
    click(page, "close")
    page.fill("#budget [name=fixed]", "50")
    page.click("#budget button[type=submit]")
    page.wait_for_selector(".forecast")
    for month in (10, 11, 12):
        click(page, "newBooking")
        page.fill("#new [name=name]", "Stadtwerke")
        page.fill("#new [name=amount]", "79,95")
        page.fill("#new [name=date]", f"2026-{month}-04")
        page.click("#new button[type=submit]")
        page.wait_for_selector("#dialog", state="hidden")
    click(page, "costDetails", "housing")
    assert "Vorschlag" in page.locator("#dialog").inner_text()
    assert "Im Monatsplan" in page.locator(".costSummary").inner_text()
    page.locator("#dialog [data-key=budget]").click()
    assert page.locator("#budget [name=housing]").input_value() == "79,95"
    assert page.locator("#budget [name=fixed]").input_value() == "50,00"
    original = page.locator("#budgetSummary").inner_text()
    page.fill("#budget [name=housing]", "123")
    assert page.locator("#budgetSummary").inner_text() != original
    click(page, "costDetails", "housing")
    assert "123" in page.locator(".costSummary").inner_text()
    click(page, "useCost", "housing")
    assert page.locator("#budgetSummary").inner_text() == original
    page.get_by_label("Wohnen & Nebenkosten in Euro").fill("")
    click(page, "costDetails", "housing")
    click(page, "useCost", "housing")
    assert page.locator("#budgetSummary").inner_text() == original
    page.click("#budget button[type=submit]")
    page.wait_for_selector('.plan [data-key=housing]:has-text("79,95")')


def test_booking_dates(page, url):
    page.goto(url + "demo/")
    click(page, "go", "entries")
    page.select_option("[name=range]", label="Zeitraum")
    start = page.get_by_label("Von", exact=True)
    end = page.get_by_label("Bis", exact=True)
    summary = page.locator("#bookings .smalltitle")
    rows = page.locator("#bookings .booking")
    assert not page.locator(".picker").count()
    assert rows.count() > 120
    assert summary.inner_text().startswith(f"{rows.count()} Buchungen")
    assert not page.locator("#bookings [data-act=more]").count()
    start.fill("2026-10-01")
    end.fill("2026-11-30")
    assert rows.count() > 60
    assert summary.inner_text().startswith(f"{rows.count()} Buchungen")
    assert "1.10.2026" in rows.last.inner_text()
    end.fill("")
    start.fill("2026-12-25")
    assert rows.count() == 3 and "Summe -140 €" in summary.inner_text()
    end.fill("2026-12-27")
    page.fill("#query", "REWE")
    page.select_option("[name=category]", "Lebensmittel")
    assert "2 Buchungen · 25.12.2026 – 27.12.2026" in summary.inner_text()
    assert "Summe -110 €" in summary.inner_text()
    for width in (1380, 390, 320):
        page.set_viewport_size({"width": width, "height": 844})
        capture(page, f"booking-dates-{width}")

    end.fill("2026-12-25")
    assert rows.count() == 1 and "Summe -50 €" in summary.inner_text()
    end.fill("2026-12-24")
    assert page.get_by_role("alert").is_visible()
    assert not rows.count() and not summary.count()
    start.fill("")
    assert not page.get_by_role("alert").count()
    assert "16.12.2026" in rows.first.inner_text()
    start.fill("2026-12-23")
    assert "Keine Treffer im gewählten Zeitraum" in page.locator("#bookings").inner_text()
    click(page, "allMonths")
    assert not start.count() and not end.count()
    assert page.locator("#query").input_value() == "REWE"
    assert rows.count() == 65  # Five REWE bookings in each of the 13 demo months.
    assert "27.12.2026" in rows.first.inner_text()
    page.select_option("[name=range]", "month")
    assert page.locator(".picker").is_visible() and rows.count() == 5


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
    page.select_option("[name=range]", label="Ausgabenzeitraum")
    assert "Kein regelmäßiger Gehaltseingang" in page.locator("#paydayRange").inner_text()
    assert not page.locator("#bookings .booking, #bookings .smalltitle").count()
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
    assert "Trotzdem übernehmen" in page.locator("#csvReview button[type=submit]").inner_text()
    page.click("#csvReview button[type=submit]")
    page.wait_for_selector("#bookings:has-text('6 Buchungen')")
    assert page.locator("[name=account] option").count() == 2  # one account plus "Alle Konten"
    page.select_option("[name=range]", label="Zeitraum")
    page.get_by_label("Von", exact=True).fill("2025-12-22")
    page.get_by_label("Bis", exact=True).fill("2026-10-18")
    summary = page.locator("#bookings .smalltitle").inner_text()
    assert "2 Buchungen · 22.12.2025 – 18.10.2026" in summary and "Summe 1.763,30 €" in summary
    page.select_option("[name=range]", "month")
    assert page.locator(".booking").count() == 2
    click(page, "go", "home")
    click(page, "balances")
    click(page, "reviewBalance")
    assert "Berechneter Saldo" in page.locator("#dialog").inner_text()
    click(page, "checkBookings")
    assert page.locator("#dialog .booking").count() == 4
    click(page, "reviewBalance")
    click(page, "close")
    click(page, "go", "income")
    page.wait_for_selector(".incomeSource:has-text('Gehalt')")
    assert not page.locator("[data-act=showEntries][data-key=salary]").count()
    click(page, "lock")


def test_watches(page, url):
    page.goto(url + "watches/")
    page.wait_for_selector(".forecast")
    assert page.get_by_role("button", name="Umsatzwarnungen").is_visible()
    for width in (320, 371, 390, 801, 881, 981, 1111, 1380):
        page.set_viewport_size({"width": width, "height": 900})
        capture(page, f"watch-header-{width}")
    click(page, "go", "top")
    click(page, "topSelect", "REWE")
    click(page, "watchShop")
    click(page, "confirm")
    page.wait_for_selector("#rankDetail [data-act=removeWatch]")
    click(page, "go", "entries")
    page.select_option("[name=type]", label="Beobachtete Umsätze")
    assert page.locator("#bookings .booking").count() == 5
    page.set_viewport_size({"width": 390, "height": 844})
    page.locator("#bookings .booking").first.click()
    page.click(".watchFields summary")
    assert page.is_checked("[data-watch=shop]")
    page.check("[data-watch=name]")
    capture(page, "watch-fields")
    page.click("#edit button[type=submit]")
    page.wait_for_selector("#dialog", state="hidden")
    assert not page.locator(".watchBell span").count()
    for i in range(2):
        click(page, "newBooking")
        page.fill("#new [name=name]", "REWE Markt Berlin")
        page.fill("#new [name=amount]", "10,95")
        page.click("#new button[type=submit]")
        page.wait_for_selector("#dialog .watchBanner:has-text('1 neuer Treffer')")
        assert page.locator("#modal-title").inner_text() == "Umsatzwarnungen"
        assert page.locator("#dialog h3:has-text('Frühere Warnungen')").count() == i
        assert page.locator(".watchHit").count() == i + 1
        assert page.locator(".watchBell span").inner_text() == str(i + 1)
        capture(page, f"watch-hits-{i}")
        click(page, "close")
    click(page, "go", "home")
    capture(page, "watch-home")
    page.click("main .watchBanner")
    click(page, "reviewAlert")
    page.wait_for_selector("#dialog .watchBanner:has-text('1 offene Warnung')")
    page.click(".watchHit .row")
    page.check("#edit [name=reviewAlert]")
    page.click("#edit button[type=submit]")
    page.wait_for_selector("#dialog", state="hidden")
    assert not page.locator(".watchBell span, .watchBanner").count()
    click(page, "watches")
    assert page.locator("#dialog h3").inner_text() == "Beobachtungsliste"
    assert page.locator("#dialog [data-act=removeWatch]").count() == 2
    click(page, "removeWatch")
    click(page, "confirm")
    page.wait_for_selector("#dialog", state="hidden")
    click(page, "watches")
    assert page.locator("#dialog [data-act=removeWatch]").count() == 1
    click(page, "close")


def test_loan_account(page, url):
    page.goto(url + "loan/")
    page.set_viewport_size({"width": 390, "height": 844})
    for field in ("password", "again"):
        page.fill("#unlock [name=" + field + "]", "Kreditkonto Beispieltresor 2026")
    page.click("#unlock button[type=submit]")
    click(page, "account")
    page.fill("#account [name=balance]", "2000")
    page.click("#account button[type=submit]")
    page.wait_for_selector('[data-act=step][data-key="4"]')
    click(page, "exitSetup")
    page.wait_for_selector(".balanceTile")
    metrics = page.locator(".metrics strong").all_text_contents()
    assert "2.000" in metrics[0]
    click(page, "go", "settings")
    click(page, "account", "")
    page.select_option("#account [name=role]", label="Kreditkonto")
    assert "Restschuld" in page.locator("#account").inner_text()
    page.fill("#account [name=balance]", "10.000")
    page.click("#account button[type=submit]")
    loan = page.locator("#main [data-act=loanDetails]")
    loan.wait_for()
    assert "-10.000" in loan.inner_text()
    loan.click()
    for text, direction, amount in (("Rate", "in", "350"), ("Sollzinsen", "out", "50")):
        page.click("#dialog [data-act=newBooking]")
        assert page.locator("#new [name=account] option:checked").inner_text() == "Privatdarlehen"
        page.fill("#new [name=name]", text)
        page.select_option("#new [name=direction]", direction)
        page.fill("#new [name=amount]", amount)
        page.click("#new button[type=submit]")
        page.wait_for_selector("#dialog [data-act=loanMonth]")
    assert "9.700" in page.locator("#dialog .hero").inner_text()
    month = page.locator("#dialog [data-act=loanMonth]").inner_text()
    assert "Gutschriften 350" in month and "Zinsen 50" in month and "+300" in month
    for width in (320, 390, 1050):
        page.set_viewport_size({"width": width, "height": 844})
        capture(page, f"loan-account-{width}")
        assert page.locator("#dialog").evaluate("el => el.scrollWidth <= el.clientWidth + 1")
    click(page, "loanMonth")
    assert page.locator("#dialog .booking").count() == 2
    page.click("#dialog [data-act=loanDetails]")
    page.click("#dialog [data-act=csv]")
    assert page.locator("#csvFile [name=target]").input_value() == loan.get_attribute("data-key")
    page.set_input_files("#csvFile [type=file]", {"name": "darlehen.csv", "mimeType": "text/csv",
        "buffer": LOAN.replace(b"24.12.", b"24.11.").replace(b"9.700", b"9.400")})
    page.click("#csvFile button[type=submit]")
    page.wait_for_selector("#loanHint")
    assert "verbunden" in page.locator("#csvReview").inner_text()
    page.select_option("#csvReview [name=mode]", "file")
    page.click("#csvReview button[type=submit]")
    page.wait_for_selector("#bookings")
    assert page.locator("#bookings .booking").count() == 4
    page.select_option("[name=type]", "income")
    assert not page.locator("#bookings .booking").count()
    page.select_option("[name=type]", "")
    click(page, "go", "home")
    assert page.locator(".metrics strong").all_text_contents() == metrics
    click(page, "balances")
    assert "2.000" in page.locator(".balanceList .totalAll").first.inner_text()
    assert "-7.400" in page.locator(".balanceList .negative:has-text('Nettovermögen')").inner_text()
    click(page, "close")
    click(page, "go", "settings")
    click(page, "go", "wealth")
    page.click("#debts [data-act=loanDetails]")
    assert page.locator("#dialog [data-act=loanMonth]").count() == 2
    assert "9.400" in page.locator("#dialog .hero").inner_text()
    click(page, "close")
    click(page, "newDebt")
    page.fill("#debt [name=name]", "Autokredit")
    page.fill("#debt [name=opening]", "10000")
    page.click("#debt [type=submit]")
    page.wait_for_selector("#dialog", state="hidden")
    click(page, "go", "entries")
    click(page, "newBooking")
    page.fill("#new [name=name]", "Testbank")
    page.fill("#new [name=amount]", "350")
    page.click("#new [type=submit]")
    page.locator("#bookings .booking").filter(has_text="Testbank").click()
    click(page, "debtPayment")
    target = page.locator("#debtPayment [name=debt]")
    target.select_option(label="Autokredit · Kredit")
    assert page.locator("#interest").is_visible()
    target.select_option(label="Privatdarlehen · Kreditkonto")
    assert not page.locator("#interest").is_visible()
    assert page.locator("#loanReference").is_visible()
    page.check("#debtPayment [name=automatic]")
    capture(page, "loan-link")
    page.click("#debtPayment [type=submit]")
    page.wait_for_selector("#bookings .booking:has-text('Privatdarlehen')")
    click(page, "go", "home")
    assert "1.650" in page.locator(".balanceTile").inner_text()
    click(page, "balances")
    page.click("#dialog [data-act=loanDetails]")
    assert "9.400" in page.locator("#dialog .hero").inner_text()
    assert page.locator("#dialog [data-act=stopDebtRule]").is_visible()
    assert "350" in page.locator("#dialog [data-act=debtPayment]").inner_text()
    click(page, "debtPayment")
    assert "Kreditkonto" in target.locator("option:checked").inner_text()
    click(page, "unlinkDebt")
    page.wait_for_selector("#dialog", state="hidden")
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

    page.wait_for_selector("[data-act=csv]")
    assert not page.locator("[data-act=bankSync]").count()
    click(page, "csv")
    select_file(ORIGINAL)
    assert page.locator(".csvCounts b").all_inner_texts() == ["2", "0", "1"]
    assert "zweiten Saldo" in page.locator("#csvCheck").inner_text()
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
    assert "Erster Import" in page.locator(".balanceList").inner_text()
    click(page, "close")
    click(page, "sync")
    page.wait_for_selector("#dialog:has-text('Letzter CSV-Import')")
    assert not page.locator("[data-act=bankSync]").count()
    capture(page, "csv-update")
    page.locator("#dialog .row[data-act=csv]").first.click()
    assert page.locator("#csvFile [name=target]").input_value()
    select_file(ORIGINAL)
    assert page.locator(".csvCounts b").all_inner_texts() == ["0", "2", "1"]
    page.click("#csvReview button[type=submit]")
    click(page, "go", "entries")
    page.locator('button.booking:has-text("REWE")').first.click()
    page.click(".watchFields summary")
    page.check("[data-watch=peer]")
    page.click("#edit button[type=submit]")
    page.wait_for_selector("#dialog", state="hidden")
    click(page, "csv")
    zero = INCOME.replace("Gehalt", "Abschluss").replace("1.800,00", "0,00")
    select_file(
        ORIGINAL.replace(b"23.12.2026", b"24.12.2026")
        + BUY.replace("22.12", "24.12").encode()
        + zero.encode()
    )
    assert page.locator(".csvCounts b").all_inner_texts() == ["2", "2", "1"]
    assert page.locator("#csvReview [name=mode]").input_value() == "file"
    assert "36,70" in page.locator("#csvCheck").inner_text()
    assert "Trotzdem übernehmen" in page.locator("#csvReview button[type=submit]").inner_text()
    page.set_viewport_size({"width": 320, "height": 740})
    page.click("#csvCheck summary")
    assert "1.999,01" in page.locator("#csvCheck").inner_text()
    assert page.locator("#dialog").evaluate("el => el.scrollWidth <= el.clientWidth + 1")
    capture(page, "csv-difference")
    page.set_viewport_size({"width": 1380, "height": 970})
    page.select_option("#csvReview [name=mode]", value="manual")
    page.fill("#csvBalance input", "1.999,01")
    assert "Abgeglichen bis" in page.locator("#csvCheck").inner_text()
    assert "2 Buchungen importieren" in page.locator("#csvReview button[type=submit]").inner_text()
    page.click("#csvReview button[type=submit]")
    page.wait_for_selector("#bookings:has-text('4 Buchungen')")
    page.wait_for_selector("#dialog .watchBanner:has-text('1 neuer Treffer')")
    assert "TESTSHOP" in page.locator(".watchHit").inner_text()
    click(page, "close")
    page.select_option("[name=type]", "alerts")
    assert page.locator("#bookings .booking").count() == 1
    page.select_option("[name=type]", "")
    assert page.locator('button.booking:has-text("Abschluss")').count() == 1
    click(page, "go", "settings")
    page.wait_for_selector('button.row:has-text("1.999,01")')
    assert not page.locator("[data-act=bankSync]").count()
    click(page, "csv")
    banks = page.locator("#csvFile [name=bank] option").all_text_contents()
    assert len(banks) == 11 and banks == sorted(banks, key=str.casefold)
    assert page.locator("#csvFile [name=bank]").input_value() == "dkb"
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
    assert page.locator(".watchBell span").inner_text() == "1"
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
    assert not page.locator("[data-act=setupPasskey]").is_visible()
    capture(page, "security")
    with page.expect_download() as downloaded:
        click(page, "backup")
    assert downloaded.value.path().read_bytes().startswith(b"Talerhoernchen\x01")
    page.set_viewport_size({"width": 390, "height": 840})
    capture(page, "security-mobile")
    page.select_option("#security [name=cipher]", label="ChaCha20-Poly1305")
    check_vault_help(page)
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
    assert page.locator("#security [name=password]").get_attribute("autocomplete") == "current-password"
    assert page.locator('#security [autocomplete="new-password"]:enabled').count() == 2
    page.fill("#security [name=newPassword]", NEW)
    page.fill("#security [name=again]", NEW)
    page.wait_for_selector("#pwLabel:has-text('Lokale Schätzung')", state="visible")
    page.wait_for_selector("#pwMeter:not([value='0'])")
    page.fill("#security [name=password]", OLD)
    # Vault rotation shares the one-second throttle with the preceding unlock.
    time.sleep(1.05)
    page.click("#security button[type=submit]")
    page.wait_for_selector("#unlock [name=keyfile]")
    check_embedded_unlock(page, url, keyfile)
    check_passkeys(page, url, keyfile)


def check_embedded_unlock(page, url, keyfile):
    # A same-origin frame under a path prefix, as with Home Assistant Ingress.
    page.route(
        url + "companion/",
        lambda r: r.fulfill(
            content_type="text/html",
            body=(
                '<iframe name="vault" src="/legacy/" '
                'style="position:fixed;inset:0;width:100%;height:100%;border:0"></iframe>'
            ),
        ),
        times=1,
    )
    # Hold the last startup request while a manager fills the initial HTML.
    pending = []
    page.route(url + "legacy/api/info", pending.append, times=1)
    with page.expect_request(url + "legacy/api/info"):
        page.goto(url + "companion/")
    frame = page.frame(name="vault")
    form = frame.locator("#unlock")
    assert form.get_attribute("autocomplete") == "on"
    assert form.get_attribute("method") == "post"
    assert form.evaluate("el => el.action") == url + "legacy/api/unlock"
    password = form.get_by_label("Tresorpasswort")
    assert password.is_visible() and password.is_editable() and not password.input_value()
    assert password.get_attribute("type") == "password"
    assert password.get_attribute("autocomplete") == "current-password"
    assert form.locator("input").count() == 1
    submit = form.get_by_role("button", name="Entsperren")
    assert submit.is_disabled()
    password.evaluate("(el, value) => el.value = value", NEW)
    pending[0].continue_()
    frame.wait_for_selector("#unlock [type=submit]:enabled")
    assert password.input_value() == NEW
    capture(page, "unlock-autofill-mobile")
    viewport = page.viewport_size
    page.set_viewport_size({"width": 360, "height": 640})
    assert frame.evaluate("document.documentElement.scrollWidth <= innerWidth")
    assert submit.evaluate("el => el.getBoundingClientRect().bottom <= innerHeight")
    password.press("Enter")
    assert form.locator("[name=keyfile]:invalid").count() == 1
    form.locator("[name=keyfile]").set_input_files(keyfile)
    # Keep showing progress after authentication while the overview loads.
    pending = []
    page.route(url + "legacy/api/state", pending.append, times=1)
    with page.expect_request("**/legacy/api/unlock") as request, page.expect_request("**/legacy/api/state"):
        submit.click()
    assert request.value.post_data_json == {
        "create": False,
        "password": NEW,
        "keyfile": keyfile["buffer"].decode(),
    }
    assert form.get_by_role("button", name="Tresor wird geöffnet …").is_disabled()
    pending[0].continue_()
    frame.wait_for_selector('.forecast:has-text("123,45")')
    assert "Stand unbekannt" in frame.locator(".balanceTile").inner_text()
    click(frame, "lock")
    assert not password.input_value()
    assert not form.locator('[name=username], [autocomplete=username]').count()
    capture(page, "unlock-mobile")
    page.set_viewport_size(viewport)


def check_passkeys(page, url, keyfile):
    # Route a secure test hostname exclusively to the temporary local Ingress fixture.
    host = "https://ha.test/"
    page.route(host + "**", lambda r: r.fulfill(response=r.fetch(url=url + r.request.url[len(host) :])))
    page.route(
        host,
        lambda r: r.fulfill(
            content_type="text/html",
            body=(
                '<iframe name="vault" src="/legacy/" '
                'style="position:fixed;inset:0;width:100%;height:100%;border:0"></iframe>'
            ),
        ),
    )
    cdp = page.context.new_cdp_session(page)
    cdp.send("WebAuthn.enable")
    options = {
        "protocol": "ctap2",
        "ctap2Version": "ctap2_1",
        "transport": "internal",
        "hasResidentKey": True,
        "hasUserVerification": True,
        "isUserVerified": True,
        "hasPrf": True,
    }
    cdp.send("WebAuthn.addVirtualAuthenticator", {"options": options})
    try:
        page.goto(host)
        frame = page.frame(name="vault")
        frame.fill("#unlock [name=password]", NEW)
        frame.set_input_files("#unlock [name=keyfile]", keyfile)
        assert not frame.locator("[data-act=unlockPasskey]").is_visible()
        page.wait_for_timeout(1050)
        frame.click("#unlock [type=submit]")
        click(frame, "go", "settings")
        click(frame, "security")
        click(frame, "setupPasskey")
        capture(page, "passkey-setup-mobile")
        frame.fill("#passkeySetup [name=password]", NEW)
        frame.set_input_files("#passkeySetup [name=keyfile]", keyfile)
        page.wait_for_timeout(1050)
        with page.expect_request("**/api/vault-passkey") as enroll:
            frame.click("#passkeySetup [type=submit]")
        frame.wait_for_selector("#dialog", state="hidden")
        stored = page.evaluate("Object.values(localStorage)")
        assert len(stored) == 1
        assert set(page.evaluate("JSON.parse(Object.values(localStorage)[0])")) == {"id", "wrapped"}
        for secret in (NEW, keyfile["buffer"].decode(), enroll.value.post_data_json["deviceKey"]):
            assert secret not in stored[0]
        # A saved binding alone is insufficient in a WebView without PRF support.
        frame.evaluate("() => { PublicKeyCredential.getClientCapabilities = async () => ({'extension:prf': false}) }")
        click(frame, "lock")
        frame.wait_for_selector("#unlock")
        assert not frame.evaluate("import('./static/passkey.js').then(m => m.available('test'))")
        assert not frame.locator("[data-act=unlockPasskey]").count()
        page.reload()
        frame = page.frame(name="vault")
        button = frame.get_by_role("button", name="Mit Passkey entsperren")
        button.wait_for()
        capture(page, "passkey-unlock-mobile")
        button.click()
        assert frame.locator("#unlock [name=keyfile]:invalid").count() == 1
        frame.set_input_files("#unlock [name=keyfile]", keyfile)
        frame.evaluate("""() => { navigator.credentials.get = () => new Promise((_, reject) => {
            window.cancelPasskey = () => reject(new DOMException('Cancel', 'NotAllowedError'))
        }) }""")
        button.click()
        assert frame.get_by_role("button", name="Passkey bestätigen …").is_disabled()
        assert frame.locator("#unlock [type=submit]").is_disabled()
        frame.evaluate("window.cancelPasskey()")
        frame.wait_for_selector("#toast:has-text('Passkey abgebrochen')")
        assert button.is_enabled() and frame.locator("#unlock [type=submit]").is_enabled()
        frame.evaluate("delete navigator.credentials.get")
        page.wait_for_timeout(1050)
        with page.expect_request("**/api/unlock") as unlocked:
            button.click()
        assert "password" not in unlocked.value.post_data_json
        frame.wait_for_selector('.forecast:has-text("123,45")')
        click(frame, "go", "settings")
        click(frame, "security")
        click(frame, "forgetPasskey")
        click(frame, "confirm")
        assert not page.evaluate("localStorage.length")
        click(frame, "lock")
        frame.wait_for_selector("#unlock")
        assert not button.is_visible()
    finally:
        cdp.send("WebAuthn.disable")
        cdp.detach()
        page.unroute(host)
        page.unroute(host + "**")


def test_bank_steps(page, url, bundled=False):
    # The backend remains offline. Simulate only the browser conversation.
    def show_bank_ui(route):
        response = route.fetch()
        route.fulfill(response=response, json={**response.json(), "fints": True, "bundledProduct": bundled})

    page.route("**/csv/api/info", show_bank_ui)
    steps = [
        dict(stage="method", choices={"900": "TAN-Test", "901": "App"}),
        dict(stage="tan", challenge="<b>Testfreigabe</b>"),
        dict(stage="selection", accounts=["DEMO1234"]),
    ]
    if bundled:
        check = reconciliation.assess({"2026-12-22": {"balance": 5000}, "2026-12-23": {"balance": 0}},
                                      [], "2026-12-23")
        steps.append(dict(stage="reconcile", count=0, accounts=[dict(name="Giro", check=check)], token="abc"))
    responses = iter([*steps, dict(stage="done", count=0)])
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
    selection = "budget"
    if bundled:
        click(page, "go", "settings")
        click(page, "account", "")
        page.select_option("#account [name=role]", "loan")
        page.fill("#account [name=balance]", "5000")
        page.click("#account [type=submit]")
        selection = "loan:" + page.locator("#main [data-act=loanDetails]").get_attribute("data-key")
        click(page, "go", "home")
    click(page, "sync")
    click(page, "bankSync")
    page.fill("#sync [name=pin]", "test")
    page.select_option("#sync [name=bank]", "sparkasse")
    assert not page.locator("#sync [name=pin]").input_value()
    assert page.locator("#sync button[type=submit]").is_disabled()
    page.select_option("#sync [name=route]", "10050000")
    assert page.locator("#sync [name=blz]").input_value() == "10050000"
    assert "banking-be3." in page.locator("#bankUrl").inner_text()
    capture(page, "fints-bundled-mobile" if bundled else "fints-mobile")
    assert page.locator("#sync [name=product]").count() == (0 if bundled else 1)
    if not bundled:
        page.fill("#sync [name=product]", "manual-test")
    for key in ["login", "pin"]:
        page.fill("#sync [name=" + key + "]", "test")
    page.click("#sync button[type=submit]")
    page.select_option("#bankStep [name=method]", "901")
    page.click("#bankStep button[type=submit]")
    page.fill("#bankStep [name=tan]", "123456")
    assert "<b>Testfreigabe</b>" in page.locator("#bankStep").inner_text()
    page.click("#bankStep button[type=submit]")
    page.select_option("#selectAccounts select", selection)
    page.click("#selectAccounts button[type=submit]")
    if bundled:
        page.wait_for_selector("#bankCheck .balanceCheck > b:has-text('50 € Differenz')")
        page.click("#bankCheck button[type=submit]")
    page.wait_for_selector("#dialog", state="hidden")
    assert replies[0]["bank"] == "sparkasse"
    if bundled:
        assert "product" not in replies[0]
    else:
        assert replies[0]["product"] == "manual-test"
    assert replies[1:4] == [{"method": "901"}, {"tan": "123456"}, {"selected": {"DEMO1234": selection}}]
    assert replies[4:] == ([{"token": "abc", "accept": True}] if bundled else [])
    click(page, "lock")


def household_demo(folder):
    app = create_app(folder, True, True)
    data = app.extensions["active"].vault.data
    account = ledger.add_account(data, "Zweites Girokonto", "budget", 5000)
    ledger.ingest(data, account, 5000, [("2026-11-28", "Vermieter", "Miete", -12000, "")])
    ledger.edit(data, next(reversed(data["entries"])), dict(period="month"))
    return app


def tips_demo(folder):
    app = create_app(folder, True, True)
    app.extensions["active"].vault.data = tip_household()
    return app


def calendar_app(folder):
    root = Path(folder) / "calendar"
    root.mkdir()
    app = ha_fixture.installed(root)
    def ingress(environ, start_response):
        with patch("ha_calendar.http.client.HTTPConnection") as connection, patch("ledger.today", return_value=NOW):
            connection.return_value.getresponse.return_value.__enter__.return_value.status = 200
            return app(dict(environ, REMOTE_ADDR="172.30.32.2"), start_response)
    return ingress


def test_calendar_export(page, url):
    page.set_viewport_size({"width": 390, "height": 844})
    page.goto(url + "calendar/")
    page.fill("#unlock [name=password]", ha_fixture.PASSWORD)
    page.click("#unlock button[type=submit]")
    page.wait_for_selector(".deadlineBanner:has-text('2 Kündigungsfristen')")
    assert page.locator(".watchBell span").inner_text() == "2"
    click(page, "dueReminders")
    contracts = page.locator("#dialog [data-act=cancellation]")
    assert "heute" in contracts.first.inner_text() and "Spotify" in contracts.first.inner_text()
    contracts.last.click()
    click(page, "editCancellation")
    page.fill("#cancellation [name=deadline]", "2027-01-31")
    page.click("#cancellation [type=submit]")
    page.wait_for_selector("#dialog", state="hidden")
    click(page, "go", "fixed")
    netflix = page.locator(".recurring:has-text('Netflix') [data-act=cancellation]")
    netflix.click()
    click(page, "calendarSettings")
    capture(page, "webhook-setup")
    page.click("#dialog .calendarHelp summary")
    assert page.locator("#dialog .calendarHelp input").input_value().endswith("/static/blueprints/kuendigung.yaml")
    assert page.locator("#dialog").evaluate("el => el.scrollWidth <= el.clientWidth + 1")
    page.click("#dialog .calendarHelp summary")
    with page.expect_download() as downloaded:
        page.locator("#dialog .calendarFile").click()
    blueprint = downloaded.value.path().read_text()
    assert "local_only: true" in blueprint and "webhook_id: !input webhook_id" in blueprint
    click(page, "createWebhook")
    key = page.input_value("#webhookId")
    assert key.startswith("talerhoernchen_") and len(key) == 63 and key not in blueprint
    assert page.locator("#webhookId").get_attribute("type") == "password"
    click(page, "calendarSettings")
    click(page, "testWebhook")
    page.wait_for_selector("#dialog:has-text('Test gesendet')")
    page.locator("#dialog [data-act=cancellation]").click()
    page.check("#calendarEarly")
    for width in (320, 390, 1360):
        page.set_viewport_size({"width": width, "height": 844})
        capture(page, f"ha-calendar-{width}")
        assert page.locator("#dialog").evaluate("el => el.scrollWidth <= el.clientWidth + 1")
    click(page, "haCalendar")
    page.wait_for_selector("#dialog:has-text('Anfrage gesendet')")
    assert "Benachrichtigungen" in page.locator("#dialog").inner_text()
    assert page.locator("#dialog b").inner_text() == "31.1.2027 und 1.1.2027"
    click(page, "close")
    netflix.click()
    assert "Zuletzt an Home Assistant gesendet" in page.locator("#dialog").inner_text()
    click(page, "haCalendar")
    page.wait_for_selector("#dialog:has-text('Anfrage gesendet')")
    assert page.locator("#dialog b").inner_text() == "31.1.2027"
    click(page, "close")
    click(page, "go", "settings")
    click(page, "calendarSettings")
    assert key not in page.content()
    click(page, "removeWebhook")
    click(page, "confirm")
    page.wait_for_selector("#dialog", state="hidden")
    click(page, "calendarSettings")
    assert page.locator("#dialog [data-act=createWebhook]").count() == 1
    click(page, "close")


def test_saving_tips(page, url):
    page.set_viewport_size({"width": 390, "height": 844})
    page.goto(url + "tips/")
    page.wait_for_selector(".tipButton:has-text('3 Ideen')")
    capture(page, "tip-start")
    click(page, "savingTips")
    tips = page.locator("#savingTips")
    assert tips.locator(".savingTip").count() == 3
    assert "30 € pro Monat" in tips.inner_text() and "299,76 € im Jahr" in tips.inner_text()
    for width in (320, 390, 1360):
        page.set_viewport_size({"width": width, "height": 850})
        capture(page, f"saving-tips-{width}")
        assert page.locator("#dialog").evaluate("el => el.scrollWidth <= el.clientWidth + 1")
    page.set_viewport_size({"width": 390, "height": 844})
    tips.locator(".tipContract:has-text('Netflix') [data-act=pauseTip]").click()
    assert "Netflix" in page.locator("#tipPause").inner_text()
    assert page.locator("#tipPause [data-act=setTipPause]").count() == 3
    capture(page, "tip-pause")
    click(page, "setTipPause", "2027-03-27")
    page.wait_for_selector("#pausedTips:has-text('Zurückgestellt (1)')")
    assert tips.locator(".tipContract").count() == 1
    assert "Spotify" in tips.inner_text() and "143,88 € im Jahr" in tips.inner_text()
    page.reload()
    page.wait_for_selector(".tipButton")
    click(page, "savingTips")
    page.click("#pausedTips summary")
    assert "27.3.2027" in page.locator("#pausedTips").inner_text()
    capture(page, "paused-tips")
    click(page, "resumeTip")
    page.wait_for_selector("#pausedTips", state="detached")
    assert tips.locator(".tipContract").count() == 2
    click(page, "pauseTip", "trend:Gastronomie")
    page.click("#tipPause [data-act=savingTips]")
    assert not page.locator("#pausedTips").count()
    # Even without a dashboard button every pause can be reached from Savings.
    page.set_viewport_size({"width": 320, "height": 850})
    for count in range(1, 5):
        tips.locator("[data-act=pauseTip]").first.click()
        click(page, "setTipPause", "2027-01-27")
        page.wait_for_selector(f"#pausedTips:has-text('Zurückgestellt ({count})')")
    assert not tips.locator(".savingTip").count() and not page.locator(".tipButton").count()
    click(page, "close")
    click(page, "go", "saving")
    click(page, "savingTips")
    assert page.locator("#pausedTips").evaluate("el => el.open")
    capture(page, "all-tips-paused")
    assert page.locator("#dialog").evaluate("el => el.scrollWidth <= el.clientWidth + 1")
    for count in (3, 2, 1, 0):
        click(page, "resumeTip")
        page.locator("#pausedTips [data-act=resumeTip]").nth(count).wait_for(state="detached")
    assert tips.locator(".savingTip").count() == 3
    click(page, "close")
    click(page, "go", "home")
    click(page, "savingTips")
    click(page, "tipBookings")
    assert page.locator("#dialog .booking").count() == 4
    page.locator("#dialog [data-act=savingTips]").click()
    click(page, "restRule", "Lebensmittel")
    assert page.input_value("#restRule [name=mode]") == "free"
    click(page, "close")
    click(page, "savingTips")
    click(page, "toggleTips")
    page.wait_for_selector(".tipButton", state="detached")
    page.reload()
    page.wait_for_selector(".forecast")
    assert not page.locator(".tipButton").count()
    click(page, "go", "saving")
    click(page, "savingTips")
    click(page, "toggleTips")
    page.wait_for_selector("#dialog", state="hidden")
    click(page, "go", "home")
    page.wait_for_selector(".tipButton")
    click(page, "savingTips")
    tips.locator("[data-act=cancellation]").first.click()
    assert page.input_value("#cancellation [name=leadDays]") == "14"
    page.fill("#cancellation [name=deadline]", "2027-01-11")
    assert "28.12.2026" in page.locator("#reminderPreview").inner_text()
    page.set_viewport_size({"width": 320, "height": 850})
    capture(page, "set-deadline")
    page.click("#cancellation [type=submit]")
    page.wait_for_selector("#dialog", state="hidden")
    assert not page.locator(".deadlineBanner,.watchBell span").count()
    click(page, "go", "fixed")
    contract = page.locator(".recurring:has-text('Netflix')")
    contract.locator("[data-act=cancellation]").click()
    click(page, "editCancellation")
    page.fill("#cancellation [name=leadDays]", "30")
    assert "Ab heute" in page.locator("#reminderPreview").inner_text()
    page.click("#cancellation [type=submit]")
    page.wait_for_selector(".deadlineBanner:has-text('Netflix')")
    page.reload()
    page.wait_for_selector(".deadlineBanner:has-text('Noch 15 Tage')")
    assert page.locator(".watchBell span").inner_text() == "1"
    capture(page, "deadline-home")
    click(page, "watches")
    page.locator("#dialog .deadlineBanner").click()
    capture(page, "deadline-detail")
    assert not page.locator("[data-act=haCalendar]").count()
    with page.expect_download() as downloaded:
        click(page, "deadlineCalendar")
    calendar = downloaded.value.path().read_bytes().decode()
    assert "DTSTART;VALUE=DATE:20270111" in calendar and "TRIGGER:-P30D" in calendar
    assert "Netflix" in calendar and "Girokonto" not in calendar
    assert all(len(line.encode()) <= 75 for line in calendar.splitlines())
    click(page, "removeCancellation")
    click(page, "confirm")
    page.wait_for_selector(".deadlineBanner", state="detached")
    assert not page.locator(".watchBell span").count()
    click(page, "go", "fixed")
    assert "Netflix" in contract.inner_text()
    assert not page.locator(".recurring:has-text('Netflix') .pill:has-text('Kündigungsfrist')").count()


def cost_demo(folder, *, cheaper=False):
    app = create_app(folder, True, True)
    data = ledger.empty()
    data["setup"] = True
    app.extensions["active"].vault.data = data
    key = ledger.add_account(data, "Girokonto", "budget", 220000)
    old, new = (-8500, -7000) if cheaper else (-7000, -8500)
    rows = [(f"2026-{m}-07", "Stadtwerke", "Stromabschlag", new if m == 12 else old, "")
            for m in (10, 11, 12)]
    rows.extend((f"2026-{m}-10", "Netflix", "Abonnement", -1599 if m == 12 else -1299, "")
                for m in (10, 11, 12))
    ledger.ingest(data, key, 220000, rows)
    ledger.edit(data, next(iter(data["entries"])), dict(period="month"))
    return app


def test_cost_changes(page, url):
    page.set_viewport_size({"width": 390, "height": 844})
    page.goto(url + "costs/")
    page.wait_for_selector(".costChangeBanner:has-text('216 € im Jahr')")
    click(page, "costChanges")
    assert page.locator(".costChangeItem").count() == 2
    assert "Stadtwerke" in page.locator(".costChangeItem").first.inner_text()
    capture(page, "cost-list")
    page.locator(".costChangeItem").first.click()
    review = page.locator("#costChangeReview")
    assert "+15 €" in review.inner_text() and "+180 €" in review.inner_text()
    for width in (320, 390, 1360):
        page.set_viewport_size({"width": width, "height": 850})
        capture(page, f"cost-change-{width}")
        assert page.locator("#dialog").evaluate("el => el.scrollWidth <= el.clientWidth + 1")
    click(page, "costChangeBookings")
    assert page.locator("#dialog .booking").count() == 2
    click(page, "reviewCostChange")
    click(page, "acceptCostChange")
    page.wait_for_selector(".costChangeBanner:has-text('Netflix')")
    click(page, "go", "fixed")
    page.wait_for_selector(".recurring:has-text('Stadtwerke'):has-text('85 €')")
    click(page, "costChanges")
    assert "Wiederholung bestätigen" in review.inner_text()
    click(page, "dismissCostChange")
    page.wait_for_selector("#dialog", state="hidden")
    page.reload()
    page.wait_for_selector(".forecast")
    assert not page.locator(".costChangeBanner").count()

    page.set_viewport_size({"width": 320, "height": 850})
    page.goto(url + "prices/")
    page.wait_for_selector(".costChangeBanner:has-text('36 € mehr'):has-text('180 € weniger')")
    page.locator(".costChangeBanner").scroll_into_view_if_needed()
    capture(page, "mixed-prices")
    click(page, "costChanges")
    assert "−180 €" in page.locator(".costChangeItem").first.inner_text()
    assert "+36 €" in page.locator(".costChangeItem").last.inner_text()
    assert page.locator("#dialog").evaluate("el => el.scrollWidth <= el.clientWidth + 1")
    capture(page, "mixed-prices-list")
    page.locator(".costChangeItem").last.click()
    click(page, "dismissCostChange")
    page.wait_for_selector(".costChangeBanner.callout:has-text('Preissenkung prüfen'):has-text('−180 € im Jahr')")
    page.locator(".costChangeBanner").scroll_into_view_if_needed()
    capture(page, "lower-price")
    click(page, "costChanges")
    impact = review.locator(".costChangeImpact.callout").inner_text()
    assert "−15 €" in impact and "−17,6" in impact and "180 €" in impact and "Ersparnis" in impact
    for width in (320, 390, 1360):
        page.set_viewport_size({"width": width, "height": 850})
        capture(page, f"price-drop-{width}")
        assert page.locator("#dialog").evaluate("el => el.scrollWidth <= el.clientWidth + 1")
    click(page, "costChangeBookings")
    assert page.locator("#dialog .booking").count() == 2
    click(page, "reviewCostChange")
    click(page, "acceptCostChange")
    page.wait_for_selector("#dialog", state="hidden")
    page.reload()
    click(page, "go", "fixed")
    page.wait_for_selector(".recurring:has-text('Stadtwerke'):has-text('70 €')")
    assert not page.locator(".costChangeBanner").count()


def test_household_summary(page, url):
    page.set_viewport_size({"width": 390, "height": 844})
    page.goto(url + "household/")
    page.wait_for_selector(".householdSummary")
    click(page, "monthlyReview")
    summary = page.locator("#reviewDetails")
    assert "November 2026" in page.locator("[name=reviewDate] option:checked").inner_text()
    assert "1.663 €" in summary.inner_text() and "903 €" in summary.inner_text()
    assert "76 € mehr zurückgelegt" in summary.inner_text()
    for width in (320, 390, 750, 1360):
        page.set_viewport_size({"width": width, "height": 900})
        page.locator(".householdSummary").scroll_into_view_if_needed()
        capture(page, f"review-{width}")
    page.select_option("[name=reviewDate]", value="2026-12-01")
    assert "Zwischenstand" in summary.inner_text() and "2.810 €" in summary.inner_text()
    click(page, "reviewBookings")
    assert page.locator("#dialog .booking").count() == 30
    click(page, "close")
    click(page, "safetyBuffer")
    assert not summary.is_visible()
    click(page, "monthlyReview")
    assert page.input_value("[name=reviewDate]") == "2026-12-01"
    click(page, "safetyBuffer")
    page.fill("#safetyForm input", "500")
    preview = page.locator("#safetyPreview").inner_text()
    assert "270 €" in preview and "54 €" in preview and "100 €" in preview
    for width in (320, 390, 750, 1360):
        page.set_viewport_size({"width": width, "height": 900})
        page.locator(".householdSummary").scroll_into_view_if_needed()
        capture(page, f"safety-{width}")
    page.click("#safetyForm [type=submit]")
    page.wait_for_selector(".payday:has-text('500 € Sicherheitspuffer')")
    assert page.locator(".metric strong").all_inner_texts() == ["910 €", "5.500 €", "270 €", "400 €"]
    assert "100 € fehlen" in page.locator(".summaryButton[data-act=safetyBuffer]").inner_text()
    click(page, "whatIf")
    page.fill("#whatIf [name=amount]", "50")
    assert "150 € unter dem Sicherheitspuffer" in page.locator("#comparison").inner_text()
    click(page, "close")
    page.reload()
    click(page, "safetyBuffer")
    assert page.input_value("#safetyForm input") == "500,00"
    click(page, "clearBuffer")
    assert "370 €" in page.locator("#safetyPreview").inner_text()
    page.click("#safetyForm [type=submit]")
    page.wait_for_selector(".metric:has-text('370 €')")
    assert "770 €" in page.locator(".payday").inner_text()


def test_planning_tools(page, url):
    def submit(form):
        page.locator(f"#{form} [type=submit]").click()
        page.wait_for_selector("#" + form, state="hidden")

    def fit(name):
        capture(page, name)
        assert page.locator("#dialog").evaluate("el => el.scrollWidth <= el.clientWidth + 1")

    page.set_viewport_size({"width": 390, "height": 844})
    page.goto(url + "tools/")
    click(page, "whatIf")
    page.fill("#whatIf [name=amount]", "200")
    page.select_option("#whatIf [name=category]", "Freizeit & Alltag")
    result = page.locator("#comparison").inner_text().replace("\xa0", " ")
    assert "-80 €" in result and "34 €" in result, result
    expected = ledger.overview(demo.example(), demo.DAY)["forecast"]["points"][4]["balance"] - 20000
    assert page.locator("#comparison").evaluate("""(el, expected) => {
        const euro = new Intl.NumberFormat('de-DE', {style:'currency', currency:'EUR',
          minimumFractionDigits:expected % 100 ? 2 : 0})
        return el.innerText.includes(euro.format(expected / 100))
    }""", expected)
    fit("purchase")
    click(page, "close")
    click(page, "go", "budget")
    click(page, "restBudget")
    fit("rest-budget")
    click(page, "restRule", "Lebensmittel & Drogerie")
    page.select_option("#restRule [name=mode]", "save")
    page.fill("#restRule [name=newPlan]", "Kino")
    submit("restRule")
    assert "Sparen für Kino" in page.locator("#dialog").inner_text()
    click(page, "shiftBudget")
    page.select_option("#shiftBudget [name=source]", "Mobilität")
    page.select_option("#shiftBudget [name=target]", "Freizeit & Alltag")
    page.fill("#shiftBudget [name=amount]", "80")
    fit("shift")
    submit("shiftBudget")
    assert "605" in page.locator("#dialog").inner_text()
    click(page, "undoShift")
    page.wait_for_selector('[data-act=undoShift]', state="hidden")
    click(page, "close")
    click(page, "go", "entries")
    page.locator("#bookings .booking").filter(has_text="REWE").first.click()
    click(page, "splitExpense")
    page.locator("#parts select").first.select_option("Lebensmittel")
    page.locator("#parts select").last.select_option("Mobilität")
    page.locator("#parts input").first.fill("10")
    page.locator("#parts [data-act=fillPart]").last.click()
    fit("split")
    submit("splitExpense")
    page.locator("#bookings .booking").filter(has_text="2 Teile").first.click()
    assert "Aufteilung ändern" in page.locator("#dialog").inner_text()
    click(page, "close")
    click(page, "go", "reports")
    page.select_option("#report [name=mode]", "line")
    page.select_option("#report [name=category]", "Mobilität")
    capture(page, "reports")
    page.click("#report [type=submit]")
    page.fill("#reportName input", "Fahrten")
    submit("reportName")
    page.wait_for_selector("[data-act=reportOpen]")
    click(page, "go", "entries")
    page.locator("#bookings .booking").filter(has_text="Autohaus").first.click()
    click(page, "debtPayment")
    page.fill("#debt [name=name]", "Autokredit")
    page.fill("#debt [name=opening]", "10000")
    page.fill("#debt [name=rateMilli]", "6")
    assert "300" in page.locator("#principal").inner_text()
    page.check("#debt [name=automatic]")
    fit("link-loan")
    submit("debt")
    click(page, "go", "settings")
    click(page, "go", "wealth")
    capture(page, "wealth")
    click(page, "debtDetails")
    assert "9.700" in page.locator("#dialog").inner_text()
    fit("loan")
    click(page, "close")
    click(page, "newDebt")
    page.select_option("#debt [name=kind]", "card")
    page.fill("#debt [name=name]", "Meine Karte")
    page.fill("#debt [name=opening]", "0")
    submit("debt")
    page.locator("#debts .row").filter(has_text="Meine Karte").click()
    click(page, "cardPurchase")
    page.fill("#cardPurchase [name=name]", "Bäckerei")
    page.fill("#cardPurchase [name=amount]", "21,50")
    submit("cardPurchase")
    assert "21,50" in page.locator("#debts").inner_text()
    click(page, "balances")
    assert "Nettovermögen" in page.locator("#dialog").inner_text()
    fit("balances-with-loan")
    page.locator(".balanceList .row").filter(has_text="Autokredit").click()
    assert "9.700" in page.locator("#dialog").inner_text()
    click(page, "close")
    page.goto(url + "two-accounts/")
    click(page, "go", "forecast")
    page.wait_for_selector("#accountRows .negative")
    capture(page, "single-account")
    page.locator("#accountRows .row").filter(has_text="Zweites Girokonto").click()
    assert "Vermieter" in page.locator("#dialog").inner_text()
    fit("single-account-detail")
    click(page, "close")


if __name__ == "__main__":
    with (
        tempfile.TemporaryDirectory() as folder,
        sync_playwright() as pw,
        patch("ledger.today", return_value=NOW),
    ):
        csv_root = Path(folder) / "csv"
        csv_root.mkdir()
        loan_root = Path(folder) / "loan"
        loan_root.mkdir()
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
                "/fixed-filter": create_app(folder, True, True),
                "/tools": create_app(folder, True, True),
                "/household": create_app(folder, True, True),
                "/costs": cost_demo(folder),
                "/prices": cost_demo(folder, cheaper=True),
                "/tips": tips_demo(folder),
                "/calendar": calendar_app(folder),
                "/two-accounts": household_demo(folder),
                "/savings": savings_demo(folder),
                "/saving-plan": savings_demo(folder),
                "/budget": create_app(folder, True, True),
                "/insurance": insurance_demo(folder),
                "/mobility": create_app(folder, True, True),
                "/annual": annual_demo(folder),
                "/rollover": annual_demo(folder, inherited=True),
                "/regular-limit": regular_limit_demo(folder),
                "/long-period": long_period_demo(folder),
                "/savings-period": savings_period_demo(folder),
                "/rates": automatic_rates_demo(folder),
                "/old-budget": old_budget_app(folder),
                "/colors": create_app(folder, True, True),
                "/notes": create_app(folder, True, True),
                "/contracts": create_app(folder, True, True),
                "/watches": create_app(folder, True, True),
                "/payday": payday_demo(folder),
                "/drop": payday_demo(folder, dip=True),
                "/reservations": reservations_demo(folder),
                "/forecast-model": create_app(folder, True, True),
                "/comparison": comparison_demo(folder),
                "/pending": payday_demo(folder, pending=True),
                "/logos": logo_demo(folder),
                "/payees": payee_demo(folder),
                "/offline": create_app(folder, False, True),
                "/csv": create_app(csv_root, False, True),
                "/loan": create_app(loan_root, False, True),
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
            test_calendar_export(page, url)
            test_saving_tips(page, url)
            test_cost_changes(page, url)
            test_household_summary(page, url)
            test_planning_tools(page, url)
            test_budget_history(page, url)
            test_savings(page, url)
            test_savings_in_budget(page, url)
            test_budget_update(page, url)
            test_booking_dates(page, url)
            test_watches(page, url)
            test_cost_assignment(page, url)
            test_recurring_mobility(page, url)
            test_annual_bills(page, url)
            test_automatic_budget(page, url)
            test_regular_limit(page, url)
            test_long_period(page, url)
            test_savings_period(page, url)
            test_automatic_rates(page, url)
            test_budget_colors(page, url)
            test_missing_logos(page, url)
            test_payee_export(page, url)
            test_fixed_filters(page, url)
            test_views(page, url)
            test_forecast_model(page, url)
            test_forecast_comparison(page, url)
            test_forecast_reservations(page, url)
            test_forecast_minus(page, url)
            test_forecast_days(page, url)
            test_future_forecast(page, url)
            test_payday(page, url)
            test_category_scope(page, url)
            test_assignment_purpose(page, url)
            test_notes_and_categories(page, url)
            test_offline(page, url)
            test_loan_account(page, url)
            test_csv_history(page, url)
            test_csv(page, url)
            test_security(page, url)
            test_bank_steps(page, url)
            # The second variant unlocks the same vault with a one-second throttle.
            page.wait_for_timeout(1050)
            test_bank_steps(page, url, bundled=True)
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
