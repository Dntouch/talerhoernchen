# Lokale Ressourcen

| Paket | Verwendete Dateien | Lizenz im Projekt |
| --- | --- | --- |
| [Simple Icons 13.21.0](https://www.npmjs.com/package/simple-icons/v/13.21.0) | 33 einfarbige SVG-Vorlagen für Händlerlogos | [CC0 1.0](static/logos/LICENSE.md) |
| [Lucide Static 0.468.0](https://www.npmjs.com/package/lucide-static/v/0.468.0) | Symbolsammlung `static/icons.svg` | [ISC und MIT](static/lucide-LICENSE.txt) |
| [Inter über Fontsource Variable 5.2.5](https://www.npmjs.com/package/@fontsource-variable/inter/v/5.2.5) | `static/inter.woff2` | [SIL Open Font License 1.1](static/inter-LICENSE.txt) |
| [zxcvbn-ts](https://github.com/zxcvbn-ts/zxcvbn) mit deutschen und allgemeinen Wörterbüchern und fastest-levenshtein | `static/vendor/strength.min.js` | [MIT](static/vendor/strength-LICENSE.txt) |

Markennamen und Logos bezeichnen die jeweiligen Zahlungspartner. Talerhörnchen ist ein unabhängiges Projekt. Die Bibliotheken für den Server sind in [requirements.txt](requirements.txt) aufgeführt.

## Farbige Logos

Die folgenden Vorlagen in `tools/logos/sources` stammen von den Anbietern oder aus den angegebenen Sammlungen. Die CC0-Angabe in der Tabelle gilt ausschließlich für Simple Icons. Die App lädt alle Bilder lokal.

| Datei | Herkunft |
| --- | --- |
| `action.svg` | [Action Nederland B.V., Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Action_Nederland_Logo_2020.svg) |
| `aldinord.svg` | [ALDI Nord, Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Aldi_Nord_201x_logo.svg) |
| `aldisud.svg` | [ALDI SÜD](https://dm.emea.cms.aldi.cx/is/content/aldiprodeu/aldi_sued_logo) |
| `arbeitsagentur.png` | [Bundesagentur für Arbeit](https://web.arbeitsagentur.de/design/dpl/assets/favicons/apple-touch-icon.png), auch für die [Familienkasse](https://www.arbeitsagentur.de/familie-und-kinder) |
| `deutschegiganetz.png` | [Deutsche GigaNetz, Verhaltenskodex im Lobbyregister](https://www.lobbyregister.bundestag.de/media/f9/30/619817/DGN_Code-of-Conduct_Verhaltenskodex_20230216.pdf), Bild aus dem Seitenkopf |
| `dfv.svg` | [Deutsche Familienversicherung](https://www.deutsche-familienversicherung.de/), kompaktes Logo im Seitenkopf |
| `dps.png` | [Dinslakener Parkhaus- und Servicegesellschaft](https://www.dps-parken.com/) |
| `erenja.png` | [Erenja](https://erenja.de/assets/favicon/erenja/apple-touch-icon.png) |
| `ernsting.png` | [Bäckerei und Konditorei Ernsting beim Brüner Gewerbeverein](https://bruener-gewerbeverein.de/blog/mitglieder/baeckerei-und-konditorei-ernsting-2/) |
| `nanunana.svg` | [Nanu-Nana](https://www.nanu-nana.de/), Logo im Seitenkopf |
| `netto.svg` | [Netto Marken-Discount, Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Netto_Marken-Discount_2018_logo.svg), SVG von Marsupilami |
| `picnic.png` | [Picnic](https://picnic.app/de/), eingebettete PNG-Datei aus dem [Mini-Logo](https://d2jxuf8ovdiw8x.cloudfront.net/uploads/sites/24/2021/01/minilogo.svg) |
| `stadtwerkevoerde.png` | [Stadtwerke Voerde](https://stadtwerke-voerde.de/assets/favicon/stadtwerke_voerde/apple-touch-icon.png) |
| `toom.png` | [toom Baumarkt](https://karriere.toom.de/apple-touch-icon.png) |
| `toros.jpg` | [Toros Döner Voerde](https://www.facebook.com/TorosDoener/), Schriftzug aus dem öffentlichen Profilbild |
| `trinkgut.svg` | [trinkgut](https://www.trinkgut.de/media/1c/e7/ec/1687794978/trinkgut-logo.svg) |
| `volksbank.svg` | [Volksbanken Raiffeisenbanken](https://www.vr.de/content/dam/vr/favicons/favicon.svg) |

## Händlerlogos erstellen

Die App verwendet 50 Markenlogos und sieben allgemeine Symbole von Lucide aus `static/logos`. Jede PNG-Datei ist 128 × 128 Pixel groß. Innerhalb des 8 Pixel breiten weißen Randes bleibt das Seitenverhältnis der Vorlage erhalten. Bei Deutsche GigaNetz, dem Dinslakener Parkhaus und Toros zeigt die App den jeweiligen Bild- oder Schriftzug aus der größeren Vorlage.

Die fertigen PNGs liegen im Repository. Für eine Neuerstellung aus den lokalen Vorlagen nutze im Projektverzeichnis Node.js mit Playwright und Chromium. Die Farbauswahl und die Zuordnung der Lucide-Symbole stehen in `tools/logos/palette.cjs`. Mit der Umgebungsvariable `CHROMIUM` kannst du eine vorhandene Browserdatei angeben.

```sh
npm install --no-save --prefix tools/logos playwright@1.66.1
tools/logos/node_modules/.bin/playwright install chromium
node tools/logos/build.cjs
```

## Passwortschätzung

Die Passwortschätzung läuft im Browser. Die gebündelten Dateien sind Teil des Images. Für einen erneuten Build des Moduls mit Node.js stehen Quellcode und festgelegte Paketversionen in `tools/strength` im Repository.

```sh
cd tools/strength
npm ci --ignore-scripts
./node_modules/.bin/esbuild meter.js --bundle --format=esm --minify --outfile=../../talerhoernchen/static/vendor/strength.min.js
```
