import { $, actions, btn, d, dot, empty, euro, h, icon, long, monthName, note, select } from './core.js'

const dates = (r) => long(r.start) + ' – ' + long(r.through)
const label = (r) => r.prorated ? dates(r) : monthName(r.month)
const signed = (amount) => (amount > 0 ? '+' : '') + euro(amount)
const activeReview = () => {
  const start = $('.summaryButton[data-act=monthlyReview]')?.dataset.start
  return d.monthlyReviews.find((r) => r.start === start)
    || d.monthlyReviews.findLast((r) => r.offset < 0 && r.count)
    || d.monthlyReviews.at(-1)
}

function heading(r) {
  const info = !r.count ? 'Noch keine Buchungen' : (r.offset ? label(r) : 'Bisher · ' + label(r))
  return h`${dot('calendar-check', 'blue')}
    <span class="grow"><b>Monatsrückblick</b><small>${info}</small></span>
    ${r.count > 0 && h`<b class="${r.surplus < 0 ? 'negative' : 'positive'}">${signed(r.surplus)}</b>`}
    ${icon('chevron-down', 18)}`
}

export function reviewButton() {
  return h`<button type="button" class="summaryButton" data-act="monthlyReview" aria-expanded="false" aria-controls="reviewPanel">${heading(activeReview())}</button>`
}

function insights(r) {
  const delta = r.delta
  const comparison = r.prorated ? 'als im vorherigen Zeitraum' : 'als im Vormonat'
  const change = delta && (r.surplus >= 0 && r.surplus - delta >= 0
    ? 'Du hast ' + euro(Math.abs(delta)) + (delta > 0 ? ' mehr' : ' weniger') + ' zurückgelegt '
    : 'Dein Ergebnis ist ' + euro(Math.abs(delta)) + (delta > 0 ? ' höher ' : ' niedriger '))
  return h`<div class="reviewHints">
    ${!r.offset && note('Zwischenstand bis heute. Der Zeitraum läuft noch.')}
    ${r.unchecked && btn('balances', 'Offene Differenz im Kontoabgleich prüfen', 'alert full')}
    ${!!change && note(change + comparison + '.', delta < 0 ? 'amber' : '')}
    ${r.underPlan && note(r.underPlan.name + ' · ' + euro(r.underPlan.amount) + ' weniger ausgegeben als geplant.')}
    ${r.increase && note(r.increase.name + ' · ' + euro(r.increase.amount) + ' mehr Fixkosten ' + comparison + '.', 'amber')}
    <small>Die Rechnung zeigt die Veränderung durch gebuchte Umsätze. Virtuelle Rücklagen sind darin schon enthalten.</small>
    ${r.transfers !== 0 && h`<small>Übrige Umbuchungen verändern den Kontostand. Sie zählen weder als Einnahme noch als Ausgabe.</small>`}
    ${r.cards > 0 && h`<small>Bei Kreditkarten zählt hier die Abbuchung vom Konto. Im Kategorienbudget zählen die einzelnen Käufe.</small>`}
    ${btn('reviewBookings', 'Buchungen ansehen', 'textbtn', r.start)}
  </div>`
}

export function reviewBody(r) {
  const line = (name, amount, css = '') => h`<div class="spread wrap reviewLine ${css}"><span>${name}</span><b>${euro(amount)}</b></div>`
  return h`<div class="reviewFigures">
    <small>${dates(r)} · ${r.count === 1 ? '1 Buchung' : r.count + ' Buchungen'}</small>
    ${line('Einnahmen', r.income)}
    ${r.refunds > 0 && line('Erstattungen', r.refunds)}
    ${line('Fixkosten', -r.fixed || 0)}
    ${line('Alltagsausgaben', -r.everyday || 0)}
    ${r.cards > 0 && line('Kreditkartenabrechnungen', -r.cards)}
    ${r.transfers !== 0 && line('Übrige Umbuchungen', r.transfers)}
    ${line(r.saving < 0 ? 'Vom Sparkonto zurückgeholt' : 'Auf Sparkonten überwiesen', -r.saving || 0)}
    ${line(r.change < 0 ? 'Veränderung auf Haushaltskonten' : 'Auf Haushaltskonten verblieben', r.change, 'accountChange')}
    ${line(r.surplus < 0 ? 'Fehlbetrag' : r.transfers ? 'Überschuss vor Umbuchungen' : 'Insgesamt zurückgelegt',
      r.surplus, 'reviewTotal' + (r.surplus < 0 ? ' amber' : ''))}
  </div>${insights(r)}`
}

export function reviewPanel() {
  const items = d.monthlyReviews.filter((r) => r.count).reverse()
  if (!items.length) return empty('Sobald du Umsätze auf einem Haushaltskonto erfasst, siehst du hier deinen Rückblick.')
  const selected = activeReview()
  return h`${select('reviewDate', 'Zeitraum', items.map((r) => [r.start, label(r) + (!r.offset ? ' · bisher' : '')]), selected.start)}
    <div id="reviewDetails" class="reviewDetails" aria-live="polite">${reviewBody(selected)}</div>`
}

export function bindReview() {
  const picker = $('#reviewPanel [name=reviewDate]')
  const button = $('.summaryButton[data-act=monthlyReview]')
  if (picker) picker.onchange = () => {
    const r = d.monthlyReviews.find((r) => r.start === picker.value)
    button.dataset.start = r.start
    button.innerHTML = heading(r)
    $('#reviewDetails').innerHTML = reviewBody(r)
  }
}

actions.reviewBookings = (start) => {
  const r = d.monthlyReviews.find((item) => item.start === start)
  const rows = d.entries.filter((row) => row.household && !row.card && row.cents && row.date >= start && row.date <= r.through)
  actions.matches(rows, 'Buchungen im Rückblick', h`<small>${dates(r)}</small>`)
}
