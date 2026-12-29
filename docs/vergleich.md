# Talerhörnchen im Vergleich mit YNAB, Zerosum und Actual Budget

**Actual Budget kommt Talerhörnchen am nächsten.** Beide lassen sich lokal betreiben und können mit erwartetem Einkommen planen. Talerhörnchen berechnet aus dem Kontostand, den Zahlungsterminen und den Sparraten, wie viel dir heute und pro Tag bis zum nächsten Gehalt bleibt. Actual bietet mehr Wahlfreiheit bei der Budgetmethode und bei eigenen Auswertungen.

Bei der **Umschlagmethode** verteilst du das Geld, das du schon hast, auf einzelne Kategorien. So arbeiten [YNAB](https://support.ynab.com/en_us/assigning-future-income-an-overview-BJsTo0jCq) und [Zerosum](https://help.zerosumapp.com/articles/7448430-zero-based-budgeting). In Actual kannst du diese Methode wählen. In Talerhörnchen planst du mit regelmäßigem Einkommen und kannst einen Puffer offenlassen.

| Was ist dir wichtig? | Welche App passt dazu? |
| --- | --- |
| Ich will von Gehalt zu Gehalt planen, auch über den Monatswechsel hinweg. | **Talerhörnchen** richtet den [Budgetzeitraum](../talerhoernchen/DOCS.md#budgetzeitraum-und-alltagsbudget) auf Wunsch am tatsächlichen Gehaltseingang aus und schlägt anhand früherer Buchungen Kategorienlimits vor. |
| Wir wollen gemeinsam jeden verfügbaren Euro verplanen und Kreditkartenzahlungen im Blick behalten. | **YNAB** bietet [bis zu sechs Personen](https://www.ynab.com/pricing) ein gemeinsames Abo. Bei gedeckten Kartenkäufen reserviert es den Betrag automatisch für die [Kreditkartenabrechnung](https://support.ynab.com/en_us/getting-started-credit-cards-in-ynab-H1pdorTTWl). |
| Wir wollen günstig mit Umschlägen starten und Belege am Handy erfassen. | **Zerosum** bietet [Belegscan, geteilte Budgets und Kreditkartenplanung](https://zerosumapp.com/) auch im Basistarif. Den europäischen Bankabruf gibt es bei Pro. |
| Ich will lokal zwischen zwei Budgetmethoden wählen und eigene Berichte bauen. | **Actual Budget** bietet [Umschläge](https://actualbudget.org/docs/budgeting/), ein [Tracking Budget](https://actualbudget.org/docs/getting-started/tracking-budget/) für erwartete Einnahmen und Ausgaben sowie [eigene Berichte](https://actualbudget.org/docs/reports/custom-reports/). |

## Reichen 526 € bis zum nächsten Gehalt?

Am 10. liegen 1.000 € auf dem Girokonto. Am 12. gehen 900 € Miete ab, am 15. kommen 500 € Kindergeld und am 20. gehen 74 € fürs Telefon ab. Das nächste Gehalt kommt am 23.

**Bis zum Gehalt bleiben rechnerisch 526 €. Vor dem Kindergeld sind aber nur 100 € frei.** Wer heute 150 € ausgibt, rutscht am 12. um 50 € ins Minus. Talerhörnchen zeigt für die fünf Tage vom 10. bis einschließlich 14. deshalb **20 € pro Tag** an. [So rechnet Talerhörnchen](../talerhoernchen/DOCS.md#bis-zum-nächsten-gehalt) · [Test mit diesen Beträgen](../tests/test_income.py)

| App | Wie siehst du einen Engpass vor dem nächsten Eingang? |
| --- | --- |
| **Talerhörnchen** | Die Gehaltsansicht berücksichtigt auch automatisch erkannte Zahlungen. Die [Kontoprognose](../talerhoernchen/DOCS.md#wie-entsteht-die-kontoprognose) reicht bis zu einem Jahr und zeigt den ersten Minustag. Die Hauptlinie folgt dem Budget. Die Schätzung daneben kombiniert bestätigte Termine, bis zu 36 Monate Ausgaben je Kategorie und den Monatsplan. Frühere Prognosefehler beeinflussen die Gewichtung. |
| **YNAB** | Der [laufende Kontostand im Web](https://support.ynab.com/en_us/how-much-to-keep-in-your-checking-account-a-guide-ryZNWymAc) zeigt den Effekt eingetragener Zahlungen. [Cost to Be Me](https://support.ynab.com/plan-and-adjust-with-edit-plan-and-cost-to-be-me-ByR7vpqPyx) vergleicht das erwartete Einkommen mit den Monatszielen. Verteilen kannst du das Geld erst nach Eingang. |
| **Zerosum** | Im Konto kannst du [wiederkehrende Buchungen](https://help.zerosumapp.com/articles/5351284-scheduled-and-recurring-transactions) bis zu 90 Tage in den laufenden Saldo einrechnen. Die separate [Vermögensprognose](https://help.zerosumapp.com/en/help/articles/1290389-analytics-and-reports) schreibt die bisherige Entwicklung des Nettovermögens fort. |
| **Actual Budget** | Die [experimentelle Kontoprognose](https://actualbudget.org/docs/experimental/balance-forecast-report/) zeigt geplante Buchungen tageweise für ausgewählte Konten. Mit dem Tracking Budget als Datenquelle zeigt sie Monatswerte für das gesamte Budget. Ein Engpass am 12. ist in dieser Monatsansicht nicht zu sehen. |

Bei **mehreren Girokonten** zeigt Talerhörnchen zusätzlich zum gemeinsamen Saldo den [Tiefstand je Konto](../talerhoernchen/DOCS.md#kauf-durchrechnen-und-einzelkonten-prüfen). So erkennst du, wenn auf dem Mietkonto Geld fehlt. Für geschätzte Alltagsausgaben kannst du das belastete Konto auswählen.

## Passt ein Familienausflug für 200 € noch in den Dezember?

Im [Demohaushalt](desktop.png) sind am 27. Dezember von **525 € für Freizeit & Alltag** bereits 405 € verbraucht. Im Limit stecken 500 € Grundbetrag und 25 € für zwei Abos. Für den Vergleich kommt der Ausflug als zusätzliche Zahlung am 27. Dezember hinzu. Alle anderen Ausgaben bleiben gleich.

| Was bleibt übrig? | Ohne Ausflug | Mit Ausflug |
| --- | ---: | ---: |
| Freizeit & Alltag am 27. Dezember | 120 € | −80 € |
| Alltagsbudget insgesamt am 27. Dezember | 370 € | 170 € |
| Alltagsbudget pro Tag für die letzten fünf Tage | 74 € | 34 € |
| Kontostand am 31. Dezember bei unveränderten übrigen Ausgaben | 400 € | 200 € |

Von 910 € Kontostand gehen bis Silvester noch 40 € fürs Internet, 100 € Sparrate und laut Plan 370 € für den Alltag ab. Die Kaufvorschau rechnet den Ausflug zusätzlich ein. Der Ausflug lässt das Konto im Plus, überschreitet aber das Freizeitlimit um **80 €**.

**Wie lässt sich die Lücke schließen?** In [YNAB](https://support.ynab.com/en_us/moving-money-in-your-plan-ryyCKbBJi/), [Zerosum](https://help.zerosumapp.com/articles/0870153-budgets-and-categories) und [Actual Budget mit Umschlägen](https://actualbudget.org/docs/budgeting/) kannst du die übrigen 80 € aus „Mobilität“ direkt nach „Freizeit“ verschieben. Für Fahrten bleibt dann im Dezember nichts übrig.

In Talerhörnchen kannst du den Ausflug unter **Kauf durchrechnen** ausprobieren. Unter [Budget → Restbudget → Budget verschieben](../talerhoernchen/DOCS.md#restbudget-je-kategorie) schiebst du einmalig 80 € von Mobilität zu Freizeit. Damit stehen im Dezember 605 € für Freizeit und 370 € für Mobilität bereit. Die Grundbeträge im Januar bleiben gleich. Übriges Geld bleibt standardmäßig frei. Pro Kategorie kannst du es auch übertragen, einer anderen Kategorie zuweisen oder virtuell sparen.

## Was passiert mit Jahresrechnungen und Sonderzahlungen?

Bei **200 € für Mobilität** und zwei fälligen Versicherungen über 450 € und 350 € zeigt Talerhörnchen im [Fälligkeitsmonat](plan-ist-versicherung.png) **1.000 €** an. Im nächsten Zeitraum stehen wieder 200 € im Plan. Kommt eine Abbuchung zu spät, mindert sie das verfügbare Geld weiterhin genau einmal. Unter [Plan & Ist](../talerhoernchen/DOCS.md#vierteljährliche-halbjährliche-und-jährliche-zahlungen) zählt der tatsächliche Buchungstag.

Wer vorher ansparen möchte, kann in Talerhörnchen eine [Rücklage mit der Rechnung verknüpfen](../talerhoernchen/DOCS.md#rücklagen-ziele-und-sparpläne). [YNAB](https://support.ynab.com/en_us/getting-started-with-targets-ryAEP08xC) und [Zerosum](https://help.zerosumapp.com/articles/6764570-budget-goals) berechnen über Jahresziele, wie viel monatlich fehlt. Die [experimentelle Budgetautomatik von Actual](https://actualbudget.org/docs/experimental/budget-automation/) bietet für eine geplante Zahlung beide Varianten an. Du kannst vorher ansparen oder den vollen Betrag im Fälligkeitsmonat einplanen.

Beim **Weihnachtsgeld** hilft Talerhörnchen schon beim Auswerten der Buchungen. Nach dreimal 5.182 € kommen in der Demo 5.932 € vom Arbeitgeber. Die App schlägt vor, [750 € als mögliche Sonderzahlung zu prüfen](../talerhoernchen/DOCS.md#gehalt-und-sonderzahlung-in-einer-überweisung). Du prüfst die Aufteilung anhand der Abrechnung. Eine mögliche Wiederholung im nächsten Jahr bleibt aus der Kontoprognose heraus.

## Wie findest du heraus, warum das Budget überschritten wurde?

Im November der Demo liegen **Lebensmittel & Drogerie mit 862 € um 12 € über Plan**. [Plan & Ist](plan-ist.png) zeigt die Buchungen hinter der Abweichung und vergleicht sechs oder zwölf Zeiträume. Bei Lidl allein waren es 40 € mehr als im Durchschnitt der drei vorangegangenen Zeiträume. Die 12 € beziehen sich auf das Kategorienlimit von 850 €, die 40 € auf frühere Einkäufe beim Händler.

[YNAB](https://support.ynab.com/en_us/spending-trends-H1inlhzAc) zeigt Ausgabentrends im Web bis zur einzelnen Buchung. [Zerosum](https://help.zerosumapp.com/en/help/articles/1290389-analytics-and-reports) bietet Monatsberichte mit Händlern, Kategorien und Tags sowie eigene Dashboards. [Actual Budget](https://actualbudget.org/) bietet frei konfigurierbare Berichte. Seine [experimentelle Budgetanalyse](https://actualbudget.org/docs/experimental/budget-analysis-report/) stellt geplante und ausgegebene Beträge über mehrere Monate gegenüber.

In Talerhörnchen lassen sich [Einkäufe aufteilen und eigene Auswertungen speichern](../talerhoernchen/DOCS.md#buchung-aufteilen-und-ausgaben-vergleichen). Beim Nettovermögen kannst du [einzelne Kredite und Kreditkarten](../talerhoernchen/DOCS.md#vermögen-kredite-und-kreditkarten) berücksichtigen. Kartenkäufe erfasst du manuell und ordnest die spätere Sammelabbuchung zu.

## Was brauchst du für einen deutschen Haushalt?

| App | Betrieb und gemeinsame Nutzung | Bankanbindung | Regulärer Jahrespreis |
| --- | --- | --- | ---: |
| **Talerhörnchen** | Lokal in Home Assistant oder auf dem Rechner. Ein [verschlüsselter Tresor](../talerhoernchen/DOCS.md#tresor-und-sicherung) mit einer aktiven Sitzung. | Manuell oder [elf deutsche CSV-Profile](../talerhoernchen/BANKEN.md), darunter DKB, ING und Sparkassen. [FinTS ist gesperrt](../talerhoernchen/DOCS.md#fints-abruf), bis eine eigene Produkt-ID vorliegt. | Kein App-Abo |
| **YNAB** | [Cloud-Dienst](https://www.ynab.com/security) für bis zu sechs Personen pro Abo. | [Direktimport in Deutschland](https://support.ynab.com/en_us/direct-import-in-europe-Syae1z_A9) bei unterstützten Banken. [CSV-Import](https://support.ynab.com/en_us/file-based-import-a-guide-Bkj4Sszyo) im Web. | [109 USD](https://www.ynab.com/pricing) |
| **Zerosum** | [Cloud-Dienst](https://zerosumapp.com/privacy) mit drei Plätzen zum Teilen bei Basic und fünf bei Pro. | CSV in beiden Tarifen. Pro enthält bis zu fünf europäische Bankverbindungen über [Synci](https://synci.io/banks/germany). Ein eigener SimpleFIN-Anbieter kostet ggf. extra. | [40 USD Basic, 75 USD Pro](https://zerosumapp.com/) |
| **Actual Budget** | [Lokal und offline](https://actualbudget.org/) nutzbar. Server für Gerätesynchronisierung, [getrennte Zugänge](https://actualbudget.org/docs/config/multi-user/) über OpenID. | [CSV, CAMT und weitere Formate](https://actualbudget.org/docs/transactions/importing/). [Bankabruf](https://actualbudget.org/docs/advanced/bank-sync/) über einen Server, in Europa z. B. mit Enable Banking. Der automatische Abruf läuft nur bei geöffneter App. | [Kostenlose Software](https://actualbudget.org/) |

**Home Assistant** ist bei beiden lokalen Lösungen möglich. Talerhörnchen ist als [App mit Ingress](../README.md#in-home-assistant-installieren) ausgelegt. Eine Installation auf Home Assistant OS und ein echter FinTS-Abruf stehen noch aus. Actual verweist auf ein [Community-Add-on für den Server](https://actualbudget.org/docs/install/) und eine separate [Integration für einen bestehenden Server](https://actualbudget.org/docs/community-repos/).

*Stand 29. Dezember 2026. Der Vergleich beschreibt den lokalen Entwicklungsstand von Talerhörnchen. Die Beispiele beruhen auf fiktiven Daten der Demo und der Tests. Die Angaben zu den anderen Apps stammen aus der verlinkten Dokumentation. Preise ohne Aktionen, gegebenenfalls zuzüglich Steuern, Hosting und Bankdiensten. Die Unterstützung einzelner Konten hängt von Bank und Kontoart ab.*
