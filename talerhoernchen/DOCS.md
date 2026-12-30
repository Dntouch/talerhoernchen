# Talerhörnchen verwenden

## Erster Start

Öffne nach dem Start die Weboberfläche in Home Assistant. Du brauchst für die Demo keine Bankverbindung und kein Passwort. Die Schaltfläche **Demo** führt durch die Einrichtung mit Beispieldaten oder setzt den Beispielhaushalt zurück. Der Stichtag ist der 27. Dezember 2026.

**Verwende in der Demo nur erfundene Daten.** Änderungen gelten für alle geöffneten Demoansichten bis zum Zurücksetzen oder Neustart. Die Demo öffnet keinen persönlichen Tresor.

## Start mit vorhandenem Tresor

Ab Version 0.5.4 prüft Talerhörnchen beim Start in Home Assistant, ob `/data/konto.vault` vorhanden ist. Dann erscheint **Tresor öffnen**, auch wenn nach einem Update der Demomodus eingeschaltet ist. Gib dein bisheriges Passwort ein und wähle gegebenenfalls die zugehörige Schlüsseldatei. Die App ändert die Einstellung in Home Assistant nicht.

Falls du einen vorhandenen Tresor erwartest und stattdessen **Demo** oder **Tresor einrichten** siehst, prüfe zuerst die installierte Version, die gewählte App-Installation und die Sicherung der App-Daten. Lege bis zur Klärung keinen neuen Tresor an.

### Mit Passkey entsperren

Öffne Home Assistant im Browser über eine vertrauenswürdige **HTTPS-Adresse mit Domainnamen**. Die Einrichtung gilt für diesen Browser, die aufgerufene Adresse und den aktuellen Tresor. Verwende dafür nur ein eigenes Gerät.

1. Öffne den Tresor wie gewohnt mit deinem Passwort. Wähle **Einstellungen → Tresorsicherheit → Passkey einrichten**.
2. Gib dein aktuelles Tresorpasswort ein und wähle gegebenenfalls deine Schlüsseldatei. Tippe auf **Passkey erstellen**. Dein Gerät kann zweimal um Bestätigung bitten, einmal zum Anlegen und einmal zum Prüfen des Passkeys.
3. Sperre den Tresor. Wähle bei Bedarf deine Schlüsseldatei, tippe auf **Mit Passkey entsperren** und bestätige die Freigabe am Gerät. Je nach System kannst du dafür Fingerabdruck, Gesichtserkennung oder Gerätecode verwenden.

