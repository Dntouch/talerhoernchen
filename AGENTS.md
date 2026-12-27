# Versionierung für GitHub

Vor jedem Push auf `main` muss die App-Version höher sein als auf dem aktuellen GitHub-Branch `main`.

- Aktualisiere `origin/main` und vergleiche die Version in `talerhoernchen/config.yaml`. Erhöhe ohne andere Vorgabe die Patchnummer einmal pro Push. Ist die Version für diesen Push bereits erhöht, behalte sie bei.
- Aktualisiere die Versionsangaben in `README.md` und `talerhoernchen/README.md`. Fasse die Änderungen seit der letzten Version oben in `talerhoernchen/CHANGELOG.md` zusammen. Historische Versionsangaben bleiben erhalten.
- Prüfe vor dem Push, dass alle vier Dateien im zu pushenden Commit dieselbe neue Version ausweisen.
