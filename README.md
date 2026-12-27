<img src="talerhoernchen/icon.png" alt="" width="90" align="right">

# Talerhörnchen

**Haushaltsplanung für Home Assistant** auf dem Handy und am Rechner. Was bleibt bis Monatsende? Welche Zahlungen kommen noch? Und reicht das Geld für die nächste Jahresrechnung?

**Version 0.1.0 · experimentell.** Beim ersten Start öffnet sich ein fiktiver Haushalt. Die Demo und der persönliche Tresor funktionieren ohne Bankverbindung. Der optionale DKB-Abruf ist deaktiviert. Ein echter FinTS-Abruf und eine Installation auf Home Assistant OS stehen noch aus.

[**Repository in Home Assistant hinzufügen**](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2FDntouch%2Ftalerhoernchen) · [Anleitung](talerhoernchen/DOCS.md) · [Handy-Ansicht](docs/mobil.png) · [Händlerregeln](docs/haendler.png)

![Übersicht mit Kontoprognose und Monatsbudget für einen fiktiven Haushalt](docs/desktop.png)

## In Home Assistant installieren

1. Öffne den Link oben und füge das Repository hinzu. Alternativ unter **Einstellungen → Apps → App installieren → ⋮ → Repositories** diese Adresse eintragen.

   ```text
   https://github.com/Dntouch/talerhoernchen
   ```

2. Wähle **Talerhörnchen** aus und installiere die App. Der Supervisor baut das Image auf dem Gerät. Für diesen Schritt ist Internetzugriff zum Laden des Basis-Images und der Python-Pakete nötig.
3. Lass den Demomodus aktiviert und FinTS ausgeschaltet. Wähle **Starten** und **Weboberfläche öffnen**. Die App nutzt Ingress ohne freigegebenen Host-Port.

Die Schritte folgen der [Home-Assistant-Anleitung für App-Repositories](https://contributors.home-assistant.io/apps/guides/repository/). Die Konfiguration nennt `amd64` und `aarch64`. Für die [lokale Installation](https://contributors.home-assistant.io/apps/first-app/) den Unterordner `talerhoernchen` nach `local_apps/talerhoernchen` kopieren und im App-Store nach Updates suchen. Die Datei `config.yaml` muss direkt in diesem Ordner liegen.

## In der Demo ausprobieren

- **Übersicht** zeigt am 27. Dezember 2026 noch 370 € Alltagsbudget bei 5.500 € geplantem Nettoeinkommen inklusive Kindergeld. Die Prognose rechnet von 910 € Kontostand mit 40 € Fixkosten, 100 € offener Sparrate und 150 € variablen Ausgaben bis zum Monatsende. Es bleiben voraussichtlich 620 €.
- **Fixkosten** schlägt einen vierteljährlichen Beitrag vor. Bestätige den Sportverein und wähle **Rücklage bilden**. In der 90-Tage-Prognose erscheint die Rechnung einmal.
- **Top-Zahlungsempfänger** fasst unterschiedliche Buchungstexte zusammen. Blende Fixkosten aus, wähle den Zeitraum oder öffne die zugrunde liegenden Umsätze.
- **Einstellungen → Händler & Zuordnungsregeln** zeigt die lokalen Regeln. Prüfe Treffer, bevor du eine Regel auf frühere Buchungen anwendest.
- **Sparen** trennt Rücklagen für Rechnungen, Sparziele mit Zielbetrag und fortlaufende Sparpläne. Für ein Kinderkonto reicht bei Bedarf die ausgehende Buchung des Haushaltskontos.
- **Demo** öffnet die Ersteinrichtung oder setzt alle Beispiele zurück. Änderungen gehen beim Neustart verloren. Bitte ausschließlich Beispieldaten verwenden.

## Eigener Haushalt ohne Bankabruf

Setze `demo` und `fints` auf `false` und starte die App neu. Richte den Tresor ein, lege ein manuelles Haushaltskonto mit dem Startsaldo **vor** der ersten erfassten Buchung an und ergänze Einnahmen und Ausgaben. Jede manuelle Buchung ändert den Saldo. Eine Anleitung zu Auswertung, Datensicherung und Grenzen steht in der [Dokumentation](talerhoernchen/DOCS.md).

**Ohne Tresorpasswort gibt es keine Wiederherstellung.** Bitte keine echten Kontodaten, Auszüge, Zugangsdaten, Tresordateien oder privaten Screenshots in Issues, Pull Requests oder Commits teilen.

## Lokal entwickeln

Python 3.12 im Projektverzeichnis verwenden. Die lokale Demo lauscht ausschließlich auf diesem Rechner unter [127.0.0.1:8099](http://127.0.0.1:8099).

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r talerhoernchen/requirements.txt
.venv/bin/python talerhoernchen/app.py --demo
```

Mit `--offline` wird der eigene Tresor unter `.local/konto.vault` geführt. Beide lokalen Startvarianten sperren den Bankabruf serverseitig.

### Tests

```sh
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python -m pip install playwright
.venv/bin/python -m playwright install chromium
.venv/bin/python tests/browser.py
```

Die Tests ersetzen den Bankclient durch eine Attrappe. Der Browser prüft Demo und temporären Tresor unter URL-Präfixen und blockiert externe Seitenaufrufe. Mit `CHROMIUM` lässt sich eine vorhandene Browserdatei angeben. `SCREENSHOTS` legt optional einen Ausgabeordner fest. Die [lokal mitgelieferten Ressourcen](talerhoernchen/THIRD_PARTY.md) benötigen zur Laufzeit keine externen Dienste.
