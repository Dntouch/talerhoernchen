import {
  actions, btn, d, dot, empty, entry, euro, h, icon, logo, long, monthName,
  periodName, save, show, sum,
} from './core.js'
import { partsOf } from './splits.js'

const labels = {
  trend: 'Alltagsausgaben vergleichen',
  recurring: 'Regelmäßige Kosten prüfen',
  leftover: 'Restbudget nutzen',
}

export function tipButton() {
  const tips = d.savingTips
  if (!tips.length || d.tipsHidden) return ''
  return btn('savingTips', h`${dot('sparkles', 'purple')}
    <span class="grow"><b>Sparvorschläge</b>
      <small>${tips.length === 1 ? labels[tips[0].kind] : tips.length + ' Ideen für dein Budget'}</small>
    </span>${icon('chevron-right', 18)}`, 'tipButton')
}

function evidence(values, heading) {
  const months = d.budgetHistory.slice(-1 - values.length, -1)
  return h`<details><summary>${heading}</summary>${months.map((p, i) => h`
    <div class="spread wrap reviewLine"><span>${p.salary ? long(p.start) + ' – ' + long(p.end) : monthName(p.month)}</span>
      <b>${euro(values[i])}</b></div>`)}
  </details>`
}

function trend(tip) {
  return h`<div class="spread wrap"><b>${tip.category}</b><b class="plus">${euro(tip.difference)} pro Monat</b></div>
    <p>In den letzten zwei abgeschlossenen Monaten hast du hier im Schnitt ${euro(tip.after)} ausgegeben.
      In den beiden Monaten davor waren es ${euro(tip.before)}.</p>
    <p>Zurück beim früheren Schnitt würdest du auf ein Jahr gerechnet ${euro(12 * tip.difference)} weniger ausgeben.</p>
    ${evidence(tip.totals, 'Monatsbeträge vergleichen')}
    ${btn('tipBookings', 'Buchungen ansehen', 'textbtn')}`
}

function recurring(tip) {
  const annual = sum(tip.items, (item) => item.annual)
  return h`<div class="spread wrap"><b>Freizeit & Digitales</b><b>${euro(annual)} im Jahr</b></div>
    <p>Prüfe, was du noch nutzt. Tippe auf einen Anbieter, um dich vor Ablauf der Kündigungsfrist erinnern zu lassen.</p>
    ${tip.items.map((item) => {
      const s = d.series.find((group) => group.id === item.id)
      const row = entry(s.last)
      return btn('cancellation', h`${logo(row)}<span class="grow"><b>${row.shop}</b>
        <small>${periodName(s.period)} · ${euro(-row.cents)}</small></span>
        <b>${euro(item.annual)} im Jahr</b>${icon('bell', 16)}`, 'row', item.id)
    })}
    <small>Jahreskosten dieser Zahlungen bei gleichbleibenden Beträgen. Die App kennt deine Nutzung nicht.</small>`
}

function leftover(tip) {
  return h`<div class="spread wrap"><b>${tip.category}</b><b class="plus">Mind. ${euro(tip.minimum)} übrig</b></div>
    <p>In den letzten drei abgeschlossenen Monaten bist du jedes Mal unter deinem Limit geblieben.
      Du kannst den Rest weiter frei auf dem Konto lassen oder künftig einem Sparziel zuweisen.</p>
    ${evidence(tip.rests, 'Beträge unter dem Limit')}
    ${btn('restRule', 'Restbudget einstellen', 'textbtn', tip.category)}
    ${btn('budgetHistory', 'Plan & Ist', 'textbtn', tip.category)}`
}

actions.savingTips = async () => {
  if (d.budgetPeriod.offset) await actions.today()
  const tips = d.savingTips
  const body = { trend, recurring, leftover }
  show('Sparvorschläge', h`<div id="savingTips" class="stack">
    ${tips.length ? h`
      <small>Diese Vorschläge basieren auf deinen Buchungen. Dein Budget und deine Sparraten bleiben unverändert.</small>
      ${tips.map((tip) => h`<section class="savingTip">
        <small>${labels[tip.kind]}</small>${body[tip.kind](tip)}
      </section>`)}
      ${btn('toggleTips', d.tipsHidden ? 'Wieder in der Übersicht anzeigen' : 'Für diesen Zeitraum in der Übersicht ausblenden', 'textbtn')}`
    : empty('Aktuell gibt es keinen passenden Vorschlag. Talerhörnchen prüft regelmäßige Ausgaben und vergleicht bis zu vier abgeschlossene Budgetmonate.')}
  </div>`)
}

actions.tipBookings = () => {
  const tip = d.savingTips.find((t) => t.kind === 'trend')
  const ids = new Set(tip.bookings)
  const rows = d.entries.flatMap(partsOf).filter((row) => ids.has(row.seq))
  actions.matches(rows, tip.category, h`<small>Einzelkäufe ohne markierte Sonderausgaben und regelmäßige Zahlungen.</small>
    ${btn('savingTips', 'Zurück zu den Sparvorschlägen', 'textbtn')}`)
}

actions.toggleTips = () => save('saving-tips', { hide: !d.tipsHidden, start: d.activePeriod.start },
  d.tipsHidden ? 'Sparvorschläge wieder eingeblendet' : 'Weiter unter „Sparen“ erreichbar')
