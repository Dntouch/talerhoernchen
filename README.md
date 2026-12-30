<img src="talerhoernchen/icon.png" alt="" width="90" align="right">

# Talerhörnchen

**Haushaltsplanung für Home Assistant** auf dem Handy und am Rechner. Was bleibt bis Monatsende? Welche Zahlungen kommen noch? Und reicht das Geld für die nächste Jahresrechnung?

**Version 0.5.43 · experimentell.** Talerhörnchen wird bereits unter Home Assistant OS getestet. Du kannst deinen Haushalt dauerhaft per CSV mit [elf Bankprofilen](talerhoernchen/BANKEN.md) führen. Dafür brauchst du weder Banking-PIN noch FinTS-Produkt-ID. Bei der Erstinstallation startet die App mit einem fiktiven Haushalt. Findet sie in Home Assistant einen Tresor, erscheint auch nach Updates direkt **Tresor öffnen**. Ein echter FinTS-Abruf steht noch aus.

[**Repository in Home Assistant hinzufügen**](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2FDntouch%2Ftalerhoernchen) · [Anleitung](talerhoernchen/DOCS.md) · [Handy-Ansicht](docs/mobil.png) · [Händlerregeln](docs/haendler.png)

![Übersicht mit Kontoprognose und Monatsbudget für einen fiktiven Haushalt](docs/desktop.png)

## In Home Assistant installieren

1. Öffne den Link oben und füge das Repository hinzu. Alternativ unter **Einstellungen → Apps → App installieren → ⋮ → Repositories** diese Adresse eintragen.

   ```text
   https://github.com/Dntouch/talerhoernchen
   ```

2. Wähle **Talerhörnchen** aus und installiere die App. Der Supervisor lädt das vorgefertigte Image für dein Gerät aus der GitHub Container Registry. Dafür braucht er Internetzugriff.
3. Lass den Demomodus aktiviert. Wähle **Starten** und **Weboberfläche öffnen**. Die App nutzt Ingress ohne freigegebenen Host-Port.

