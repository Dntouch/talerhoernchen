# Talerhörnchen verwenden

## Erster Start

Öffne nach dem Start die Weboberfläche in Home Assistant. Du brauchst für die Demo keine Bankverbindung und kein Passwort. Die Schaltfläche **Demo** führt durch die Einrichtung mit Beispieldaten oder setzt den Beispielhaushalt zurück. Der Stichtag ist der 27. Dezember 2026.

**Verwende in der Demo nur erfundene Daten.** Änderungen gelten für alle geöffneten Demoansichten bis zum Zurücksetzen oder Neustart. Die Demo öffnet keinen persönlichen Tresor.

## Persönlichen Haushalt anlegen

1. Stelle in der App-Konfiguration den Demomodus und den FinTS-Abruf auf aus. Speichere und starte die App neu.

   ```yaml
   demo: false
   fints: false
   history_days: 90
   ```

2. Wähle ein eigenes Tresorpasswort mit mindestens zwölf Zeichen. Verwende dafür auf keinen Fall die Banking-PIN. Sichere das Passwort getrennt vom Gerät.
3. Wähle **DKB-CSV importieren** oder lege ein manuelles Konto mit dem Saldo **vor** der ersten eingegebenen Buchung an. Für CSV brauchst du vorher kein Konto anzulegen.
4. Wähle die Rolle **Haushaltsbudget** für Girokonten, aus denen sich dein Budget zusammensetzt. Separate Rücklagen- und Kinderkonten bleiben außerhalb des verfügbaren Guthabens. Über **Umsätze → Buchung** kannst du auf manuellen Konten Einnahmen und Ausgaben erfassen. Der Kontostand ändert sich um den eingegebenen Betrag.
5. Prüfe Wiederholungen und Zuordnungen. Öffne anschließend **Budget → Vorschlag ansehen** und passe die Beträge an. Ein gespeicherter Monatsplan gilt ab dem ausgewählten Monat bis zum nächsten Plan.

## DKB-Umsätze per CSV

Du kannst deine Konten dauerhaft per CSV pflegen. Lass `fints` ausgeschaltet. Dafür brauchst du keine Zugangsdaten in Talerhörnchen. Der Zeitraum der Datei ist unabhängig von der Einstellung `history_days`.

1. Öffne im DKB-Webbanking die Umsatzübersicht des Giro- oder Tagesgeldkontos. Wähle den gewünschten Zeitraum ohne zusätzliche Filter und exportiere die Umsätze als CSV. Verwende möglichst die unveränderte Datei. Für den Budgetvorschlag helfen mehrere vollständige Monate.
2. Wähle in der Einrichtung **DKB-CSV importieren** oder später **Umsätze → CSV importieren**. Pro Datei sind ein Konto, bis zu 4 MiB und 10.000 Zeilen mit Umsätzen möglich. Teile größere Exporte in Zeiträume auf.
3. Prüfe in der Vorschau die letzten vier Stellen der Konto-IBAN, die neuen Ein- und Ausgänge und den Zeitraum. **Neue Buchungen ansehen** zeigt bis zu fünf Beispiele mit der vorgeschlagenen Kategorie. Die Summen enthalten nur neue Buchungen. Vorgemerkte Umsätze werden ausgelassen.
4. Prüfe den gebuchten Saldo vor der Bestätigung. Du kannst einen passenden Saldo aus dem Dateikopf verwenden, den bisherigen behalten oder den aktuellen Saldo eingeben. Ein gefilterter Zeitraum lässt keinen sicheren Rückschluss auf den Kontostand zu. Daher addiert die App die importierten Umsätze nicht zum Saldo. Bei einem neuen Konto ohne Saldoangabe in der Datei ist eine Eingabe nötig.
5. Bestätige den Import. Erst jetzt landen Buchungen und Kontoinformationen im verschlüsselten Tresor. Eine ungültige Buchungszeile stoppt die gesamte Vorschau. Die App verarbeitet die Datei im Arbeitsspeicher und legt keine Kopie der CSV ab. **Deine ursprüngliche CSV im Downloadordner bleibt unverschlüsselt.** Schütze oder entferne sie nach dem Import. Sende die Datei niemals an GitHub.

### Weitere Umsätze einlesen

Öffne **Umsätze aktualisieren** in der Kopfzeile und tippe auf dein Konto. Du siehst den letzten Import, den Zeitraum der letzten Datei und den Stichtag des Saldos. Exportiere am besten ab dem letzten enthaltenen Buchungstag oder einige Tage davor. Bei einer passenden IBAN und einem neueren datierten Saldo schlägt die Vorschau den neuen Wert vor. Ein älterer datierter Saldo ist gesperrt. Du kannst auch ausschließlich den Saldo aktualisieren.

Die App erkennt unveränderte Buchungen pro Konto anhand von Buchungstag, Betrag, Zahlungspartner, Verwendungszweck, Gegenkonto und Kundenreferenz. Kommen zwei identische Buchungen in derselben Datei vor, zählen beide. Individuelle Kategorien bleiben bei einem erneuten Import erhalten. Geänderte Buchungstexte, Referenzen oder unvollständige Tagesexporte können zu Abweichungen führen.

