import {
  $, actions, btn, d, euro, h, header, icon, monthName, note, pages, title, ui, render,
} from './core.js'
import { trend } from './outlook.js'

export const wealthLink = () => btn('go', h`${icon('chart-line', 17)} Vermögen & Kredite`, 'textbtn', 'wealth')

pages.wealth = () => {
  const values = d.wealth.slice(-Number(ui.sub || 12))
  const last = values.at(-1)
  const diff = last.net - values[0].net
  const amounts = (p) => h`<div class="row spread">Konten ohne Rücklagen<b>${euro(p.accounts)}</b></div>
    <div class="row spread">Rücklagenkonten<b>${euro(p.reserves)}</b></div>
    <div class="row spread">Offene Schulden<b>${euro(p.debt)}</b></div>`
  $('#main').innerHTML = h`${title('Vermögen & Kredite', h`<div class="seg">
    ${[6, 12, 36].map((n) => btn('wealthRange', n === 36 ? '3 Jahre' : n + ' Monate', Number(ui.sub || 12) === n ? 'chosen' : '', n))}</div>`, 'home')}
    <div class="grid two">
      <div class="stack">
        <article class="hero">${header('Nettovermögen')}<strong class="big">${euro(last.net)}</strong>
          ${values.length > 1 && h`<small>${diff > 0 ? '+' : ''}${euro(diff)} seit ${monthName(values[0].month)}</small>`}
          ${amounts(last)}
        </article>
        <article>${header('Verlauf')}
          ${values.length > 1 ? trend(values.map((p) => ({ value: p.net, label: monthName(p.month) })), 'Nettovermögen')
            : note('Mit Buchungen aus weiteren Monaten erscheint hier der Verlauf.')}
          ${values.toReversed().map((p) => h`<details><summary class="row spread">${monthName(p.month)}<b>${euro(p.net)}</b></summary>${amounts(p)}</details>`)}
        </article>
      </div>
      <div class="stack"><article id="debts"></article>
        ${note('Alle Konten zählen mit, auch Kinderkonten. Virtuelle Rücklagen stecken bereits im Kontostand. Kredite und Karten zählen ab ihrem Startdatum. Frühere Monatsenden sind aus Salden und Buchungen zurückgerechnet. Lücken im Import können den Verlauf verändern.')}
        ${btn('balances', 'Kontostände prüfen', 'secondary')}
      </div>
    </div>`
  actions.debtList?.()
}
actions.wealthRange = (n) => { ui.sub = n; render() }
