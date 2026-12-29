import {
  $, actions, btn, cash, categoryBalance, d, euro, h, header, icon, inputAmount, long, namedOptions, note,
  select, short, show, sum,
} from './core.js'
import { household } from './balances.js'
import { forecastLow } from './household-summary.js'

// Known debits follow their source account. Give the user a single, visible
// assumption for amounts without an account, keeping the household sum exact.
function accountsAt(points, everyday) {
  const events = d.forecast.events.filter((e) => e.date <= points.at(-1).date)
  const first = points[0].date
  const prior = d.forecast.points.filter((p) => p.date < first)
  return household().map((account) => {
    const assigned = events.filter((e) => (e.account || everyday) === account.id)
    const charges = assigned.filter((e) => e.date >= first)
    const byDate = new Map()
    for (const e of charges) byDate.set(e.date, (byDate.get(e.date) || 0) + e.cents)
    const opening = account.balance + sum(assigned.filter((e) => e.date < first), (e) => e.cents) +
      (everyday === account.id ? sum(prior, (p) => p.variable) : 0)
    let balance = opening
    const values = points.map((point) => {
      const variable = everyday === account.id ? point.variable : 0
      balance += variable + (byDate.get(point.date) || 0)
      return { date: point.date, value: balance, variable }
    })
    const start = prior.length ? values[0] : { date: d.today, value: account.balance }
    const low = values.reduce((a, b) => a.value <= b.value ? a : b, start)
    return { account, opening, values, charges, low }
  })
}

function defaultAccount() {
  const accounts = household()
  const counts = new Map()
  for (const r of d.entries) {
    if (r.household && r.cents < 0 && !r.goal && !r.costKey)
      counts.set(r.account, (counts.get(r.account) || 0) + 1)
  }
  return accounts.sort((a, b) => (counts.get(b.id) || 0) - (counts.get(a.id) || 0))[0]?.id
}

export function trend(values, title, format = euro) {
  if (values.length === 1) return h`<div class="spread wrap"><b>${values[0].label}</b>${format(values[0].value)}</div>`
  const numbers = values.map((p) => p.value)
  const min = Math.min(...numbers, 0), max = Math.max(...numbers, 0)
  const y = (v) => 104 - 98 * (v - min) / (max - min || 1)
  const x = (n) => n * 600 / (values.length - 1)
  const line = numbers.map((v, i) => [x(i), y(v)].join(',')).join(' ')
  return h`<div class="trend">
    <svg viewBox="0 0 600 110" preserveAspectRatio="none" role="img" aria-label="${title}">
      <polygon points="0,${y(0)} ${line} 600,${y(0)}" fill="#d9f7ea"/>
      <line x2="600" y1="${y(0)}" y2="${y(0)}" stroke="#90a5ae" stroke-dasharray="4"/>
      <polyline points="${line}" stroke="#047653" vector-effect="non-scaling-stroke" stroke-width="2.5" fill="none"/>
      ${numbers.map((v, i) => (numbers.length <= 24 || i === numbers.indexOf(min)) && h`<circle cx="${x(i)}" cy="${y(v)}" r="4" fill="${v < 0 ? '#b32723' : '#047653'}"/>`)}
    </svg>
    <div class="spread"><small>${values[0].label} · ${format(numbers[0])}</small><small>${values.at(-1).label} · ${format(numbers.at(-1))}</small></div>
  </div>`
}

export function accountPanel(points) {
  if (household().length < 2) return ''
  return h`<article id="individual">${header('Einzelkonten')}
    ${select('everyday', 'Alltagsausgaben über', namedOptions(household()), defaultAccount())}
    <small>Hier rechnen wir auch mit Raten ohne bekanntes Ausgangskonto. Die Auswahl gilt für diese Vorschau.</small>
    <div id="accountRows"></div>
  </article>`
}

export function bindAccounts(points) {
  const picker = $('#individual select')
  if (!picker) return
  picker.dataset.start = points[0].date
  picker.dataset.end = points.at(-1).date
  picker.onchange = () => {
    const results = accountsAt(points, picker.value)
    $('#accountRows').innerHTML = h`${results.map(({ account, values, low }) =>
      btn('accountPath', h`<span class="grow"><b>${account.name}</b>
      <small class="${low.value < 0 ? 'negative' : ''}">Tiefstand ${short(low.date)} · ${euro(low.value)}</small></span>
      <b>${euro(values.at(-1).value)}</b>${icon('chevron-right', 16)}`, 'row', account.id))}`
  }
  picker.onchange()
}

