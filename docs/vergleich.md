# Talerhörnchen im Vergleich mit YNAB, Zerosum und Actual Budget

**Für die Frage „Was kann ich heute ausgeben und was bleibt mir bis zum Gehalt?“ ist Talerhörnchen 0.5.38 meine erste Wahl unter diesen vier Apps.** Es verbindet den tatsächlichen Gehaltseingang, die Fälligkeiten auf den einzelnen Girokonten und das Tagesbudget. Wer ein bestimmtes Guthaben am Monatsende behalten möchte, kann schon vor dem Kauf sehen, wie viel davon übrig bliebe.

Der größte praktische Nachteil ist die Aktualität der Daten. Solange der Bankabruf gesperrt ist, hängt die Prognose davon ab, dass du Umsätze und Kontostände aktuell hältst. **Actual Budget** kommt Talerhörnchen beim lokalen Betrieb am nächsten. **YNAB** und **Zerosum** bieten mehr Möglichkeiten, die künftige Tilgung eines Kredits durchzuspielen.

Bei der **Umschlagmethode** verteilst du das Geld, das du schon hast, auf einzelne Kategorien. So arbeiten [YNAB](https://support.ynab.com/en_us/assigning-future-income-an-overview-BJsTo0jCq) und [Zerosum](https://help.zerosumapp.com/articles/7448430-zero-based-budgeting). In Actual kannst du diese Methode wählen. In Talerhörnchen planst du mit regelmäßigem Einkommen und kannst einen Puffer offenlassen.

| Was ist dir wichtig? | Welche App passt dazu? |
| --- | --- |
| Ich will von Gehalt zu Gehalt planen, auch über den Monatswechsel hinweg. | **Talerhörnchen** richtet den [Budgetzeitraum](../talerhoernchen/DOCS.md#budgetzeitraum-und-alltagsbudget) auf Wunsch am tatsächlichen Gehaltseingang aus und schlägt anhand früherer Buchungen Kategorienlimits vor. |
| Ich möchte jeden verfügbaren Euro verplanen und Kreditkartenzahlungen im Blick behalten. | **YNAB** reserviert bei gedeckten Kartenkäufen den Betrag automatisch für die [Kreditkartenabrechnung](https://support.ynab.com/en_us/getting-started-credit-cards-in-ynab-H1pdorTTWl). |
| Ich möchte günstig mit Umschlägen starten und Belege am Handy erfassen. | **Zerosum** kann auf dem Handy [Betrag, Datum und Händler vom Beleg lesen](https://help.zerosumapp.com/articles/0267935-transactions). Den europäischen Bankabruf über Synci gibt es bei [Pro](https://zerosumapp.com/). |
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

Bei **mehreren Girokonten** zeigt Talerhörnchen zusätzlich zum gemeinsamen Saldo den [Tiefstand je Konto](../talerhoernchen/DOCS.md#kauf-durchrechnen-und-einzelkonten-prüfen). So erkennst du, wenn auf dem Mietkonto Geld fehlt. Die Vorschau legt variable Ausgaben und Zahlungen ohne bekannte Kontozuordnung zusammen auf ein wählbares Konto. Wer im Alltag mehrere Karten nutzt, sollte diese Annahme prüfen.

## Wie viel bleibt am Monatsende wirklich frei?

In der [Demo](kontoprognose.png) liegen am 27. Dezember 910 € auf dem Girokonto. 40 € fürs Internet und 100 € Sparrate gehen noch ab. Für die verbleibenden fünf Tage stehen im Budget 370 € zur Verfügung.

| Welche Frage stellst du? | Antwort von Talerhörnchen |
| --- | --- |
| Was bleibt, wenn ich mein Restbudget vollständig nutze? | **400 €** auf dem Girokonto. Das ist die Budgetlinie. |
| Was bleibt, wenn ich wie bisher einkaufe? | Die Schätzung erwartet noch 232,15 € für den Alltag und damit **537,85 €** auf dem Girokonto. Die Differenz von 137,85 € zum Plan ist unsicher. |
| Was davon ist frei verfügbar? | **Nach Reservierungen** zieht virtuelle Rücklagen und bereits für den Folgemonat reserviertes Gehalt ab. In diesem Beispiel ist zum 31. Dezember nichts mehr reserviert. Bei 150 € virtueller Rücklage wären von den 400 € noch 250 € frei. |

Für den [nächsten Budgetzeitraum](../talerhoernchen/DOCS.md#wie-sieht-der-nächste-budgetzeitraum-aus) laufen Budget und Schätzung mit ihrem jeweiligen Vortagessaldo weiter. Ein erkanntes Gehalt kann schon den Zeitraum bestimmen. Als Geldeingang in der Kontoprognose zählt es erst, wenn du die Serie bestätigst.

**Wie belastbar ist die Schätzung?** Talerhörnchen prüft die Alltagsausgaben rückwirkend und vergleicht frühere Kontoprognosen nach 7, 30 und 90 Tagen mit den erfassten Salden. Dafür braucht es dieselben Konten und einen Saldo zum jeweiligen Stichtag. Ob Talerhörnchen genauer vorhersagt als die drei anderen Apps, lässt sich aus diesem Funktionsvergleich nicht ableiten.

## Passt ein Familienausflug für 200 € noch in den Dezember?

Im [Demohaushalt](desktop.png) sind am 27. Dezember von **525 € für Freizeit & Alltag** bereits 405 € verbraucht. Im Limit stecken 500 € Grundbetrag und 25 € für zwei Abos. Für den Vergleich kommt der Ausflug als zusätzliche Zahlung am 27. Dezember hinzu. Alle anderen Ausgaben bleiben gleich.

| Was bleibt übrig? | Ohne Ausflug | Mit Ausflug |
| --- | ---: | ---: |
| Freizeit & Alltag am 27. Dezember | 120 € | −80 € |
| Alltagsbudget insgesamt am 27. Dezember | 370 € | 170 € |
| Alltagsbudget pro Tag für die letzten fünf Tage | 74 € | 34 € |
| Kontostand am 31. Dezember bei unveränderten übrigen Ausgaben | 400 € | 200 € |

**Wenn du 400 € auf dem Konto behalten willst, musst du nach dem Ausflug mit 170 € für die übrigen fünf Tage auskommen.** Das sind 34 € pro Tag. Die 200 € in der letzten Tabellenzeile zeigen, was passiert, wenn du zusätzlich zum Ausflug weiterhin die ursprünglichen 370 € ausgibst.

**Wie lässt sich die Lücke schließen?** In [YNAB](https://support.ynab.com/en_us/moving-money-in-your-plan-ryyCKbBJi/), [Zerosum](https://help.zerosumapp.com/articles/0870153-budgets-and-categories) und [Actual Budget mit Umschlägen](https://actualbudget.org/docs/budgeting/) kannst du die übrigen 80 € aus „Mobilität“ direkt nach „Freizeit“ verschieben. Für Fahrten bleibt dann im Dezember nichts übrig.

In Talerhörnchen kannst du den Ausflug unter **Kauf durchrechnen** ausprobieren. Unter [Budget → Restbudget → Budget verschieben](../talerhoernchen/DOCS.md#restbudget-je-kategorie) schiebst du einmalig 80 € von Mobilität zu Freizeit. Damit stehen im Dezember 605 € für Freizeit und 370 € für Mobilität bereit. Das deckt das Freizeitlimit. Insgesamt bleiben nach dem Kauf weiterhin 170 € im Budget. Die Grundbeträge im Januar bleiben gleich.

Übriges Geld bleibt standardmäßig frei. Pro Kategorie kannst du es auch übertragen, einer anderen Kategorie zuweisen oder virtuell sparen. In Actual werden bei der [Umschlagmethode](https://actualbudget.org/docs/budgeting/) positive Reste fortgeführt. Beim [Tracking Budget](https://actualbudget.org/docs/getting-started/tracking-budget/) entfällt der automatische Übertrag. Weitere Regeln bietet die [experimentelle Budgetautomatik](https://actualbudget.org/docs/experimental/budget-automation/).

## Was passiert mit Jahresrechnungen und Sonderzahlungen?

Bei **200 € für Mobilität** und zwei fälligen Versicherungen über 450 € und 350 € zeigt Talerhörnchen im [Fälligkeitsmonat](plan-ist-versicherung.png) **1.000 €** an. Im nächsten Zeitraum stehen wieder 200 € im Plan. Kommt eine Abbuchung zu spät, mindert sie das verfügbare Geld weiterhin genau einmal. Unter [Plan & Ist](../talerhoernchen/DOCS.md#vierteljährliche-halbjährliche-und-jährliche-zahlungen) zählt der tatsächliche Buchungstag.

Wer vorher ansparen möchte, kann in Talerhörnchen eine [Rücklage mit der Rechnung verknüpfen](../talerhoernchen/DOCS.md#rücklagen-ziele-und-sparpläne). [YNAB](https://support.ynab.com/en_us/getting-started-with-targets-ryAEP08xC) und [Zerosum](https://help.zerosumapp.com/articles/6764570-budget-goals) berechnen über Jahresziele, wie viel monatlich fehlt. Die [experimentelle Budgetautomatik von Actual](https://actualbudget.org/docs/experimental/budget-automation/) bietet für eine geplante Zahlung beide Varianten an. Du kannst vorher ansparen oder den vollen Betrag im Fälligkeitsmonat einplanen.

Beim **Weihnachtsgeld** hilft Talerhörnchen schon beim Auswerten der Buchungen. Nach dreimal 5.182 € kommen in der Demo 5.932 € vom Arbeitgeber. Die App schlägt vor, [750 € als mögliche Sonderzahlung zu prüfen](../talerhoernchen/DOCS.md#gehalt-und-sonderzahlung-in-einer-überweisung). Du prüfst die Aufteilung anhand der Abrechnung. Eine mögliche Wiederholung im nächsten Jahr bleibt aus der Kontoprognose heraus.

## Wie findest du heraus, warum das Budget überschritten wurde?

Im November der Demo liegen **Lebensmittel & Drogerie mit 862 € um 12 € über Plan**. [Plan & Ist](plan-ist.png) zeigt die Buchungen hinter der Abweichung und vergleicht sechs oder zwölf Zeiträume. Bei Lidl allein waren es 40 € mehr als im Durchschnitt der drei vorangegangenen Zeiträume. Die 12 € beziehen sich auf das Kategorienlimit von 850 €, die 40 € auf frühere Einkäufe beim Händler.

[YNAB](https://support.ynab.com/en_us/spending-trends-H1inlhzAc) zeigt Ausgabentrends im Web bis zur einzelnen Buchung. [Zerosum](https://help.zerosumapp.com/en/help/articles/1290389-analytics-and-reports) bietet Monatsberichte mit Händlern, Kategorien und Tags sowie eigene Dashboards. [Actual Budget](https://actualbudget.org/) bietet frei konfigurierbare Berichte. Seine [experimentelle Budgetanalyse](https://actualbudget.org/docs/experimental/budget-analysis-report/) stellt geplante und ausgegebene Beträge über mehrere Monate gegenüber.

In Talerhörnchen lassen sich [Einkäufe aufteilen und eigene Auswertungen speichern](../talerhoernchen/DOCS.md#buchung-aufteilen-und-ausgaben-vergleichen). Eine gespeicherte Ansicht behält ihren festen Zeitraum. Wer etwa jeden Monat automatisch die letzten zwölf Monate je Konto oder Händler vergleichen möchte, hat mit den [dynamischen Zeiträumen und Gruppierungen von Actual](https://actualbudget.org/docs/reports/custom-reports/) mehr Möglichkeiten.

## Wie weit reicht die Kreditverwaltung?

Bei 10.000 € Restschuld, 6 % Sollzins und 350 € Monatsrate zeigt Talerhörnchen nach der ersten Zahlung [geschätzt 9.700 € Restschuld](autokredit.png). Die ganze Rate belastet das Girokonto, 300 € davon senken die Schuld. Im Folgemonat verschiebt sich die Aufteilung auf 48,50 € Zinsen und 301,50 € Tilgung. Du kannst die Bankwerte pro Rate übernehmen.

| App | Was kannst du mit einem Kredit machen? |
| --- | --- |
| **Talerhörnchen** | [Abbuchungen einem Kredit zuordnen](../talerhoernchen/DOCS.md#kreditrate-zuordnen), bei Bedarf per Vertragsnummer, und die Restschuld im Nettovermögen verfolgen. Die Ratenserie für die Kontoprognose bestätigst und beendest du separat. Ein Rechner für das voraussichtliche Tilgungsende fehlt. |
| **YNAB** | Der [Kreditrechner](https://www.ynab.com/blog/ynab-loan-planner) zeigt, wie viel Zeit und Zinsen du mit einer höheren Rate oder einer Sondertilgung sparen könntest. |
| **Zerosum** | Die [Kreditansicht](https://help.zerosumapp.com/en/help/articles/9843146-accounts-and-transfers) vergleicht Mindestzahlung, bisheriges Zahlungstempo und eigenen Plan. Du kannst eine Zielrate oder ein Wunschdatum ausprobieren und frühere Konditionen hinterlegen. |
| **Actual Budget** | Eine Hypothek lässt sich als [Konto außerhalb des Budgets](https://actualbudget.org/docs/accounts/) im Vermögen führen. Für laufende [Kreditkarten](https://actualbudget.org/docs/budgeting/credit-cards/) empfiehlt Actual ein Konto im Budget. |

Bei der [Kreditkarte in Talerhörnchen](../talerhoernchen/DOCS.md#kreditkarte-abrechnen) erfasst du die Käufe manuell. Die spätere Sammelabbuchung zählt als Umbuchung. Die Prognose nimmt an, dass beim nächsten Termin der gesamte offene Betrag fällig wird. Bei Teilzahlung oder einem abweichenden Abrechnungsstichtag kann die tatsächliche Abbuchung anders ausfallen.

## Stimmen die Zahlen mit der Bank überein?

Talerhörnchen zeigt den [Stichtag je Konto](../talerhoernchen/DOCS.md#kontostand-und-letzte-aktualisierung) und erkennt unveränderte Buchungen beim [erneuten CSV-Import](../talerhoernchen/DOCS.md#weitere-umsätze-einlesen). Ein gefilterter Export kann trotzdem Buchungen auslassen. Der übernommene Saldo kann also stimmen, während in den Kategorien Ausgaben fehlen.

[YNAB](https://support.ynab.com/en_us/reconciling-accounts-a-guide-BJFE3fHys), [Zerosum](https://help.zerosumapp.com/articles/1621609-reconciling-accounts) und [Actual Budget](https://actualbudget.org/docs/accounts/reconciliation/) haben dafür einen geführten Kontoabgleich.

**Nachtrag für Talerhörnchen 0.5.40** – Der [automatische Kontoabgleich](../talerhoernchen/DOCS.md#automatischer-kontoabgleich) vergleicht die Veränderung zwischen zwei datierten Salden mit den erfassten Buchungen. Die CSV-Vorschau zeigt offene Differenzen vor der Übernahme. Unter **Kontostand** kannst du die Rechnung und die betroffenen Umsätze prüfen. Eine passende Summe allein garantiert noch keine vollständige Buchungsliste.

## Was brauchst du für einen deutschen Haushalt?

| App | Betrieb und gemeinsame Nutzung | Bankanbindung | Regulärer Jahrespreis |
| --- | --- | --- | ---: |
| **Talerhörnchen** | Lokal in Home Assistant oder auf dem Rechner. Ein [verschlüsselter Tresor](../talerhoernchen/DOCS.md#tresor-und-sicherung) mit einer aktiven Sitzung. | Manuell oder [elf deutsche CSV-Profile](../talerhoernchen/BANKEN.md), darunter DKB, ING und Sparkassen. [FinTS ist gesperrt](../talerhoernchen/DOCS.md#fints-abruf), bis eine eigene Produkt-ID vorliegt. | Kein App-Abo |
| **YNAB** | [Cloud-Dienst](https://www.ynab.com/security) für bis zu sechs Personen pro Abo. | [Direktimport in Deutschland](https://support.ynab.com/en_us/direct-import-in-europe-Syae1z_A9) bei unterstützten Banken. [CSV-Import](https://support.ynab.com/en_us/file-based-import-a-guide-Bkj4Sszyo) im Web. | [109 USD](https://www.ynab.com/pricing) |
| **Zerosum** | [Cloud-Dienst](https://zerosumapp.com/privacy) mit drei Plätzen zum Teilen bei Basic und fünf bei Pro. | CSV in beiden Tarifen. Pro enthält bis zu fünf europäische Bankverbindungen über [Synci](https://synci.io/banks/germany). Ein eigener SimpleFIN-Anbieter kostet ggf. extra. | [40 USD Basic, 75 USD Pro](https://zerosumapp.com/) |
| **Actual Budget** | [Lokal und offline](https://actualbudget.org/) nutzbar. Server für Gerätesynchronisierung, [getrennte Zugänge](https://actualbudget.org/docs/config/multi-user/) über OpenID. | [CSV, CAMT und weitere Formate](https://actualbudget.org/docs/transactions/importing/). [Bankabruf](https://actualbudget.org/docs/advanced/bank-sync/) über einen Server, in Europa z. B. mit Enable Banking. Der automatische Abruf läuft nur bei geöffneter App. | [Kostenlose Software](https://actualbudget.org/) |

**Home Assistant** ist bei beiden lokalen Lösungen möglich. Talerhörnchen ist als [App mit Ingress](../README.md#in-home-assistant-installieren) ausgelegt. Eine Installation auf Home Assistant OS und ein echter FinTS-Abruf stehen noch aus. Actual verweist auf ein [Community-Add-on für den Server](https://actualbudget.org/docs/install/) und eine separate [Integration für einen bestehenden Server](https://actualbudget.org/docs/community-repos/).

*Stand 29. Dezember 2026. Vergleich von [Talerhörnchen 0.5.38](https://github.com/Dntouch/talerhoernchen/tree/fc7a1503f95e1fd821199e9e65db00e0cc612ecd) anhand der Demo, der Implementierung und der Tests mit den verlinkten Herstellerangaben der anderen Apps. Preise ohne Aktionen, gegebenenfalls zuzüglich Steuern, Hosting und Bankdiensten. Die Unterstützung einzelner Konten hängt von Bank und Kontoart ab.*