Bei fehlender eigener IBAN musst du ab dem zweiten Import das Zielkonto auswählen. Ein Konto mit erkannter IBAN bleibt von einem zuvor manuell angelegten Konto getrennt. Wenn beide dasselbe Girokonto darstellen, stelle das manuelle Konto auf **Nur beobachten**, um den Saldo einmal zu berücksichtigen. Ein optionaler späterer FinTS-Abruf nutzt dieselbe IBAN. Prüfe in diesem Fall Überschneidungen, weil sich die Buchungstexte beider Quellen unterscheiden können.

### Unterstützte Dateien

Unterstützt werden deutsche DKB-Girokonto- und Tagesgeldexporte in Euro mit Buchungsdatum, getrennten Spalten für Zahler und Empfänger oder dem älteren gemeinsamen Partnerfeld. Der Import liest UTF-8 mit oder ohne BOM sowie Windows-1252, deutsche Beträge und zwei- oder vierstellige Jahreszahlen. Als Orientierung dienten [Beispiele zum DKB-Export](https://smartkontoauszug.de/blog/dkb-csv-export) und die [Diskussion zum DKB-Spaltenformat](https://homebanking-hilfe.de/forum/topic.php?t=27998). Getestet wurde mit erfundenen Buchungen. Kreditkartenabrechnungen, PDF und Excel-Arbeitsmappen werden nicht unterstützt.

## Zuordnungen und Wiederholungen

- Öffne eine Buchung und ändere die Kategorie. **Für diesen Zahlungspartner künftig merken** speichert eine Regel für künftige Buchungen mit gleichlautendem Namen und gleicher Zahlungsrichtung. Ohne Häkchen gilt die Auswahl nur für die einzelne Buchung.
- Unter **Einstellungen → Händler & Zuordnungsregeln** kannst du Schreibweisen zusammenführen, eigene Logos auswählen und Bedingungen für Empfänger, Verwendungszweck, Betrag, IBAN, Richtung oder Konto kombinieren. UND bindet stärker als ODER. Die letzte passende aktive Regel gewinnt. Manuell vergebene Kategorien bleiben erhalten.
- Prüfe mit **Passende Buchungen prüfen** die Treffer, bevor du die Regel rückwirkend anwendest. Bei Zahlungsdiensten wie PayPal hilft ein zusätzlicher Begriff aus dem Verwendungszweck.
- Die 35 mitgelieferten Firmenlogos, die Schrift und die Symbole liegen in der App. Eigene Bilddateien werden im Browser verkleinert und im persönlichen Modus zusammen mit der Regel verschlüsselt gespeichert.
- Unter **Fixkosten** erscheinen Vorschläge für regelmäßige Ausgaben und Einnahmen. Bei jährlichen Zahlungen genügen zwei ähnliche Termine, sonst werden mindestens drei gesucht. Du kannst schon für eine einzelne Buchung eine Wiederholung festlegen. Prüfe vor allem Gehalt, Miete und größere Rechnungen. Nur bestätigte Serien fließen als wiederkehrende Zahlungen in die Prognose ein.
- Unter **Top-Zahlungsempfänger** siehst du Ausgänge eines, dreier oder zwölf Monate mit Vergleich zum vorherigen Zeitraum. Eigene Umbuchungen und zugeordnete Sparraten fallen heraus. Erstattungen werden nicht mit den Ausgängen verrechnet.

## Budget und Prognose lesen

Der Vorschlag verwendet den Median aus bis zu zwölf vergangenen Monaten mit Buchungen. Der laufende Monat und ein unvollständiger erster Monat bleiben nach Möglichkeit außen vor. Fehlt Historie, dient der jüngste erfasste Monat als Ausgangspunkt. Lücken im Datenbestand können die Schätzung verzerren. Variable Limits werden auf die nächsten 50 € aufgerundet. Bestätigte wöchentliche und monatliche Ausgaben zählen zu den Fixkosten. Für längere Intervalle kannst du eine Rücklage bilden.

Der **freie Puffer** ist die Differenz aus geplantem Einkommen und allen verplanten Beträgen. Der **Tagesbetrag** verteilt das verbleibende Alltagsbudget auf die Tage einschließlich heute. Anstehende Zahlungen und virtuelle Reservierungen können ihn begrenzen. Die Kontoprognose startet beim zuletzt erfassten Saldo der Haushaltskonten. Sie berücksichtigt bestätigte Termine und offene externe Sparraten. Bis Monatsende wird das Ausgabentempo der letzten sieben abgeschlossenen Tage fortgeschrieben. Fehlen Ausgaben, wird das geplante Alltagsbudget auf den Monat verteilt. Für spätere Monate gilt das aktuelle Alltagsbudget.

Die Prognose ist eine Schätzung. Auch bei einem eingetragenen Monatsgehalt braucht sie eine bestätigte Einkommensserie für das nächste Gehalt. Unbekannte Zahlungen, abweichende Buchungstage oder ein veralteter Saldo verändern das Ergebnis. Die Ansichten für andere Monate verwenden den jeweiligen Budgetplan und die aktuell hinterlegten Sparraten.

## Rücklagen, Ziele und Sparpläne

| Art | Beispiel | So funktioniert es |
| --- | --- | --- |
| Rücklage | 720 € Kfz-Versicherung im Jahr | Wähle Betrag, Fälligkeit und Intervall. Bei 0 € Rate berechnet die App den Bedarf bis zum Fälligkeitsmonat. |
| Sparziel | 3.000 € für den Familienurlaub | Gib die Monatsrate oder einen Zieltermin an. Die App zeigt den Fortschritt. |
| Sparplan | 100 € monatlich fürs Kind | Der Plan läuft ohne Zielbetrag. Über den Buchungstext lassen sich Einzahlungen zuordnen. |

Wähle für jedes Ziel die Aufbewahrung. **Virtuell** bindet Geld im Haushaltsbudget. **Externes Konto ohne Abruf** berücksichtigt die ausgehende Rate. Alternativ kannst du ein erfasstes separates Konto wählen. Talerhörnchen führt keine Überweisungen aus. Für Rechnungen vom Girokonto musst du Geld vom separaten Konto selbst bereitstellen. Rücküberweisungen werden nicht vorausgesetzt.

Lege die Rücklage für eine bereits bestätigte Rechnung über **Fixkosten → Rücklage bilden** an, damit die Prognose die Fälligkeit nur einmal erfasst. Eine verknüpfte Rechnung vermindert die Rücklage bei einer späteren passenden Buchung. Bei getrennt geführten Rechnungen erfasst du die Entnahme selbst.

Ein Suchbegriff für Sparraten wirkt auf alle passenden Ausgänge, auch rückwirkend. Wähle ihn möglichst eindeutig. Prüfe ältere Einzahlungen, bevor du einen Anfangsbestand angibst. Manuelle Einzahlungen und Entnahmen verändern nur die Zuordnung zum Ziel. Erfasse bereits zugeordnete Buchungen nicht noch einmal als Sparbewegung.

Die Statistik zeigt Einzahlungen abzüglich Entnahmen aus Sparzielen und Sparplänen über 6, 12 oder 36 Monate. Rücklagen für Rechnungen bleiben bei der Sparquote außen vor.

## Tresor und Sicherung

- Die App schreibt Konten, Buchungen, Regeln, eigene Logos, Sparpläne und optional den Anmeldenamen gemeinsam in `/data/konto.vault`. Die Datei ist mit AES-256-GCM verschlüsselt. Den Schlüssel leitet die App mit Argon2id aus deinem Passwort ab. Die allgemeinen Schalter und der Abrufzeitraum stehen in den Home-Assistant-Optionen.
- Es gibt einen Tresor und jeweils eine aktive Sitzung. Sperre ihn mit dem Schloss. Nach 15 Minuten ohne Aktivität wird die Sitzung gesperrt. Während der Nutzung sind entschlüsselte Daten im Speicher von App und Browser vorhanden. Verwende einen vertrauenswürdigen Zugang zu Home Assistant über HTTPS.
- **Bei verlorenem Passwort gibt es keine Wiederherstellung.** Sichere vor Updates und vor der Deinstallation die App-Daten samt Tresordatei. Auch eine Sicherung erfordert das ursprüngliche Passwort.
- Keine Zugangsdaten, echten Buchungen oder Tresordateien an GitHub senden. Prüfe vor dem Teilen von Screenshots, ob die Demo aktiv ist.

## Optionaler DKB-Abruf

**Dieser Teil ist experimentell und wurde nur mit einem simulierten Bankclient geprüft.** Lass `fints` für die erste Erprobung ausgeschaltet. Weder Demo noch lokale Entwicklungsstarts erlauben einen Abruf.

Für eine spätere reale Abfrage sind `demo: false`, `fints: true` und eine passende [registrierte FinTS-Produkt-ID](https://www.fints.org/de/hersteller/produktregistrierung) erforderlich. Eine Produkt-ID ist nicht mitgeliefert. `history_days` erlaubt 1 bis 730 Tage pro Abruf, voreingestellt sind 90. Der tatsächlich verfügbare Zeitraum hängt von der Bank ab.

Der vorgesehene Ablauf beginnt manuell über **Umsätze aktualisieren → DKB per FinTS abrufen**. Gib bei jedem Abruf die PIN neu ein, bestätige bei Aufforderung in der DKB-App und wähle die Konten. Der Adapter fordert nur Salden und gebuchte EUR-Umsätze an. Es gibt keinen Zeitplan und keine Zahlungsaufträge. Die Produkt-ID und auf Wunsch der Anmeldename werden nach erfolgreichem Abruf im Tresor hinterlegt. PIN und Bankdialog werden nicht zur Wiederverwendung gespeichert. Den gemerkten Namen kannst du in den Einstellungen entfernen.
