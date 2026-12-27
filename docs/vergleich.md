# Talerhörnchen im Vergleich mit YNAB, Zerosum und Actual Budget

**Actual Budget kommt Talerhörnchen am nächsten.** Beide laufen lokal und können mit erwarteten Einnahmen planen. Talerhörnchen schlägt dir anhand deiner Buchungen einen Monatsplan vor. Bei Actual wählst du zwischen der Umschlagmethode und dem [Tracking Budget](https://actualbudget.org/docs/getting-started/tracking-budget/), bei dem du für jeden Monat Einnahmen und Ausgaben einträgst.

Bei der **Umschlagmethode** verteilst du das Geld, das du schon hast, auf Kategorien. So arbeiten auch YNAB und Zerosum. Für ein gemeinsames Budget ohne eigenen Server bietet [YNAB](https://www.ynab.com/pricing) ein Abo für bis zu sechs Personen. [Zerosum](https://zerosumapp.com/) ist günstiger und lässt dich wählen, ob der europäische Bankabruf im Abo enthalten sein soll.

## Passt ein Familienausflug für 200 € noch in den Dezember?

Am 27. Dezember hat der [Beispielhaushalt](desktop.png) noch **910 € auf dem Girokonto**. Vom Alltagsbudget sind **370 €** übrig, davon **120 € für Freizeit & Alltag**. Der Ausflug käme zu den bisher erwarteten Ausgaben hinzu.

| Was bleibt übrig? | Ohne Ausflug | Mit Ausflug |
| --- | ---: | ---: |
| Restbudget für Freizeit & Alltag am 27. Dezember | 120 € | −80 € |
| Restliches Alltagsbudget insgesamt am 27. Dezember | 370 € | 170 € |
| Geschätzter Kontostand am 31. Dezember | 620 € | 420 € |

**Talerhörnchen** rechnet bis Silvester mit 40 € Fixkosten, 100 € offener Sparrate und 150 € für den Alltag. Die [Kontoprognose](../talerhoernchen/DOCS.md#budget-und-prognose-lesen) schätzt die Alltagsausgaben hier anhand der letzten sieben Tage. Die rechte Spalte ist eine Beispielrechnung mit unveränderten übrigen Ausgaben. Der Ausflug würde das Freizeitlimit um 80 € überschreiten, obwohl das Konto im Plus bliebe.

**Bei der Umschlagmethode** stellt sich die Frage, woher die fehlenden 80 € kommen sollen. In [YNAB](https://support.ynab.com/en_us/moving-money-in-your-plan-ryyCKbBJi/), [Zerosum](https://help.zerosumapp.com/articles/7448430-zero-based-budgeting) und [Actual Budget](https://actualbudget.org/docs/budgeting/) kannst du sie zum Beispiel aus dem Umschlag „Mobilität“ verschieben. Damit wäre der Ausflug gedeckt, aber für Fahrten blieben im Dezember 0 € übrig. Der Kontostand ändert sich erst mit der Zahlung.

In Talerhörnchen kannst du die [Monatslimits anpassen](../talerhoernchen/DOCS.md#persönlichen-haushalt-anlegen). Erhöhst du das Freizeitlimit von 500 € auf 580 € und senkst das Mobilitätslimit von 450 € auf 370 €, gelten diese Werte **auch im Januar**, sofern dort noch kein eigener Plan hinterlegt ist. Soll die Ausnahme nur im Dezember gelten, speichere für Januar wieder die ursprünglichen Limits.

## Wie weit kannst du vorausplanen?

| App | Grundlage des Budgets | Blick nach vorn |
| --- | --- | --- |
| **Talerhörnchen** | Regelmäßiges Einkommen, Fixkosten, Sparraten und Monatslimits. Ein Puffer darf frei bleiben. | [Bis zu einem Jahr](../talerhoernchen/planning.py) ab dem letzten erfassten Saldo. Bestätigte Termine und offene externe Sparraten zählen zum Zahlungstag. Für spätere Monate gelten die Alltagslimits. |
| **YNAB** | Du verteilst [bereits vorhandenes Geld](https://support.ynab.com/en_us/assigning-future-income-an-overview-BJsTo0jCq). Ziele zeigen, was du noch finanzieren möchtest. | In der Web-App zeigt der [laufende Kontostand](https://support.ynab.com/en_us/how-much-to-keep-in-your-checking-account-a-guide-ryZNWymAc), wie sich geplante Zahlungen auf den Saldo auswirken. |
| **Zerosum** | Du verteilst vorhandenes Geld und kannst damit auch [spätere Monate](https://help.zerosumapp.com/articles/7448430-zero-based-budgeting) finanzieren. | Für [wiederkehrende Buchungen](https://help.zerosumapp.com/articles/5351284-scheduled-and-recurring-transactions) lassen sich bis zu 90 Tage im Konto einblenden. Die [Vermögensprognose](https://help.zerosumapp.com/en/help/articles/1290389-analytics-and-reports) nutzt den bisherigen Verlauf. |
| **Actual Budget** | Umschläge oder Monatsplanung mit erwarteten Beträgen. | Die [experimentelle Kontoprognose](https://actualbudget.org/docs/experimental/balance-forecast-report/) nutzt geplante Buchungen oder die Monatswerte des Tracking Budget. |

Ein Beispiel für die [Einnahmenprüfung in Talerhörnchen](../talerhoernchen/DOCS.md#gehalt-und-sonderzahlung-in-einer-überweisung) ist das Dezembergehalt. Nach dreimal 5.182 € kommen 5.932 € vom Arbeitgeber. Die App schlägt vor, **750 € als mögliche Sonderzahlung** zu prüfen. Du kannst den Betrag korrigieren oder eine dauerhafte Gehaltserhöhung bestätigen. Eine mögliche Wiederholung des Weihnachtsgelds im nächsten Jahr bleibt aus der Kontoprognose heraus.

## Was brauchst du für einen deutschen Haushalt?

| App | Betrieb und gemeinsame Nutzung | Bankanbindung | Jahrespreis |
| --- | --- | --- | ---: |
| **Talerhörnchen** | Lokal in Home Assistant oder auf dem Rechner. Ein [verschlüsselter Tresor](../talerhoernchen/DOCS.md#tresor-und-sicherung) mit einer aktiven Sitzung. | [Elf deutsche CSV-Profile](../talerhoernchen/BANKEN.md), darunter DKB, ING und Sparkassen. FinTS bisher nur simuliert. | Kein App-Abo |
| **YNAB** | [Cloud-Dienst](https://www.ynab.com/security) für bis zu sechs Personen pro Abo. | [Direktimport in Deutschland](https://support.ynab.com/en_us/direct-import-in-europe-Syae1z_A9) bei unterstützten Banken. [CSV-Import](https://support.ynab.com/en_us/file-based-import-a-guide-Bkj4Sszyo) im Web. | [109 USD](https://www.ynab.com/pricing) |
| **Zerosum** | [Cloud-Dienst](https://zerosumapp.com/privacy) mit drei Plätzen zum Teilen bei Basic und fünf bei Pro. | CSV in beiden Tarifen. Pro enthält den europäischen Bankabruf über [Synci](https://synci.io/banks/germany). Bei Basic zahlst du einen optionalen eigenen SimpleFIN-Anbieter separat. | [40 USD Basic, 75 USD Pro](https://zerosumapp.com/) |
| **Actual Budget** | [Lokal und offline](https://actualbudget.org/) nutzbar. Eigener Server für Gerätesynchronisierung, [getrennte Zugänge](https://actualbudget.org/docs/config/multi-user/) über OpenID. | [CSV und CAMT](https://actualbudget.org/docs/transactions/importing/). Für den [Bankabruf](https://actualbudget.org/docs/advanced/bank-sync/) brauchst du einen Server, in Europa z. B. mit Enable Banking. | [Kostenlose Software](https://actualbudget.org/docs/vision/) |

**Für Home Assistant** ist Talerhörnchen als [App mit Ingress](../README.md#in-home-assistant-installieren) ausgelegt. Die Installation auf Home Assistant OS und ein echter [FinTS-Abruf](../talerhoernchen/DOCS.md#optionaler-fints-abruf) stehen noch aus. FinTS ist standardmäßig aus und erfordert eine registrierte Produkt-ID. Für Actual Budget gibt es eine [Integration aus der Community](https://actualbudget.org/docs/community-repos/), die Home Assistant mit einem Actual-Server verbindet.

*Stand 27. Dezember 2026. Grundlage sind die lokale Talerhörnchen-Demo und die verlinkten Anbieterangaben. Reguläre Jahrespreise ohne Aktionen, gegebenenfalls zuzüglich Steuern, Hosting und Bankdiensten. Die Unterstützung einzelner Konten hängt von Bank und Kontoart ab.*