**Warum fehlt die Schaltfläche?** Der Browser muss WebAuthn mit Gerätefreigabe und der [PRF-Erweiterung](https://developer.mozilla.org/en-US/docs/Web/API/Web_Authentication_API/WebAuthn_extensions#prf) unterstützen. Ob der gewählte Passkey die Erweiterung tatsächlich beherrscht, zeigt sich bei der Einrichtung. Im Entsperrdialog erscheint die Schaltfläche erst nach erfolgreicher Einrichtung. Bei einer IP-Adresse, fehlender Unterstützung oder gesperrtem Browserspeicher kannst du weiter das Passwort eingeben oder automatisch ausfüllen lassen.

**Home-Assistant-App** (Quellcode geprüft am 28. Dezember 2026). In der eingebetteten Ansicht ist derzeit auf beiden Plattformen mit Einschränkungen zu rechnen. In der [Android-App 2026.12.3](https://github.com/home-assistant/android/blob/2026.12.3/app/src/main/kotlin/io/homeassistant/companion/android/util/compose/webview/HAWebView.kt#L230-L240) fehlt die [Aktivierung von WebAuthn](https://developer.android.com/identity/sign-in/credential-manager-webview). Die [iOS-App 2026.12.0](https://github.com/home-assistant/iOS/blob/release/2026.12.0/2026.3418/Configuration/Entitlements/App-ios.entitlements#L7-L12) hat keine [Zuordnung der Anmeldedomäne für Passkeys](https://developer.apple.com/documentation/authenticationservices/supporting-passkeys) zu deiner eigenen Home-Assistant-Adresse. Nutze in diesem Fall den Browser oder [Autofill in der App](#tresorpasswort-auf-dem-handy-ausfüllen).

**Was wird gespeichert?** Der Browser speichert die Passkey-Kennung und einen verschlüsselten Tresorschlüssel. Das Gerät gibt bei der Freigabe über PRF Schlüsselmaterial für diesen Passkey frei. Der Browser leitet daraus ein Geheimnis für den Tresor und die Webadresse ab und sendet es zusammen mit dem verschlüsselten Schlüssel über die bestehende Verbindung an Talerhörnchen. Eine eingerichtete Schlüsseldatei bleibt immer erforderlich. Das Passwort, die Schlüsseldatei und der abgeleitete Wert werden für diese Funktion weder im Browser noch auf dem Server dauerhaft hinterlegt. Die biometrischen Daten bleiben beim Gerät.

**Bewahre dein Passwort und gegebenenfalls die Schlüsseldatei auf.** Auch wenn dein Gerät Passkeys synchronisiert, braucht jeder Browser seine eigene Verknüpfung. Nach dem Löschen der Browserdaten oder einer Neuverschlüsselung des Tresors musst du sie neu einrichten. Für eine Sicherung brauchst du weiterhin die damaligen Zugangsdaten.

Unter **Einstellungen → Tresorsicherheit → Passkey in diesem Browser entfernen** löschst du die lokale Verknüpfung. Lösche den Passkey bei Bedarf zusätzlich in der Passwortverwaltung des Geräts. Bei Geräteverlust kannst du den aktuellen Tresor auf einem anderen Gerät mit **Tresor neu verschlüsseln** für alle bisherigen Verknüpfungen sperren. Ältere Sicherungen bleiben unverändert.

### Tresorpasswort auf dem Handy ausfüllen

Du kannst den [Google Passwortmanager auf Android](https://support.google.com/accounts/answer/6208650?co=GENIE.Platform%3DAndroid&hl=de), die App [„Passwörter“ auf dem iPhone](https://support.apple.com/de-de/guide/iphone/iphf9219d8c9/ios) oder einen anderen Autofill-Dienst verwenden. Die manuelle Eingabe bleibt möglich.

1. Aktiviere auf dem Handy das automatische Ausfüllen für deinen Passwortdienst. Lege für die HTTPS-Adresse deiner Home-Assistant-Instanz einen eigenen Eintrag **Talerhörnchen** mit deinem Tresorpasswort an. Lass den Benutzernamen in diesem Eintrag leer. Die Anmeldung für Home Assistant bleibt unverändert.
2. Tippe in **Tresor öffnen** auf **Tresorpasswort** und wähle den Eintrag **Talerhörnchen**. Je nach Gerät und Einstellungen bestätigst du das Ausfüllen mit Fingerabdruck, Gesicht oder Gerätecode.
3. Wähle bei Bedarf deine Schlüsseldatei und tippe auf **Entsperren**.

Die biometrische Prüfung übernimmt dein Handy. Talerhörnchen erhält das ausgefüllte Passwort und kann keine erneute Freigabe bei jedem Ausfüllen erzwingen. Falls die Home-Assistant-App keine Vorschläge zeigt, öffne Home Assistant im Browser und rufe dort Talerhörnchen auf.

#### Beispiel für Bitwarden auf Android

Aktiviere unter **Einstellungen → Automatisches Ausfüllen** den [Autofill-Dienst](https://bitwarden.com/de-de/help/auto-fill-android/). Für die [biometrische Freigabe](https://bitwarden.com/help/biometrics/) aktiviere **Einstellungen → Kontosicherheit → Mit Biometrie entsperren**. Wenn Bitwarden nach jeder Nutzung sperren soll, wähle als [Sitzungszeitlimit](https://bitwarden.com/help/vault-timeout/) **Sofort** und als Aktion **Sperren**. Das gilt für alle Logins in Bitwarden.

**Bitwarden zeigt den falschen Eintrag an?** Prüfe, welche Adresse Bitwarden erkennt.

- Bei einer Webadresse hinterlege die Adresse deiner Home-Assistant-Instanz mit der [URI-Erkennung „Host“](https://bitwarden.com/help/uri-match-detection/). Speichere keinen Ingress-Link mit Sitzungspfad.
- Erkennt Bitwarden die [offizielle Android-App aus Google Play](https://play.google.com/store/apps/details?id=io.homeassistant.companion.android), lautet die App-URI `androidapp://io.homeassistant.companion.android`.

Die Zuordnung gilt für den gesamten Host oder die ganze App. Prüfe deshalb vor dem Ausfüllen, dass du in Talerhörnchen bist. Bei der Anmeldung an Home Assistant brauchst du dessen eigenen Login.

**Gar kein Vorschlag?** Prüfe zuerst, ob du Home Assistant über HTTPS öffnest. Laut [Bitwarden](https://bitwarden.com/help/auto-fill-android/) funktioniert das automatische Ausfüllen in Chrome und Brave auf Android über HTTP standardmäßig nicht. Wenn du zu Hause HTTP und unterwegs HTTPS verwendest, teste die HTTPS-Adresse auch im Heim-WLAN.

Probiere in den Autofill-Einstellungen von Bitwarden die Anzeige als **Pop-up**. Wenn du im Handy-Browser testest, aktiviere für **Chrome**, **Brave** oder **Vivaldi** zusätzlich die jeweilige Browser-Integration in Bitwarden. Wähle im Browser das automatische Ausfüllen durch einen anderen Dienst. Diese Einstellung gilt nur für den jeweiligen Browser.

## Persönlichen Haushalt anlegen

1. Schalte in der App-Konfiguration den Demomodus aus. Speichere und starte die App neu.

   ```yaml
   demo: false
   ```

2. Wähle ein eigenes Tresorpasswort mit mindestens zwölf Zeichen. Verwende dafür auf keinen Fall die Banking-PIN. Sichere das Passwort getrennt vom Gerät.
3. Wähle **CSV importieren** oder lege ein manuelles Konto mit dem Saldo **vor** der ersten eingegebenen Buchung an. Für CSV brauchst du vorher kein Konto anzulegen.
4. Wähle die Rolle **Haushaltsbudget** für Girokonten, aus denen sich dein Budget zusammensetzt. Separate Rücklagen- und Kinderkonten bleiben außerhalb des verfügbaren Guthabens. Über **Umsätze → Buchung** kannst du auf manuellen Konten Einnahmen und Ausgaben erfassen. Der Kontostand ändert sich um den eingegebenen Betrag.
5. Prüfe Wiederholungen und Zuordnungen. Öffne anschließend **Budget → Vorschlag ansehen** und passe die Beträge an. Speichere deinen ersten Plan mit **Budget übernehmen**. Ab dann legt die App zu Beginn jedes Budgetzeitraums automatisch einen eigenen Plan an.

## Umsätze per CSV

Du kannst deine Konten dauerhaft per CSV pflegen. Dafür brauchst du keine Bankzugangsdaten in Talerhörnchen.

1. Öffne im Webbanking die Umsatzübersicht des Kontos. Wähle den gewünschten Zeitraum ohne zusätzliche Filter und exportiere die Umsätze als CSV. Verwende möglichst die unveränderte Datei. Für den Budgetvorschlag helfen mehrere vollständige Monate.
2. Wähle in der Einrichtung **CSV importieren** oder später **Umsätze → CSV importieren**. Wähle deine Bank und die Datei. Pro Datei sind ein Konto, bis zu 4 MiB und 10.000 Zeilen mit Umsätzen möglich. Teile größere Exporte in Zeiträume auf.
3. Prüfe in der Vorschau die letzten vier Stellen der Konto-IBAN, die neuen Ein- und Ausgänge und den Zeitraum. **Neue Buchungen ansehen** zeigt bis zu fünf Beispiele mit der vorgeschlagenen Kategorie. Die Summen enthalten nur neue Buchungen. Vorgemerkte Umsätze werden ausgelassen.
4. Prüfe den gebuchten Saldo vor der Bestätigung. Du kannst einen passenden Saldo aus dem Dateikopf verwenden, den bisherigen behalten oder den aktuellen Saldo eingeben. Ein gefilterter Zeitraum lässt keinen sicheren Rückschluss auf den Kontostand zu. Daher addiert die App die importierten Umsätze nicht zum Saldo. Bei einem neuen Konto ohne Saldoangabe in der Datei ist eine Eingabe nötig.
5. Zeigt der [automatische Kontoabgleich](#automatischer-kontoabgleich) eine Abweichung, öffne **Differenz prüfen**. Du kannst abbrechen und die Datei ergänzen oder **Trotzdem übernehmen** wählen.
6. Bestätige den Import. Erst jetzt landen Buchungen und Kontoinformationen im verschlüsselten Tresor. Eine ungültige Buchungszeile stoppt die gesamte Vorschau. Die App verarbeitet die Datei im Arbeitsspeicher und legt keine Kopie der CSV ab. **Deine ursprüngliche CSV im Downloadordner bleibt unverschlüsselt.** Schütze oder entferne sie nach dem Import. Sende die Datei niemals an GitHub.

### Wenn die Übersicht nach einem Import nicht lädt

Bei älteren Versionen konnte eine Buchung über 0,00 € beim Öffnen die Meldung „Bitte die Eingaben prüfen“ auslösen. Sichere die App-Daten in Home Assistant und aktualisiere die bestehende Installation auf 0.5.3 oder neuer. Öffne den vorhandenen Tresor mit deinem bisherigen Passwort und gegebenenfalls deiner Schlüsseldatei. Prüfe unter **Umsätze → Alle Monate**, welche Buchungen gespeichert sind. Bei diesem Fehler ist kein erneuter Import nötig.

Die App prüft jetzt vor dem Speichern, ob sich die neuen Buchungen auswerten lassen. Schlägt diese Prüfung fehl, bleibt der alte Stand erhalten. Falls nach dem Entsperren die Übersicht nicht lädt, kannst du über **Verschlüsselte Sicherung herunterladen** den aktuellen Tresor sichern. **Übersicht erneut laden** wiederholt nur den Lesevorgang.

### Umsätze nach Zeitraum filtern

Wähle unter **Umsätze** in der Monatsauswahl **Ausgabenzeitraum**. Die Liste übernimmt den [eingestellten Zeitraum der Übersicht](#bis-zum-nächsten-gehalt) und zeigt die Buchungen vom ersten Tag bis einschließlich heute. Aus der Berechnung in der Übersicht kommst du über **Umsätze im Ausgabenzeitraum** direkt dorthin.

- Bei **Automatisch · höchstes Gehalt** beginnt die Liste am tatsächlichen Buchungstag des letzten Hauptgehalts. Hast du einen Arbeitgeber gewählt, zählt dessen letzter Gehaltseingang.
- Bei **Jeweils nächstes Gehalt** zählt der jüngste Gehaltseingang aller regelmäßigen Gehaltsserien, auch wenn als Nächstes ein anderer Arbeitgeber zahlt.
- Bei **Vom 1. bis zum 1.** beginnt die Liste am Ersten des laufenden Monats.

Der Starttag zählt mit, einschließlich des Gehalts selbst. Wähle zusätzlich **Ausgaben**, um nur die Ausgaben dieses Zeitraums zu summieren. **Zeitraum ändern** speichert deine Auswahl auch für die Übersicht und das Budget.

Für einen frei gewählten Zeitraum wähle **Zeitraum**. Trage unter **Von** und **Bis** den ersten und letzten Buchungstag ein. Beide Tage zählen mit. Lass ein Feld leer, um alle Umsätze ab oder bis zu einem bestimmten Tag zu sehen.

Die Liste zeigt sofort alle gespeicherten Buchungen, die zum gewählten Zeitraum, deiner Suche und den übrigen Filtern passen. Die Anzahl und die Summe beziehen sich auf die gesamte Liste.

### Wenn der aktuelle Monat leer bleibt

Nach einem Import zeigt **Umsätze** zunächst **Alle Monate**. Über den Buchungen stehen der erste und der letzte Buchungstag der Auswahl. Die Daten stammen aus den gebuchten Umsätzen. Das Enddatum deiner Suche im Onlinebanking und der Stichtag des Kontostands können davon abweichen. Endet die Datei vor dem Vormonat, weist die Vorschau darauf hin.

Bei einem leeren Monat öffnet **Alle Monate anzeigen** die passenden Buchungen aus anderen Monaten. Die übrigen Filter und die Suche bleiben erhalten. Mit **Alle Umsätze → Gehalt** findest du als Gehalt erkannte Eingänge auf Haushaltskonten. Fehlt ein Zeitraum, importiere die ergänzende Datei für dasselbe Konto. Kontrolliere vor der Bestätigung den ersten und letzten Buchungstag, die Anzahl neuer Buchungen und den Saldo.

### Weitere Umsätze einlesen

Öffne **Umsätze aktualisieren** in der Kopfzeile und tippe auf dein Konto. Du siehst den letzten Import, den Zeitraum der letzten Datei und den Stichtag des Saldos. Exportiere am besten ab dem letzten enthaltenen Buchungstag oder einige Tage davor. Bei einer passenden IBAN und einem neueren datierten Saldo schlägt die Vorschau den neuen Wert vor. Ein älterer datierter Saldo ist gesperrt. Du kannst auch ausschließlich den Saldo aktualisieren.

Die App erkennt unveränderte Buchungen pro Konto anhand von Buchungstag, Betrag, Zahlungspartner, Verwendungszweck, Gegenkonto und Kundenreferenz. Kommen zwei identische Buchungen in derselben Datei vor, zählen beide. Individuelle Kategorien und Notizen bleiben bei einem erneuten Import erhalten. Geänderte Buchungstexte, Referenzen oder unvollständige Tagesexporte können zu Abweichungen führen.

Bei fehlender eigener IBAN musst du ab dem zweiten Import das Zielkonto auswählen. Ein Konto mit erkannter IBAN bleibt von einem zuvor manuell angelegten Konto getrennt. Wenn beide dasselbe Girokonto darstellen, stelle das manuelle Konto auf **Nur beobachten**, um den Saldo einmal zu berücksichtigen. Ein [Kreditkonto](#kreditkonto-mit-eigenen-umsätzen) ohne IBAN kannst du beim Import ausdrücklich mit der IBAN der Datei verbinden.

### Unterstützte Dateien

Siehe [Bankprofile und Grenzen](https://github.com/Dntouch/talerhoernchen/blob/main/talerhoernchen/BANKEN.md) für alle elf Banken und Bankengruppen. Das Bankprofil wird nach Bestätigung beim Konto gespeichert. Bei späteren Importen über das Konto ist es vorausgewählt. Prüfe bei jedem neuen Format insbesondere das Vorzeichen von Einnahmen und Ausgaben sowie die Zuordnung zum eigenen Konto.

Unterstützt werden deutsche DKB-Girokonto- und Tagesgeldexporte in Euro mit Buchungsdatum, getrennten Spalten für Zahler und Empfänger oder dem älteren gemeinsamen Partnerfeld. Der Import liest UTF-8 mit oder ohne BOM sowie Windows-1252, deutsche Beträge und zwei- oder vierstellige Jahreszahlen. Als Orientierung dienten [Beispiele zum DKB-Export](https://smartkontoauszug.de/blog/dkb-csv-export) und die [Diskussion zum DKB-Spaltenformat](https://homebanking-hilfe.de/forum/topic.php?t=27998). Getestet wurde mit erfundenen Buchungen. Kreditkartenabrechnungen, PDF und Excel-Arbeitsmappen werden nicht unterstützt.

## Zuordnungen und Wiederholungen

### Umsatzwarnungen

Öffne unter **Umsätze** eine Buchung und klappe **Bei neuen Umsätzen warnen** auf. Wähle aus, woran Talerhörnchen weitere Zahlungen erkennen soll, und tippe auf **Speichern**.

| Markierung | Wann die Warnung erscheint |
| --- | --- |
| Zahlungspartner | Der vollständige Name aus der Buchung stimmt überein. |
| Händlergruppe | Die App ordnet den neuen Umsatz demselben Händlernamen zu. So kannst du mehrere Filialen gemeinsam beobachten. Das geht auch direkt unter **Top-Zahlungsempfänger**. |
| Gegenkonto | Die mitgelieferte IBAN oder Kontonummer stimmt überein, auch bei geändertem Namen. Diese Option erscheint nur bei vorhandenem Gegenkonto. |
| Text aus dem Verwendungszweck | Der neue Verwendungszweck enthält den eingegebenen Ausschnitt, zum Beispiel eine Vertragsnummer. |

Jede Markierung gilt für sich. Möchtest du nur einen bestimmten Anbieter hinter PayPal beobachten, gib allein dessen Namen aus dem Verwendungszweck ein. Ein Häkchen bei PayPal selbst kann auch Zahlungen an andere Händler erfassen. Bei Namen und Buchungstexten gleicht die App Groß- und Kleinschreibung, Satzzeichen und Abstände an.

Talerhörnchen prüft Ein- und Ausgänge aller Konten beim bestätigten CSV-Import und bei manueller Eingabe. Auch nachträglich eingelesene ältere Buchungen können neu sein. Bereits gespeicherte Umsätze, erkannte Dubletten, vorgemerkte Zahlungen und Zeilen über 0,00 € lösen keine Warnung aus. Bei mehreren Treffern für dieselbe Buchung erscheint eine einzige Warnung.

Bei einem Treffer öffnet sich das Fenster **Umsatzwarnungen**. Tippe auf die Buchung, um die Details zu prüfen. **Als geprüft markieren** schließt die Warnung für diesen Umsatz. Die nächste passende Zahlung wird wieder gemeldet.

Über die **Glocke** in der Kopfzeile oder **Einstellungen → Umsatzwarnungen** findest du alle offenen Warnungen und deine **Beobachtungsliste**. Entfernst du eine Markierung, bleiben bisherige Warnungen zur Prüfung erhalten. Unter **Umsätze → Alle Umsätze** kannst du nach **Beobachtete Umsätze** oder **Offene Warnungen** filtern.

Im persönlichen Modus liegen Markierungen und offene Warnungen im verschlüsselten Tresor. Es gibt keinen automatischen Bankabruf und keine Push-Nachrichten. Die Markierung blockiert keine Zahlung.

### Kategorien und Notizen

Öffne unter **Umsätze** eine Buchung oder erfasse eine neue. In **Notiz** kannst du bis zu 1.000 Zeichen mit Zeilenumbrüchen eintragen. Der Verwendungszweck bleibt erhalten. Die Umsatzsuche findet auch Wörter aus deinen Notizen. Unter **Alle Umsätze** kannst du nach **Mit Notiz** und **Ohne Notiz** filtern.

Für **Kategorie** und **Notiz** wählst du den Geltungsbereich getrennt. So kannst du alle Einkäufe bei einem Händler der Kategorie „Einkäufe“ zuordnen und „Geburtstagsgeschenk für Mia“ nur bei einem Einkauf vermerken.

- **Nur diese Buchung** ist vorausgewählt. Bestehende Regeln bleiben unverändert.
- **Diese und künftige Buchungen** berücksichtigt auch alle passenden Buchungen, die du später importierst oder erfasst.
- **Alle bisherigen und künftigen Buchungen** bezieht zusätzlich die bereits gespeicherten Buchungen aller Monate ein. Andere manuell zugewiesene Kategorien und Notizen bleiben erhalten.

Die beiden letzten Optionen speichern eine Regel für denselben Zahlungspartner und dieselbe Zahlungsrichtung auf allen Konten. Maßgeblich ist der Name aus der Buchung. Mit **Verwendungszweck enthält** kannst du die Regel zusätzlich auf einen bestimmten Vertrag oder Händler begrenzen. Lässt du das Feld leer, gilt die Regel für alle passenden Zahlungen an diesen Partner. Bei PayPal kann das mehrere Händler betreffen.

**Beispiel mit zwei Verträgen bei den Stadtwerken**

1. Öffne einen Abschlag für die Ladesäule und wähle „Mobilität“. Trage bei Bedarf „Ladesäule“ als Notiz ein.
2. Wähle für Kategorie und Notiz jeweils den gewünschten Zeitraum. Gib unter **Verwendungszweck enthält** einen eindeutigen, wiederkehrenden Ausschnitt wie „VK 123456“ aus dieser Buchung ein. Der Text gilt für beide Regeln. Bei **Nur diese Buchung** entsteht für das betreffende Feld keine Regel.
3. Tippe auf **Passende Buchungen prüfen**. Die Vorschau zeigt bisherige Treffer mit Datum, Betrag und Verwendungszweck. Prüfe, dass der Hausstrom fehlt, und speichere die Buchung.

Groß- und Kleinschreibung, Satzzeichen und Abstände gleicht die App beim Vergleich an. Der Betrag darf sich ändern. Die Fixkostenerkennung nutzt die Textbedingung der Kategorieregel, um auch ähnlich hohe Abschläge auseinanderzuhalten. Eine reine Notizregel ändert die Fixkosten nicht.

Eine neue Regel mit Text lässt eine bereits gespeicherte allgemeine Regel bestehen. Willst du diese eingrenzen, öffne sie unter **Einstellungen → Händler & Zuordnungsregeln**. Ergänze mit **UND** die Bedingung **Verwendungszweck enthält** und wähle bei Bedarf **Auch auf bestehende Buchungen anwenden**. Treffen mehrere Regeln zu, gilt pro Feld die zuletzt gespeicherte passende Regel. Manuelle Zuordnungen haben Vorrang.

Wenn du eine automatisch zugewiesene Notiz änderst oder leerst, gilt das zunächst nur für diese Buchung. Mit **Notiz aus Regel übernehmen** stellst du die automatische Zuordnung wieder her. Unter **Einstellungen → Händler & Zuordnungsregeln** kannst du die Notiz einer Regel ändern, ihre Bedingungen anpassen oder die Regel löschen.

### Buchung aufteilen und Ausgaben vergleichen

Öffne unter **Umsätze** einen einzelnen Einkauf und tippe auf **Buchung aufteilen**. Für einen Einkauf über 65 € kannst du etwa 40 € Lebensmittel und 15 € Drogerie eintragen. Füge einen dritten Teil für Kleidung hinzu und wähle **Rest einsetzen**. Speichern ist möglich, wenn alle Teile zusammen genau 65 € ergeben.

Der Kontoauszug zeigt weiterhin einen Einkauf. Im Budget, unter **Plan & Ist** und beim Filtern nach einer Kategorie zählt jeweils der passende Teilbetrag. Über **Aufteilung ändern** kannst du die Aufteilung korrigieren oder aufheben.

Unter **Umsätze → Eigene Auswertungen** kannst du Kategorien oder Monate vergleichen und Ausgaben als Zeitverlauf anzeigen. Wähle den Zeitraum und bei Monatswerten auf Wunsch eine einzelne Kategorie. Tippe auf eine Zeile für die einzelnen Buchungen. **Ansicht speichern** merkt sich die Auswahl samt festem Zeitraum. Nachträglich erfasste Buchungen zählen mit. Sparraten und Umbuchungen bleiben außen vor.

### Händlerregeln und Wiederholungen

- **Einstellungen → Händler & Zuordnungsregeln → Ohne Logo** zeigt Buchungspartner nach der Anzahl ihrer Buchungen ohne eigenes Logo. Die Liste enthält alle Konten und Monate und lässt Umbuchungen und Sparziele aus. Sie fasst Schreibweisen mit abweichender Großschreibung, Satzzeichen oder Leerzeichen zusammen. Das Datum zeigt die letzte betroffene Buchung.
- Initialen, allgemeine Symbole und ein ersatzweise angezeigtes PayPal-Logo zählen als fehlendes Logo. Wähle einen Eintrag, um ein Logo zuzuweisen oder ein eigenes Bild hochzuladen. Die Liste aktualisiert sich beim Speichern. Wenn du die Regel nur auf künftige Buchungen anwendest, bleiben frühere Treffer sichtbar.
- Die Bedingung **Erkannter Händler ist** bezieht sich auf die automatische Erkennung vor eigenen Regeln. Bei „PayPal *Kleiner Laden“ kannst du so gezielt den Laden auswählen. **Empfänger ist** prüft dagegen den Namen aus der Bankbuchung.
- Unter **Einstellungen → Händler & Zuordnungsregeln** kannst du Schreibweisen zusammenführen, eigene Logos auswählen und Bedingungen für Empfänger, Verwendungszweck, Betrag, IBAN, Richtung oder Konto kombinieren. UND bindet stärker als ODER. Die App wertet Notiz und Kategorie getrennt aus. Manuell vergebene Kategorien und Notizen haben Vorrang.
- Prüfe mit **Passende Buchungen prüfen** die Treffer, bevor du die Regel rückwirkend anwendest. Bei Zahlungsdiensten wie PayPal hilft ein zusätzlicher Begriff aus dem Verwendungszweck.
- Bei PayPal zeigt die App den im Buchungstext erkennbaren Händler an, etwa Microsoft, fraenk oder Buhl Data Service. Auch bei einer Regel namens „PayPal“ mit automatischem Logo bleibt der Händler sichtbar. Eigene Händlernamen und ausdrücklich gewählte Logos haben Vorrang. Den ursprünglichen Zahlungspartner findest du weiterhin in den Buchungsdetails.
- Ohne eindeutige Händlerangabe bleibt PayPal stehen. „UBER LASTSCHRIFT“ ist ein Zahlungshinweis. Für eine Fahrt mit „PAYPAL *UBER BV“ erscheint weiterhin Uber.
- Auch frühere Buchungen erhalten die neuen Logos ohne erneuten Import. Bei direkten Buchungen bleiben Name und Kategorie erhalten. Die App erkennt zum Beispiel Nabu Casa, Wüstenrot, Westnetz und die beiden Stepper-Märkte 1039 und 1083 (EDEKA).
- „Aldi“, „ALDI SE U. CO. KG“ und die Filialen am Kurierweg und an der Bahnhofstraße 145a in Voerde zeigen ALDI Süd. Bei „ALDI Nord“ erscheint weiterhin das Logo von ALDI Nord.
- „Getraenkesupermarkt/Voerde“ und „Getr.nkesupermarkt/Voerde“ zeigen trinkgut. Ohne Orts- oder Händlerzusatz bleibt das allgemeine Getränkemarkt-Symbol. Die Kurzform „Landeshauptkasse des Landes“ zeigt das NRW-Logo. Nennt die Buchung ein anderes Bundesland, greift diese Zuordnung nicht.
- Einige gekürzte Buchungstexte sind lokalen Anbietern zugeordnet. „Hirsch Apotheke“ steht für die Hirsch-Apotheke Voerde, „Erich Kästner Schule“ für die Schule in Voerde und „Campingplatz/Soltau“ für Auf dem Simpel. Bei abweichenden Ortsangaben greifen diese Kurzformen nicht. Falls du einen anderen Anbieter meinst, kannst du unter **Logo ändern** ein anderes Motiv auswählen.
- Bei allgemeinen Bezeichnungen wie „Baeckerei“, „Imbiss“ oder „Parkhaus“ zeigt die App ein passendes Symbol. Fehlt ein Händlerlogo, erkennt die App auch Buchungstexte wie „Taschengeld“, „Teilzahlung Darlehen“ oder „Girokartenumsatz“. Unter **Logo ändern** kannst du ein Logo, ein Symbol, die Initialen oder ein eigenes Bild wählen.
- Alle Logos, Symbole und Schriften liegen in der App. Die Händlerlogos verwenden ein einheitliches PNG-Format mit 128 × 128 Pixeln. Neue eigene Bilder passt der Browser proportional auf eine weiße Fläche mit 8 Pixeln Rand ein. Im persönlichen Modus speichert die App sie zusammen mit der Regel verschlüsselt. Bereits gespeicherte Bilder bleiben unverändert.
- Unter **Fixkosten** erscheinen Vorschläge für regelmäßige Ausgaben und Einnahmen. Bei jährlichen Zahlungen genügen zwei ähnliche Termine, sonst werden mindestens drei gesucht. Du kannst schon für eine einzelne Buchung eine Wiederholung festlegen. Prüfe vor allem Gehalt, Miete und größere Rechnungen. Nur bestätigte Serien fließen als wiederkehrende Zahlungen in die Prognose ein.
- Unter **Top-Zahlungsempfänger** siehst du Ausgänge eines, dreier oder zwölf Monate mit Vergleich zum vorherigen Zeitraum. Eigene Umbuchungen und zugeordnete Sparraten fallen heraus. Erstattungen werden nicht mit den Ausgängen verrechnet.

### Preisänderungen erkennen

Fällt eine regelmäßige Abbuchung höher oder niedriger aus, erscheint in der aktuellen **Übersicht** und unter **Fixkosten** ein Hinweis. Tippe auf **Kostensteigerung prüfen** oder **Preissenkung prüfen**. Du siehst beide Beträge, die Buchungstage, den Verwendungszweck und den Unterschied in Euro und Prozent.

Sinkt dein monatlicher Stromabschlag von 85 € auf 70 €, zahlst du 15 € weniger je Abbuchung. Bleibt es ein Jahr dabei, sind das 180 € weniger. Steigt gleichzeitig ein Abo um 3 € im Monat, zeigt die Übersicht die 36 € Mehrkosten pro Jahr getrennt von der möglichen Ersparnis. In der Liste steht die Änderung mit der größten Auswirkung aufs Jahr oben.

Mit **Buchungen vergleichen** öffnest du die zugehörigen Umsätze. Prüfe, ob die neue Rate dauerhaft gilt. Auch ein einmaliger Rabatt oder eine Nachzahlung kann den Betrag verändern.

- **Neue Rate bestätigen** ordnet die Abbuchung der bisherigen Serie zu. So verschwindet ein bereits bezahlter Termin aus den offenen Zahlungen, falls die App den neuen Betrag noch nicht zugeordnet hat. Bei kleinen Änderungen kann die Prognose den neuen Betrag bereits verwenden. Der Dialog weist dann darauf hin.
- **Wiederholung bestätigen** legt eine feste Serie an, falls die App den Rhythmus bisher nur vermutet. Die Prognose verwendet den neuen Betrag. Gespeicherte Kategorienlimits und Buchungsbeträge bleiben bei beiden Bestätigungen erhalten.
- **Nur den Hinweis ausblenden** blendet diese Änderung aus und lässt die Prognose unverändert. Spätere Erhöhungen oder Senkungen können erneut erscheinen. Schließe den Dialog mit **×**, um später zu entscheiden.

Die App vergleicht aufeinanderfolgende Abbuchungen je Haushaltskonto und Händler. Für mehrere Verträge beim selben Anbieter kannst du sie mit **Verwendungszweck enthält** trennen. Bei bestätigten Serien genügt ein bisheriger Betrag. Sonst sucht die App zwei gleich hohe vorherige Abbuchungen, bei wöchentlichen Zahlungen drei. Bei jährlichen Versicherungen genügt ein Vorjahresbeitrag, wenn Gegenkonto oder Verwendungszweck übereinstimmen.

Die Erkennung beginnt bei 0,50 € Unterschied je Abbuchung. Die erste Abbuchung zum neuen Betrag darf höchstens 90 Tage zurückliegen, die letzte bei monatlichen Zahlungen höchstens 45 Tage und bei wöchentlichen höchstens 14 Tage. Gutschriften, Umbuchungen, Sparraten, aufgeteilte Buchungen, zugeordnete Kredite, Kartenkäufe und markierte Sonderausgaben fallen heraus. Eine höhere Kategoriesumme im Monatsrückblick kann auch durch eine zusätzliche Zahlung entstehen.

### Fehlende Händlerlogos vorschlagen

1. Öffne **Einstellungen → Händler & Zuordnungsregeln → Ohne Logo → Export**. Mit der Suche kannst du die Liste vorher eingrenzen. Der Export berücksichtigt nur Empfänger von Ausgaben.
2. Wähle die Firmen aus, für die du dir ein Logo wünschst. Prüfe auch die Namen unter **Auch als**. Dort siehst du zum Beispiel verschiedene Filialen, die eine eigene Regel zusammenfasst, oder den erkannten Händler hinter PayPal. Mit **×** entfernst du einzelne Schreibweisen nur aus dem Export.
3. Ergänze bei Bedarf die Marke, den Ort der Filiale oder die offizielle Domain. Wenn auf dem Kontoauszug nur der Name eines Marktbetreibers steht, hilft uns zum Beispiel die Angabe „EDEKA“.
4. Wähle **TXT herunterladen**. Die Datei enthält die gewählten Namen, Schreibweisen und deine Ergänzungen. Beträge, Buchungstage, Kontodaten, Verwendungszwecke, Notizen und Buchungshäufigkeiten gehören nicht zum Export. Die App verschickt nichts.

**Prüfe die Textdatei vor dem Teilen.** Die App filtert typische Zahlungsreferenzen, kann aber Privatnamen und persönliche Angaben im Händlernamen nicht zuverlässig erkennen. Auch Filialangaben können Rückschlüsse auf deinen Wohnort zulassen.

Wenn du uns die Datei schicken möchtest, wähle unter dem Downloadknopf [**neues GitHub-Issue**](https://github.com/Dntouch/talerhoernchen/issues/new). GitHub öffnet sich in einem neuen Tab. Gib einen Titel wie „Fehlende Händlerlogos“ ein und hänge die geprüfte TXT-Datei selbst an. **Issue und Anhang sind öffentlich.**

## Monatsrückblick und Sicherheitspuffer

Sobald du ein Haushaltskonto hast, findest du beides direkt in der aktuellen **Übersicht**. Tippe auf die jeweilige Zeile, um die Details aufzuklappen.

### Monatsrückblick

Der Rückblick öffnet den letzten abgeschlossenen [Budgetzeitraum](#budgetzeitraum-und-alltagsbudget) mit Buchungen. Unter **Zeitraum** kannst du auch den laufenden Zwischenstand und frühere Zeiträume wählen. Bei einem Gehaltswechsel zeigen die Datumsangaben, welche Tage zählen.

| Beispiel | Betrag |
| --- | ---: |
| Einnahmen | 5.500 € |
| Fixkosten | −2.850 € |
| Alltagsausgaben | −1.750 € |
| Auf Sparkonten überwiesen | −400 € |
| **Auf Haushaltskonten verblieben** | **500 €** |
| **Insgesamt zurückgelegt** | **900 €** |

Die 500 € zeigen, um wie viel das Guthaben auf deinen Haushaltskonten durch die erfassten Buchungen gestiegen ist. Mit den 400 € auf dem Sparkonto ergibt das 900 € Überschuss. Unter **Buchungen ansehen** kannst du die Beträge nachvollziehen.

- Die App erkennt Sparüberweisungen über zugeordnete Sparziele oder die Gegen-IBAN eines Rücklagen- oder Kinderkontos. Rücküberweisungen mindern die Sparsumme. Bei Überweisungen zwischen Haushaltskonten heben sich beide Seiten auf. Übrige Umbuchungen siehst du separat, wenn ihr Saldo von null abweicht.
- Virtuell zurückgelegtes Geld ist im Kontostand enthalten. Bei einer Kreditkarte zählt für die Kontoveränderung die Sammelabbuchung. Für den Vergleich mit dem Kategorienbudget zählen die einzelnen Käufe.
- Bei ausreichenden Daten siehst du die Veränderung zum vorherigen Zeitraum, eine Kategorie unter ihrem geplanten Limit und einen Anstieg der gebuchten Fixkosten. Höhere Ausgaben in einer Kategorie können auch durch eine zusätzliche Zahlung entstehen.

Fehlende Buchungen können das Ergebnis verzerren. Bei einer offenen Differenz im [Kontoabgleich](#automatischer-kontoabgleich) kannst du die betroffenen Konten direkt prüfen.

### Sicherheitspuffer

Trage den Betrag ein, der auf deinen Haushaltskonten zusammen nach offenen Zahlungen und virtuellen Rücklagen übrig bleiben soll. Die Vorschau zeigt sofort, wie viel für Einkäufe und pro Tag verfügbar bleibt. Wähle **Puffer speichern**. Mit **0 €** schaltest du den Puffer wieder aus.

Im Beispielhaushalt sind noch 910 € auf dem Girokonto. 40 € Fixkosten und 100 € Sparrate stehen aus. Mit einem Sicherheitspuffer von 500 € bleiben **270 € für Einkäufe**. Bei fünf Tagen sind das **54 € pro Tag**. Liegt dein restliches Alltagsbudget darunter, gilt der niedrigere Betrag. Ein späterer Geldeingang kann den Tagesbetrag vor seinem Eingang zusätzlich begrenzen.

Die Kontoprognose zeigt weiterhin, was bei Ausschöpfung des Plans passieren würde. Würden die vollen 370 € Restbudget ausgegeben, blieben im Beispiel nur 400 €. Die Übersicht warnt vor den fehlenden 100 €. Auch **Kauf durchrechnen** zeigt den Abstand zum Puffer. Prüfe bei mehreren Konten zusätzlich die [Einzelkonten](#kauf-durchrechnen-und-einzelkonten-prüfen).

Der Puffer erzeugt keine Buchung und verändert keine Kategorienlimits. Bei bekanntem Startsaldo berücksichtigt der laufende Monatsplan nur den Betrag, der zum Auffüllen fehlt. War der Kontostand zu Beginn negativ, kommt der Ausgleich des Startminus hinzu.

## Kontostand und letzte Aktualisierung

Im laufenden Monat steht der **Kontostand** oben in der Übersicht. Er zeigt die Summe der zuletzt erfassten gebuchten Salden der Haushaltskonten. Bei mehreren Haushaltskonten siehst du den ältesten Stichtag, bei fehlendem Datum „Stand unbekannt“. Der Betrag kann von der Bank-App abweichen, etwa durch neue oder vorgemerkte Umsätze. Der Abruf erfolgt nur auf deinen Wunsch.

Öffne **Kontostand**, um jedes Konto samt Quelle, Stichtag und Aktualisierung zu prüfen. Rücklagen, Kinderkonten und beobachtete Konten erscheinen separat. **Alle Konten** addiert auch diese Salden. Bei einem Kreditkonto heißt die Summe **Konten ohne Kredite**. Die Restschuld steht unter **Kredite & Kreditkarten** und mindert das Nettovermögen. Verwendest du dieselbe Bankverbindung mehrfach, zählt jedes angelegte Konto mit. Beim Blättern in andere Monate kommst du über **Letzte Kontostände** zu den zuletzt erfassten Werten.

| Markierung | Saldo-Stichtag |
| --- | --- |
| Grün | Heute |
| Gelb | Vor einem bis sechs Tagen |
| Rot | Vor mindestens sieben Tagen |
| Grau | Unbekannt oder nicht plausibel |

Der **Stand** stammt bei CSV aus dem Dateikopf und bei FinTS aus dem gebuchten Banksaldo, sofern die Quelle ein Datum liefert. **Aktualisiert am** nennt den Zeitpunkt der Übernahme in Berliner Zeit. Auch ein heute importierter Auszug kann einen älteren Saldo enthalten. **Bisherigen Saldo behalten** belässt dessen Zeitangaben. Fehlen sie bei älteren Tresoren, zeigt die App nur bekannte Informationen.

Bei manuellen Konten ändern sich Betrag und Stand beim Eintragen oder Löschen von Buchungen. Du kannst einen unveränderten Saldo im Kontodialog mit **Saldo heute geprüft** bestätigen. Eine Umbenennung allein ändert den Stand nicht.

### Automatischer Kontoabgleich

Sobald für dasselbe Konto zwei Salden von verschiedenen Tagen vorliegen, prüft Talerhörnchen die Rechnung. Bei 1.500 € Startsaldo, 2.500 € Eingängen und 1.300 € Ausgängen erwartet die App 2.700 €. Meldet die Bank 2.650 €, zeigt die CSV-Vorschau **50 € Differenz**. Unter **Differenz prüfen** siehst du die Rechnung und Hinweise auf mögliche Ursachen.

Der Abgleich zählt alle erfassten Buchungen vom Tag nach dem ersten Stichtag bis einschließlich zum zweiten Stichtag. Auch früher importierte Buchungen im Zeitraum zählen. Ein weiterer Saldo vom selben Tag ersetzt den bisherigen Wert für diesen Tag. Bei einem manuellen Konto gilt der Startsaldo vor der ersten Buchung, daher zählt hier auch der Eröffnungstag. Erst ein eingegebener oder ausdrücklich bestätigter Saldo ermöglicht die nächste Prüfung.

Eine aufgeteilte Ausgabe zählt einmal, eine Kreditrate in voller Höhe. Bei einer Kreditkarte zählt auf dem Girokonto erst die Sammelabbuchung. Vorgemerkte Umsätze und virtuelle Rücklagen verändern die Rechnung nicht. Bei einer Umbuchung prüft die App Abgang und Eingang jeweils auf dem betreffenden Konto.

Nach **Trotzdem übernehmen** bleibt der Hinweis unter **Übersicht → Kontostand → Differenz prüfen** sichtbar. Über **Buchungen ansehen** kannst du den Zeitraum mit dem Kontoauszug vergleichen. Fehlen Umsätze, importiere einen vollständigen Export. Mit **Bisherigen Saldo behalten** kannst du dabei einen neueren Kontostand bewahren. Sobald die Rechnung stimmt, verschwindet die Differenz. Der Abgleich erzeugt keine Ausgleichsbuchung und verändert keine Umsätze.

**Abgeglichen bis** bestätigt die Summe bis zum angegebenen Tag. Zwei fehlende Zahlungen mit entgegengesetzten Beträgen können sich aufheben. Auch buchungsfreie Tage und ähnliche Zahlungen sind nur Hinweise.

## Vermögen, Kredite und Kreditkarten

Tippe auf **Kontostand → Vermögen & Kredite**. Das Nettovermögen ergibt sich aus den Kontoständen einschließlich Rücklagen und Kinderkonten abzüglich offener Schulden. Virtuell zurückgelegtes Geld ist im Kontostand enthalten. Tippe im Verlauf auf einen Monat, um die Beträge einzeln zu sehen. Für frühere Monatsenden rechnet Talerhörnchen von den letzten Salden zurück. Fehlende Buchungen können das Ergebnis verzerren. Über Raten erfasste Kredite und Karten zählen ab dem angegebenen Startdatum.

### Kreditkonto mit eigenen Umsätzen

Zeigt deine Bank für das Darlehen einen eigenen Saldo, Gutschriften und Zinsen, wähle **Einstellungen → Konten → + Konto → Verwendung → Kreditkonto**. Gib die Restschuld vor der ersten Buchung ein. Aus 10.000 € Restschuld macht die App einen Kontosaldo von −10.000 €. Führe das Darlehen nur einmal. Ein zusätzlicher Kredit unter **Vermögen & Kredite → Neu** würde die Restschuld doppelt zählen.

Öffne das Kreditkonto in den Einstellungen oder unter **Kontostand**. Dort siehst du die Restschuld und für jeden Monat die Gutschriften, Zinsen und weiteren Belastungen. Tippe auf einen Monat für die einzelnen Buchungen.

- **Manuell** kannst du über **Buchung erfassen** die Gutschrift der Rate und die Zinsbelastung getrennt eingeben. Bei 350 € Gutschrift und 50 € Zinsen sinkt die Restschuld von 10.000 € auf 9.700 €. Wird eine Belastung nicht als Zins erkannt, wähle in der Buchung die Kategorie **Zinsen**.
- Über **CSV importieren** kannst du eine passende Umsatzliste in Euro übernehmen. Prüfe die IBAN und den gebuchten Saldo mit Vorzeichen. Bei 9.700 € Restschuld lautet er −9.700 €. Der Saldo enthält die Buchungen bereits. Bei einem ersten Import mit eigener IBAN kannst du ein manuell angelegtes Kreditkonto als Ziel wählen. Prüfe Überschneidungen mit manuellen Einträgen. Nach der Verknüpfung pflegst du das Konto per Import. Auch beim Anlegen direkt aus einer CSV kannst du in der Vorschau **Kreditkonto** wählen.

Der Saldo und die Umsätze des Kreditkontos bleiben außerhalb des Haushaltsbudgets, des verfügbaren Geldes und der Kontoprognose. Für den Haushalt zählt die Abbuchung auf dem Girokonto.

### Kreditrate zuordnen

Öffne unter **Umsätze** die Abbuchung auf dem Girokonto und wähle **Kredit oder Karte zuordnen**.

**Mit Kreditkonto** wählst du den Eintrag mit dem Zusatz **Kreditkonto**. Die Abbuchung erscheint dort unter **Zugeordnete Raten vom Girokonto**. Die Zuordnung erzeugt keine Gutschrift und ändert den Kreditsaldo nicht. Du kannst weitere Abbuchungen automatisch zuordnen lassen. Die Restschuld richtet sich ausschließlich nach dem Kreditkonto.

**Ohne eigenen Kontoauszug** kannst du die Restschuld aus den Raten berechnen lassen.

1. Wähle einen bestehenden Kredit oder lege ihn an. Gib die Restschuld **vor der ersten zugeordneten Rate** an. Du kannst auch mitten in der Laufzeit beginnen.
2. Gib nach Wunsch den jährlichen Sollzins an. Bei festen Monatsraten schätzt Talerhörnchen den Zinsanteil aus der jeweiligen Restschuld mal Sollzins geteilt durch zwölf. Bei 10.000 € und 6 % sind es zuerst 50 €. Von 350 € Rate tilgst du damit 300 €. Im Folgemonat sind es 48,50 € Zinsen und 301,50 € Tilgung.
3. Für genaue Werte trägst du pro Zahlung die Zinsen und Gebühren laut Abrechnung ein. Diese Angabe hat Vorrang. Bei reiner Tilgung gibst du **0** ein. Ohne Sollzins oder bei einer weiteren Rate im selben Monat bleibt die Aufteilung bis zur Prüfung offen. Eine Änderung des Sollzinses wirkt auf alle geschätzten Raten.
4. Optional ordnet die App weitere Abbuchungen desselben Empfängers auf diesem Konto automatisch zu. Bei mehreren Verträgen mit einer Bank gib die Vertragsnummer aus dem Verwendungszweck an. Bei mehreren passenden Regeln entscheidest du einzeln.

Unter **Kontostand** kannst du den Kredit direkt öffnen und einzelne Zahlungen korrigieren. Die Rate belastet das Girokonto einmal. Nur die Tilgung verringert die Restschuld. Damit künftige Raten in der Prognose erscheinen, bestätige unter **Fixkosten** die Wiederholung. Beende sie nach der letzten Rate.

### Kreditkarte abrechnen

Lege unter **Vermögen & Kredite → Neu** die Kreditkarte mit offenem Betrag, Abrechnungskonto und Abbuchungstag an. Führe diesen Betrag nur einmal als Schuld. Ist er bereits als negativer Kontostand enthalten, würde er sonst doppelt zählen.

Über **Kartenkauf erfassen** belastest du die Kategorie am Kauftag. Das Girokonto bleibt bis zur Abrechnung unverändert. Die Prognose nimmt an, dass der gesamte offene Betrag am nächsten Abbuchungstag fällig ist. Ordne die tatsächliche Abbuchung unter **Umsätze** der Karte zu. Sie reduziert den offenen Betrag und zählt als Umbuchung. Einzelne Kartenkäufe erfasst du manuell.

## Bis zum nächsten Gehalt

Auf der **Übersicht** im laufenden Monat siehst du, wie viel vom aktuellen Haushaltsguthaben bis zum nächsten Hauptgehalt oder bis Monatsende übrig bleibt. Tippe auf den Betrag, um die einzelnen Zahlungen zu prüfen. Über **Zeitraum ändern** oder **Einstellungen → Zeitraum für Ausgaben** speicherst du deine Auswahl für den Haushalt.

**Frei verfügbar** ist der geschätzte Betrag für den Alltag im gesamten verbleibenden Zeitraum. Die Karte zeigt, welche offenen Fixkosten und Sparbeträge schon abgezogen sind und welche Eingänge, etwa Kindergeld, bereits mitgezählt wurden. **Pro Tag** zeigt, wie viel du gleichmäßig ausgeben kannst, ohne vor einem späteren Eingang ins Minus zu geraten. In den Details siehst du bei Bedarf, welcher Teil der Gesamtsumme schon heute verfügbar ist.

| Auswahl | So rechnet die App |
| --- | --- |
| Automatisch · höchstes Gehalt | Standard. Das höchste regelmäßige Gehalt bestimmt das Ende des Zeitraums. Für den Vergleich zählt der Monatswert ohne erkannte Sonderzahlungen. Bei Gleichstand entscheidet zuerst der Arbeitgebername in alphabetischer Reihenfolge. |
| Bestimmter Arbeitgeber | Wähle eine Gehaltsserie anhand von Arbeitgeber, Konto und Betrag aus. Die Auswahl bleibt auch bei neuen Buchungen und einer Änderung der Gehaltshöhe erhalten. Fehlt die Serie, fordert die App dich zur erneuten Auswahl auf. |
| Jeweils nächstes Gehalt | Der früheste anstehende Gehaltstermin zählt, unabhängig vom Betrag. |
| Vom 1. bis zum 1. | Die App rechnet ab heute bis einschließlich Monatsende. Alle erwarteten regelmäßigen Eingänge zählen mit, auch ein spätes Gehalt. Die Buchungen am nächsten Ersten gehören zum neuen Zeitraum. Diese Auswahl funktioniert auch ohne Gehaltsserie. |

Bei einem Gehaltszeitraum endet die Rechnung am Vortag des gewählten Zahltags. Bekommt ihr zum Beispiel 1.200 € am 10. und 3.500 € am 28., rechnet die Automatik bis einschließlich 27. Das kleinere Gehalt und das Kindergeld zählen am erwarteten Zahlungstag. Bereits gebuchte Eingänge stecken im Kontostand und werden nur einmal berücksichtigt.

Talerhörnchen erkennt monatliche Gehälter je Konto und Arbeitgeber normalerweise nach drei aufeinanderfolgenden Eingängen. Es verwendet bis zu sechs Buchungstage. Passt eine Vorziehung auf den Freitag vor einem Wochenende besser zu den bisherigen Zahlungen, berücksichtigt die App dieses Muster. Feiertage können den Termin zusätzlich verschieben. Sobald das maßgebliche Gehalt gebucht und eingelesen ist, rechnet die App bis zum nächsten Termin weiter. Auch wöchentliche Gehälter sind wählbar.

Für diese Schätzung zählen bestätigte Zahlungen, automatisch erkannte regelmäßige Abbuchungen und Kindergeld, offene externe Sparraten und virtuell reserviertes Geld. Unbestätigte Zahlungen sind als **Automatisch erkannt** markiert. Du kannst sie unter **Fixkosten** prüfen und falsche Wiederholungen ablehnen. Überfällige Eingänge zählen erst nach der Buchung. Prüfe deshalb auch den Stand der Haushaltskonten. Fehlt noch eine Gehaltsserie, kannst du weitere Monate importieren oder bei einem Gehalt **Wiederholung → Monatlich** wählen.

Beispiel für den 10. eines Monats mit Gehalt am 23. Auf dem Konto liegen 1.000 €. Am 12. gehen 900 € Miete ab, am 15. kommen 500 € Kindergeld und am 20. gehen 74 € fürs Telefon ab. Damit bleiben **526 € insgesamt**. Bis zum Kindergeld kannst du davon **100 €** ausgeben. Für die ersten fünf Tage sind das höchstens **20 € pro Tag**. Nach dem Eingang berechnet die App den Tagesbetrag neu. Droht schon ohne weitere Ausgaben ein Engpass, zeigt sie Datum und Fehlbetrag.

**Alltag im Monatsplan** verwendet denselben Zeitraum und berücksichtigt zusätzlich deine [Kategorienlimits](#budgetzeitraum-und-alltagsbudget). **Frei verfügbar** kann auch unverplantes Einkommen enthalten. Die beiden Beträge gehören zum selben Guthaben.

## Einnahmen prüfen

Tippe auf **Monatseinkommen** in der Übersicht (mobil **Einkommen**) oder auf **Einnahmen prüfen** im Budget. Wähle den Monat für die gebuchten Eingänge und den Verlauf über sechs oder zwölf Monate. Ein Balken öffnet die zugehörigen Buchungen. **Monatlich planbar** zeigt immer den aktuellen Vorschlag für die Haushaltskonten. CSV, FinTS und manuell erfasste Buchungen werden gleich ausgewertet. Für vorhandene Umsätze reicht das Öffnen des Tresors nach dem Update.

| Zahlung | Auswirkung auf die Planung |
| --- | --- |
| Gehalt, Kindergeld, Rente, Unterhalt, Miete | Monatliche Serien gehen in den Budgetvorschlag ein. Die Kontoprognose verwendet erst bestätigte Termine. |
| Weihnachtsgeld, Urlaubsgeld, Bonus und andere Sonderzahlungen | Zählen zum tatsächlichen Einkommen des Buchungsmonats. Sie erhöhen das regelmäßig eingeplante Einkommen nicht. |
| Steuererstattungen und Rückerstattungen | Erscheinen separat. Sie bleiben bei Einkommen und Sparquote außen vor. |
| Eigene Umbuchungen und Eingänge außerhalb der Haushaltskonten | Bleiben bei der Berechnung des Haushaltseinkommens außen vor. |
| Weitere Eingänge | Einmalige Gutschriften zählen im Eingangsmonat. Erst wiederkehrende Zahlungen kommen für den Monatsplan infrage. |

Die Erkennung nutzt den Zahlungspartner, den Buchungstext, die Kategorie und das zeitliche Muster. Als monatliche Serie kommen typischerweise drei aufeinanderfolgende Monate mit ähnlichem Buchungstag infrage. Bei kürzerer Historie kannst du eine einzelne Buchung öffnen und **Wiederholung → Monatlich** wählen. Prüfe Vorschläge besonders bei mehreren Zahlungen desselben Arbeitgebers auf dasselbe Konto, unklaren Buchungstexten und fehlenden Monaten.

Die App kann ein früheres Gehalt erkennen, auch wenn sie dafür keine laufende Serie vorschlägt. Unter **Monatlich planbar** siehst du dann das Datum des letzten erkannten Gehalts. **Gehaltseingänge ansehen** öffnet die passenden Buchungen über alle Monate. Bei neuen CSV-Buchungen berücksichtigt die Erkennung auch eindeutige Gehaltshinweise wie „SALA“ in einer separaten Spalte für Umsatztyp oder Buchungstext. Ältere Buchungen werden aus den gespeicherten Angaben neu ausgewertet. Fehlende Hinweise aus einer früher verworfenen Spalte kannst du über **Art des Eingangs → Gehalt** ergänzen.

Öffne eine Einnahmequelle, um den nächsten Termin und die zugehörigen Buchungen zu prüfen. Bei schwankenden monatlichen Zahlungen verwendet die App einen niedrigen Vergleichswert, zum Beispiel den zweitkleinsten der letzten sechs Beträge. Bei drei identischen jüngsten Werten verwendet sie in der Regel diesen Betrag. Wöchentliche Serien werden mit 52 Zahlungen pro Jahr auf einen Monatswert umgerechnet. Seltenere Zahlungen können nach Bestätigung zum Fälligkeitstag in der Prognose erscheinen. Über **Eigenen Planwert festlegen** kannst du den Betrag pro Eingang ändern. Der Monatsplan lässt sich im Budget gesondert übernehmen oder von Hand ändern.

### Gehalt am Monatsende

Öffne unter **Einnahmen → Monatlich planbar** eine Gehaltsserie. Unter **Budgetmonat für das Gehalt** kannst du für jeden Arbeitgeber **Eingangsmonat** oder **Folgemonat** wählen. Die Voreinstellung **Automatisch** verwendet den üblichen Zahltag der monatlichen Serie. Grundlage ist der gerundete Median von bis zu sechs Buchungstagen mit einer möglichen Korrektur für [vorgezogene Zahlungen am Wochenende](#bis-zum-nächsten-gehalt). Liegt der übliche Zahltag am 25. oder später, wählt die Automatik den Plan des Folgemonats.

Das Gehalt erscheint am Buchungstag im Kontostand und im Einkommensverlauf. Beginnt damit der neue Ausgabenzeitraum, zählt es sofort für den Puffervergleich. Auch ein zweites Gehalt, das innerhalb des laufenden Zeitraums eingeht, zählt mit. Bei **Vom 1. bis zum 1.** bleiben alle Gehälter im Eingangsmonat verfügbar.

Wählst du in der Kontoprognose einen Stichtag über das Ende des Gehaltszeitraums hinaus, kann die App für spätere Eingänge wieder Gehalt für den Folgemonat reservieren. Sie zeigt den Abzug beim Puffervergleich an. Die Reservierung endet am Ersten. Für die Prognose künftiger Zahlungen musst du die Serie bestätigen. Fehlt die Serie, öffne einen Gehaltseingang und wähle **Wiederholung → Monatlich**.

### Gehaltserhöhung

Talerhörnchen sucht je Gehaltsserie mindestens drei ähnlich hohe Zahlungen gefolgt von mindestens drei höheren, ebenfalls stabilen Monatszahlungen ohne Lücke. Als stabil gilt eine Abweichung vom jeweiligen Median von höchstens 0,5 % oder 1 €, je nachdem, was größer ist. Die Erhöhung muss mindestens 1 % und mindestens 10 € betragen. Der letzte Gehaltseingang darf höchstens 45 Tage zurückliegen. Das sind Erkennungsregeln, keine Bestätigung der Ursache.

Mit **Budget anpassen** prüfst du den neuen Haushaltsbetrag. Erst **Änderung übernehmen** bestätigt die Gehaltsserie und speichert das Budget für den angezeigten Monat. Ist das zuletzt gebuchte Gehalt für den Folgemonat bestimmt, gilt die Änderung für diesen Folgemonat, sonst für den laufenden Monat. Ausgabenlimits und Sparziele bleiben bestehen. **Ignorieren** blendet diesen Vorschlag aus und belässt den bisherigen Planwert. Der Jahresbetrag im Vorschlag ist die monatliche Differenz mal zwölf.

### Gehalt und Sonderzahlung in einer Überweisung

Überweist der Arbeitgeber im Dezember 5.932 € und in den drei Vormonaten jeweils 5.182 €, zeigt **Sonderzahlung prüfen** den Mehrbetrag von 750 €. Auch „Gehalt“ oder ein leerer Verwendungszweck kann dafür genügen. Bis zur Entscheidung erscheint der Mehrbetrag unter **Noch zu prüfen** und als schraffierter Anteil im Verlauf. Der gesamte Zahlungseingang zählt genau einmal. Das gespeicherte Monatsbudget bleibt gleich.

- Die drei vorausgehenden Monate müssen jeweils ein erkennbares Gehalt desselben Zahlers auf demselben Haushaltskonto enthalten. Die Beträge dürfen höchstens 2 % vom mittleren Wert (Median) abweichen, die Buchungstage höchstens sieben Tage vom untersuchten Monatstag. Bei mehreren möglichen Eingängen, unterschiedlichen bekannten Absenderkonten oder Lücken entfällt der Vorschlag.
- Ein einzelner Mehrbetrag von mindestens 10 % und mindestens 100 € löst die Prüfung aus. Liegt der nächste Eingang ebenfalls mindestens um die Hälfte des Mehrbetrags über dem üblichen Gehalt, entfällt dieser Hinweis. Die Erkennung dauerhafter Gehaltserhöhungen läuft getrennt.
- Die App prüft, ob es im selben Monat des Vorjahrs einen ähnlichen Mehrbetrag gab (bis zu 25 % Abweichung). Beginnt ein Export mit dem damaligen Gehalt, können auch die drei Folgemonate als Vergleich dienen. Im November und Dezember schlägt die App ohne genaueren Hinweis Weihnachtsgeld vor. Die tatsächliche Ursache und der Nettoanteil lassen sich nur mit weiteren Informationen wie der Abrechnung klären.

Wähle die Art der Sonderzahlung und bei Bedarf **Beträge bearbeiten**. Gib den einmaligen Anteil ein. Der reguläre Rest wird automatisch berechnet. Mit **Aufteilung bestätigen** speicherst du die Zuordnung im Tresor. Alternativ kannst du den gesamten Eingang einmalig als Gehalt zählen. Für das jüngste Monatsgehalt kannst du auch **Dauerhafte Gehaltserhöhung** wählen. Prüfe dann das neue Haushaltseinkommen vor der Übernahme. Der neue Betrag wird dabei als eigener Planwert für diese Gehaltsserie gespeichert.

Nach zwei ähnlich hohen, zugeordneten Sonderzahlungen im gleichen Monat aufeinanderfolgender Jahre zeigt **Kontoprognose → 1 Jahr** eine mögliche Wiederholung an. Diese Information bleibt separat. Der erwartete Kontostand und der reguläre Budgetvorschlag enthalten keine künftigen Boni.

### Zuordnung korrigieren

Öffne einen gebuchten Eingang und ändere **Art des Eingangs**. Mit **Automatisch** verwendest du wieder die lokale Erkennung. Wähle **Gehalt**, um einen einmaligen Anteil in Euro und dessen Art einzutragen. Nennt der Buchungstext ausdrücklich Gehalt und Sonderzahlung, schätzt die App den Anteil bei drei identischen vorherigen Gehältern und eindeutiger Zuordnung direkt. Kontrolliere die Aufteilung anhand der Abrechnung. Die Originalbuchung und der Kontostand bleiben unverändert.

## Budget und Prognose lesen

### Plan und Ist vergleichen

Öffne **Übersicht → Monatsplan → Plan & Ist** oder **Budget → Plan & Ist**. Wähle sechs oder zwölf Zeiträume und tippe auf ein Balkenpaar. Blau zeigt den Plan, Grün den Ist-Wert und Rot den Anteil über Plan. Die Abweichung ist **Ist minus Plan**. Im laufenden Zeitraum zählen Buchungen bis heute. Die Statistik endet beim ausgewählten Zeitraum, spätestens beim laufenden. Über die Pfeile im Monatsplan kannst du weiter zurückgehen.

- **Gesamtbudget** umfasst Wohnen, Fixkosten, Kategorienlimits und geplante Sparraten einschließlich Rücklagen. Zum Ist zählen die zugeordneten Ausgaben der Haushaltskonten und Einzahlungen einschließlich virtueller Sparraten. Entnahmen und reine Umbuchungen zählen nicht mit.
- **Ausgaben gesamt** zeigt nur die Ausgaben. Die Balken neben den Kategorien zeigen die Abweichung nach links für weniger und nach rechts für mehr als geplant. Tippe auf eine Kategorie, um ihren Verlauf und die einzelnen Buchungen zu sehen.
- **Einzelne Buchungen** lassen sich für Konto, Verwendungszweck und Notiz aufklappen. Bei einer Überschreitung markiert die App den Teil der letzten Ausgaben, der über das Budget hinausging. Automatisch zusätzlich eingeplante Beiträge bleiben dabei außen vor. Eine Markierung sagt nichts darüber aus, ob der Kauf beabsichtigt war.

Bei einer Überschreitung zeigt die App auch, bei welchem Händler die Summe der Einzelkäufe am stärksten gestiegen ist. Grundlage ist der Durchschnitt der drei vorherigen vergleichbaren Zeiträume mit Buchungen und einem Plan für diese Kategorie. Serien bleiben dabei außen vor. Im November der Demo liegen die Ausgaben für **Lebensmittel & Drogerie** mit 862 € um 12 € über Plan. Bei Lidl allein sind es 40 € mehr als im Durchschnitt. Andere Einkäufe können einen Teil davon ausgleichen.

**Automatische Übernahme.** Speichere den ersten Monatsplan mit **Budget übernehmen**. Zu Beginn des nächsten Budgetzeitraums übernimmt die App die bisherigen Grundbeträge und speichert den neuen Plan samt Sparraten für **Plan & Ist**. Bei Kategorien mit **Regelmäßig** zählt die aktuelle Summe der zugeordneten Zahlungen. Versicherungen und andere fällige Beiträge sind rechts im Gesamtbetrag des betreffenden Zeitraums enthalten. Für einen bereits gespeicherten Monat bleibt dein eigener Plan bestehen.

Bei Kalendermonaten startet der Plan am Ersten. Bei Gehaltszeiträumen zählt der tatsächliche Gehaltseingang. Wenn zum Beispiel am 22. Dezember das Gehalt für Januar eingeht, startet der Januarplan schon an diesem Tag. Bei kurzen Gehaltszeiträumen über den Monatswechsel legt die App die beiden benötigten Monatspläne an, soweit sie noch fehlen. Die Statistik rechnet die Grundbeträge anteilig nach Tagen.

Ist der Tresor gesperrt, holt die App die Übernahme beim nächsten Öffnen nach. Auch ein bestätigter Import mit mehreren Gehaltseingängen kann fehlende Zeiträume ergänzen. Für übersprungene Zeiträume gelten die zuletzt bekannten Planwerte. Beim ersten Start nach dem Update beginnt die Automatik mit dem laufenden Zeitraum. Frühere Lücken bleiben erhalten.

**Manuell anpassen.** Im Monatsplan siehst du, aus welchem Monat ein Plan automatisch übernommen wurde. Wähle **Budget anpassen**, ändere die Beträge und speichere mit **Budget übernehmen**. Die Statistik berücksichtigt die Änderungen sofort. Das Blättern zwischen Zeiträumen speichert keine Entwürfe. Du kannst einen künftigen Monat auch vorab selbst planen.

Die Statistik vergleicht nur Monate mit einem eigenen gespeicherten Plan. Fehlt der Plan, siehst du die Ist-Werte ohne Abweichung. Ein ausdrücklich gesetztes Limit von 0 € ist dagegen ein Planwert. Ein Strich beim Ist bedeutet, dass es im Zeitraum keine erfassten Buchungen gibt. Unvollständige Importe können den Vergleich verzerren.

Die Auswertung verwendet die heutigen Zuordnungen und bestätigten Serien mit den Limits des jeweiligen Monats. Korrekturen und nachträglich bestätigte Serien können frühere Auswertungen verändern. Bei kurzen Gehaltszeiträumen zählt der Tagesanteil der Monatsbeträge, bei einem Monatswechsel müssen beide Pläne gespeichert sein. Fällige Zahlungen zählen vollständig im betreffenden Zeitraum. Die App speichert die Sparraten beim Übernehmen eines Budgets mit. Bei älteren Plänen ohne gespeicherte Sparraten kennzeichnet sie Schätzungen.

### Kategorien zuordnen

Öffne **Budget → Kategorien zuordnen** oder **Einstellungen → Kategorien zuordnen**. Wähle eine Ausgabenkategorie und lege getrennt fest, wohin Einzelbuchungen und wiederkehrende Zahlungen zählen. Mit **Zuordnung speichern** gilt die Wahl für alle Monate und Haushaltskonten. Unter **Eigene Zuordnungen** kannst du sie ändern oder mit **Auto** zurücksetzen.

Wenn zum Beispiel ein Möbelkauf der Kategorie „Wohnen“ unter „Freizeit & Alltag“ erscheint, wähle für **Wohnen → Einzelbuchungen** den Posten **Wohnen & Nebenkosten**. Dort erscheint der Kauf im passenden Budgetzeitraum unter **Einzelbuchungen**. Er belastet das Alltagsbudget nicht mehr und erzeugt keine künftigen Zahlungen. Der laufende Monatsbetrag für die Miete bleibt gleich.

Für Einzelbuchungen und regelmäßige Zahlungen stehen **Wohnen & Nebenkosten**, **Sonstige Fixkosten** und die Monatslimits zur Auswahl. Eigene Limits kannst du nach dem Speichern des Budgets auswählen. Die manuelle Zuordnung einer einzelnen Serie hat Vorrang vor der Zuordnung ihrer Kategorie.

Bei **Auto** sucht Talerhörnchen für bestätigte Serien zuerst ein gleichnamiges Limit. Das gilt auch für eigene Kategorien. Lebensmittel und Drogerie können das gemeinsame Limit **Lebensmittel & Drogerie** nutzen, Freizeit und Alltag entsprechend **Freizeit & Alltag**. Ohne passendes Limit zählen Wohnen und Energie zu **Wohnen & Nebenkosten**, die übrigen Serien zu **Sonstige Fixkosten**.

Wenn du für wöchentliche oder monatliche Serien einen bestimmten Budgetposten festlegst, verschiebt **Zuordnung speichern** den Monatsbetrag im Plan. Bei mehreren Serien zählt die Summe ihrer Monatsbeträge. Mit **Auto** wählt die App wieder selbst das passende Limit. In beiden Fällen zählt im jeweiligen Budgetzeitraum jeder bestätigte Zahlungstermin. Für Einzelbuchungen ändert sich nur die Auswertung.

Vor dem Speichern siehst du den Betrag und den Budgetmonat, für den die App den Plan anpasst. Separat gespeicherte Pläne anderer Monate bleiben erhalten. Die Zuordnung der Buchungen gilt auch für frühere Zeiträume. Fehlt das Ziellimit im Plan, legt die App es beim Verschieben an. Reicht der bisherige Planbetrag nicht aus, weist die App darauf hin und überträgt höchstens den vorhandenen Betrag.

Ein geöffneter Budgetentwurf wird ebenfalls angepasst. Mit **Budget übernehmen** speicherst du weitere Änderungen im Entwurf. Die App verschiebt den Betrag dabei kein zweites Mal. Gibt es noch keinen gespeicherten Plan, aktualisiert sich der Budgetvorschlag.

### Frühere Zuordnungen nach dem Update

Beim ersten Öffnen der Übersicht nach dem Update prüft die App einmalig, ob bereits zugeordnete wöchentliche und monatliche Zahlungen im aktiven Monatsplan fehlen. Du musst die Zuordnung dafür weder wiederholen noch **Budget übernehmen** wählen. Frühere Monate, separat gespeicherte Folgepläne und die übrigen Planbeträge bleiben unverändert.

Die App vergleicht die betroffenen Posten mit dem Budgetvorschlag und, falls vorhanden, dem vorherigen Plan. Passen die Beträge noch zum Vorschlag vor der Zuordnung oder ist das Ziellimit leer, verschiebt sie den Monatsbetrag automatisch, sofern der bisherige Posten ausreicht. Erkennbare frühere Verschiebungen lässt sie aus. Sie speichert den Abgleich zusammen mit dem Plan im Tresor. Auch nach einem Neustart läuft er kein zweites Mal.

Ältere Versionen haben nicht vermerkt, welche Beträge schon verschoben wurden. Bei eigenen Planwerten kann deshalb eine Prüfung nötig sein. Öffne in der **Übersicht** den Hinweis **Frühere Zuordnungen prüfen**. Setze bei **Noch zu prüfen** nur für fehlende Beträge ein Häkchen. Unter **Monatsplan beim Update angepasst** kannst du auch rein automatische Änderungen einsehen. Entferne ein gesetztes Häkchen, um die jeweilige Verschiebung rückgängig zu machen.

Die Vorschau zeigt die neuen Planbeträge. **Prüfung abschließen** speichert nur die Änderungen an der Auswahl und schließt den Abgleich ab. Der Hinweis ist nur verfügbar, solange der Budgetmonat, die betroffenen Beträge und die zugehörigen Serien noch zur Vorschau passen.

### Kündigungserinnerungen

1. Öffne unter **Fixkosten** eine bestätigte Ausgabe und tippe auf **Kündigungserinnerung**.
2. Übernimm unter **Kündigen bis** den letzten Kündigungstag aus dem Vertrag. Er kann deutlich vor dem Ende der Zahlungen liegen. Die App leitet die Frist nicht aus dem Abbuchungstag ab.
3. Wähle den Vorlauf von 0 bis 365 Tagen. Voreingestellt sind 14 Tage. Die Vorschau zeigt, wann die Erinnerung erstmals erscheint.
4. Tippe auf **Erinnerung speichern**. Ab dem gewählten Tag siehst du beim Öffnen der App einen Hinweis in der aktuellen **Übersicht**, unter **Fixkosten** und an der Glocke. Verstrichene Fristen bleiben sichtbar, bis du sie änderst oder als erledigt markierst.

Du kündigst beim Anbieter selbst. Eine Erinnerung verändert weder deine Zahlungen noch die Prognose. Sobald du den letzten Zahlungstag kennst, kannst du **Serienende eintragen**. Das entfernt auch die Erinnerung. Wenn du den Vertrag behältst, kannst du den nächsten Kündigungstag eintragen oder die Erinnerung entfernen.

#### In den Home-Assistant-Kalender eintragen

Talerhörnchen braucht dafür keine Administratorrechte. Eine Automation in Home Assistant übernimmt die Termine in den Kalender, den du einmal in der Vorlage auswählst. Wenn auch die Termine lokal bleiben sollen, verwende den **Lokalen Kalender** von Home Assistant. Andere Kalender können ihre Einträge mit externen Diensten synchronisieren.

**Einmal einrichten**

1. Öffne im entsperrten persönlichen Modus **Einstellungen → Home-Assistant-Kalender**. Lade den [Blueprint](static/blueprints/kuendigung.yaml) herunter. Lege die Datei im Home-Assistant-Konfigurationsordner unter `blueprints/automation/talerhoernchen/kuendigung.yaml` ab und lade die Automationen neu. Alternativ kannst du den [Importlink](https://github.com/Dntouch/talerhoernchen/blob/main/talerhoernchen/static/blueprints/kuendigung.yaml) unter **Einstellungen → Automationen & Szenen → Blaupausen → Blaupause importieren** in Home Assistant einfügen.
2. Erstelle unter **Blaupausen** aus **Talerhörnchen · Kündigungsfristen** eine Automation. Wähle einen Kalender, in dem du Termine anlegen kannst.
3. Tippe in Talerhörnchen auf **Geheime Webhook-ID erstellen** und dann auf **ID kopieren**. Füge die ID in die Automation ein und speichere sie. Verwende diese ID ausschließlich für diese eine Automation.
4. Tippe auf **Weiter zum Verbindungstest → Test senden**. Öffne die Benachrichtigungen in Home Assistant und achte auf **Talerhörnchen · Verbindung bestätigt** mit der aktuellen Uhrzeit. Der Test sendet keine Vertragsdaten und legt keinen Termin an.

**Eine Frist übertragen**

Öffne die gespeicherte **Kündigungserinnerung** und tippe auf **In Kalender eintragen**. Der letzte Kündigungstag wird als ganztägiger Termin angelegt. Liegt der Erinnerungstag heute oder in der Zukunft, kannst du ihn als zweiten Termin auswählen. Ob dein Handy dich benachrichtigt, hängt von deinen Kalendereinstellungen und Automationen ab.

**Anfrage gesendet** bestätigt nur den Versand. Prüfe die Benachrichtigungen in Home Assistant. Die Automation prüft anhand einer Kennung, welche Termine bereits vorhanden sind, ergänzt fehlende Einträge und kontrolliert das Ergebnis. Wenn eine Rückmeldung ausbleibt, prüfe die Automation und die Webhook-ID. Nachträgliche Änderungen und Löschungen nimmst du direkt im Kalender vor.

**Was bleibt lokal?**

Talerhörnchen sendet ausschließlich an den [internen Host](https://contributors.home-assistant.io/apps/guides/communication/) `http://homeassistant:8123`. Der [Webhook](https://www.home-assistant.io/triggers/webhook/) akzeptiert mit `local_only: true` ausschließlich lokale POST-Anfragen. Auch über den Fernzugriff von Nabu Casa lässt er sich nicht auslösen. Talerhörnchen erhält keine Kalenderinhalte. Übertragen werden Anbieter, Frist, optionaler Erinnerungstag und eine Kennung zur Duplikatprüfung. Personen mit Kalenderzugriff können diese Angaben sehen.

Halte die Webhook-ID wie ein Passwort geheim. Wer sie kennt, kann aus dem lokalen Netz die Automation auslösen. Talerhörnchen speichert die ID im verschlüsselten Tresor und zeigt sie nur bei der Einrichtung an. Sie steht auch in der Home-Assistant-Automation. Um die Verbindung vollständig zu beenden, wähle **Verbindung trennen** und deaktiviere oder lösche die Automation in Home Assistant. Vorhandene Termine bleiben erhalten.

Wenn Home Assistant intern einen anderen Port oder ausschließlich HTTPS nutzt, kannst du **Kalenderdatei (.ics) speichern** verwenden. Das geht auch in der Demo und im eigenständigen Betrieb. Beim Import hängt es vom Kalender ab, ob er den Erinnerungsvorlauf übernimmt.

### Fixkosten und Monatslimits

Unter **Fixkosten** kannst du nach Namen, Kategorien, Buchungstexten und Notizen suchen. Die Suche berücksichtigt auch frühere Buchungen einer Serie. Mit **Frequenz** kannst du die Treffer zusätzlich auf ein Intervall eingrenzen. **Filter zurücksetzen** zeigt wieder alle laufenden Serien und Vorschläge.

Über der Liste steht der laufende Budgetzeitraum. **Gebucht am** zeigt nur Abbuchungen und Eingänge aus diesem Zeitraum. **Offen** nennt die ausstehenden Termine derselben Serie. Beginnt das Budget am 23. Dezember, gilt eine Abbuchung vom 3. Dezember für den vorherigen Zeitraum. Die Rate am 3. Januar bleibt offen, bis die passende Buchung vorliegt.

Für eine bestätigte Serie wählst du **Serie beenden**. Bei **Sofort** entfallen alle offenen Termine, auch überfällige. Bei **Zum Datum** zählen Fälligkeiten bis einschließlich des gewählten Tages. Solange die Serie läuft, siehst du **Endet am …**. Danach verschwindet sie aus der Fixkostenliste. Bereits gebuchte Zahlungen bleiben im Budget ihres Zeitraums erhalten.

Über **Umsätze** kannst du eine frühere Buchung der Serie öffnen und unter **Serienende ändern** ein anderes Datum setzen oder das **Ende aufheben**. Die Änderung gilt nur für die Planung in Talerhörnchen. Verträge und Bankaufträge laufen unabhängig davon weiter. Eine verknüpfte Rücklage kannst du unter **Sparen** separat anpassen.

Tippe im **Monatsplan** auf **Wohnen & Nebenkosten** oder **Sonstige Fixkosten**. Du siehst pro Zahlung den Empfänger, das Intervall, den Monatsbetrag und ob die Serie bestätigt ist. Ein weiterer Klick öffnet die zugehörigen Buchungen. In der Demo ergeben 1.350 € Miete, 215 € für die Stadtwerke und 35 € für Wasser zusammen 1.600 €.

Über den **Stift** neben einer Zahlung kannst du die **Zuordnung ändern**. Wähle einen Fixkostenposten oder ein Monatslimit und tippe auf **Zuordnung speichern**. Die Auswahl gilt für diese Serie und künftige passende Buchungen. Andere Zahlungen an denselben Empfänger behalten ihre Zuordnung. **Automatisch** verwendet wieder die Zuordnung der Kategorie der letzten Buchung. In beiden Fällen bleibt der Bestätigungsstatus der Serie erhalten. Im Monatslimit findest du den Stift unter **Automatisch im Zeitraum eingeplant** oder **Regelmäßige Zahlungen im Zeitraum**.

Wähle **Variable Ausgabe** oder **Als Einzelbuchungen behandeln**, wenn die App eine Wiederholung irrtümlich erkannt hat. Damit beendest du die Wiederholung für die ganze Serie. Die Buchungen folgen wieder der Zuordnung für Einzelbuchungen und die zugehörigen Termine entfallen in der Kontoprognose.

Ist nur die Kategorie einer einzelnen Buchung falsch, öffne **Letzte Buchung bearbeiten** oder wähle die Buchung in der Liste der Zahlung aus. Bei variablen Ausgaben kannst du direkt auf die Buchung tippen. Mit **Nur diese Buchung** bleibt die Korrektur auf diesen Umsatz beschränkt.

**Regelmäßige Zahlungen im Zeitraum.** Tippe unter **Budget** auf die Kategorie. Bei bestätigten Serien siehst du die einzelnen Termine mit Betrag und Status. Für ein Abo über 9,99 € können zwischen dem 23. Dezember und dem 27. Januar zwei Raten anfallen. Ist die erste am 28. Dezember gebucht und die nächste für den 25. Januar geplant, zählen zusammen 19,98 €. Sobald die zweite Buchung eintrifft, ersetzt sie den offenen Termin. In einem kurzen Zeitraum ohne Termin entfällt die Rate. Unbestätigte Vorschläge sind gekennzeichnet und zählen vorläufig mit ihrem Monatsbetrag.

Wenn du eine Monatskarte für 58 € und eine Leasingrate von 320 € dem Limit **Mobilität** zugeordnet hast und beide einmal fällig sind, stehen im neuen Entwurf 378 € im Feld. Für weitere 100 € zum Tanken trägst du 478 € ein. Über **378 € einsetzen** kannst du wieder die Summe der beiden Raten wählen. Der Median der Einzelkäufe dient hier zum Vergleich.

Bei einem älteren Plan mit 0 € Grundbetrag schlägt die App ab dem laufenden Zeitraum ebenfalls die regelmäßige Summe vor. **Bisher** zeigt den vorherigen Grundbetrag. Mit **Budget übernehmen** speicherst du deine Eingabe für den ausgewählten Monat, auch wenn du bewusst 0 € einträgst.

Bei **Auto** kommt jede bestätigte wöchentliche oder monatliche Zahlung im passenden Kategorienlimit zum Grundbetrag hinzu. Bei 200 € für Mobilität und 350 € monatlicher Leasingrate zeigt der Monatsplan **550 € für Mobilität**. Rechts bearbeitest du die 550 €. Die Rate erscheint mit Datum und Betrag unter der Kategorie. Sie bleibt bis zur Abbuchung vorgemerkt. Bei ausreichendem Kontostand bleiben 200 € für weitere Ausgaben.

Für einen wöchentlichen Beitrag von 10 € kommen bei vier Terminen 40 € und bei fünf Terminen 50 € hinzu. Auch bei Gehaltszeiträumen zählt jeder Termin im angezeigten Datumsbereich. Eine passende Buchung ersetzt den offenen Termin. Unter **Fixkosten → Im Monatslimit** findest du die bestätigten Serien.

Bei bisherigen Fixkosten berücksichtigt die App zuerst die übrigen dort eingeplanten Serien. Bis zur Höhe des verbleibenden Planbetrags zieht sie den bereits enthaltenen Monatsanteil für automatisch zugeordnete Zahlungen ab. Für den gespeicherten Monatsanteil rechnet sie wöchentliche Beträge mit 52 Zahlungen pro Jahr auf einen Monat um. Beim Berechnen des Zeitraums ersetzt sie diesen Anteil durch die fälligen Raten. So übernimmt der nächste Zeitraum keine zusätzlichen Termine aus dem vorherigen. Umbuchungen und Sparraten bleiben außen vor.

Unter **Fixkosten** kannst du Vorschläge bestätigen oder ablehnen. Erst nach Bestätigung erscheint die Zahlung als Termin in der Kontoprognose. Bei Ablehnung gilt wieder die Zuordnung für Einzelbuchungen. Ab dem laufenden Monat füllt die App die beiden Fixkostenfelder im Budgetentwurf automatisch aus, wenn dort bisher 0 € standen. Du kannst einen abweichenden Planwert beibehalten oder den berechneten Betrag in der Detailansicht einsetzen. Mit **Budget übernehmen** speicherst du diese Eingaben.

Tippe bei den **variablen Ausgaben** auf eine Kategorie, um die Buchungen und ihre Summe im ausgewählten Zeitraum zu sehen. Bei automatischer Zuordnung haben eigene Limits schon im Entwurf Vorrang. Legst du zum Beispiel ein Limit für Drogerie an, erscheinen die zugehörigen Buchungen nur noch dort.

### Vierteljährliche, halbjährliche und jährliche Zahlungen

Eine bestätigte Zahlung erhöht den Monatsplan um den vollen Betrag in dem Zeitraum, in dem sie fällig ist. Das gilt auch für Gehaltszeiträume über einen Monatswechsel. Bei **Auto** verwendet Talerhörnchen zuerst das passende Kategorienlimit. Fehlt ein passendes Limit, erscheint die Zahlung unter **Wohnen & Nebenkosten** oder **Sonstige Fixkosten**. Eine eigene Zuordnung für wiederkehrende Zahlungen hat Vorrang.

Bei 200 € für Mobilität und einem fälligen Jahresbeitrag von 300 € zeigt der Monatsplan **500 € für Mobilität**. Davon sind 300 € für den Beitrag eingeplant. Für weitere Ausgaben bleiben bei ausreichendem Kontostand 200 €. Sobald die Abbuchung zur Serie passt, ersetzt der gebuchte Betrag den offenen Posten. Eine mit einer Rücklage verknüpfte Rechnung ist bereits über die Rücklage eingeplant.

Ist der Beitrag beim Zeitraumwechsel noch offen, bleibt er im ursprünglichen Plan. Im neuen Zeitraum stehen für Mobilität wieder 200 €. Die **Kontoprognose** berücksichtigt die offenen 300 € weiterhin und zeigt das ursprüngliche Fälligkeitsdatum. Erkennt die App die verspätete Abbuchung, zählt sie unter **Plan & Ist** am tatsächlichen Buchungstag.

Unter **Budget** bearbeitest du rechts den Gesamtbetrag von 500 €. Links siehst du die darin enthaltenen Beiträge und den Grundbetrag. Ändere das Feld zum Beispiel auf 550 €. Der Grundbetrag steigt auf 250 €. Beim Speichern trennt die App den Jahresbeitrag vom Grundbetrag. Im nächsten Zeitraum ohne fälligen Beitrag gelten wieder die 250 €. Bei Kategorien mit **Regelmäßig** startet der nächste Entwurf mit der Summe der regelmäßigen Zahlungen.

Du kannst auch weniger einplanen, als im Zeitraum fällig ist. Die App zeigt dir die Differenz an. Die Kontoprognose berücksichtigt weiterhin die vollen Abbuchungen. Unter **Plan & Ist** siehst du nach der Buchung, welcher Anteil das Budget übersteigt.

**Beispiel mit zwei Kfz-Versicherungen.** Bestätige beide Verträge mit ihrem jeweiligen Intervall und ordne sie **Mobilität** zu. Bei 200 € Grundbetrag und Beiträgen von 450 € und 350 € stehen im Fälligkeitsmonat rechts **1.000 €** im Eingabefeld. Darin sind beide Beiträge bereits enthalten. Bei einer Werkstattrechnung über 220 € zeigt **Plan & Ist** nach beiden Abbuchungen 1.020 € Ist und markiert 20 € bei der Werkstatt. Im Folgemonat ohne Versicherungsbeitrag startet der Plan automatisch wieder mit 200 €.

### Budgetzeitraum und Alltagsbudget

**Übersicht**, **Budget** und der Umsatzfilter **Ausgabenzeitraum** folgen der Auswahl unter **Einstellungen → Zeitraum für Ausgaben**. Der Datumsbereich im Budget umfasst den ganzen Zeitraum. Die Umsatzliste zeigt die Buchungen ab dem Starttag bis einschließlich heute.

- **Hauptgehalt oder gewählter Arbeitgeber** – Bei monatlichem Gehalt gilt das volle Limit vom tatsächlichen Gehaltseingang bis zum Tag vor dem nächsten Eingang. Ein vorgezogenes Gehalt startet den neuen Zeitraum sofort. Welcher gespeicherte Plan gilt, richtet sich nach dem [Budgetmonat für das Gehalt](#gehalt-am-monatsende). Ist das Dezembergehalt für Januar bestimmt und kommt am 22. Dezember an, läuft ab diesem Tag der Januarplan. Am 1. Januar bleiben die bisherigen Ausgaben angerechnet.
- **Jeweils nächstes Gehalt** – Bei mehreren Gehältern verteilen sich die Grundbeträge nach Kalendertagen auf die kürzeren Zeiträume. Für den 22. Dezember bis 9. Januar zählen zehn Dezembertage und neun Januartage. Jeder Monat bringt seinen eigenen Planwert ein. Über alle Teilzeiträume eines Monats bleibt jeder Cent erhalten. Das gilt auch bei wöchentlichem Gehalt. Die Eingabefelder enthalten den vollen monatlichen Grundbetrag und die im ausgewählten Zeitraum fälligen Zahlungen.
- **Vom 1. bis zum 1.** – Die Limits gelten vom Ersten bis einschließlich Monatsende. Spätes Gehalt zählt wie alle anderen erwarteten regelmäßigen Eingänge mit.

Über die Pfeile blätterst du durch die Zeiträume. Für frühere Zeiträume zählen die tatsächlichen Gehaltstage. Fehlen die nötigen Buchungen, zeigt die App den Kalendermonat. Zukünftige Gehaltstage sind Schätzungen. Steht ein fälliges Gehalt noch aus, bleibt der laufende Zeitraum offen. Aktualisiere die Umsätze, um die neue Buchung zu übernehmen.

Für den Vorschlag wertet Talerhörnchen bei einem maßgeblichen Monatsgehalt bis zu zwölf vollständige Gehaltszeiträume aus. Bei kürzeren Zeiträumen oder Kalendermonaten bilden die Monatsausgaben die Grundlage für die Monatslimits. Fehlt Historie, dient der jüngste erfasste Zeitraum als Ausgangspunkt. Die App rundet den Median auf die nächsten 50 € auf.

Im **Alltagsbudget** zeigt **Grau** den gebuchten Anteil und **Blau** den für offene Zahlungen reservierten Anteil. Der noch freie Betrag ist bei mehr als 20 % **grün**, bei 20 % oder weniger **orange**. Geht die Rechnung genau auf, stehen 0 € frei. Ein **roter** Rand warnt erst, wenn Buchungen und offene Zahlungen zusammen das Limit überschreiten. Bei einer passenden Abbuchung wechselt der Betrag von reserviert zu gebucht.

**Für weitere Einkäufe** zeigt, wie viel du im laufenden Zeitraum noch ausgeben kannst. Die Rechnung darunter zieht vom Budget die gebuchten Ausgaben und die noch offenen Zahlungen ab. Unter **Berechnung anzeigen → Offene Zahlungen** siehst du die einzelnen Beträge mit Namen, Kategorie und Termin. Automatisch erkannte, noch unbestätigte Zahlungen sind gekennzeichnet.

**Davon nicht durch das Konto gedeckt** erklärt, warum du trotz eines höheren Restbudgets weniger ausgeben kannst. Auch das [frei verfügbare Geld](#bis-zum-nächsten-gehalt) begrenzt das Alltagsbudget. Ein späterer Eingang kann einen früheren Engpass nicht ausgleichen. Ohne erkannten Gehaltstermin verwendet der automatische Modus vorläufig den Kalendermonat mit bestätigten Zahlungen.

Beispiel für den 27. Dezember mit Gehalt am 22. Dezember und dem nächsten erwarteten Gehalt am 27. Januar. Von 600 € Kategorienlimits sind seit dem 22. Dezember 400 € ausgegeben. Im Plan bleiben **200 €**. Reicht das Geld nach Abzügen aus, ergibt das für die 31 verbleibenden Tage einschließlich heute **6,45 € pro Tag**.

**Unverplantes Einkommen** ist der Teil des geplanten Einkommens, der nach Fixkosten, Kategorienlimits und Sparraten übrig bleibt. Ein Minus auf den Haushaltskonten zu Beginn des Zeitraums wird zuerst ausgeglichen. Bei 3.000 € Einkommen, 2.400 € verplanten Beträgen und −250 € Startsaldo bleiben **350 € nach Ausgleich unverplant**. Ein positives Startguthaben erhöht das Einkommen nicht. Reicht das Einkommen für den Plan und den Ausgleich zusammen nicht aus, zeigt die App den **Fehlbetrag im Plan**.

Der Startsaldo gilt vor der ersten Buchung des Zeitraums, also auch vor einem Gehaltseingang am ersten Tag. Die App verwendet je Haushaltskonto den am Vortag erfassten Saldo. Fehlt er, rechnet sie den letzten datierten Kontostand anhand von Buchungen und Saldoänderungen zurück. Bei fehlenden Umsätzen kann dieser Wert abweichen. Fehlt für ein Haushaltskonto auch dafür ein passender Stichtag, zeigt die App die Differenz **ohne Startsaldo**.

Die Kontoprognose beginnt beim aktuellen Kontostand. Ein Startminus ist darin bereits enthalten. Bei aktivem [Sicherheitspuffer](#sicherheitspuffer) vergleicht die Übersicht den erwarteten Saldo nach Reservierungen mit deinem Mindestbetrag. Ohne Mindestbetrag dient das unverplante Einkommen als Vergleich, sofern der Startsaldo bekannt ist und der Plan keinen Fehlbetrag aufweist. Wird das nächste Gehalt am 27. Januar erwartet, siehst du die **Prognose zum 26.01.** Das nächste Gehalt gehört bereits zum neuen Zeitraum.

Tippe auf die Kachel, um in der **Kontoprognose** zwischen **Zeitraumende**, **Monatsende**, **30 Tage**, **90 Tage** und **1 Jahr** zu wechseln. Bei **Vom 1. bis zum 1.** oder ohne bekannten Gehaltstermin öffnet sich die Prognose zum Monatsende.

### Wie sieht der nächste Budgetzeitraum aus?

Blättere in der **Übersicht** mit dem Pfeil nach rechts oder tippe in der **Kontoprognose** auf **Nächster Zeitraum**. Öffnest du die Prognose nach dem Vorblättern, bleibt der ausgewählte Zeitraum sichtbar. Mit **Zum aktuellen Zeitraum** kommst du in der Übersicht zurück.

Beginnt der Zeitraum am 28. Januar, ist der prognostizierte Kontostand vom Abend des 27. Januar dein Startsaldo. Das bestätigte Gehalt am 28. Januar zählt einmal als Einnahme. Ein unbestätigtes Gehalt kann schon die Zeiträume festlegen. Damit es auch als Geldeingang zählt, bestätige die Serie unter **Einnahmen**.

Budgetlinie und Schätzung laufen jeweils mit ihrem eigenen Stand vom Vortag weiter. Die Beträge unter der Kurve und die geplanten Kontobewegungen beziehen sich auf die ausgewählten Tage. Der niedrigste Tagesendstand hilft dir, einen Engpass vor der nächsten Zahlung zu erkennen. **Nach Reservierungen** zeigt, was am letzten Tag nach Abzug der zurückgelegten Beträge bleibt.

Die Vorschau umfasst vollständige Budgetzeiträume innerhalb der nächsten 365 Tage. Ist das aktuelle Gehalt überfällig und noch nicht gebucht, wartet die App auf den Eingang, bevor sie den nächsten Zeitraum anzeigt.

### Wie entsteht die Kontoprognose?

Die **Kontoprognose** zeigt den vollständigen Kontostand. Sie startet beim zuletzt erfassten Saldo der Haushaltskonten und berücksichtigt bestätigte Termine und offene externe Sparraten. Bestätigte Serien im Monatslimit belasten den Kontostand und das Restbudget am Zahlungstag.

Die **durchgezogene Linie** zeigt den Kontostand, wenn du dein restliches Budget ausschöpfst. Die App zieht bereits gebuchte Ausgaben und offene Zahlungen von den Limits des aktiven Zeitraums ab. Den positiven Rest verteilt sie gleichmäßig auf die verbleibenden Tage einschließlich heute. Überschrittene Kategorien mindern den Gesamtbetrag. Die App verteilt den Ausgleich anteilig auf die positiven Reste, ohne deine Limits zu ändern. Ist der Gesamtbetrag aufgebraucht, rechnet die Budgetlinie mit 0 € für weitere Einkäufe. Ein Kontoengpass bleibt in der Linie sichtbar.

Die **blau gestrichelte Linie** zeigt die Schätzung aus den bisherigen Einkäufen und den Monatslimits. Sie kann über das Budget hinausgehen. Ohne gespeicherten oder fortgeführten Plan oder bei ausstehendem Gehalt ohne bekanntes Zeitraumende folgt die Hauptlinie der Schätzung.

Die **violette Linie** zeigt, wie viel vom prognostizierten Kontostand nach Reservierungen bleibt. Bei 500 € Kontostand und 150 € für einen virtuellen Notgroschen sind das 350 €. Gehalt, das bereits für den Folgemonat reserviert ist, wird ebenfalls abgezogen. Überweisungen auf separate Sparkonten sind schon im Kontostand enthalten. Ein negativer Wert auf der violetten Linie bedeutet, dass die Reservierungen den prognostizierten Kontostand übersteigen.

Sobald im gewählten Zeitraum Geld reserviert ist, kannst du die Linie in der Übersicht und in der Kontoprognose über **Nach Reservierungen** ein- und ausblenden. Der Betrag daneben gilt für den letzten Tag der Prognose. Wenn du einen Tag auswählst, siehst du den Betrag für diesen Tag und die einzelnen Abzüge in den Tagesdetails.

Tippe auf **Variable Ausgaben** unter der Kurve oder in den Tagesdetails. Du siehst [Budget und Schätzung je Kategorie](../docs/variable-ausgaben.png) für genau die gewählten Tage. Öffne eine Kategorie für die Rechnung. Bei der Schätzung findest du größere Käufe, die laufende Anpassung und die Monatsberechnung mit den Vorjahreswerten. **Laufende Käufe der letzten 90 Tage** zeigt die berücksichtigten Einkäufe je Monat und den Durchschnitt pro erfasstem Tag. Das hilft, ungewöhnlich teure Wochen einzuordnen. Die Posten aus **Aus Monatslimits** sind getrennt aufgeführt.

#### Start mit oder ohne Import

- **Ohne Buchungen** nutzt die App deine gespeicherten Monatslimits abzüglich der darin enthaltenen Serien. Ohne Limits und ohne verwertbare Ausgaben zeigt sie nur die bekannten Zahlungen. Unter **Variable Ausgaben** weist sie darauf hin, dass die Schätzung für den Alltag noch fehlt.
- **Mit den ersten Buchungen** fließen abgeschlossene Tage ein. Heutige Buchungen stecken bereits im Saldo und zählen frühestens morgen für die Schätzung. Die Kurzfristprognose gewichtet die täglichen Durchschnittswerte der letzten 90, 30 und 7 Tage mit 50 %, 30 % und 20 %. Sie nutzt die verfügbaren Tage und teilt mindestens durch sieben.
- **Mit längerer Historie** prüft die App ab 90 erfassten Tagen jeden weiteren abgeschlossenen Monat. Nach drei prüfbaren Monaten je Kategorie passt sie die Gewichte automatisch an. Neue Kategorien beginnen weiterhin mit der Kurzfristprognose.
- **Nach einem Import** wertet die App die letzten 36 Monate sofort lokal aus. Bei zwei vollständigen Jahren mit regelmäßigen Ausgaben lassen sich zum Beispiel 21 Monate rückwirkend prüfen. Tage ohne Einkäufe zählen mit. Ganze Monate ohne Haushaltsbuchungen überspringt die App und nennt sie in der Prognose. Lücken innerhalb eines Monats lassen sich aus den Buchungen allein nicht sicher erkennen.

#### Wie lernt die Prognose weiter?

Beim ersten Laden der Übersicht mit verwertbaren Buchungen berechnet die App den Lernstand und speichert ihn im verschlüsselten Tresor. Er enthält unter anderem die Monatstests, die Gewichte je Kategorie und die Fehler für die drei Szenarien. Er bleibt auch nach dem Sperren oder einem Neustart erhalten. Eine CSV-Vorschau verändert den gespeicherten Stand nicht.

Beim nächsten Öffnen prüft die App, welche Buchungen und Zuordnungen sich geändert haben. Sie übernimmt unveränderte Ergebnisse und aktualisiert die Kontokurve mit dem aktuellen Saldo, den Terminen und dem Budget. Am Tageswechsel verschieben sich die Zeiträume für die laufende Schätzung. Neue Buchungen zählen dafür ab dem Folgetag. Sobald ein weiterer Monat abgeschlossen ist, kommt der nächste Rücktest hinzu.

Änderst du zum Beispiel im Dezember einen Einkauf aus dem Oktober, prüft die App für die betroffene Kategorie Oktober und November erneut. Auch frühere 90-Tage-Vergleiche, die den Einkauf einschließen, erhalten die korrigierte Summe. Eine geänderte Händlerregel, ein anderer Gehaltsrhythmus oder eine geschlossene Importlücke kann mehrere Kategorien betreffen.

Nach 36 Monaten fallen die ältesten Buchungen schrittweise aus der laufenden Schätzung. Für die Rücktests scheidet der älteste Monat als Ganzes aus, sobald er die Zeitgrenze überschreitet. Dann können alle davon abhängigen Tests neu nötig sein. Fehlt der Lernstand oder ändert sich das Berechnungsverfahren, baut die App ihn automatisch aus den vorhandenen Buchungen wieder auf.

#### Berechnung nach Kategorien

Öffne **Variable Ausgaben → Berechnung nach Kategorien**. Wähle einen Monat und tippe auf ein Limit. Unter **Methoden und Gewichte** siehst du die Hochrechnung für den ganzen Monat, das Gewicht und die bisherige mittlere absolute Abweichung jeder Methode.

1. **Alltag und Tanken.** Bei weniger als drei Einkaufstagen sowie für Drogerie und Kleidung nutzt die Kurzfristprognose den längsten verfügbaren Zeitraum bis 90 Tage. Beim Tanken schätzt sie ab drei Tanktagen den typischen Betrag und Abstand über den Median. Ein längerer Abstand seit dem letzten Tanken senkt die Schätzung.
2. **Große Beträge.** Ab drei Käufen ermittelt die App den Median der Beträge und den Median der absoluten Abstände davon. Die Grenze ist der größte von drei Werten – 20 €, der dreifache Median oder der Median plus das 4,5-Fache des typischen Abstands. Bei weniger Daten gilt zunächst 200 €. Für seltene Anschaffungen und Kategorien mit wenigen Einkaufstagen liegt die Grenze höchstens bei 200 €. Wiederholte kleinere Einkäufe ähnlicher Höhe können zum Alltag zählen. Ein einzelner außergewöhnlich hoher Kauf bleibt aus der Hochrechnung heraus.
3. **Zeiträume und Trends.** Die App vergleicht die Kurzfristprognose mit sieben Tagen, 3, 6, 12, 24 und bis zu 36 Monaten sowie dem jeweiligen Monat früherer Jahre. Für den Trend vergleicht sie die letzten 90 Tage mit den 90 davor und übernimmt die halbe Veränderung, höchstens ±25 %. Eine weitere Methode kombiniert 24, 12, 6 und 3 Monate und den Vergleichsmonat der Vorjahre mit 25 %, 25 %, 20 %, 15 % und 15 %. Fehlen Zeiträume, verteilt sie deren Gewichte anteilig.
4. **Tagesverlauf.** Typische Einkaufstage, der Gehaltstag und die beiden Folgetage oder regelmäßige Tankabstände können den Monatsbetrag anders auf die Tage verteilen. Dafür muss ein Muster in mindestens drei Testmonaten mit Käufen im Mittel besser abschneiden als eine gleichmäßige Verteilung. Der Monatsbetrag bleibt gleich.
5. **Gewichtung für den Haushalt.** Vor dem Abgleich mit dem Plan prüft die App, wie genau die Summe der Kategorieprognosen und die Kurzfristprognose in den letzten 3, 6 und 12 Monaten waren. Jedes vollständige Vergleichsfenster mit unterschiedlichen Prognosen zählt gleich viel. Die Methode mit kleinerem mittlerem absolutem Fehler erhält mehr Gewicht. Pro Fenster liegt der Anteil zwischen 10 und 90 %. Solange noch keine drei Monate mit unterschiedlichen Ergebnissen vorliegen, begrenzt die App den Anteil der Kategorieprognose zusätzlich. Ohne Vergleich zählt die Kurzfristprognose.
6. **Korrektur wiederkehrender Fehler.** Die App prüft für bis zu zwölf Monate, ob beide Methoden in dieselbe Richtung danebenlagen. Dazu braucht sie mindestens sechs verwertbare Monate. Die Richtung muss in mindestens zwei Dritteln der Fälle und in mindestens vier der jüngsten sechs Monate übereinstimmen. Dann berücksichtigt die App die Hälfte der mittleren relativen Abweichung (Median) zur näheren Schätzung, begrenzt auf ±8 %. Die Korrektur betrifft nur die laufenden Ausgaben.
7. **Monatsplan.** Die App fasst die geschätzten Ausgaben pro Limit zusammen und zählt die erfassten Tage ab dem ersten berücksichtigten Kauf in diesem Limit. Ab 90 Tagen und mindestens drei Einkaufstagen zählen die Ausgaben zu 70 %, das gespeicherte Limit nach Abzug der darin enthaltenen Serien zu 30 %. Bei 480 € hochgerechneten Einkäufen und 600 € Planwert ergibt das **516 €**. Bei weniger Daten steigt das Gewicht des Plans. Ohne gespeichertes Limit zählt die Historie allein. Die Schätzung kann über dem Limit liegen.
8. **Laufender Monat.** Ab sieben abgeschlossenen Tagen prüft die App, wie viel du bis gestern im Vergleich zum erwarteten Tagesverlauf ausgegeben hast. Dafür braucht sie je Kategorie mindestens 90 erfasste Tage, einen Monatstest und zwei Einkaufstage im laufenden Monat. Wochentage, Gehalt und Tankrhythmus können den erwarteten Verlauf beeinflussen. Die App übernimmt die halbe relative Abweichung, gewichtet mit dem verstrichenen Monatsanteil. Sie erhöht oder senkt die noch erwarteten laufenden Ausgaben um höchstens 15 %. Die Gewichtung mit deinem Limit gilt auch hier. Andere Monate bleiben unverändert.

#### Größere Käufe

- **Regelmäßige größere Käufe** ähnlicher Höhe in derselben Kategorie erhalten einen eigenen Termin, wenn sich der Monatsabstand mindestens zweimal wiederholt. Bei jährlichen Käufen reichen zwei Beobachtungen. Die App verwendet den typischen Monatsbetrag und Buchungstag. Ein bestätigter Serientermin läuft weiterhin separat.
- **Unregelmäßige Anschaffungen** ähnlicher Höhe in mindestens zwei Monaten erhalten einen geglätteten Monatsbetrag. Die App verteilt den typischen Betrag nach der Häufigkeit auf die beobachteten Monate, mindestens auf drei. Eine einzelne Anschaffung erzeugt keinen laufenden Zuschlag. Beide Schätzmethoden berücksichtigen größere Käufe getrennt vom Alltag. Budgetlimits gelten weiterhin für die Summe.

Öffne unter **Umsätze** eine Buchung und aktiviere **Einmalige Sonderausgabe**, etwa für eine Waschmaschine. Bei einer aufgeteilten Buchung gilt das für alle Teile. Die Ausgabe zählt in voller Höhe im Saldo und im Budget. Die Prognose lässt sie bei künftigen Alltagsausgaben aus. Mit dem Filter **Sonderausgaben** findest du markierte Buchungen und kannst die Auswahl zurücknehmen.

#### Rücktest und Szenarien

Im **Rücktest der Alltagsausgaben** vergleichst du die mittleren absoluten Fehler der Gesamtprognose, der Kategorieprognosen und der Kurzfristprognose. Für jeden Monat verwendet die App nur Buchungen und Testergebnisse vor dem Monatsanfang. Die Anpassung für den laufenden Monat bleibt im Rücktest außen vor.

Öffne einen Monat, um die Gewichtung und die Abweichungen einzelner Kategorien zu sehen. Die größten Abweichungen stehen oben. „Zu hoch“ bedeutet, dass die App mehr Ausgaben erwartet hatte, als tatsächlich gebucht wurden. Die Abweichungen können sich gegenseitig ausgleichen. Auch neue Kategorien ohne frühere Schätzung erscheinen mit ihren gebuchten Ausgaben.

**Vergleich mit Median und Vorjahr** berücksichtigt nur Testmonate mit vollständigen Vergleichswerten. Die App stellt der Schätzung und der Kurzfristprognose zwei einfache Vergleichswerte gegenüber. Der erste ist der mittlere der drei vorherigen Monatsbeträge, der zweite der Betrag aus demselben Monat des Vorjahres. Die Werte werden auch beim Öffnen eines Testmonats angezeigt, soweit verfügbar.

Der Rücktest nutzt die heutigen Zuordnungen und vergleicht variable Ausgaben vor der Gewichtung mit dem Monatsplan. Automatisch als ungewöhnlich erkannte Käufe zählen zu den tatsächlichen Ausgaben im Testmonat. Manuell markierte Sonderausgaben bleiben außen vor. Aus einem Import allein lassen sich frühere Planstände und damals bekannte Termine nicht zuverlässig rekonstruieren. Den Vergleich mit tatsächlich erfassten Kontoständen findest du separat.

**Sparsam** und **Hohe Ausgaben** zeigen die Bandbreite um die Schätzung. Beide Linien und beide Szenarien verwenden dieselben festen Termine. Die Tageszahlen bezeichnen die jeweilige Prognosedauer. Die App zeigt auch, wie oft Ausgaben unterschätzt oder Kontostände überschätzt wurden und wie groß die größte solche Abweichung war. Für 7, 30 und 90 Tage nutzt die App ab jeweils vier abgeschlossenen Vergleichen die beobachteten Abweichungen. Echte Kontostandsvergleiche haben Vorrang vor Rücktests der Alltagsausgaben. Als Richtwert dient der Betrag, den mindestens 80 % der absoluten Fehler nicht überschritten haben. Die App schätzt Zwischenwerte und längere Zeiträume über die Quadratwurzel der Dauer und lässt die Bandbreite mit der Zeit gleich bleiben oder wachsen.

Bis genügend Vergleiche vorliegen, nutzt die App die Streuung ganzer Wochenbeträge oder bei weniger als zwei verwertbaren Wochen vorläufig 20 % der geschätzten Ausgaben. Die mögliche Ersparnis ist täglich auf die geschätzte Ausgabe begrenzt. Die Szenarien können sich decken und geben keine Eintrittswahrscheinlichkeit an.

Unter **Wie genau war die Prognose?** siehst du die durchschnittliche absolute Abweichung für **7, 30 und 90 Tage**. Budgetlinie und Schätzung werden getrennt gemessen. Für die Budgetlinie zählen nur echte Prognosen mit einem Plan über den gesamten Zeitraum. Ältere Messungen bleiben der Schätzung zugeordnet. Beim Laden der Übersicht mit aktuellen Salden aller Haushaltskonten merkt sich die App die letzte Prognose des Tages im persönlichen Tresor. Für den Vergleich müssen Salden derselben Konten für den genauen Zieltag vorliegen. Auch ein späterer CSV-Import mit diesem Saldostichtag kann einen Vergleich vervollständigen. Ohne passenden Stichtag bleibt der Vergleich offen. Salden und Prognosen für diesen Vergleich werden nach 455 Tagen beim nächsten Laden entfernt. Die Demo hat ein festes Datum und sammelt keine echten Messreihen.

Tippe in der Übersicht oder in der Kontoprognose auf die **Kurve** oder auf ein Datum darunter. Die blaue Linie markiert den gewählten Tag. Unter der Kurve siehst du den erwarteten Kontostand am Tagesende, das verbleibende Alltagsbudget und die für diesen Tag geplanten Buchungen. Geschätzte variable Ausgaben stehen separat. Mit den Pfeilen wechselst du tageweise, mit **×** schließt du die Tagesdetails.

Das **Restbudget** gilt für den Ausgabenzeitraum des gewählten Tages. Am ersten Tag eines neuen Zeitraums beginnt die Rechnung mit dessen Kategorienlimits. Steht ein fälliges Gehalt noch aus, bleibt die Prognose für das Restbudget offen.

**Rot** zeigt, wann der gemeinsame Kontostand der Haushaltskonten unter 0 € fällt. Der rote Punkt markiert den ersten Minustag. In der Detailansicht siehst du den Saldo davor und die für diesen Tag erwarteten Zahlungen und variablen Ausgaben. Der Tiefstand kann später folgen. Lag schon der zuletzt erfasste Saldo im Minus, ist der Startpunkt rot.

Die **orange gestrichelte Linie** markiert den ersten Tag, an dem die geschätzten Ausgaben zusammen mit den Zahlungen aus Monatslimits das Alltagsbudget überschreiten. Das kann auch bei positivem Kontostand passieren. Die Warnung und die Zusammenfassung beziehen sich auf das Alltagsbudget des laufenden Ausgabenzeitraums. Ist das Budget bereits überschritten, steht der Hinweis direkt unter der Kurve.

Die Prognose ist eine Schätzung. Auch bei einem eingetragenen Monatsgehalt braucht sie eine bestätigte Einkommensserie für das nächste Gehalt. Unbekannte Zahlungen, abweichende Buchungstage oder ein veralteter Saldo verändern das Ergebnis. Die Ansichten für andere Monate verwenden den jeweiligen Budgetplan und die aktuell hinterlegten Sparraten.

### Kauf durchrechnen und Einzelkonten prüfen

Tippe in der Übersicht oder der **Kontoprognose** auf **Kauf durchrechnen**. Gib den Preis ein, wähle eine Kategorie und bei mehreren Konten das Zahlkonto. Die Vorschau zeigt den Kauf für heute, das neue Tagesbudget und den erwarteten Kontostand zum Zeitraumende. Alle übrigen Ausgaben bleiben gleich. Die Vorschau speichert keine Buchung.

Bei mehreren Haushaltskonten zeigt **Kontoprognose → Einzelkonten** den Tiefstand je Konto. Regelmäßige Buchungen laufen über ihr bekanntes Konto. Unter **Alltagsausgaben über** wählst du, auf welchem Konto du variable Ausgaben und Zahlungen ohne bekannte Kontozuordnung ausprobieren möchtest. Tippe auf ein Konto für die geplanten Bewegungen.

### Sparvorschläge

In der aktuellen **Übersicht** siehst du **Sparvorschläge**, sobald mindestens eine Idee zu deinen Daten passt. Du kannst sie für den laufenden Budgetzeitraum ausblenden. Unter **Sparen → Sparvorschläge** erreichst du sie weiterhin. Die Auswertung läuft lokal und ändert weder Limits noch Sparraten.

Mit **Zurückstellen** pausierst du einen einzelnen Vorschlag für **1, 3 oder 6 Monate**. Bei regelmäßigen Kosten gilt die Pause nur für die gewählte Serie. Bei Alltagsausgaben und Restbudget gilt sie nur für den jeweiligen Hinweis zur gewählten Kategorie. Ab dem angezeigten Datum prüft Talerhörnchen wieder, ob der Vorschlag noch passt. Preisänderungen und Kündigungserinnerungen bleiben aktiv.

Unter **Sparen → Sparvorschläge → Zurückgestellt** kannst du jede Pause vorzeitig beenden. Das geht auch, wenn du alle Vorschläge zurückgestellt hast.

- **Alltagsausgaben vergleichen** wertet einzelne Ausgaben für Freizeit, Digitales, Gastronomie und Einkäufe aus. Wenn du in beiden letzten abgeschlossenen Monaten jeweils mindestens 5 € und 10 % über dem Schnitt der beiden vorherigen Monate lagst, siehst du die Kategorie mit der größten Differenz. Bei einem Anstieg von durchschnittlich 70 € auf 100 € könntest du beim früheren Schnitt 30 € im Monat einsparen. Tippe zum Prüfen auf **Buchungen ansehen**. Markierte Sonderausgaben und regelmäßige Zahlungen bleiben außen vor.
- **Regelmäßige Kosten prüfen** zeigt bis zu drei bestätigte Serien aus Freizeit und Digitales mit mindestens zwei Buchungen. Die Jahreskosten beruhen auf der letzten Rate. Ob du ein Abo noch nutzt, entscheidest du selbst. Tippe auf den Anbieter, um eine Kündigungserinnerung anzulegen. Verträge mit einer offenen Preisänderung, einer Erinnerung oder einem geplanten Ende werden übersprungen.
- **Restbudget nutzen** zeigt eine Kategorie, in der du drei abgeschlossene Monate in Folge mit erfassten Ausgaben mindestens 5 € unter dem Limit geblieben bist. Der Betrag ist ein Rückblick. Prüfe unter **Restbudget einstellen**, ob der Rest weiter frei auf dem Konto bleiben oder einem Ziel zugutekommen soll. Bei einer bestehenden Verteilregel oder einem gefährdeten Sicherheitspuffer entfällt dieser Vorschlag.

Die Monatsvergleiche brauchen aufeinanderfolgende vollständige Budgetzeiträume mit Buchungen. Bei offenen Differenzen im Kontoabgleich, einer Lücke oder anteiligen Zeiträumen endet der Vergleich.

### Restbudget je Kategorie

Öffne im gespeicherten aktuellen Plan **Budget → Restbudget**. Wenn du einfach etwas Geld übrig behalten möchtest, brauchst du nichts einzustellen. Das Geld bleibt auf dem Konto. Talerhörnchen führt keine Überweisungen aus.

| Auswahl | Was geschieht mit 40 € Restbudget? |
| --- | --- |
| Frei auf dem Konto lassen | Die 40 € bleiben frei verfügbar. Das nächste Limit bleibt unverändert. |
| In diese Kategorie übertragen | Beim nächsten Mal stehen in derselben Kategorie zusätzlich 40 € zur Verfügung. |
| In eine andere Kategorie übertragen | Die gewählte Zielkategorie erhält im nächsten Zeitraum 40 € zusätzlich. |
| Automatisch sparen | Ein virtuelles Sparziel oder ein neuer Spartopf erhält bis zu 40 € zusätzlich zur regulären Rate. Was über den Zielbetrag hinausgeht, bleibt frei. |

Die Regel greift am Ende des Budgetzeitraums, bei Gehaltsplanung mit dem nächsten gebuchten Gehalt. Nur positive Reste zählen. Offene eingeplante Zahlungen bleiben berücksichtigt. Nachträgliche Buchungen können Überträge und Sparbeträge korrigieren.

**Budget verschieben** gilt sofort und nur für den laufenden Zeitraum. Verschiebe zum Beispiel 80 € von Mobilität zu Freizeit. Die Grundbeträge für den nächsten Zeitraum bleiben gleich. Unter **Restbudget** kannst du die Verschiebung rückgängig machen.

## Rücklagen, Ziele und Sparpläne

| Art | Beispiel | So funktioniert es |
| --- | --- | --- |
| Rücklage | 720 € Kfz-Versicherung im Jahr | Wähle Betrag, Fälligkeit und Intervall. Die App schlägt eine Monatsrate vor. |
| Sparziel | 300 € für Badarmaturen | Mit Zieldatum berechnet Talerhörnchen die Monatsrate. Du kannst auch selbst eine Rate festlegen. |
| Sparplan | 100 € monatlich fürs Kind | Der Plan läuft ohne Zielbetrag. Über den Buchungstext lassen sich Einzahlungen zuordnen. |

Sobald du speicherst, zeigt der **Monatsplan** in der **Übersicht** und unter **Budget** jeden Eintrag mit Name und Monatsrate. Die Summe jeder Gruppe enthält die darunter aufgeführten Raten. Auch eine bereits eingezahlte Rate bleibt für den Monat eingeplant. Du brauchst das Budget dafür nicht erneut zu übernehmen.

Wähle für jeden Eintrag die **Aufbewahrung**. Mit **Virtuell im Haushaltsbudget** bleibt das Geld auf dem Haushaltskonto. **Externes Konto ohne Abruf** berücksichtigt die ausgehende Rate. Alternativ kannst du ein erfasstes separates Konto wählen. Talerhörnchen führt keine Überweisungen aus. Für Rechnungen vom Girokonto musst du Geld vom separaten Konto selbst bereitstellen.

### Automatisch im Haushaltsbudget zurücklegen

Für virtuelle Sparpläne, Sparziele und Rücklagen legt Talerhörnchen die Rate jeden Monat selbst zurück. Du brauchst keine Einzahlung zu erfassen. Der Betrag steht unter **Bewegungen** als **Automatisch zurückgelegt**. Er verringert das frei verfügbare Geld. Kontostand und Bankumsätze bleiben unverändert.

Bei einem gespeicherten Budget mit monatlichem Gehalt zählt eine virtuelle Rate je Budgetzeitraum. Läuft der Zeitraum vom 23. Dezember bis 27. Januar, beginnt am 1. Januar keine neue Rate. Für **Tag der Rate** zählt der erste passende Termin im Zeitraum. Fehlt der Tag, zählt der letzte Tag des Zeitraums. Bei Kalenderplanung, mehreren Gehaltszeiträumen pro Monat oder ohne gespeicherten Plan bleibt es bei einer Rate im Kalendermonat. Bis dahin ist der Betrag im Budget vorgemerkt. Ist der Tag beim Anlegen schon vorbei, zählt die erste Rate sofort. Für bestehende virtuelle Einträge startet die Automatik beim ersten Öffnen nach dem Update. Beim nächsten Öffnen berücksichtigt die App auch zwischenzeitlich fällige Raten. Bereits zugeordnete Einzahlungen decken die Rate ganz oder teilweise.

Bei einem gespeicherten Budget zählt, was vom geplanten Einkommen nach Wohnen, Fixkosten, Monatslimits und den Raten für separate Konten übrig ist. Der Plan berücksichtigt die Fälligkeiten im Budgetzeitraum. Ein Minus zu Beginn verringert den verfügbaren Betrag. Ein positives Startguthaben erhöht das geplante Einkommen nicht. Reicht das Geld nicht aus, haben virtuelle Sparziele und Sparpläne Vorrang vor virtuellen Rücklagen. Innerhalb jeder Gruppe teilt die App den Betrag anteilig auf. Ohne gespeichertes Budget verwendet sie die eingestellten Raten. Prüfe deshalb, ob dein Kontostand die Reservierungen deckt.

Lege die Rücklage für eine bereits bestätigte Rechnung über **Fixkosten → Rücklage bilden** an, damit die Prognose die Fälligkeit nur einmal erfasst. Eine verknüpfte Rechnung vermindert die Rücklage bei einer späteren passenden Buchung. Bei getrennt geführten Rechnungen erfasst du die Entnahme selbst.

Den **Vorschlag** siehst du direkt im Feld **Monatsrate**. Für eine Rechnung über 720 € im Juli bleiben ab Dezember sieben Raten bis einschließlich Juni. Hast du schon 160 € zurückgelegt, trage sie als **Anfangsbestand** ein. Dann schlägt Talerhörnchen 80 € pro Monat vor. Die App rundet auf volle Cent auf. Ist die Rechnung noch diesen Monat fällig, schlägt sie den ganzen Restbetrag vor.

Mit **Rate automatisch anpassen** berücksichtigt Talerhörnchen auch nach dem Speichern den Sparstand und die verbleibende Zeit. Gib für eine feste Rate deinen eigenen Betrag ein. Damit schaltest du die Automatik aus. Setze das Häkchen wieder, um den aktuellen Vorschlag zu übernehmen.

### Monatsfortschritt und Folgeraten

Gib **Zielbetrag**, **Anfangsbestand** und **Zieldatum** ein. Der laufende Zeitraum zählt mit. Bei virtuellen Sparzielen mit monatlichem Gehaltsbudget zählt dafür der Monat, in dem der Zeitraum beginnt. Für 300 € bis zum 31. März schlägt Talerhörnchen ab Dezember drei Raten zu 100 € vor. Der **Tag der Rate** legt den Buchungstag für die Kontoprognose fest.

Öffne ein Sparziel oder eine Rücklage, um die bisherigen Einzahlungen, den offenen Betrag und die Rate für den nächsten Monat zu sehen. Die Vorschau berücksichtigt vorgemerkte virtuelle Raten. Bei separaten Konten zeigt sie, was du brauchst, falls bis Monatsende nichts mehr eingeht. Wenn die nächste Rate ansteht, verteilt die Automatik den tatsächlichen Restbetrag auf die verbleibenden Raten. Für Rücklagen zählt die nächste Fälligkeit. Die Kontoprognose nimmt an, dass du die offene Rate auf dem separaten Konto noch einzahlst. Sie begrenzt die Einzahlungen bis zur Rechnung auf den fehlenden Betrag.

**Rot** markiert gefährdete Sparziele und Rücklagen, wenn die feste Rate bis zum Termin nicht reicht oder die gemeinsamen Sparraten den verfügbaren Betrag im Budgetzeitraum übersteigen. **Berechnung für alle Sparraten** zeigt den Zeitraum, das geplante Einkommen, die Ausgaben einschließlich fälliger Zahlungen, ein mögliches Startminus und die Summe der Raten aller Sparziele, Sparpläne und Rücklagen. Der separat angezeigte Fehlbetrag eines einzelnen Ziels ist darin bereits enthalten. Bei Sparzielen warnt die App auch vor einem verstrichenen Zieldatum. Für den Folgemonat gilt auch hier die Annahme, dass keine weiteren Einzahlungen mehr eingehen. Der Budgetvergleich zieht Wohnen, Fixkosten und Ausgabenlimits vom geplanten Einkommen ab. Ohne gespeicherten Plan oder erkennbares Einkommen entfällt dieser Vergleich. Unter **Sparziel anpassen** oder **Rücklage anpassen** siehst du vor dem Speichern, wie sich ein anderer Zielbetrag oder Termin auf die Raten auswirkt.

### Sparziele und Rücklagen auf einem Sparkonto

Wähle unter **Aufbewahrung** dasselbe erfasste Sparkonto. Bei neuen Sparzielen und Rücklagen ist **Kontozuwachs anteilig anrechnen** vorausgewählt. Bei bestehenden Einträgen kannst du die Option beim Bearbeiten einschalten. Für externe Konten ohne Abruf zählen die manuell erfassten und zugeordneten Einzahlungen.

Ab der Aktivierung zählt für das Konto pro Kalendermonat die Summe der erfassten Eingänge abzüglich der Ausgänge. Auf manuellen Konten zählen auch direkte Änderungen des Saldos. Vorhandenes Guthaben kannst du über den Anfangsbestand aufteilen. Aktualisiere die Kontoumsätze vollständig, denn auch Zinsen und andere Gutschriften fließen in den Zuwachs ein.

Bereits zugeordnete Einzahlungen bleiben beim gewählten Eintrag. Der übrige Zuwachs deckt **zuerst die offenen Monatsraten der Sparziele**, danach die der Rücklagen. Innerhalb jeder Gruppe zählt der Anteil an den offenen Raten. Bleibt danach Geld übrig, verteilt die App es auf beide Gruppen nach den Monatsraten bis zu den jeweiligen Zielbeträgen. Die Aufteilung steht unter **Bewegungen** als **Anteil am Kontozuwachs**. Sie löst keine Überweisung aus.

Sind für ein Fahrrad und eine Kfz-Versicherung jeweils 25 € offen und kommen 40 € hinzu, erhält das Sparziel für das Fahrrad 25 €. Die übrigen 15 € fließen in die Rücklage für die Versicherung.

Bei drei Zielen zu je 100 € und vier Sparmonaten sind zusammen 75 € pro Monat geplant. Steigt der Kontostand im ersten Monat um 60 €, bekommt jedes Ziel 20 € angerechnet. Es fehlen je 5 €. Ohne weitere Einzahlung steigt die automatische Rate für die drei verbleibenden Monate auf je 26,67 €. Bei 75 € Zuwachs sind alle drei Raten erreicht.

Ein Suchbegriff für Sparraten wirkt auf alle passenden Ausgänge, auch rückwirkend. Wähle ihn möglichst eindeutig. Prüfe ältere Einzahlungen, bevor du einen Anfangsbestand angibst. Manuelle Einzahlungen und Entnahmen verändern nur die Zuordnung zum Ziel. Erfasse bereits zugeordnete Buchungen nicht noch einmal als Sparbewegung.

Die Statistik zeigt Einzahlungen abzüglich Entnahmen aus Sparzielen und Sparplänen über 6, 12 oder 36 Monate. Rücklagen für Rechnungen bleiben bei der Sparquote außen vor.

## Tresor und Sicherung

- Die App schreibt Konten, Buchungen, Regeln, eigene Logos, Sparpläne und optional die Anmeldenamen gemeinsam in `/data/konto.vault`. Neue Tresore nutzen Format 2 mit AES-256-GCM als Voreinstellung. Alternativ ist ChaCha20-Poly1305 wählbar. Im Klartext stehen technische Angaben wie Formatversion, Verfahren, Parameter, Zufallswerte und die Angabe, ob eine Schlüsseldatei nötig ist. Die allgemeinen Schalter und der Abrufzeitraum stehen in den Home-Assistant-Optionen.
- Argon2id leitet den Schlüssel aus dem Passwort und gegebenenfalls dem zusätzlichen Geheimnis der Schlüsseldatei ab. Voreingestellt sind 64 MiB mit drei Durchläufen. Du kannst 128 MiB mit drei oder 256 MiB mit vier Durchläufen wählen. Prüfe den freien Arbeitsspeicher auf dem Home-Assistant-Gerät. Die lokale Einschätzung der Passwortstärke im Browser dient zur Orientierung. Es gibt keinen externen Passwortdienst.
- Es gibt einen Tresor und jeweils eine aktive Sitzung. Sperre ihn mit dem Schloss. Nach 15 Minuten ohne Aktivität wird die Sitzung gesperrt. Während der Nutzung sind entschlüsselte Daten im Speicher von App und Browser vorhanden. Verwende einen vertrauenswürdigen Zugang zu Home Assistant über HTTPS.
- **Ohne Passwort oder bei Verlust einer eingerichteten Schlüsseldatei gibt es keine Wiederherstellung.** Sichere die Schlüsseldatei separat vom Tresor. Lade niemals Auszüge, Zugangsdaten, Schlüsseldateien oder Sicherungen bei GitHub hoch.

### Bestehenden Tresor aktualisieren

1. Entsperre den Tresor und öffne **Einstellungen → Tresorsicherheit**. Format 1 aus 0.1 und 0.2 bleibt beim Öffnen und normalen Speichern erhalten. Ein App-Update allein ändert die Verschlüsselung nicht.
2. Lade die **verschlüsselte Sicherung** herunter. Auch nach einer späteren Änderung bleiben alte Sicherungen mit dem damals gültigen Passwort und der damals benötigten Schlüsseldatei lesbar. Ein Wechsel schützt nur die neu geschriebene Datei.
3. Wähle die gewünschten Einstellungen. Du kannst das Passwort beibehalten oder es ändern. Wenn du eine Schlüsseldatei hinzufügst oder ersetzt, erzeugt der Browser 32 zufällige Bytes. Speichere die Datei und wähle genau diesen Download zur Kontrolle erneut aus. Die App hinterlegt keine Kopie der Schlüsseldatei im Tresor.
4. Bestätige mit dem bisherigen Passwort und, falls bereits eingerichtet, der bisherigen Schlüsseldatei. Die App schreibt zuerst eine verschlüsselte temporäre Datei und prüft sie durch erneutes Entschlüsseln. Erst nach bestandener Prüfung ersetzt sie den bisherigen Tresor. Bei erfolgreichem Wechsel endet die Sitzung.
5. Öffne den Tresor erneut und prüfe deine Konten. Ältere App-Versionen können Format 2 nicht öffnen. Erstelle eine neue Sicherung und entscheide, welche früheren Sicherungen samt zugehörigen Zugangsdaten du noch benötigst.

Der Download ist eine Kopie der Tresordatei. Es gibt keinen Importknopf für Sicherungen. Für eine manuelle Wiederherstellung muss die App gestoppt sein. Bewahre die bisherige Datei separat auf. Lege die Sicherung unter dem Dateinamen `konto.vault` im Datenverzeichnis einer kompatiblen Version ab. Lokal ist das `.local`, im App-Container `/data`. Sichere in Home Assistant vor einem Update oder einer Deinstallation zusätzlich die App-Daten.

## FinTS-Abruf

**Der FinTS-Abruf ist vorerst gesperrt.** Talerhörnchen hat noch keine [registrierte FinTS-Produkt-ID](https://www.fints.org/de/hersteller/produktregistrierung). Deshalb entfallen der Schalter und der Abrufzeitraum in Home Assistant. Auch eine frühere Einstellung `fints: true` oder eine eigene Produkt-ID schaltet den Abruf nicht frei.

Bisherige Buchungen bleiben erhalten. Du kannst weiterhin [Umsätze per CSV importieren](#umsätze-per-csv) oder Konten manuell führen. Unter **Einstellungen** kannst du gemerkte Bank-Anmeldenamen entfernen.
