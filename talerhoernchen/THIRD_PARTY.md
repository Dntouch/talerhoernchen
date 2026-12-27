# Lokale Ressourcen

| Paket | Verwendete Dateien | Lizenz im Projekt |
| --- | --- | --- |
| [Simple Icons 13.21.0](https://www.npmjs.com/package/simple-icons/v/13.21.0) | 35 SVG-Symbole in `static/logos` | [CC0 1.0](static/logos/LICENSE.md) |
| [Lucide Static 0.468.0](https://www.npmjs.com/package/lucide-static/v/0.468.0) | Symbolsammlung `static/icons.svg` | [ISC und MIT](static/lucide-LICENSE.txt) |
| [Inter über Fontsource Variable 5.2.5](https://www.npmjs.com/package/@fontsource-variable/inter/v/5.2.5) | `static/inter.woff2` | [SIL Open Font License 1.1](static/inter-LICENSE.txt) |
| [zxcvbn-ts](https://github.com/zxcvbn-ts/zxcvbn) mit deutschen und allgemeinen Wörterbüchern und fastest-levenshtein | `static/vendor/strength.min.js` | [MIT](static/vendor/strength-LICENSE.txt) |

Markennamen und Logos bezeichnen die jeweiligen Zahlungspartner. Talerhörnchen ist ein unabhängiges Projekt. Die Bibliotheken für den Server sind in [requirements.txt](requirements.txt) aufgeführt.

Die Passwortschätzung läuft im Browser. Die gebündelten Dateien sind Teil des Images. Für einen erneuten Build des Moduls mit Node.js stehen Quellcode und festgelegte Paketversionen in `tools/strength` im Repository.

```sh
cd tools/strength
npm ci --ignore-scripts
./node_modules/.bin/esbuild meter.js --bundle --format=esm --minify --outfile=../../talerhoernchen/static/vendor/strength.min.js
```
