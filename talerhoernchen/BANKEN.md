# Banken und Umsatzformate

Talerhörnchen enthält die DKB und zehn weitere Profile für deutsche Privatkonten. Die Auswahl ist keine Marktanteilsrangliste. Alle Tests nutzen erfundene Buchungen und simulierte Bankantworten. Es gab keinen Abruf mit echten Bankzugängen. Ob ein bestimmter Export passt, hängt von den Spalten, der Kontoart und der Version des Onlinebankings ab.

## Was die Profile abdecken

Die CSV-Spalte nennt Beispiele für die lokale Erkennung. Die letzte Spalte führt zu Hinweisen zur Einrichtung der optionalen FinTS-Verbindung. Gleiche CSV-Strukturen werden gemeinsam verarbeitet. Der Import prüft den Aufbau, er kann die Herkunft der Datei nicht bestätigen.

| Bank oder Gruppe | Beispiel für unterstützte CSV-Spalten | FinTS und Quellen |
| --- | --- | --- |
| DKB | Buchungsdatum, Status, Zahler und Empfänger oder älteres gemeinsames Partnerfeld | [DKB](https://www.dkb.de/geschaeftskunden/electronic-banking) mit bevorzugter App-Freigabe 940, sofern angeboten |
| Sparkassen | Auftragskonto, Begünstigter/Zahlungspflichtiger, Betrag, Info | Drei Institute, siehe unten |
| Volks- und Raiffeisenbanken | IBAN Auftragskonto, Name und IBAN des Zahlungsbeteiligten | Eigene BLZ und [Atruvia 1 oder 2](https://www.vb-mittelhessen.de/banking-und-vertraege/banking/banking-firmenkunden/fints-ebics.html) nach Angabe des Instituts |
| ING | Buchung, Auftraggeber/Empfänger, Betrag und zugehörige Währung, auch bei separater Saldowährung | [ING](https://www.ing.de/hilfe/log-in/fints/) |
| Commerzbank | Buchungstag, Auftraggeber/Empfänger, Buchungstext, Betrag | [HBCI mit PIN/TAN freischalten](https://www.commerzbank.de/hilfe/karten-bezahlen/hbci-informationen/) |
| Deutsche Bank | Begünstigter/Auftraggeber, Verwendungszweck, Betrag oder Soll und Haben | [Deutsche Bank](https://www.deutsche-bank.de/pk/konto-und-karte/services/hbci-fints.html) |
| Postbank | Buchungstag, Begünstigter/Auftraggeber, Verwendungszweck, Betrag oder Soll und Haben | [Postbank](https://www.postbank.de/privatkunden/services/fints.html) und [Serverangaben im MSU-Handbuch](https://www.msu.de/downloads/manuals/faq/Einstellungen-Banken-Online-Banking-Mac-PC.pdf#page=200) |
| comdirect | Buchungstag, Buchungstext mit Empfänger oder Auftraggeber, Umsatz in EUR | [comdirect](https://www.comdirect.de/cms/sicherheit-software-banking-fints.html) |
| HypoVereinsbank | Buchungstag, Begünstigter/Absender, Buchungstext, Betrag und Währung | [Serverangaben im MSU-Handbuch](https://www.msu.de/downloads/manuals/faq/Einstellungen-Banken-Online-Banking-Mac-PC.pdf#page=191) |
| Consorsbank | Buchung, Buchungstext, Auftraggeber/Empfänger, Verwendungszweck, Betrag | [Consorsbank](https://www.consorsbank.de/web/Wissen/FAQ/kontokarten/HBCI-Schnittstelle-Konto-und-Zahlungsverkehrsprogramm) |
| BBBank | IBAN Auftragskonto, Name des Zahlungsbeteiligten und Betrag wie im VR-Export | [BBBank](https://www.bbbank.de/privatkunden/girokonto/banking/hbci.html) |

Die Testfälle in [test_banks.py](../tests/test_banks.py) und [test_dkb_csv.py](../tests/test_dkb_csv.py) zeigen die konkret geprüften Varianten. Anhaltspunkte für die Spalten liefern unter anderem die [Beispiele verschiedener Banken bei RechnungsFee](https://github.com/nicolettas-muggelbude/RechnungsFee/blob/main/vorlagen/bank-csv/README.md) und die [comdirect-Community](https://community.comdirect.de/t5/website-apps/ums%C3%A4tze-exportieren-im-csv-format/td-p/3134/highlight/true).

## Vor dem Import

- Wähle eine unveränderte Umsatzliste in Euro mit einem Konto pro Datei. Unterstützt sind UTF-8 und Windows-1252 sowie Semikolon, Komma oder Tabulator als Trennzeichen. Beträge brauchen das deutsche Dezimalformat. Bei einem Komma als Trennzeichen müssen Beträge mit Dezimalkomma in Anführungszeichen stehen.
- Prüfe in der Vorschau die Bank, den Zeitraum, einzelne Buchungen und die Summen. Kontrolliere den aktuellen gebuchten Saldo unabhängig von der Umsatzsumme. Eine mehrdeutige Spalte oder ein ungültiger Betrag kann die ganze Datei zurückweisen.
- Wenn der Import nicht passt, reicht zur Anpassung häufig die Spaltenüberschrift. Bitte nur die Zeile mit den Spaltennamen ohne Kontodaten nennen. Entferne persönliche Angaben auch aus Überschriften. Keine Dateiköpfe, echten Buchungen oder Auszüge teilen.

## Grenzen von FinTS

Für Sparkassen sind [Berlin](https://subsembly.com/download/BankingVEU.Handbuch.pdf#page=43), [Frankfurt am Main](https://www.datev-community.de/t5/Betriebliches-Rechnungswesen/Zahlungsverkehr-und-1822direkt-Frankfurter-Sparkasse/m-p/58878/highlight/true) und [Pforzheim Calw](https://github.com/raphaelm/python-fints/issues/165) hinterlegt. Auch bei anderen Sparkassen lässt sich das CSV-Profil verwenden. Die [Bankenliste der Deutschen Kreditwirtschaft](https://www.fints.org/de/hersteller/bankenliste) ist nicht enthalten.

Einige Serverangaben stammen aus älteren Veröffentlichungen. Prüfe die angezeigte Adresse vor dem Anmelden immer anhand aktueller Informationen deines Instituts. Wenn sie abweicht, brich den Abruf ab. Der Server akzeptiert nur die fest hinterlegten Ziele in [banks.py](banks.py). Er probiert keine alternativen Adressen aus.

Die App nutzt FinTS mit PIN/TAN. Sie unterstützt App-Bestätigungen, manuelle TANs und von der Bibliothek gelieferte PNG- oder JPEG-Challenges. Chipkarten, Schlüsseldateien für den Bankzugang und optische Flickercodes sind nicht implementiert. Die optionale Talerhörnchen-Schlüsseldatei betrifft ausschließlich den lokalen Tresor. Bankseitige Freischaltung, unterstützte Geschäftsvorfälle und verfügbare Umsatzzeiträume können abweichen. CSV funktioniert unabhängig davon.
