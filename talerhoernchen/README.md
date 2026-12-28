# Talerhörnchen

Haushaltsbudget, Fixkosten, Sparziele und Kontoprognose in Home Assistant. Die deutschsprachige Oberfläche ist für Handy und Rechner ausgelegt. Händler und Kategorien werden lokal zugeordnet.

**Experimentelle Version 0.5.16** zeigt bei der Erstinstallation einen fiktiven Familienhaushalt. Bei vorhandenem Tresor startet die App in Home Assistant auch nach Updates direkt mit **Tresor öffnen**. Im persönlichen Tresor kannst du [CSV-Dateien aus elf Bankprofilen](https://github.com/Dntouch/talerhoernchen/blob/main/talerhoernchen/BANKEN.md) regelmäßig importieren oder Konten manuell führen. Der optionale FinTS-Abruf ist ab Werk ausgeschaltet und wurde nur simuliert.

Home Assistant lädt das passende Image für `amd64` oder `aarch64`. Diese erste Image-Version enthält keine gemeinsame FinTS-Produkt-ID. Für den optionalen Bankabruf bleibt das Feld für eine eigene Produkt-ID sichtbar.

In der **Übersicht** siehst du, wie viel du bis zum nächsten Hauptgehalt noch ausgeben kannst. Talerhörnchen wählt automatisch das höchste regelmäßige Gehalt und berücksichtigt weitere Gehälter und Kindergeld. Unter **Einstellungen → Zeitraum für Ausgaben** kannst du auch ein bestimmtes Gehalt, den jeweils nächsten Gehaltseingang oder den Kalendermonat wählen.

Das **Monatsbudget** folgt diesem Zeitraum. Bei mehreren Gehältern verteilt die Option **Jeweils nächstes Gehalt** die Kategorienlimits nach Kalendertagen. Unter **Umsätze → Ausgabenzeitraum** siehst du die Buchungen seit Beginn des laufenden Zeitraums.

Unter **Übersicht → Kontostand** siehst du die zuletzt erfassten Salden und deren Aktualisierung. **Monatseinkommen** öffnet die Einnahmen. Bei einem ungewöhnlich hohen Gehalt kannst du den möglichen Sonderanteil prüfen, korrigieren und als Weihnachtsgeld, Urlaubsgeld oder Prämie zuordnen. Eine Gehaltserhöhung lässt sich getrennt bestätigen.

Unter **Einstellungen → Tresorsicherheit** kannst du eine verschlüsselte Sicherung herunterladen und vorhandene Tresore auf Format 2 aktualisieren. Ohne Passwort und eine gegebenenfalls eingerichtete Schlüsseldatei gibt es keine Wiederherstellung.

[Anleitung und Einstellungen](https://github.com/Dntouch/talerhoernchen/blob/main/talerhoernchen/DOCS.md) · [Screenshots](https://github.com/Dntouch/talerhoernchen#talerh%C3%B6rnchen)