actions.accountPath = (key) => {
  const picker = $('#individual select')
  const { start, end } = picker.dataset
  const points = d.forecast.points.filter((p) => p.date >= start && p.date <= end)
  const rows = accountsAt(points, picker.value)
  const { account, opening, low, values, charges } = rows.find((r) => r.account.id === key)
  show(account.name, h`<div class="stack">
    <div class="spread">${values[0].date === d.today ? 'Letzter Saldo' : 'Prognostizierter Startsaldo'}<b>${euro(opening)}</b></div>
    ${trend(values.map((p) => ({...p, label: short(p.date)})), account.name)}
    <div class="spread wrap ${low.value < 0 ? 'alert' : 'callout'}">Tiefstand am ${long(low.date)}<b>${euro(low.value)}</b></div>
    <div class="spread wrap">Variable Ausgaben der Hauptlinie<b>${euro(sum(values, (p) => p.variable))}</b></div>
    <div><b>Geplante Buchungen</b>
    ${charges.map((e) => h`<div class="row"><span class="grow">${e.name}<small>${long(e.date)}${!e.account && ' · Konto geschätzt'}</small></span><b>${euro(e.cents)}</b></div>`)}
    ${!charges.length && h`<small>Keine geplanten Buchungen</small>`}</div>
  </div>`)
}

export const scenarioButton = () => !d.budgetPeriod.offset && household().length
  ? btn('whatIf', h`${icon('shopping-bag', 17)} Kauf durchrechnen`, 'textbtn') : ''

actions.whatIf = () => {
  const accounts = household()
  const everyday = $('#individual select')?.value || defaultAccount()
  const keys = Object.keys(d.budgetLimits)
  show('Was wäre, wenn …?', h`<form id="whatIf" class="stack">
    ${cash('amount', 'Kaufpreis heute in €', null)}
    ${keys.length > 0 && select('category', 'Kategorie', keys)}
    ${accounts.length > 1 && select('account', 'Bezahlen mit', namedOptions(accounts), everyday)}
    <div id="comparison" class="costSummary" aria-live="polite"></div>
    <small>Ein zusätzlicher Kauf heute. Alle übrigen Ausgaben bleiben gleich. Es wird nichts gebucht oder gespeichert.</small>
    ${btn('close', 'Fertig', 'secondary')}
  </form>`)
  const f = $('#whatIf')
  const update = () => {
    const amount = inputAmount(f.elements.amount)
    const output = $('#comparison')
    output.hidden = amount === null || amount <= 0
    if (output.hidden) return
    const key = f.elements.category?.value
    const account = f.elements.account?.value || everyday
    const end = d.budgetPeriod.end
    const points = d.forecast.points.filter((p) => end ? p.date <= end : p.date.startsWith(d.today.slice(0, 7)))
    const last = points.at(-1)
    const path = accountsAt(points, everyday).find((p) => p.account.id === account)
    const after = path.low.value - amount
    const low = forecastLow(points)
    const { usable, days, daily } = d.allowance
    let perDay = days ? Math.floor((usable - amount) / days) : 0
    if (days && d.payday) {
      perDay = Math.min(perDay, d.payday.openingCash - amount)
      d.payday.cashDays.forEach((value, i) => { perDay = Math.min(perDay, Math.floor((value - amount) / (i + 1))) })
    }
    const row = (name, value, next = value - amount) => h`<div class="spread wrap">
      <span>${name}</span><b class="${next < 0 ? 'negative' : ''}">${euro(value)} → ${euro(next)}</b></div>`
    output.innerHTML = h`<b>Vorher → nach dem Kauf</b>
      ${row('Kontostand heute', path.account.balance)}
      ${key && row(key, categoryBalance(key).remain)}
      ${days ? row('Pro Tag', daily, Math.max(0, perDay)) : note('Gehalt noch offen. Das Tagesbudget ist unbekannt.')}
      ${row('Prognose ' + short(last.date), path.values.at(-1).value)}
      ${accounts.length > 1 && row('Haushalt ' + short(last.date), last.balance)}
      ${d.safetyBuffer > 0 && row('Abstand zum Sicherheitspuffer am ' + short(low.date), low.value - d.safetyBuffer)}
      ${d.safetyBuffer > 0 && low.value - amount < d.safetyBuffer && note('Der Haushalt liegt nach dem Kauf am ' + long(low.date) + ' voraussichtlich ' + euro(d.safetyBuffer - low.value + amount) + ' unter dem Sicherheitspuffer.', 'amber')}
      ${after < 0 && note('Tiefstand auf ' + path.account.name + ' am ' + short(path.low.date) + ' · ' + euro(after), 'amber')}`
  }
  f.oninput = update
  f.onsubmit = (e) => e.preventDefault()
  update()
  f.elements.amount.focus()
}
