# Änderungen

## 0.5.43

- Unter **Einstellungen → Konten → + Konto** kannst du ein **Kreditkonto** mit eigenem Saldo anlegen. Erfasse Gutschriften und Zinsen von Hand oder importiere die Umsätze per CSV. Die Monatsübersicht zeigt die Saldoänderung. Die Restschuld mindert das Nettovermögen. Haushaltskontostand, verfügbares Geld und Kontoprognose bleiben davon unberührt.
- Ordne die Abbuchung auf dem Girokonto einem **Kredit** oder einem **Kreditkonto** zu. Auf Wunsch erkennt die App weitere Raten automatisch. Beim Kreditkonto zählt die Rate einmal im Haushalt. Für die Restschuld gilt der Kontosaldo, damit die Tilgung beim Import nicht doppelt zählt.
- Einzelne **Sparvorschläge** kannst du für einen, drei oder sechs Monate zurückstellen und unter **Sparen → Sparvorschläge → Zurückgestellt** jederzeit wieder aktivieren.

## 0.5.42

- Der **Monatsrückblick** in der Übersicht zeigt dir, wie viel auf den Haushaltskonten geblieben ist und wie viel du auf Sparkonten überwiesen hast. Mit dem **Sicherheitspuffer** legst du fest, welcher Betrag auf den Haushaltskonten bleiben soll. Vor dem Speichern siehst du die Auswirkung auf dein Tagesbudget.
- Bei regelmäßigen Abbuchungen weist Talerhörnchen auf **Preiserhöhungen und Preissenkungen** ab 0,50 € hin. Vergleiche die Buchungen und die mögliche Veränderung pro Jahr. Du entscheidest, ob du die neue Rate bestätigst.
- Unter **Fixkosten** kannst du **Kündigungserinnerungen** mit Vorlauf einrichten. Über die Kalenderdatei oder den [lokalen Blueprint für Home Assistant](DOCS.md#in-den-home-assistant-kalender-eintragen) übernimmst du Termine auf Wunsch in deinen Kalender. Talerhörnchen braucht dafür keine Administratorrechte.
- **Sparvorschläge** in der Übersicht und unter **Sparen** zeigen dir regelmäßige Ausgaben, gestiegene Alltagskosten und wiederkehrendes Restbudget.
- 32 neue Händlerlogos und zusätzliche Erkennungsregeln helfen dir, auch gekürzte Buchungstexte zuzuordnen.

## 0.5.41

- Der **Kontoabgleich** behält den letzten datierten Banksaldo aus älteren Tresoren auch bei manuellen Buchungen oder beim CSV-Import mit **Bisherigen Saldo behalten**. Hat sich der Kontostand seit dem letzten Abgleich geändert, zeigt die App an, dass ein neuer Saldo nötig ist.
- In der **CSV-Vorschau** siehst du die jüngste offene Differenz direkt. Frühere Abweichungen kannst du aufklappen, auch wenn der letzte Zeitraum bereits stimmt. Die [Anleitung zum Kontoabgleich](DOCS.md#automatischer-kontoabgleich) erklärt die Berechnung und wie du fehlende Buchungen nachträgst.

## 0.5.40

- In der **Übersicht** endet der Monatsplan direkt unter dem letzten Eintrag. Auch bei einer langen Liste geplanter Kontobewegungen behalten Monatsplan und Alltagsbudget jeweils ihre eigene Höhe.
- Der **Kontoabgleich** vergleicht die Buchungen zwischen zwei Stichtagen mit der Veränderung des Kontostands. Die CSV-Vorschau zeigt mögliche Differenzen vor dem Import. Unter **Kontostand** kannst du offene Differenzen und die zugehörigen Buchungen prüfen. Die App erstellt keine automatische Ausgleichsbuchung.

## 0.5.39

- Im **Alltagsbudget** stehen die Kategorien wieder direkt untereinander. Auch wenn der Monatsplan oder die Liste der geplanten Kontobewegungen länger ist, bleiben die Abstände kompakt. Die Budgetberechnung bleibt unverändert.
- Der [Vergleich mit YNAB, Zerosum und Actual Budget](../docs/vergleich.md) geht ausführlicher auf die Kontoprognose, die Kreditverwaltung und den Kontoabgleich ein.

## 0.5.38

- Blättere in der **Übersicht** vor oder wähle in der **Kontoprognose** die Option **Nächster Zeitraum**. Für vollständige Budgetzeiträume innerhalb der nächsten 365 Tage siehst du den prognostizierten Startsaldo, den niedrigsten Tagesendstand und den Betrag nach Reservierungen.
- Budget und Schätzung laufen mit ihrem jeweiligen Stand vom Vortag weiter. Die Tagesdetails, Einzelkonten und geplanten Kontobewegungen zeigen nur die ausgewählten Tage. Ein Hinweis macht auf unbestätigtes Gehalt aufmerksam, das in der Prognose fehlt.
- Die Vorschau berücksichtigt fällige Zahlungen im jeweiligen Kategorienlimit und zeigt die erwarteten Sparraten. Virtuelle Reservierungen bleiben von Überweisungen auf separate Sparkonten getrennt.

## 0.5.37

- Die **Kontoprognose** zeigt mit einer violetten Linie, wie viel nach virtuellen Reservierungen und bereits für den Folgemonat zurückgelegtem Gehalt bleibt. Über **Nach Reservierungen** kannst du die Linie in der Übersicht und der Kontoprognose ein- und ausblenden.
- Wähle einen Tag aus, um den prognostizierten Kontostand, die einzelnen Abzüge und den verfügbaren Betrag zu sehen. Wenn die Reservierungen den Kontostand übersteigen, zeigt die violette Linie den Fehlbetrag. Die rote Kontowarnung richtet sich weiterhin nach dem erwarteten Kontostand.

## 0.5.36

- Unter **Fixkosten** kannst du nach Namen, Kategorien, Buchungstexten und Notizen suchen und nach Frequenz filtern. Die Liste zeigt gebuchte und offene Termine im laufenden Budgetzeitraum getrennt an.
- Bestätigte Serien kannst du sofort oder zu einem Datum beenden. Am gewählten Tag fällige Zahlungen zählen noch mit. Danach verschwindet die Serie aus der Liste. Über einen früheren Umsatz kannst du das Ende ändern oder aufheben.
- Die **Sparplanung** berücksichtigt die Fälligkeiten im Budgetzeitraum und ein mögliches Minus zu Beginn. Bei einem gespeicherten Budget mit monatlichem Gehalt wird jede virtuelle Rate einmal je Gehaltszeitraum reserviert, auch über einen Monatswechsel hinweg.
- Unter **Berechnung für alle Sparraten** siehst du, wie sich ein Fehlbetrag aus dem geplanten Einkommen, den Ausgaben, einem möglichen Startminus und allen Sparraten ergibt.

## 0.5.35

- Die **Budgetplanung** zählt bei bestätigten wöchentlichen und monatlichen Zahlungen jeden Termin im Budgetzeitraum, auch bei manueller Zuordnung. Fallen zwischen zwei Gehaltseingängen zwei Monatsraten an, sind beide eingeplant. Eine passende Buchung ersetzt den offenen Termin.
- Das **Alltagsbudget** zeigt pro Kategorie, wie viel bereits gebucht, für offene Zahlungen reserviert und noch frei ist. Bei genau 0 € Rest entfällt die rote Warnung. Auch beim Durchrechnen eines Kaufs und beim Verschieben von Budget zählen die Reservierungen mit.
- Beim **unverplanten Einkommen** berücksichtigt die App zuerst ein Minus auf den Haushaltskonten zu Beginn des Zeitraums. Unter **Budget** siehst du, ob der Startsaldo am Vortag erfasst wurde, aus Buchungen zurückgerechnet werden konnte oder unbekannt ist. Die Kontoprognose rechnet weiter ab dem aktuellen Saldo.

## 0.5.34

- Die **Kontoprognose** zeigt mit der durchgezogenen Linie, wie viel auf dem Konto bleibt, wenn du dein Restbudget ausschöpfst. Die blau gestrichelte Linie zeigt die Schätzung anhand deiner bisherigen Ausgaben und Monatslimits. Du siehst auch, wenn nur die Schätzung ins Minus rutscht.
- Tippe auf **Variable Ausgaben**, um Budget und Schätzung je Kategorie für den gewählten Zeitraum oder einen einzelnen Tag zu vergleichen. Die Details zeigen offene Zahlungen, größere Käufe, die laufende Anpassung und die Vergleichswerte aus früheren Jahren.
- Der **Rücktest der Alltagsausgaben** vergleicht die Schätzung auch mit dem Median der drei vorherigen Monate und dem gleichen Monat im Vorjahr. Bei den Szenarien siehst du, wie oft die Ausgaben höher oder der Kontostand niedriger als geschätzt war. Die App misst die Abweichungen beider Linien getrennt, sobald passende Kontostände vorliegen.
- Das **Alltagsbudget** zeigt die Rechnung vom geplanten Budget bis zum verfügbaren Betrag. Offene Zahlungen sind im Rest je Kategorie bereits abgezogen und einzeln aufrufbar. Wenn das Konto weniger deckt, siehst du die Differenz als eigenen Abzug.

## 0.5.33

- Die **Kontoprognose** vergleicht die Kategorieprognosen mit der Kurzfristprognose über die letzten 3, 6 und 12 Monate. Die genauere Methode bekommt mehr Gewicht. Liegen beide wiederholt zu hoch oder zu niedrig, korrigiert die App die Schätzung der laufenden Ausgaben um bis zu 8 %.
- Regelmäßige größere Käufe erhalten einen voraussichtlichen Termin. Für unregelmäßige Anschaffungen schätzt die App einen Monatsdurchschnitt. Einzelne außergewöhnlich hohe Ausgaben bleiben aus der Hochrechnung heraus.
- Ab sieben abgeschlossenen Tagen kann die App die laufenden Ausgaben für den Restmonat um bis zu 15 % anpassen. Sie berücksichtigt dabei typische Einkaufstage, Gehaltstermine und Tankabstände.
- Im **Rücktest der Alltagsausgaben** kannst du jeden Monat öffnen. Dort siehst du die Gewichtung und die Abweichungen je Kategorie, beginnend mit der größten.
- Beim ersten Öffnen nach dem Update berechnet die App den Lernstand aus deinen vorhandenen Buchungen einmal neu. Anschließend verwendet sie die gespeicherten Ergebnisse im verschlüsselten Tresor weiter.

## 0.5.32

- Die **Kontoprognose** speichert Monatstests, Kategoriegewichte und Prognosefehler im verschlüsselten Tresor. Beim ersten Öffnen nach dem Update baut die App den Lernstand aus den vorhandenen Buchungen auf. Danach verwendet sie ihn auch nach einem Neustart weiter.
- Neue Buchungen fließen ab dem Folgetag in die Schätzung ein. Nach einem Monatswechsel ergänzt die App den nächsten Rücktest. Bei nachträglichen Buchungen, Korrekturen und geänderten Zuordnungen berechnet sie die betroffenen Tests automatisch neu.
- Eine CSV-Vorschau lässt den gespeicherten Lernstand unverändert. Erst beim Bestätigen speichert die App den neuen Stand zusammen mit den importierten Buchungen.

## 0.5.31

- Die **Kontoprognose** startet mit deinem Monatsplan und wertet bis zu 36 Monate Buchungen aus. Importierte Umsätze zählen sofort. Ganze Monate ohne Haushaltsbuchungen werden als Lücken angezeigt und übersprungen.
- Im **Rücktest der Alltagsausgaben** siehst du, wie genau die Schätzungen für vergangene Monate waren. Je Kategorie passt die App die Gewichtung von kurzen und langen Zeiträumen, Trends und Vorjahresmonaten an die bisherigen Fehler an.
- Die Prognose berücksichtigt typische Einkaufstage, Ausgaben nach dem Gehalt und Tankabstände, wenn sie sich im Rücktest bewähren. Große Anschaffungen, die sich im selben Kalendermonat verschiedener Jahre wiederholen, können gezielt in die Schätzung einfließen.
- Die drei Szenarien nutzen bei genügend Vergleichen die gemessenen Abweichungen für 7, 30 und 90 Tage. Vergleiche mit erfassten Kontoständen haben Vorrang. Die App verteilt Monatsbeträge centgenau auf die Tage.

## 0.5.30

- Unter **Budget → Restbudget** bleibt übriges Geld standardmäßig frei auf dem Konto. Je Kategorie kannst du es auch übertragen, einer anderen Kategorie zuweisen oder virtuell sparen. Einmalige Verschiebungen gelten nur für den laufenden Zeitraum.
- Mit **Kauf durchrechnen** siehst du vorab, wie sich eine Ausgabe auf Kontostand, Kategorienlimit, Tagesbudget und Prognose auswirkt. Bei mehreren Haushaltskonten zeigt die **Kontoprognose** auch den Tiefstand je Konto.
- Die Prognose kombiniert den Monatsplan mit bis zu 90 Tagen Buchungshistorie und zeigt drei Szenarien. Du kannst Sonderausgaben aus der Schätzung ausnehmen und frühere Prognosen mit den tatsächlichen Kontoständen vergleichen.
- Unter **Kontostand → Vermögen & Kredite** siehst du den Verlauf des Nettovermögens. Ordne Abbuchungen einem Kredit zu und prüfe Zinsen, Tilgung und Restschuld. Kartenkäufe zählen am Kauftag, die zugeordnete Abrechnung als Umbuchung.
- Unter **Umsätze** kannst du Einkäufe auf mehrere Kategorien aufteilen und eigene Auswertungen nach Zeitraum und Kategorie speichern.
- Anleitung, Bildschirmbilder und der Vergleich mit YNAB, Zerosum und Actual Budget wurden aktualisiert.

## 0.5.29

- Der **FinTS-Abruf** ist vorerst gesperrt, weil Talerhörnchen noch keine eigene Produkt-ID hat. Der Schalter und der Abrufzeitraum entfallen in Home Assistant. Auch eine frühere Aktivierung bleibt wirkungslos.
- Vorhandene Buchungen bleiben erhalten. Du kannst weiterhin Umsätze per CSV importieren und Konten manuell führen.

## 0.5.28

- Sobald du auf **Entsperren** tippst oder die Eingabetaste drückst, zeigt der Button einen Ladekreis und **Tresor wird geöffnet …**. Die Anzeige bleibt sichtbar, bis die Übersicht erscheint. Währenddessen kannst du die Anfrage nicht doppelt absenden.
- Auch beim Erstellen des Tresors und beim Bestätigen eines Passkeys siehst du den aktuellen Schritt. Bei einem falschen Passwort oder einem abgebrochenen Passkey-Versuch kannst du es erneut versuchen.

## 0.5.27

- Überfällige Beiträge bleiben im Monatsplan des Zeitraums, in dem sie fällig waren. Sie erhöhen das neue Budget auch dann nicht, wenn die Abbuchung beim Monatswechsel oder Gehaltseingang noch fehlt.
- Die **Kontoprognose** zeigt das ursprüngliche Fälligkeitsdatum. Offene Beträge mindern das verfügbare Geld weiterhin genau einmal. Erkennt die App eine verspätete Abbuchung, zählt sie unter **Plan & Ist** am tatsächlichen Buchungstag.

## 0.5.26

- Nach dem ersten gespeicherten Monatsplan übernimmt die App das Budget zu Beginn jedes neuen Zeitraums automatisch. **Plan & Ist** berücksichtigt den neuen Plan samt Sparraten. Über **Budget anpassen** kannst du ihn jederzeit ändern. Bereits gespeicherte Pläne bleiben erhalten.
- Bei Gehaltszeiträumen zählt der tatsächliche Gehaltseingang. Ist der Tresor gesperrt, holt die App die Übernahme beim nächsten Öffnen nach. Die Automatik beginnt mit dem laufenden Zeitraum und lässt frühere Lücken unverändert.
- Im Monatsplan bleiben Beträge und Eurozeichen auch bei langen Empfängernamen in einer Zeile.

## 0.5.25

- Im **Monatsplan** bearbeitest du rechts das Gesamtbudget der jeweiligen Kategorie. Fällige Zahlungen wie Kfz-Versicherungen sind bereits enthalten und zählen auch beim erneuten Speichern nur einmal.
- Bei **Regelmäßig** startet der neue Entwurf mit der Summe der zugeordneten Zahlungen. Tippe auf die Kategorie, um die einzelnen Beträge zu prüfen und die berechnete Summe wieder einzusetzen. Eigene Beträge bleiben für den gespeicherten Monat erhalten.
- Liegt dein Budget unter den fälligen Zahlungen, siehst du die Differenz. Die Kontoprognose berücksichtigt die vollen Abbuchungen. **Plan & Ist** zeigt nach der Buchung den Anteil über dem Budget.

## 0.5.24

- **Monatsplan → Plan & Ist** vergleicht Gesamtbudget, Ausgaben und einzelne Kategorien über sechs oder zwölf Zeiträume. Tippe auf einen Balken und eine Kategorie, um die zugehörigen Buchungen zu sehen.
- Bei einer Überschreitung zeigt die App, welcher Anteil der letzten Buchungen über dem Budget lag. Sind drei vergleichbare Zeiträume vorhanden, siehst du auch, bei welchem Händler die Einzelkäufe am stärksten gestiegen sind.
- Der Monatsplan kennzeichnet übernommene Grundbeträge als Entwurf. Mit **Budget übernehmen** speicherst du den Monat separat einschließlich der geplanten Sparraten. Bestätigte Quartals- und Jahresbeiträge zählen nur im fälligen Zeitraum. Für Monate ohne eigenen Plan zeigt die Statistik die Ist-Werte ohne Abweichung.

## 0.5.23

- 131 neue Händlerlogos erweitern die lokale Sammlung auf 400 individuelle Motive. Talerhörnchen erkennt weitere Filialen, abgekürzte Buchungstexte und Händler hinter PayPal. Auch frühere Buchungen erhalten die Logos ohne erneuten Import.
- Unter **Einstellungen → Händler & Zuordnungsregeln → Ohne Logo → Export** kannst du fehlende Firmen auswählen, Schreibweisen prüfen und Hinweise wie Marke oder Ort ergänzen. Die App erstellt eine lokale Textdatei. Prüfe sie vor dem Teilen auf private Angaben.
- Meldet die GitHub Container Registry beim ersten Upload einen unbekannten Blob, versucht der Build den Upload nach 20 Sekunden einmal erneut.

## 0.5.22

- Bei **Auto** rechnet Talerhörnchen bestätigte wöchentliche und monatliche Fixkosten zum Grundbetrag des passenden Kategorienlimits hinzu. Das gilt auch für eigene Kategorien. Manuelle Zuordnungen bleiben erhalten. Ohne passendes Limit bleibt die Zahlung bei den Fixkosten.
- Der **Monatsplan** zeigt die einzelnen Zahlungen mit Datum, Betrag und Buchungsstatus. Für einen Wochenbeitrag von 10 € kommen bei vier Terminen 40 € und bei fünf Terminen 50 € hinzu. Auch bei Gehaltszeiträumen über den Monatswechsel zählt jeder Termin einmal.
- Die Berechnung berücksichtigt bereits eingeplante Fixkosten und offene Abbuchungen beim verfügbaren Alltagsbudget, in der Kontoprognose und beim virtuellen Sparen. Unter **Budget** kannst du den Grundbetrag weiterhin separat bearbeiten.

## 0.5.21

- Talerhörnchen legt die Monatsraten für virtuelle Sparpläne, Sparziele und Rücklagen automatisch im Haushaltsbudget zurück. Bei bestehenden Einträgen beginnt die Automatik beim ersten Öffnen nach dem Update. Bereits zugeordnete Einzahlungen zählen mit. Der Kontostand bleibt unverändert.
- Reicht das gespeicherte Budget nur für einen Teil der virtuellen Raten, haben Sparziele und Sparpläne Vorrang vor Rücklagen. Unter **Bewegungen** siehst du, wie viel Talerhörnchen zurückgelegt hat.
- Bestätigte vierteljährliche, halbjährliche und jährliche Zahlungen erhöhen das passende Kategorienlimit oder die Fixkosten im fälligen Budgetzeitraum. Der reguläre Monatsbetrag bleibt gespeichert. Die tatsächliche Abbuchung ersetzt den offenen Posten. Rechnungen mit verknüpfter Rücklage zählen nur einmal.

## 0.5.20

- Der **Monatsplan** zeigt in der **Übersicht** und unter **Budget** jeden Sparplan, jedes Sparziel und jede Rücklage mit Namen und Monatsrate. Nach dem Speichern aktualisiert sich der Plan automatisch. Jede Rate zählt einmal, auch wenn sie schon eingezahlt wurde.
- Rücklagen zeigen wie Sparziele den Monatsfortschritt, die voraussichtliche Folgerate und Warnungen bei fehlender Deckung. Die Kontoprognose begrenzt die Einzahlungen bis zur nächsten Rechnung auf den noch fehlenden Betrag.
- Auf einem gemeinsamen Sparkonto deckt der noch nicht zugeordnete Zuwachs zuerst die offenen Monatsraten der Sparziele und danach die der Rücklagen. Für bestehende Rücklagen kannst du **Kontozuwachs anteilig anrechnen** beim Bearbeiten aktivieren.

## 0.5.19

- Unter **Tresor öffnen** entfällt das Feld für den Benutzernamen. Das **Tresorpasswort** lässt sich weiterhin automatisch ausfüllen. Eine eingerichtete Schlüsseldatei brauchst du wie bisher.
- Die Anleitung für Bitwarden auf Android erklärt, wie du den Eintrag für Talerhörnchen ohne Benutzernamen einrichtest und bei fehlenden Vorschlägen die HTTPS-Verbindung prüfst.

## 0.5.18

- Unter **Tresor öffnen** sind **Benutzername (optional)** und **Tresorpasswort** von Anfang an sichtbar und leer. So können Passwortmanager auch Einträge mit einem anderen Benutzernamen als „Talerhörnchen“ ausfüllen. Talerhörnchen sendet den Benutzernamen beim Entsperren nicht an den Server.
- Automatisch ausgefüllte Felder bleiben beim Laden der App erhalten. Eine eingerichtete Schlüsseldatei brauchst du weiterhin zum Entsperren.

## 0.5.17

- Unter **Tresor öffnen → Passwortmanager verwenden** kannst du den Eintrag für Talerhörnchen auswählen, wenn dein Handy am Passwortfeld keine Vorschläge anzeigt. Die Ansicht braucht auf kleinen Displays weniger Platz.
- In kompatiblen Browsern mit HTTPS und WebAuthn-PRF kannst du unter **Einstellungen → Tresorsicherheit** einen Passkey für diesen Browser einrichten und entfernen. Die eingebetteten Home-Assistant-Apps für Android und iOS unterstützen diese Funktion derzeit nur eingeschränkt.
- Das Tresorformat bleibt unverändert. Bewahre dein Passwort weiterhin auf. Eine eingerichtete Schlüsseldatei brauchst du auch beim Entsperren per Passkey. Nach einer Neuverschlüsselung musst du den Passkey neu verknüpfen.
- Die Zeilen für Sparziele in der Übersicht behalten ihre Höhe, wenn die Karte zusätzlichen Platz hat.

## 0.5.16

- Home Assistant lädt für `amd64` und `aarch64` ein vorgefertigtes Image. Bei einer Installation über dasselbe Repository genügt das normale Update. Der Tresor und die App-Einstellungen bleiben erhalten.
- Die ersten Images enthalten keine gemeinsame FinTS-Produkt-ID. Für den optionalen Abruf kannst du weiterhin eine eigene ID eingeben. FinTS bleibt ab Werk ausgeschaltet.
- Sparziele mit Zieldatum zeigen die offene Rate und den voraussichtlichen Bedarf im Folgemonat. Nach ausgefallenen oder zusätzlichen Einzahlungen passt sich die automatische Rate an. Bei gefährdeten Zielen kannst du Änderungen an Betrag und Termin vorab prüfen.
- Mehrere Sparziele können sich ein Sparkonto teilen. Auf Wunsch verteilt die App dessen monatlichen Zuwachs anteilig und berücksichtigt bereits zugeordnete Einzahlungen.

## 0.5.15

- Nach dem Update gleicht die App frühere Zuordnungen wöchentlicher und monatlicher Zahlungen einmalig mit dem aktiven Monatsplan ab. Erkennbare fehlende Beträge verschiebt sie automatisch. Alle übrigen Planbeträge bleiben gleich.
- Unter **Übersicht → Frühere Zuordnungen prüfen** kannst du unklare Fälle einzeln auswählen. Sie bleiben zunächst abgewählt, damit du bereits berücksichtigte Beträge nicht doppelt übernimmst. Automatische Verschiebungen kannst du dort auch rückgängig machen.
- Die App speichert den Abgleich zusammen mit dem Monatsplan im Tresor. Auch nach einem Neustart wird der Abgleich kein zweites Mal ausgeführt.

## 0.5.14

- Wenn du eine wöchentliche oder monatliche Zahlung einem anderen Budgetposten zuordnest, verschiebt **Zuordnung speichern** den Monatsbetrag automatisch. Das gilt auch für mehrere Serien einer Kategorie. Alle übrigen Planbeträge und der freie Puffer bleiben gleich.
- Die Vorschau zeigt den Betrag und den Budgetmonat, ab dem die Änderung gilt. Reicht der bisherige Planbetrag nicht aus, weist die App darauf hin und überträgt höchstens den verfügbaren Betrag.
- Auch ein offener Budgetentwurf wird angepasst. Deine übrigen Eingaben bleiben erhalten. **Budget übernehmen** speichert den Entwurf, ohne den Monatsbetrag erneut zu verschieben.

## 0.5.13

- Unter **Kategorien zuordnen** kannst du wöchentliche und monatliche Zahlungen einem Monatslimit wie **Mobilität** zuweisen. Über den Stift kannst du auch einzelne Serien verschieben. Bestätigte Zahlungstermine bleiben erhalten und zählen in der Kontoprognose nur einmal.
- Mit **Verwendungszweck enthält** kannst du bei demselben Zahlungspartner verschiedene Verträge für Kategorien und Notizen unterscheiden. Vor dem Speichern kannst du passende Buchungen prüfen. Die Erkennung regelmäßiger Zahlungen berücksichtigt die Textbedingung der Kategorieregel.
- Tippe in der **Kontoprognose** auf die Kurve oder ein Datum, um Kontostand, Restbudget und geplante Buchungen für diesen Tag zu sehen. Mit den Pfeilen wechselst du zwischen den Tagen. Das Restbudget folgt dem jeweiligen Ausgabenzeitraum.

## 0.5.12

- Die **Kontoprognose** markiert den ersten Tag mit negativem Kontostand. Unter 0 € verläuft die Kurve rot. Sobald sich der Saldo erholt und 0 € erreicht, wird sie wieder grün. In den Details siehst du den vorherigen Saldo und die erwarteten Zahlungen und Ausgaben am ersten Minustag.
- Eine **orange gestrichelte Linie** zeigt, wann die variablen Ausgaben voraussichtlich das Alltagsbudget überschreiten. Der Restbetrag bezieht sich auf den laufenden Ausgabenzeitraum und steht getrennt vom Kontostand und vom freien Puffer im Monatsplan.

## 0.5.11

- Die **Kontoprognose** in der Übersicht zeigt den erwarteten Saldo am Ende des gewählten Ausgabenzeitraums. Bei einem Gehaltszeitraum ist das der Tag vor dem nächsten Zahltag. Steht ein fälliges Gehalt noch aus, bleibt der Puffervergleich bis zur Buchung offen.
- Beim Vergleich mit dem **freien Puffer** zählt das Gehalt für den laufenden Zeitraum sofort mit. Die App zieht es auch vor dem Monatswechsel kein zweites Mal ab. Bei **Vom 1. bis zum 1.** zählen auch späte Gehälter zum Eingangsmonat.
- In den Prognosedetails siehst du den freien Puffer des aktiven Monatsplans als Betrag und kannst zwischen **Zeitraumende** und **Monatsende** wechseln.
- Im **Alltagsbudget** zeigen die Farben, wie viel vom Kategorienlimit übrig ist. Über 20 % bleibt der Balken grün, bei höchstens 20 % wird er orange. Ist das Limit erreicht oder überschritten, erhält der leere Balken einen roten Rand.

## 0.5.10

- **Monatsbudget** und **Alltagsbudget** folgen dem gewählten Ausgabenzeitraum. Beim Hauptgehalt beginnt der neue Zeitraum am tatsächlichen Buchungstag. Die bisherigen Ausgaben bleiben über den Monatswechsel hinweg angerechnet.
- Bei mehreren Gehältern verteilt **Jeweils nächstes Gehalt** die Kategorienlimits anteilig nach Kalendertagen. Die gespeicherten Monatsbeträge bleiben erhalten. Im Budget siehst du, wie viel du bereits ausgegeben hast und um welchen Betrag du gegebenenfalls über dem Limit liegst.
- Unter **Umsätze → Ausgabenzeitraum** findest du alle Buchungen vom Beginn des laufenden Zeitraums bis einschließlich heute. Über die Pfeile in der Übersicht und im Budget kannst du auch frühere Zeiträume prüfen.
- Die Übersicht zeigt unter **Frei verfügbar**, welche Fixkosten und Sparbeträge bereits abgezogen und welche erwarteten Eingänge eingerechnet sind. Das Alltagsbudget berücksichtigt zusätzlich die Kategorienlimits.

## 0.5.9

- Bei mehreren Gehältern bestimmt automatisch das höchste regelmäßige Monatsgehalt den Zeitraum. Weitere Gehälter und Kindergeld zählen am erwarteten Zahlungstag. Bereits gebuchte Eingänge sind im Kontostand enthalten und zählen nur einmal.
- Unter **Einstellungen → Zeitraum für Ausgaben** oder direkt in der Übersicht über **Zeitraum ändern** kannst du auch ein bestimmtes Gehalt, den jeweils nächsten Gehaltseingang oder den Kalendermonat wählen. Die App speichert die Auswahl für deinen Haushalt.
- Mit **Vom 1. bis zum 1.** zählen alle erwarteten Eingänge bis einschließlich Monatsende, auch ein spätes Gehalt. Diese Option funktioniert auch ohne Gehaltsserie. Der separate Monatsplan bleibt unverändert.

## 0.5.8

- **Bis zum nächsten Gehalt** zeigt in der Übersicht, wie viel du insgesamt, heute und pro Tag ausgeben kannst. Die Rechnung berücksichtigt auch über den Monatswechsel hinweg Kindergeld, regelmäßige Abbuchungen, offene Sparraten und virtuell reserviertes Geld.
- Talerhörnchen schätzt den Zahltag je Arbeitgeber aus bisherigen Gehaltseingängen. Bei einem erkennbaren Muster berücksichtigt die App vorgezogene Zahlungen vor dem Wochenende. Sobald das Gehalt gebucht ist, beginnt der neue Zeitraum.
- Tippe auf den Betrag, um die einzelnen Zahlungen und automatisch erkannten Wiederholungen zu prüfen. Droht vor dem nächsten Eingang ein Engpass, siehst du Datum und Fehlbetrag. Die bisherige Monatsrechnung findest du unter **Alltag im Monatsplan**.

## 0.5.7

- Unter **Umsätze → Zeitraum** kannst du den ersten und letzten Buchungstag frei wählen oder eine Grenze offenlassen. Die Liste zeigt sofort alle passenden Buchungen mit Anzahl und Summe.
- Bei Rücklagen siehst du die vorgeschlagene **Monatsrate** schon beim Eingeben. Mit **Rate automatisch anpassen** berücksichtigt Talerhörnchen auch später den Sparstand und die Zeit bis zur Fälligkeit. Du kannst auch eine feste Rate eintragen.
- Unter **Händler & Zuordnungsregeln → Ohne Logo** findest du zuerst die Händler mit den meisten Buchungen ohne eigenes Logo. Mit **Erkannter Händler ist** kannst du zum Beispiel einem einzelnen Shop hinter PayPal ein Logo zuweisen. Zur Auswahl stehen 130 neue Motive.
- Aufklappbare Hilfetexte im Tresor erklären die Auswahl der Verschlüsselung, die Einstellungen für Argon2id und den Umgang mit der Schlüsseldatei.

## 0.5.6

- Mit **Bei neuen Umsätzen warnen** kannst du Zahlungspartner, Händlergruppen, Gegenkonten oder Textstellen im Verwendungszweck beobachten. Bei neuen Treffern zeigt die App nach dem CSV-Import, dem FinTS-Abruf oder der manuellen Eingabe eine Warnung pro Buchung an.
- Über die **Glocke** öffnest du die Beobachtungsliste und markierst Warnungen als geprüft. Unter **Umsätze** kannst du nach beobachteten Buchungen oder offenen Warnungen filtern.
- Bei PayPal-Zahlungen zeigt Talerhörnchen den Händler an, wenn er aus dem Buchungstext hervorgeht. Eigene Händlernamen und ausdrücklich gewählte Logos haben Vorrang. Die erweiterten Händlerlogos und Symbole erscheinen auch bei früheren Buchungen ohne erneuten Import.

## 0.5.5

- Liegt dein üblicher Zahltag am 25. oder später, reserviert Talerhörnchen das reguläre Gehalt automatisch für den Folgemonat. Unter **Einnahmen** kannst du den Budgetmonat je Arbeitgeber selbst festlegen.
- Im **Monatsplan** kannst du die einzelnen Fixkosten prüfen und wiederkehrende Zahlungen einem anderen Posten zuordnen. Unter **Budget → Kategorien zuordnen** legst du für Einzelbuchungen und regelmäßige Zahlungen getrennt fest, wo sie ins Budget einfließen.
- Unter **Umsätze** kannst du Notizen erfassen, durchsuchen und nach Buchungen mit oder ohne Notiz filtern. Für Kategorie und Notiz wählst du unabhängig voneinander, ob sie auch für andere Buchungen gelten. Manuelle Angaben bleiben beim erneuten CSV-Import derselben Buchungen erhalten.
- Talerhörnchen erkennt weitere Händler und zeigt die neuen, lokal gespeicherten Logos auch bei früheren Buchungen an.

## 0.5.4

- Findet Talerhörnchen in Home Assistant einen vorhandenen Tresor, erscheint beim Start direkt **Tresor öffnen**. Das gilt auch nach einem Update, wenn der Demomodus in der Konfiguration wieder eingeschaltet ist.
- Passwort und gegebenenfalls Schlüsseldatei bleiben erforderlich. Die App ändert weder den Tresor noch die Einstellungen. Für FinTS muss der Demomodus in der Konfiguration ausdrücklich ausgeschaltet sein.

## 0.5.3

- Wenn nach einem CSV-Import beim Entsperren „Bitte die Eingaben prüfen“ erschien, konnte eine Buchung über 0,00 € die Übersicht blockieren. Aktualisiere die bestehende App und öffne den Tresor wie gewohnt. Beide Importe bleiben erhalten. Ein erneuter Import ist dafür nicht nötig.
- Vor dem Speichern eines CSV-Imports berechnet die App die Übersicht mit den neuen Buchungen. Scheitert die Auswertung, bleibt der bisherige Tresor unverändert.
- Wenn die Übersicht nach erfolgreichem Entsperren nicht lädt, kannst du sie erneut laden, eine verschlüsselte Sicherung herunterladen oder den Tresor wieder sperren.

## 0.5.2

- **Umsätze** öffnet nach dem CSV-Import alle Monate und zeigt den tatsächlichen Buchungszeitraum samt Jahr. Bei einem leeren Monat führt ein Klick zu Treffern in anderen Monaten. Die Importvorschau weist auf ältere Dateien hin.
- **Gehalt** ist als eigener Filter verfügbar. Fehlt eine laufende Gehaltsserie, zeigt **Einnahmen** das letzte erkannte Gehalt mit einem Link zu den Buchungen. Für neue CSV-Umsätze werden auch eindeutige Gehaltshinweise in separaten Bankspalten ausgewertet.
- Umsatzzeilen mit 0,00 € bleiben sichtbar und blockieren die Budgetauswertung nicht mehr.

## 0.5.1

- In der Seitenleiste von Home Assistant zeigt Talerhörnchen jetzt eine Hand mit einer Münze (`mdi:hand-coin-outline`). Das Eichhörnchen bleibt das App-Symbol.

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
