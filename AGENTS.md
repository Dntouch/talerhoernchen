# Vollständiger Stand bei Commit und Push

- Nimm bei jedem Commit alle aktuellen Änderungen im Repository auf. Dazu gehören geänderte, gelöschte und neue, von Git nicht ignorierte Dateien. Berücksichtige auch Änderungen aus parallelen Arbeiten und außerhalb der aktuellen Aufgabe.
- Prüfe vor jedem Push mit `git status --short`, ob noch Änderungen offen sind. Committe diese vor dem Push, damit der vollständige aktuelle Stand auf GitHub ankommt.
- Klammere einzelne Dateien oder Änderungen nur auf ausdrückliche Anweisung des Nutzers aus.

# Versionierung für GitHub

Vor jedem Push auf `main` muss die App-Version höher sein als auf dem aktuellen GitHub-Branch `main`.

- Aktualisiere `origin/main` und vergleiche die Version in `talerhoernchen/config.yaml`. Erhöhe ohne andere Vorgabe die Patchnummer einmal pro Push. Ist die Version für diesen Push bereits erhöht, behalte sie bei.
- Aktualisiere die Versionsangaben in `README.md` und `talerhoernchen/README.md`. Fasse die Änderungen seit der letzten Version oben in `talerhoernchen/CHANGELOG.md` zusammen. Historische Versionsangaben bleiben erhalten.
- Prüfe vor dem Push, dass alle vier Dateien im zu pushenden Commit dieselbe neue Version ausweisen.

# Build nach jedem GitHub-Push prüfen

- Ermittle nach jedem Push den GitHub-Actions-Lauf für den gepushten Commit (vollständige SHA, Branch und Ereignis `push`). Warte auf den Abschluss und prüfe das Ergebnis. Falls für den Branch kein Build vorgesehen ist oder der Status nicht abrufbar ist, weise ausdrücklich darauf hin.
- Prüfe bei **Talerhörnchen-Images** auch die Veröffentlichung und die öffentliche Verfügbarkeit für `amd64` und `arm64`. Melde die Version erst nach erfolgreicher Prüfung als veröffentlicht.
- Lies bei einem Fehler die Logs der betroffenen Jobs. Scheitert der Lauf beim Upload zu GHCR mit `unknown blob` oder `BLOB_UNKNOWN`, starte die davon betroffenen fehlgeschlagenen Jobs desselben Laufs einmal automatisch neu. Warte auch diesen Versuch ab. Dafür sind weder ein neuer Commit noch eine neue Version nötig.
- Gib das Ergebnis mit Link zum Lauf an. Nenne bei anhaltenden oder anderen Fehlern den betroffenen Schritt und die Ursache, soweit sie aus dem Protokoll hervorgeht.
