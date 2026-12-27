# Vollständiger Stand bei Commit und Push

- Nimm bei jedem Commit alle aktuellen Änderungen im Repository auf. Dazu gehören geänderte, gelöschte und neue, von Git nicht ignorierte Dateien. Berücksichtige auch Änderungen aus parallelen Arbeiten und außerhalb der aktuellen Aufgabe.
- Prüfe vor jedem Push mit `git status --short`, ob noch Änderungen offen sind. Committe diese vor dem Push, damit der vollständige aktuelle Stand auf GitHub ankommt.
- Klammere einzelne Dateien oder Änderungen nur auf ausdrückliche Anweisung des Nutzers aus.

# Versionierung für GitHub

Vor jedem Push auf `main` muss die App-Version höher sein als auf dem aktuellen GitHub-Branch `main`.

- Aktualisiere `origin/main` und vergleiche die Version in `talerhoernchen/config.yaml`. Erhöhe ohne andere Vorgabe die Patchnummer einmal pro Push. Ist die Version für diesen Push bereits erhöht, behalte sie bei.
- Aktualisiere die Versionsangaben in `README.md` und `talerhoernchen/README.md`. Fasse die Änderungen seit der letzten Version oben in `talerhoernchen/CHANGELOG.md` zusammen. Historische Versionsangaben bleiben erhalten.
- Prüfe vor dem Push, dass alle vier Dateien im zu pushenden Commit dieselbe neue Version ausweisen.
