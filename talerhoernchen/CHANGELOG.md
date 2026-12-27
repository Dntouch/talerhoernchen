# Änderungen

## 0.5.0

- Die Übersicht zeigt den letzten gebuchten Kontostand, das geplante Einkommen, das verfügbare Alltagsbudget und die Monatsendprognose. Ein Klick öffnet alle Konten mit Quelle, Stichtag und Aktualisierung. Fehlende Zeitangaben in bestehenden Tresoren bleiben als unbekannt gekennzeichnet.
- Die App schlägt bei einem einzelnen deutlich höheren Gehalt eine Aufteilung vor, auch ohne Hinweis auf Weihnachtsgeld oder Bonus. Der Mehrbetrag bleibt bis zur Prüfung separat sichtbar. Betrag und Art kannst du ändern oder eine dauerhafte Gehaltserhöhung bestätigen.
- Die Jahresansicht weist auf mögliche Wiederholungen ähnlicher Sonderzahlungen hin. Diese Beträge erhöhen die Prognose nicht. Vorhandene Buchungen werden beim Öffnen neu ausgewertet. Das Tresorformat bleibt gleich.

## 0.4.0

- Eigener Bereich **Einnahmen** mit Monatsaufteilung, Verlauf über sechs oder zwölf Monate und Planwerten je Einnahmequelle.
- Gehalt, Kindergeld, Unterhalt, Rente und Miete werden lokal zugeordnet. Einmalige Boni und Erstattungen erhöhen den regulären Budgetvorschlag nicht. Bei einer gemeinsamen Überweisung von Gehalt und Bonus lässt sich der Sonderanteil korrigieren.
- Mögliche Gehaltserhöhungen nach drei stabilen höheren Zahlungen mit Vergleich zum bisherigen Niveau. Der neue Gesamtbetrag für den Haushalt wird vor der Übernahme angezeigt.
- Bereits gespeicherte Budgets bleiben bestehen. Die Auswertung nutzt auch vorhandene Buchungen. Kein erneuter Import und keine Änderung des Tresorformats erforderlich.

## 0.3.0

- Zehn weitere Bankprofile neben der DKB. Die CSV-Vorschau berücksichtigt unter anderem getrennte Soll- und Habenbeträge, mehrere Währungsspalten und eigene Konten in den Buchungszeilen.
- Optionale FinTS-Anbindung mit vorgegebenen Bankservern und Freigabe per App oder TAN. Bei Sparkassen sind drei Institute hinterlegt. Bankdialoge wurden ausschließlich simuliert.
- Neue Tresore verwenden Format 2. Bestehende Tresore behalten Format 1, bis du die Aktualisierung unter **Einstellungen → Tresorsicherheit** bestätigst. Lade vorher eine verschlüsselte Sicherung herunter.
- Lokale Passwortstärkeanzeige, Passwortwechsel, wählbares Argon2id-Profil, zweites Verschlüsselungsverfahren und optionale Schlüsseldatei. Bewahre die Datei getrennt vom Tresor auf. Ältere App-Versionen öffnen Format 2 nicht.

## 0.2.0

- DKB-CSV-Import für Girokonten und Tagesgeld im persönlichen Tresor. FinTS kann dauerhaft ausgeschaltet bleiben.
- Vorschau für neue, überlappende und vorgemerkte Umsätze. Der Kontostand wird separat bestätigt.
- Folgeimporte über **Umsätze aktualisieren** mit letztem Import und Saldo-Stichtag pro Konto.
- Schnellere Prüfung wiederkehrender Zahlungen bei vielen Buchungen desselben Händlers.

## 0.1.0

- Erste experimentelle Version mit Beispielhaushalt, Tresor, Haushaltsbudget, Prognose, Sparplanung und lokalen Händlerregeln.
