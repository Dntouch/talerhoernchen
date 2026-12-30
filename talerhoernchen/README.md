# Talerhörnchen

Haushaltsbudget, Fixkosten, Sparziele und Kontoprognose in Home Assistant. Die deutschsprachige Oberfläche ist für Handy und Rechner ausgelegt. Händler und Kategorien werden lokal zugeordnet.

**Experimentelle Version 0.5.43** zeigt bei der Erstinstallation einen fiktiven Familienhaushalt. Bei vorhandenem Tresor startet die App in Home Assistant auch nach Updates direkt mit **Tresor öffnen**. Im persönlichen Tresor kannst du [CSV-Dateien aus elf Bankprofilen](https://github.com/Dntouch/talerhoernchen/blob/main/talerhoernchen/BANKEN.md) regelmäßig importieren oder Konten manuell führen. Der FinTS-Abruf ist vorerst gesperrt, weil Talerhörnchen noch keine eigene Produkt-ID hat.

Home Assistant lädt das passende Image für `amd64` oder `aarch64`.

Beim Öffnen des Tresors kannst du das Passwort auf dem Handy automatisch ausfüllen lassen. In kompatiblen Browsern über HTTPS kannst du zusätzlich unter **Einstellungen → Tresorsicherheit** einen [Passkey einrichten](https://github.com/Dntouch/talerhoernchen/blob/main/talerhoernchen/DOCS.md#mit-passkey-entsperren). Die eingebettete Ansicht der Home-Assistant-Apps unterstützt das derzeit nur eingeschränkt.

In der **Übersicht** siehst du, wie viel du bis zum nächsten Hauptgehalt noch ausgeben kannst. Talerhörnchen wählt automatisch das höchste regelmäßige Gehalt und berücksichtigt weitere Gehälter und Kindergeld. Unter **Einstellungen → Zeitraum für Ausgaben** kannst du auch ein bestimmtes Gehalt, den jeweils nächsten Gehaltseingang oder den Kalendermonat wählen.

Klappe direkt in der Übersicht den **Monatsrückblick** auf. Er zeigt, wie viel auf den Haushaltskonten geblieben ist und wie viel du auf Sparkonten überwiesen hast. Unter **Sicherheitspuffer** kannst du einen Mindestbetrag für alle Haushaltskonten zusammen festlegen. Vor dem Speichern siehst du, wie sich dein Tagesbudget verändert.

Unter **Übersicht** und **Fixkosten** siehst du, wenn eine regelmäßige Abbuchung um mindestens 0,50 € steigt oder sinkt. Vergleiche die Abbuchungen und sieh dir die möglichen Mehrkosten oder Ersparnisse pro Jahr an. Du kannst die neue Rate für die Prognose bestätigen oder den Hinweis ausblenden.

Unter **Fixkosten → Kündigungserinnerung** trägst du den letzten Kündigungstag und den Vorlauf ein. Über **Einstellungen → Home-Assistant-Kalender** kannst du im persönlichen Modus einen [Blueprint einrichten](https://github.com/Dntouch/talerhoernchen/blob/main/talerhoernchen/DOCS.md#in-den-home-assistant-kalender-eintragen). Du wählst den Kalender einmal in der Automation und entscheidest bei jeder Frist, ob du sie übertragen möchtest. Der Webhook nimmt nur lokale Anfragen an. Talerhörnchen benötigt keine Administratorrechte.

Die **Sparvorschläge** in der Übersicht und unter **Sparen** zeigen dir regelmäßige Ausgaben, gestiegene Alltagskosten und wiederkehrendes Restbudget. Du entscheidest, ob du etwas ändern möchtest.

Die **Kontoprognose** zeigt dein Restbudget als Hauptlinie. Die gestrichelte Linie zeigt die Schätzung. Tippe auf **Variable Ausgaben**, um die Beträge je Kategorie zu vergleichen. Sie wertet bis zu 36 Monate Buchungen aus und passt die Berechnung je Kategorie an frühere Prognosefehler an. Importierte Monate zählen sofort. Der Lernstand bleibt im verschlüsselten Tresor erhalten. Bei Korrekturen rechnet die App die betroffenen Monatstests neu. Unter **Umsätze** kannst du Käufe als **Einmalige Sonderausgabe** markieren. Die Prognose vergleicht ihre Schätzungen nach 7, 30 und 90 Tagen mit den erfassten Kontoständen.

Das **Monatsbudget** folgt dem gewählten Zeitraum. Bei mehreren Gehältern verteilt die Option **Jeweils nächstes Gehalt** die Kategorienlimits nach Kalendertagen. Unter **Umsätze → Ausgabenzeitraum** siehst du die Buchungen seit Beginn des laufenden Zeitraums.

Im **Monatsplan** bearbeitest du rechts den Gesamtbetrag jeder Kategorie. Tippe auf die Kategorie, um die regelmäßigen Zahlungen zu prüfen. Quartals- und Jahresbeiträge sind nur im fälligen Zeitraum enthalten. Speichere den ersten Plan mit **Budget übernehmen**. Danach speichert die App den Plan für jeden neuen Zeitraum automatisch. Über **Budget anpassen** kannst du ihn jederzeit ändern.

Unter **Budget → Restbudget** kannst du Geld einmalig zwischen Kategorien verschieben. Übriges Geld bleibt am Ende des Zeitraums frei. Du kannst es je Kategorie auch übertragen oder virtuell sparen. Mit **Kauf durchrechnen** prüfst du vorab den Kontostand und dein Tagesbudget.

**Monatsplan → Plan & Ist** vergleicht Gesamtbudget und einzelne Kategorien über sechs oder zwölf Zeiträume. Unter **Umsätze** kannst du einzelne Einkäufe aufteilen und eigene Auswertungen speichern.

Öffne eine Abbuchung unter **Umsätze** und wähle **Kredit oder Karte zuordnen**. Unter **Kontostand → Vermögen & Kredite** siehst du die verbleibende Schuld und den Verlauf deines Nettovermögens.

Unter **Übersicht → Kontostand** siehst du die zuletzt erfassten Salden und deren Aktualisierung. Ab dem zweiten Stichtag prüft der automatische Kontoabgleich, ob die Buchungen zum neuen Saldo passen. Über **Differenz prüfen** öffnest du die Rechnung und die zugehörigen Buchungen.

**Monatseinkommen** öffnet die Einnahmen. Bei einem ungewöhnlich hohen Gehalt kannst du den möglichen Sonderanteil prüfen, korrigieren und als Weihnachtsgeld, Urlaubsgeld oder Prämie zuordnen. Eine Gehaltserhöhung lässt sich getrennt bestätigen.

Unter **Einstellungen → Tresorsicherheit** kannst du eine verschlüsselte Sicherung herunterladen und vorhandene Tresore auf Format 2 aktualisieren. Ohne Passwort und eine gegebenenfalls eingerichtete Schlüsseldatei gibt es keine Wiederherstellung.

[Anleitung und Einstellungen](https://github.com/Dntouch/talerhoernchen/blob/main/talerhoernchen/DOCS.md) · [Screenshots](https://github.com/Dntouch/talerhoernchen#talerh%C3%B6rnchen)