Die Schritte folgen der [Home-Assistant-Anleitung für App-Repositories](https://contributors.home-assistant.io/apps/guides/repository/). Unterstützt werden `amd64` und `aarch64`. Für eine [lokale Installation aus dem Quellcode](https://contributors.home-assistant.io/apps/first-app/) den Unterordner `talerhoernchen` nach `local_apps/talerhoernchen` kopieren und in der kopierten `config.yaml` die Zeile `image:` entfernen. Danach im App-Store nach Updates suchen. Eigene Builds enthalten keine FinTS-Produkt-ID.

Der [FinTS-Abruf](talerhoernchen/DOCS.md#fints-abruf) ist vorerst gesperrt, weil Talerhörnchen noch keine eigene Produkt-ID hat. [Hinweise zur Veröffentlichung der Images](docs/images.md)

## In der Demo ausprobieren

- [**Kauf durchrechnen**](docs/kauf-durchrechnen.png) zeigt, was ein Ausflug für 200 € im Dezember ändert. Unter [**Budget → Restbudget**](docs/restbudget.png) kannst du die fehlenden 80 € einmalig von Mobilität zu Freizeit verschieben. Am Monatsende bleibt der Rest [standardmäßig frei](talerhoernchen/DOCS.md#restbudget-je-kategorie).
- Öffne unter **Umsätze** die Rate über 350 € beim Autohaus und wähle [**Kredit oder Karte zuordnen**](talerhoernchen/DOCS.md#kreditrate-zuordnen). Bei 10.000 € Restschuld und 6 % Sollzins siehst du unter **Kontostand** nach der ersten Rate [eine geschätzte Restschuld von 9.700 €](docs/autokredit.png).
- **Übersicht** zeigt am 27. Dezember 2026 noch 370 € Alltagsbudget bei 5.500 € geplantem Nettoeinkommen inklusive Kindergeld. Wenn du die 370 € ausschöpfst, bleiben von 910 € Kontostand nach 40 € Fixkosten und 100 € Sparrate **400 €**. Die Schätzung erwartet für den Alltag 232,15 € und damit **537,85 €** auf dem Konto.
- Öffne in der Übersicht den [**Monatsrückblick**](talerhoernchen/DOCS.md#monatsrückblick). Im November blieben 903 € auf dem Girokonto und 760 € gingen auf Sparkonten. Unter [**Sicherheitspuffer**](talerhoernchen/DOCS.md#sicherheitspuffer) kannst du für Dezember 500 € als Mindestbetrag einstellen. Dann bleiben 270 € für Einkäufe oder 54 € pro Tag.
- Bei [**Preisänderungen**](talerhoernchen/DOCS.md#preisänderungen-erkennen) zeigt die Übersicht mögliche Ersparnisse und Mehrkosten getrennt an. Du kannst die Abbuchungen vergleichen und die neue Rate für die Prognose bestätigen.
- Unter **Fixkosten** kannst du für bestätigte Ausgaben eine [**Kündigungserinnerung**](talerhoernchen/DOCS.md#kündigungserinnerungen) einrichten. Mit dem [Blueprint](talerhoernchen/static/blueprints/kuendigung.yaml) kannst du die Frist und auf Wunsch einen früheren Erinnerungstermin in deinen [Home-Assistant-Kalender](talerhoernchen/DOCS.md#in-den-home-assistant-kalender-eintragen) übernehmen.
- [**Sparvorschläge**](talerhoernchen/DOCS.md#sparvorschläge) zeigen auffällige Alltagsausgaben, die Jahreskosten regelmäßiger Zahlungen und wiederkehrende Reste im Kategorienbudget.
- Die [**Kontoprognose**](talerhoernchen/DOCS.md#wie-entsteht-die-kontoprognose) zeigt [Budget und Schätzung nebeneinander](docs/kontoprognose.png). Tippe auf [Variable Ausgaben](docs/variable-ausgaben.png), um die Beträge je Kategorie nachzuvollziehen. Die Schätzung nutzt bis zu 36 Monate Buchungen. Auch ältere Importe zählen sofort. Die App speichert den [Lernstand](talerhoernchen/DOCS.md#wie-lernt-die-prognose-weiter) im verschlüsselten Tresor und verwendet abgeschlossene Monatstests beim nächsten Öffnen wieder. Öffne im **Rücktest der Alltagsausgaben** einen Monat. Die Kategorien mit den größten Abweichungen stehen oben. Unter **Berechnung nach Kategorien** siehst du die Gewichte der einzelnen Methoden und des Plans. Unter **Umsätze** kannst du einen Kauf als **Einmalige Sonderausgabe** markieren.
- **[Bis zum nächsten Gehalt](talerhoernchen/DOCS.md#bis-zum-nächsten-gehalt)** zeigt in der Demo 770 € für fünf Tage. Die App zieht die offene Internetrechnung und die Sparrate ab. Tippe auf den Betrag, um die Rechnung zu sehen.
- Der [Budgetzeitraum](talerhoernchen/DOCS.md#budgetzeitraum-und-alltagsbudget) folgt deiner Auswahl unter **Einstellungen → Zeitraum für Ausgaben**. Unter **Umsätze → Ausgabenzeitraum** siehst du die Buchungen vom Beginn dieses Zeitraums bis heute.
- Tippe auf **Kontostand**, um [die einzelnen Konten und ihren Stand](docs/kontostaende.png) zu sehen. Fürs Budget zählt das Girokonto. Mit Tagesgeld und Kinderkonten liegen die Salden zusammen bei 8.475 €. Aktualisierungen erfolgen manuell.
- **Monatsplan → [Plan & Ist](talerhoernchen/DOCS.md#plan-und-ist-vergleichen)** zeigt [das Gesamtbudget](docs/plan-ist.png) und [einzelne Kategorien](docs/plan-ist-mobil.png) über sechs oder zwölf Zeiträume. Tippe auf November und dann auf **Lebensmittel & Drogerie**, um die 12 € über Plan nachzuvollziehen. [Beispiel mit zwei Kfz-Versicherungen](docs/plan-ist-versicherung.png)
- **Fixkosten** schlägt einen vierteljährlichen Beitrag vor. Bestätige den Sportverein und wähle **Rücklage bilden**. In der 90-Tage-Prognose erscheint die Rechnung einmal.
- **Top-Zahlungsempfänger** fasst unterschiedliche Buchungstexte zusammen. Blende Fixkosten aus, wähle den Zeitraum oder öffne die zugrunde liegenden Umsätze.
- Unter **Umsätze** kannst du [Kategorie und Notiz](talerhoernchen/DOCS.md#kategorien-und-notizen) getrennt auf weitere Buchungen anwenden. Mit **Verwendungszweck enthält** unterscheidest du mehrere Verträge beim selben Zahlungspartner.
- Für **[Umsatzwarnungen](talerhoernchen/DOCS.md#umsatzwarnungen)** öffne eine Buchung und wähle **Bei neuen Umsätzen warnen**. Die Glocke zeigt [offene Warnungen und deine Beobachtungsliste](docs/umsatzwarnungen.png).
- Unter **Budget** bearbeitest du rechts den Gesamtbetrag jeder Kategorie. Die [fälligen Beiträge](talerhoernchen/DOCS.md#vierteljährliche-halbjährliche-und-jährliche-zahlungen) sind bereits enthalten. Nach dem ersten gespeicherten Plan übernimmt die App das Budget zu Beginn jedes neuen Zeitraums automatisch. Über **[Kategorien zuordnen](talerhoernchen/DOCS.md#kategorien-zuordnen)** legst du für Einzelkäufe und regelmäßige Zahlungen getrennt fest, wohin sie zählen.
- **Einstellungen → Händler & Zuordnungsregeln** zeigt die lokalen Regeln. Prüfe Treffer, bevor du eine Regel auf frühere Buchungen anwendest. Unter **Ohne Logo → Export** kannst du [fehlende Händlerlogos vorschlagen](talerhoernchen/DOCS.md#fehlende-händlerlogos-vorschlagen).
- **Sparen** trennt Rücklagen für Rechnungen, Sparziele mit Zielbetrag und fortlaufende Sparpläne. Für ein Kinderkonto reicht bei Bedarf die ausgehende Buchung des Haushaltskontos.
- **Demo** öffnet die Ersteinrichtung oder setzt alle Beispiele zurück. Änderungen gehen beim Neustart verloren. Bitte ausschließlich Beispieldaten verwenden.

## Gehalt, Kindergeld und Sonderzahlungen

Öffne **Übersicht → Monatseinkommen** (mobil **Einkommen**) oder **Budget → Einnahmen prüfen**. In der Demo ist das Gehalt seit September von 4.982 € auf 5.182 € gestiegen. Zusammen mit 518 € Kindergeld stehen regelmäßig 5.700 € zur Verfügung. Das gespeicherte Budget bleibt bei 5.500 €, bis du die Anpassung bestätigst.

Im Dezember steht im Verwendungszweck der Überweisung über 5.932 € nur „Gehalt“. Unter [**Sonderzahlung prüfen**](docs/sonderzahlung.png) schlägt die App vor, davon 750 € als Weihnachtsgeld zu behandeln. Prüfe den Betrag anhand der Abrechnung und passe bei Bedarf die Aufteilung an. Der gesamte Eingang zählt einmal zum Dezember, zusammen mit Kindergeld sind das 6.450 €. Nach Bestätigung erscheint unter **Kontoprognose → 1 Jahr** ein separater Hinweis auf eine mögliche Wiederholung im nächsten Dezember.

[Einnahmen auf dem Handy](docs/einnahmen-mobil.png) · [So entsteht der Vorschlag](talerhoernchen/DOCS.md#einnahmen-prüfen)

![Einnahmen mit Monatsverlauf und Vorschlag zur Gehaltserhöhung](docs/einnahmen.png)

## Eigener Haushalt ohne Bankabruf

Setze `demo` auf `false` und starte die App neu. Richte den Tresor ein und wähle unter **CSV importieren** die Bank deiner Umsatzliste. Prüfe Konto, Zeitraum, neue Buchungen und Saldo. Bestätige erst dann den Import. Alternativ kannst du ein manuelles Konto mit dem Saldo vor der ersten Buchung anlegen.

Für den nächsten Export öffnest du **Umsätze aktualisieren** über das Pfeilsymbol in der Kopfzeile und wählst das Konto. Überlappende Zeiträume sind möglich. Die App zeigt den letzten Import und den Stichtag des Saldos getrennt an. Die gleichen Regeln, Budgets und Auswertungen gelten für alle Datenquellen. [Anleitung und unterstützte Formate](talerhoernchen/DOCS.md#umsätze-per-csv)

Der [automatische Kontoabgleich](talerhoernchen/DOCS.md#automatischer-kontoabgleich) prüft je Konto, ob die Buchungen zwischen zwei Stichtagen zum neuen Saldo passen. Offene Differenzen siehst du in der CSV-Vorschau und unter **Übersicht → Kontostand**.

Unter **Einstellungen → Home-Assistant-Kalender** richtest du die freiwillige Kalenderübergabe ein. Talerhörnchen braucht dafür keine Administratorrechte. Der [lokale Webhook](https://www.home-assistant.io/triggers/webhook/) akzeptiert keine Aufrufe über Nabu Casa. Die Automation prüft vorhandene Termine im gewählten Kalender und bestätigt das Ergebnis in Home Assistant.

[Importvorschau auf dem Handy](docs/csv-mobil.png)

![Importvorschau mit erfundenen Buchungen](docs/csv-import.png)

## Bestehenden Tresor aktualisieren

Auf dem Handy kannst du das [Tresorpasswort automatisch ausfüllen lassen](talerhoernchen/DOCS.md#tresorpasswort-auf-dem-handy-ausfüllen). In kompatiblen Browsern über HTTPS kannst du unter **Einstellungen → Tresorsicherheit** einen [Passkey einrichten](talerhoernchen/DOCS.md#mit-passkey-entsperren). In der eingebetteten Ansicht der Home-Assistant-Apps ist die Passkey-Funktion derzeit eingeschränkt.

Ein Update der App lässt das Tresorformat unverändert. Öffne **Einstellungen → Tresorsicherheit**, lade eine verschlüsselte Sicherung herunter und bestätige bei Bedarf den Wechsel auf Format 2. Dort kannst du auch das Passwort ändern, das Argon2id-Profil wählen und eine Schlüsseldatei einrichten. [Anleitung zu Sicherung und Verschlüsselung](talerhoernchen/DOCS.md#tresor-und-sicherung) · [Ansicht auf dem Handy](docs/tresor-mobil.png)

**Ohne Passwort oder bei Verlust einer eingerichteten Schlüsseldatei gibt es keine Wiederherstellung.** Bitte keine echten Kontodaten, Auszüge, Zugangsdaten, Tresordateien, Schlüsseldateien oder privaten Screenshots in Issues, Pull Requests oder Commits teilen.

## Lokal entwickeln

Python 3.12 im Projektverzeichnis verwenden. Die lokale Demo lauscht ausschließlich auf diesem Rechner unter [127.0.0.1:8099](http://127.0.0.1:8099).

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r talerhoernchen/requirements.txt
.venv/bin/python talerhoernchen/app.py --demo
```

Mit `--offline` wird der eigene Tresor unter `.local/konto.vault` im Arbeitsverzeichnis geführt. Beide lokalen Startvarianten sperren den Bankabruf serverseitig. Für eine parallel laufende persönliche Instanz unter [127.0.0.1:8100](http://127.0.0.1:8100) verwende im gleichen Projektverzeichnis den folgenden Befehl.

```sh
.venv/bin/python talerhoernchen/app.py --offline --port 8100
```

Starte nur einen Prozess pro Tresordatei. Der lokale Tresor und der Tresor in Home Assistant werden getrennt geführt.

### Tests

```sh
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python -m pip install playwright
.venv/bin/python -m playwright install chromium
.venv/bin/python tests/browser.py
```

Die Tests ersetzen den Bankclient durch eine Attrappe. Der Browser prüft Demo und temporären Tresor unter URL-Präfixen und blockiert externe Seitenaufrufe. Mit `CHROMIUM` lässt sich eine vorhandene Browserdatei angeben. `SCREENSHOTS` legt optional einen Ausgabeordner fest. Die [lokal mitgelieferten Ressourcen](talerhoernchen/THIRD_PARTY.md) benötigen zur Laufzeit keine externen Dienste.

Optional prüft `python tests/ha_blueprint.py` den Blueprint mit einem temporären lokalen Kalender in Home Assistant Core. Verwende dafür eine separate Python-3.14-Umgebung mit `homeassistant==2026.12.4` und `ical==14.3.1`. Der Test simuliert lokale, externe und Cloud-Anfragen im Prozess und benötigt keinen Zugang zu einer bestehenden Installation.
