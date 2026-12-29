import {
  $, actions, btn, cash, cents, d, dot, euro, form, h, icon, inputAmount, long, note, save, short, submit,
} from './core.js'
import { bindReview, reviewButton, reviewPanel } from './monthly-review.js'
import { tipButton } from './saving-tips.js'

// Include today's starting cash even if a large payment is expected later today.
export function forecastLow(points) {
  let low = { date: d.today, value: d.balance - d.forecast.openingReserved }
  for (const point of points) {
    const value = point.balance - point.reserved
    if (value < low.value) low = { date: point.date, value }
  }
  return low
}

function periodLow() {
  const end = d.activePeriod.end
  return end && forecastLow(d.forecast.points.filter((p) => p.date <= end))
}

function safetyButton() {
  const low = periodLow()
  const amount = d.safetyBuffer
  const gap = low ? amount - low.value : 0
  const shortfall = d.payday?.shortfall || 0
  const warning = amount > 0 && (gap > 0 || shortfall > 0)
  let info = 'Mindestbetrag festlegen'
  if (amount) {
    if (!low) info = 'Zeitraumende offen'
    else if (shortfall > gap) info = euro(shortfall) + ' fehlen am ' + short(d.payday.lowDate)
    else info = gap > 0 ? 'Prognose · ' + euro(gap) + ' fehlen am ' + short(low.date) : 'Laut Prognose gedeckt'
  }
  return h`<button type="button" class="summaryButton ${warning && 'amber'}" data-act="safetyBuffer" aria-expanded="false" aria-controls="safetyPanel">
    ${dot('shield-check')}<span class="grow"><b>Sicherheitspuffer</b><small>${info}</small></span>
    ${amount > 0 && h`<b>${euro(amount)}</b>`}${icon('chevron-down', 18)}
  </button>`
}

export function householdSummary() {
  return h`<section class="householdSummary">
    ${reviewButton()}
    <div id="reviewPanel" hidden></div>
    ${safetyButton()}
    <div id="safetyPanel" hidden></div>
    ${tipButton()}
  </section>`
}

function toggle(action) {
  const button = $('.summaryButton[data-act="' + action + '"]')
  const target = document.getElementById(button.getAttribute('aria-controls'))
  const open = target.hidden
  for (const item of document.querySelectorAll('.summaryButton')) {
    item.setAttribute('aria-expanded', String(open && item === button))
    const panel = document.getElementById(item.getAttribute('aria-controls'))
    panel.hidden = !open || item !== button
    panel.replaceChildren()
  }
  return open && target
}

actions.monthlyReview = () => {
  const panel = toggle('monthlyReview')
  if (!panel) return
  panel.innerHTML = reviewPanel()
  bindReview()
}

// Reuse the server's dated cash path. Changing the floor shifts every day
// equally. A later credit must never fund a purchase before its booking day.
function preview(amount) {
  const { days, ceiling, left, pending = 0 } = d.allowance
  if (!days) return note('Das Gehalt steht noch aus. Das Tagesbudget folgt nach dem Eingang.')
  const shift = d.safetyBuffer - amount
  let limit = ceiling + shift
  let daily = Infinity
  if (d.payday) {
    const opening = d.payday.openingCash + shift
    const cash = d.payday.cashDays.map((value) => value + shift)
    const minimum = Math.min(opening, ...cash)
    limit = minimum < 0 ? minimum : cash.at(-1)
    daily = Math.min(opening, ...cash.map((value, i) => Math.floor(value / (i + 1))))
  }
  const usable = Math.max(0, Math.min(left - pending, limit))
  daily = Math.max(0, Math.min(daily, Math.floor(usable / days)))
  const low = periodLow()
  const row = (name, value) => h`<div class="spread wrap reviewLine">${name}<b>${euro(value)}</b></div>`
  return h`${row('Für Einkäufe verfügbar', usable)}${row('Davon pro Tag', daily)}
    ${low && amount > 0 && row('Tiefstand nach Reservierungen am ' + short(low.date), low.value)}
    ${limit < 0 ? note('Schon ohne weitere Einkäufe fehlen ' + euro(-limit) + ' für die geplanten Zahlungen' + (amount ? ' und den Puffer.' : '.'), 'amber')
      : low && amount > 0 && low.value < amount && note('Am ' + long(low.date) + ' liegt die Prognose ' +
        euro(amount - low.value) + ' unter deinem Mindestbetrag. Der verfügbare Betrag für Einkäufe berücksichtigt den Puffer bereits.', 'amber')}`
}

actions.safetyBuffer = () => {
  const panel = toggle('safetyBuffer')
  if (!panel) return
  panel.innerHTML = h`<form class="reviewDetails" id="safetyForm">
    <div class="stack">
      ${cash('amount', 'Mindestbetrag für alle Haushaltskonten zusammen in €', d.safetyBuffer)}
      <small>Dieser Betrag soll nach offenen Zahlungen und virtuellen Rücklagen übrig bleiben. Er reduziert bei Bedarf dein Tagesbudget. Mit 0 € schaltest du den Puffer aus.</small>
      <div class="line wrap">${submit('Puffer speichern')}${d.safetyBuffer > 0 && btn('clearBuffer', 'Auf 0 € setzen', 'textbtn')}</div>
    </div>
    <div id="safetyPreview" aria-live="polite"></div>
  </form>`
  const f = form('safetyForm', (fields) => save('safety-buffer', { amount: cents(fields.amount) }, 'Sicherheitspuffer gespeichert'))
  const field = f.elements.amount
  field.oninput = () => {
    const amount = inputAmount(field)
    $('#safetyPreview').innerHTML = amount === null || amount < 0 ? '' : preview(amount)
  }
  field.oninput()
  field.focus()
  field.select()
}

actions.clearBuffer = () => {
  const field = $('#safetyForm').elements.amount
  field.value = '0,00'
  field.oninput()
  field.focus()
  field.select()
}
