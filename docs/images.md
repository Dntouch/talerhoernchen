# Offizielle Images für Talerhörnchen

Home Assistant lädt `ghcr.io/dntouch/talerhoernchen` mit der Versionsnummer aus [config.yaml](../talerhoernchen/config.yaml) als Tag. Das gemeinsame Manifest verweist auf `linux/amd64` und `linux/arm64` (in Home Assistant `aarch64`). Der Slug und der Tresor unter `/data/konto.vault` bleiben beim Umstieg gleich.

## FinTS nach der Bestätigung aktivieren

Sobald die FinTS-Leitstelle die gemeinsame Verwendung schriftlich bestätigt und die ID zugeteilt hat, in [Settings → Secrets and variables → Actions](https://github.com/Dntouch/talerhoernchen/settings/secrets/actions) **New repository secret** wählen. Als Namen `FINTS_PRODUCT_ID` und als Wert ausschließlich die zugeteilte Produkt-ID eintragen.

Der nächste Build **einer neuen App-Version** verwendet das Secret automatisch. Das Speichern eines Secrets löst keinen Build aus. Bereits veröffentlichte Versionen behalten ihre bisherige ID oder die manuelle Eingabe. Das gilt auch bei einem späteren Austausch oder Entfernen des Secrets. Die App startet weiterhin mit ausgeschaltetem FinTS. [Anleitung zum Bankabruf](../talerhoernchen/DOCS.md#optionaler-fints-abruf)

- Ohne Secret baut der Workflow das Standard-Image. Für den optionalen Bankabruf bleibt das Feld für eine eigene Produkt-ID sichtbar.
- Mit Secret übergibt der Workflow den Wert als [BuildKit-Secret](https://docs.docker.com/build/building/secrets/) an die Stufe `registered`. Diese Stufe wird ohne Cache gebaut. Die App liest die Datei außerhalb des Webverzeichnisses nur bei aktiviertem FinTS. Ein normales `docker build talerhoernchen` verwendet die unabhängige Stufe `standalone`.
- **Die Produkt-ID ist aus dem ausgelieferten Image auslesbar.** Das Secret schützt die Übermittlung beim Build. Die ID gehört weder in den öffentlichen Quellcode noch in eine Build-Variable, eine Beispieldatei oder ein Issue. Antragsunterlagen, Kontaktdaten und Bankzugangsdaten gehören auch nicht ins Secret. Der Build-Kontext ist auf `talerhoernchen/` begrenzt.

## Neue Version veröffentlichen

Der [Workflow](../.github/workflows/images.yml) läuft im Originalrepository bei Pushes auf `codex/image-release` und `main` sowie bei manuellem Start auf diesen Zweigen. Für GHCR nutzt er den automatischen GitHub-Token. Die beiden nativen Runner führen die Python-Tests ohne Netzwerk und ohne echte Produkt-ID aus. Erst wenn beide Images den anschließenden Funktionstest bestanden haben, erstellt der Workflow den gemeinsamen Versionstag.

1. Vor dem Release `origin/main` aktualisieren und die neue Version in der App-Konfiguration, beiden READMEs und oben im Changelog abgleichen. Den vollständigen Stand committen und vor jedem Push mit `git status --short` auf offene Änderungen prüfen.
2. Zuerst den Release-Commit mit `git push origin HEAD:refs/heads/codex/image-release` bereitstellen. So kann Home Assistant die neue Version erst sehen, wenn das zugehörige Image bereitsteht.
3. **Beim ersten Upload** ist das [GHCR-Paket](https://github.com/users/Dntouch/packages/container/package/talerhoernchen) standardmäßig privat. Unter **Package settings → Change visibility** einmalig **Public** auswählen. Falls die Prüfung ohne Anmeldung bereits fehlgeschlagen ist, in GitHub Actions nur den fehlgeschlagenen Job erneut starten.
4. Den erfolgreichen Workflow einschließlich der anonymen Prüfung beider Plattformen abwarten. Erneut `git status --short` und den Stand von `origin/main` prüfen. Bei unverändertem Stand **denselben Commit** mit `git push origin HEAD:main` freigeben. Der Workflow erkennt die bereits veröffentlichte Version und prüft sie erneut.
5. Sind inzwischen Änderungen hinzugekommen, diese vollständig übernehmen und vor dem Push auf `main` eine noch freie höhere Version bereitstellen. Ein bereits veröffentlichter Tag wird für einen anderen Commit abgelehnt.

Ein direkter Push auf `main` startet den Build ebenfalls. Dann kann Home Assistant das Update schon während des Builds anbieten. Die [Home-Assistant-Anleitung](https://contributors.home-assistant.io/apps/guides/publishing/) empfiehlt, das Image zuerst bereitzustellen. [GitHub zum Zugriff auf Containerpakete](https://docs.github.com/en/packages/working-with-a-github-packages-registry/working-with-the-container-registry)
