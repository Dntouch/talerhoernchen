import { partsOf } from './splits.js'
import { accountPanel, bindAccounts, scenarioButton } from './outlook.js'
import { scenarios, forecastDetails, bindBreakdown } from './forecast.js'
import { adjustment, remainingButton } from './remainders.js'
import {
  h,
  $,
  actions,
  pages,
  d,
  ui,
  info,
  icon,
  dot,
  glyph,
  logo,
  art,
  btn,
  ib,
  bar,
  header,
  title,
  note,
  empty,
  percent,
  monthName,
  monthMove,
  current,
  monthPicker,
  entry,
  periodName,
  short,
  long,
  sum,
  euro,
  cents,
  checked,
  categoryBalance,
  select,
  alphabetical,
  categoryOptions,
  cash,
  cashValue,
  inputAmount,
  submit,
  form,
  show,
  close,
  toast,
  go,
  api,
  save,
  reload,
  render,
} from './core.js'
import { balanceTile, household } from './balances.js'
import { costChangeBanner } from './cost-changes.js'
import { reminderBanner } from './cancellations.js'
import { householdSummary } from './household-summary.js'
import { reviewBody } from './monthly-review.js'
import { budgetName, costNames, historyButton, savingNames } from './budget-history.js'
import { paydayCard, paymentDate } from './payday.js'
import { goalWarning } from './savings.js'
import { editBooking, isFixedExpense } from './bookings.js'
import { shopWatch, watchBanner } from './watches.js'

const getMain = () => $('#main')
const limitNames = () =>
  alphabetical(new Set([...Object.keys(d.suggested.limits), ...Object.keys(d.plan.limits)]))
const costSeries = (key) => d.series.filter((s) => s.budgetKey === key)
// The editable total includes dated payments. Only the base carries forward.
const regularSeries = (key) => costSeries(key).filter((s) => !s.periodCost)
const monthlyTotal = (groups) => sum(groups, (s) => s.monthly)
const regularCosts = (key) => d.regularCosts.filter((item) => item.key === key)
const rateChange = (key) => billTotal(regularCosts(key)) - (d.regularRates[key] || 0)
const regularAmount = (key) => monthlyTotal(regularSeries(key)) + rateChange(key)
const plannedBase = (key) => (d.budgetBase[key] || 0) + plannedBills(regularCosts(key))
function draftLimit(key, proposed) {
  const value = (proposed ? d.suggested : d.plan).limits[key] ?? 0
  const saved = d.planSaved && (value > 0 || d.zeroLimits.includes(key))
  const fill = proposed || (d.budgetPeriod.offset >= 0 && !saved)
  const amount = fill && regularSeries(key).length ? regularAmount(key) : proposed ? value : plannedBase(key)
  return amount + draftBills(key, proposed)
}
const inBudget = (r) => r.date >= d.budgetPeriod.start && r.date <= d.budgetPeriod.through
const budgetRows = () => d.entries.filter(inBudget).flatMap(partsOf)
const singleCosts = (key) => budgetRows().filter((r) => r.costKey === key && !r.monthlyCost && !r.periodCost)
const periodCosts = (key) => d.periodCosts.filter((item) => item.key === key)
const instalments = (s) => s.firstBill && (s.periodCost ? periodCosts : regularCosts)(s.budgetKey)
  .filter((item) => entry(item.entry).series === s.id)
// Keep the saved monthly share for the calculation. Only show a past contract
// in the breakdown when it actually contributed a payment in this period.
const visibleCost = (s) => !s.ended || instalments(s)?.length
const billTotal = (items) => sum(items, (item) => item.amount)
const scheduled = (key) => billTotal(periodCosts(key))
const allDue = (key) => scheduled(key) + billTotal(regularCosts(key))
const plannedBills = (items) => sum(items, (item) => item.planned ?? item.amount)
const draftBills = (key, proposed) => proposed ? scheduled(key) : plannedBills(periodCosts(key))
const includedRates = () => ui.sub === 'suggest' || ui.setup === 5 ? d.suggestedRates : d.includedRates
const suggestedCost = (key) => d.suggested[key] - d.suggestedRates[key]
const periodCost = (key) => suggestedCost(key) + rateChange(key)
function storedCost(key, amount) {
  // Invert the split between the editable cost and automatic category rates.
  // A deliberately smaller fixed budget leaves no room for an included rate.
  const plan = ui.sub === 'suggest' || ui.setup === 5 ? d.suggested : d.plan
  if (amount === plan[key] - includedRates()[key]) return plan[key]
  return amount < suggestedCost(key) ? amount : amount + d.suggestedRates[key]
}
function billStatus(item) {
  if (!item.booked) return item.overdue ? 'überfällig' : 'offen'
  const date = entry(item.entry).date
  return date === item.date ? 'gebucht' : 'gebucht am ' + short(date)
}
const billLabel = (item) => entry(item.entry).shop + ' · ' + short(item.date) + ' · ' + billStatus(item)
function budgetDates() {
  const { start, end } = d.budgetPeriod
  return end ? long(start) + ' – ' + long(end) : 'Seit ' + long(start) + ' · Gehalt ausstehend'
}
const budgetPicker = () =>
  monthPicker(d.budgetPeriod.salary ? budgetDates() : monthName(d.budgetPeriod.month), 'budgetStep')
const periodLabel = () => h`<small class="budgetDates">${budgetDates()}</small>`
const tiles = (txt, page) => header(txt, ib('go', 'chevron-right', 'Details zu ' + txt, page))
const extra = () => sum(d.goals, (g) => g.monthly)
const total = (p, bills = d.billTotal) =>
  p.fixed + p.housing + sum(Object.values(p.limits)) + extra() + bills
// An opening deficit uses income, but is already reflected in today's bank balance.
const deficit = (opening) => Math.max(0, -(opening?.balance ?? 0))
const topUp = () => d.budgetPeriod.offset ? 0 : d.bufferTopUp
const activeBuffer = () => d.activePlan.income - total(d.activePlan, d.activeBillTotal) - deficit(d.activeOpening) - d.bufferTopUp
const bufferGap = (point) => d.safetyBuffer ? point.balance - point.reserved - d.safetyBuffer
  : d.activeOpening && activeBuffer() >= 0 ? point.balance - point.salaryHeld - activeBuffer() : null
const gapLabel = (gap) => gap == null ? 'Prognostizierter Kontostand'
  : gap === 0 ? 'Puffer genau erreicht' : euro(Math.abs(gap)) + (gap > 0 ? ' über' : ' unter') + ' dem Puffer'
function planLabel(left) {
  if (!d.budgetOpening) return 'Ohne Startsaldo'
  if (left < 0) return 'Fehlbetrag im Plan'
  return deficit(d.budgetOpening) ? 'Nach Ausgleich unverplant' : 'Unverplantes Einkommen'
}
function openingNote(opening) {
  if (!opening) return 'Startsaldo unbekannt. Die Rechnung zeigt nur Einkommen abzüglich Planbeträgen.'
  const source = opening.estimated ? 'aus den erfassten Buchungen zurückgerechnet' : 'am Vortag erfasst'
  return 'Startsaldo am ' + long(opening.start) + ' vor den ersten Buchungen · ' + euro(opening.balance) + ' · ' + source + '.'
}
function planSummary(past) {
  const amount = total(d.plan)
  const needed = deficit(d.budgetOpening)
  const left = d.plan.income - amount - needed - topUp()
  return h`<div class="${past ? 'pair' : 'spread wrap'}">
    <span>Verplant<b>${euro(amount)}</b></span>
    <span>${planLabel(left)}<b class="${left < 0 ? 'negative' : ''}">${euro(left)}</b></span>
  </div>
  ${needed > 0 && h`<small>Für das Minus zu Beginn sind zusätzlich ${euro(needed)} abgezogen${d.budgetOpening.estimated && ' (zurückgerechnet)'}.</small>`}
  ${topUp() > 0 && h`<small>${euro(topUp())} zum Auffüllen des Sicherheitspuffers berücksichtigt.</small>`}
  ${!d.budgetOpening && h`<small>${openingNote(null)}</small>`}
  ${!past && bar(amount + needed + topUp(), d.plan.income, 'green')}`
}
const salaryLabel = (date) => 'Gehalt für ' + monthName(monthMove(date.slice(0, 7), 1))
const stamp = () =>
  info.demo
    ? 'Beispiel vom 27.12.2026'
    : d.updated
      ? 'Letzte Erfassung ' +
        new Date(d.updated).toLocaleString('de-DE', { dateStyle: 'short', timeStyle: 'short' })
      : 'Manuell geführt'

function savingsRows(preview) {
  const rates = new Map()
  if (preview) {
    const add = (key, value) => rates.set(key, (rates.get(key) || 0) + value)
    for (const e of preview.events) if (e.kind === 'saving') add(e.goal, -e.cents)
    for (const r of d.forecast.virtualRates) {
      if (r.date >= preview.points[0].date && r.date <= preview.points.at(-1).date) add(r.goal, r.amount)
    }
  }
  const amount = (g) => preview ? rates.get(g.id) || 0 : g.monthly
  return Object.entries(savingNames).map(([kind, name]) => {
    const items = d.goals.filter((g) => g.kind === kind)
    return btn(
      'budgetGoal',
      h`${glyph(name)}
        <span class="spread"><b>${name}</b><b>${euro(sum(items, amount))}</b></span>
        ${icon('chevron-right', 16)}
        ${items.map((g) => h`<small class="spread"><span>${g.name}${preview && !g.account && ' · virtuell'}</span><span>${euro(amount(g))}</span></small>`)}`,
      'row savingsRow',
      kind,
    )
  })
}
function planRows(preview) {
  const row = (action, key, name, value) => {
    const bills = periodCosts(key)
    const regular = regularCosts(key)
    return btn(
      action === 'bucket' && (d.budgetPeriod.offset > 0 || bills.length || regularSeries(key).length) ? 'limitDetails' : action,
      h`${glyph(name)}<span class="grow">
        <span class="spread"><span>${name}</span><b>${euro(value)}</b></span>
        ${adjustment(key)}
        ${regular.length > 0 && h`<small>Regelmäßig im Zeitraum · ${euro(billTotal(regular))}</small>`}
        ${bills.map((item) => h`<small class="spread"><span>${billLabel(item)}</span><span>${euro(item.amount)}</span></small>`)}
        ${value < billTotal(bills) + billTotal(regular) && h`<small class="negative">${euro(billTotal(bills) + billTotal(regular) - value)} der Zahlungen sind nicht eingeplant.</small>`}
      </span>${icon('chevron-right', 16)}`,
      'row',
      key,
    )
  }
  return [
    Object.entries(costNames).map(([k, name]) => row('costDetails', k, name, d.budgetFixed[k])),
    Object.entries(d.budgetLimits).map(([k, value]) => row('bucket', k, k, value)),
    (preview || d.budgetPeriod.offset <= 0) && savingsRows(preview),
  ]
}
function ledgerTotals() {
  const rows = budgetRows()
  const fixed = rows.filter((x) => x.costKey)
  return { fixed, paid: sum(fixed, (x) => -x.cents) }
}
const statusIcon = (done) =>
  done ? h`<span class="tick">${icon('check', 16)}</span>` : h`<span class="pill orange">offen</span>`
function balanceLines(values, coords, x, zero) {
  // Split the centreline at zero. Clipping a thick stroke vertically would
  // colour small positive amounts red when the chart spans thousands of euros.
  const lines = [{ negative: values[0] < 0, points: [coords[0]] }]
  for (let i = 1; i < values.length; i++) {
    const negative = values[i] < 0
    const previous = lines.at(-1)
    if (previous.negative !== negative) {
      const start = values[i - 1]
      const crossing = [x(i - 1 + start / (start - values[i])), zero].join(',')
      previous.points.push(crossing)
      lines.push({ negative, points: [crossing] })
    }
    lines.at(-1).points.push(coords[i])
  }
  return lines.map(({ negative, points }) =>
    h`<polyline stroke="${negative ? '#b32723' : '#047653'}"
      vector-effect="non-scaling-stroke" points="${points.join(' ')}"/>`
  )
}
// The forecast already includes transfers to other accounts in the balance.
// Only subtract funds that remain in the household accounts but are earmarked.
const afterReservations = (point) => point.balance - point.reserved
let showAvailable = true
function forecastChart(points, opening) {
  const balances = [opening || {
    balance: d.balance, reserved: d.forecast.openingReserved, budgetLeft: d.forecast.budgetLeft,
  }, ...points]
  const hasReservations = balances.some((p) => p.reserved > 0)
  const firstMinus = balances.findIndex((p) => p.balance < 0)
  // The opening point of a preview still has the preceding period's budget.
  const budgetEnd = opening ? points.at(-1).date : d.forecast.budgetEnds[0]
  const overBudget = balances.findIndex((p, i) =>
    (i ? p.date <= budgetEnd : !opening) && (p.estimateLeft ?? p.budgetLeft) < 0)
  const events = d.forecast.events.filter((e) => e.date >= points[0]?.date && e.date <= points.at(-1)?.date)
  return { points, balances, opening, events, hasReservations, firstMinus, overBudget, budgetEnd }
}
function futureChart() {
  const { offset, start, end } = d.budgetPeriod
  const { points, budgetEnds } = d.forecast
  const index = Math.max(1, offset)
  const before = points.findIndex((p) => p.date === budgetEnds[index - 1])
  const last = points.findIndex((p) => p.date === budgetEnds[index])
  // Never label a partial horizon or a calendar fallback as a full pay period.
  if (before < 0 || last <= before) return null
  if (offset > 0 && (points[before + 1].date !== start || points[last].date !== end)) return null
  return forecastChart(points.slice(before + 1, last + 1), points[before])
}
function plotScale({ balances, hasReservations }) {
  const last = balances.length - 1
  const available = showAvailable && hasReservations ? balances.map(afterReservations) : []
  const low = Math.min(...available, ...balances.flatMap((p) => [p.balance, p.highSpending ?? p.balance]))
  const high = Math.max(0, ...balances.flatMap((p) => [p.balance, p.frugal ?? p.balance]))
  const x = (i) => 18 + (664 * i) / last
  const y = (v) => (high === low ? 70 : 118 - ((v - low) / (high - low)) * 88)
  // Day 1 is the first closing estimate after the opening balance.
  const day = (fraction) => Math.round(((fraction * 700 - 18) * last) / 664)
  return { low, x, y, day, available }
}
function plotContent({ balances, firstMinus, overBudget }, scale) {
  const values = balances.map((x) => x.balance)
  const last = values.length - 1
  const { low, x, y, available } = scale
  const zero = low < 0 ? y(0) : 138
  const coords = values.map((v, i) => [x(i), y(v)].join(','))
  const estimate = balances.map((p, i) => [x(i), y(p.estimateBalance ?? p.balance)].join(','))
  const band = (key) => estimate.concat(
    balances.map((p, i) => [x(i), y(p[key] ?? p.balance)].join(',')).reverse()
  ).join(' ')
  const markers = new Set([0, last])
  if (firstMinus >= 0) markers.add(firstMinus)
  return h`
    ${[0, last].map((i) => h`<strong class="${i ? 'last' : 'first'} ${values[i] < 0 ? 'negative' : ''}" style="top:${y(values[i]) / 1.4}%">${euro(values[i])}</strong>`)}
    <svg viewBox="0 0 700 140" preserveAspectRatio="none" aria-hidden="true">
      <polygon class="frugalBand" fill="#bef2d9" points="${band('frugal')}"/>
      <polygon class="spendingBand" fill="#ffe1b9" points="${band('highSpending')}"/>
      ${balances.some((p) => p.planned) && h`<path class="estimateLine" d="M${estimate.join(' L')}" stroke="#345db4"
        fill="none" stroke-width="2" stroke-dasharray="5 4" vector-effect="non-scaling-stroke"/>`}
      ${low < 0 && h`<line class="zeroLine" y1="${zero}" y2="${zero}" x2="700" stroke="#8594a6" stroke-dasharray="4 4" vector-effect="non-scaling-stroke"/>`}
      ${overBudget > 0 && h`<line class="budgetLine" data-day="${overBudget}" x1="${x(overBudget)}" x2="${x(overBudget)}" y1="27" y2="140" stroke="#c97500" stroke-dasharray="4 3" stroke-width="2" vector-effect="non-scaling-stroke"/>`}
      ${available.length > 0 && h`<path class="availableLine" d="M${available.map((v, i) => [x(i), y(v)].join(',')).join(' L')}"
        fill="none" stroke="var(--available)" stroke-width="2.5" stroke-dasharray="9 3 2 3" stroke-linejoin="round" vector-effect="non-scaling-stroke"/>`}
      <g fill="none" stroke-width="3" stroke-linecap="round">
        ${balanceLines(values, coords, x, zero)}
      </g>
    </svg>
    ${low < 0 && h`<span class="zeroLabel" style="top:${zero / 1.4}%">0 €</span>`}
    ${available.length > 0 && balances[last].reserved > 0 && h`<i class="availablePoint" data-day="${last}" style="left:${x(last) / 7}%;top:${y(available[last]) / 1.4}%"></i>`}
    ${Array.from(markers, (i) => h`<i class="${values[i] < 0 ? 'red' : ''} ${i === firstMinus ? 'firstMinus' : ''}" data-day="${i}" style="left:${x(i) / 7}%;top:${y(values[i]) / 1.4}%"></i>`)}
    <span class="dayCursor" hidden><i></i><i class="availablePoint" hidden></i></span>`
}
function timeline({ balances, firstMinus, overBudget, hasReservations, opening }) {
  const last = balances.length - 1
  // Give the first negative date priority over nearby ticks on small screens.
  const ticks = last <= 5 ? balances.map((_, i) => i) : [1, 2, 3].map((f) => Math.round((f * last) / 4))
  const indices = []
  for (const i of [firstMinus, 0, last, ...ticks]) {
    if (i >= 0 && indices.every((j) => Math.abs(j - i) >= last / 5)) indices.push(i)
  }
  indices.sort((a, b) => a - b)
  return h`<div class="plot" tabindex="0" role="slider"
      aria-label="Tag der Kontoprognose" aria-controls="forecastDay" aria-valuemin="1" aria-valuemax="${last}"
      aria-valuenow="1" aria-valuetext="${long(balances[1].date)}">
  </div><div class="axis">${indices.map((i) => h`<span class="${i === firstMinus ? 'negative' : ''}" data-day="${i}" style="--at:${(i / last) * 100}%">${i ? short(balances[i].date) : opening ? 'Start' : 'Saldo'}</span>`)}</div>
  ${hasReservations && h`<label class="availableToggle">
    <input type="checkbox" aria-label="Linie nach Reservierungen anzeigen" ${checked(showAvailable)}>
    <span>Nach Reservierungen</span><b></b>
  </label>`}
  <button type="button" class="dayHint" aria-controls="forecastDay">${icon('calendar-days', 16)} Tagesdetails anzeigen</button>
  <section id="forecastDay" hidden aria-label="Tagesprognose" aria-live="polite">
    <div class="dayNav">
      <button type="button" class="square prevDay" aria-label="Vorheriger Tag">${icon('chevron-left')}</button>
      <b></b>
      <button type="button" class="square nextDay" aria-label="Nächster Tag">${icon('chevron-right')}</button>
      <button type="button" class="square closeDay" aria-label="Tagesdetails schließen">${icon('x', 18)}</button>
    </div>
    <div class="dayBody"></div>
  </section>
  ${overBudget >= 0 && h`<div class="budgetWarning orange">
    Alltagsbudget ${overBudget ? 'laut Schätzung ab ' + short(balances[overBudget].date) : 'bereits'} überschritten
  </div>`}`
}
const flowNames = {
  income: 'Einnahmen',
  fixed: 'Fixkosten',
  recurring: 'Aus Monatslimits',
  saving: 'Sparraten',
  variable: 'Variable Ausgaben',
}
const flowIcons = {
  income: 'banknote',
  fixed: 'calendar-days',
  recurring: 'repeat-2',
  saving: 'coins',
  variable: 'shopping-basket',
}
function dayDetails(point) {
  const events = d.forecast.events.filter((e) => e.date === point.date)
  const end = d.forecast.budgetEnds.find((date) => date >= point.date)
  return h`<div class="dayAmounts">
      <div><small>Kontostand am Tagesende</small>
        <strong class="${point.balance < 0 ? 'negative' : ''}">${euro(point.balance)}</strong></div>
      <div><small>Restbudget${end && ' bis ' + short(end)}</small>
        ${end
          ? h`<strong class="${point.budgetLeft < 0 ? 'orange' : ''}">${euro(point.budgetLeft)}</strong>`
          : h`<b>Gehalt ausstehend</b>`}
      </div>
    </div>
    ${point.reserved > 0 && h`<div class="dayReservations">
      ${point.reserved > point.salaryHeld && h`<div class="spread wrap">Virtuelle Reservierungen<b>${euro(-point.reserved + point.salaryHeld)}</b></div>`}
      ${point.salaryHeld > 0 && h`<div class="spread wrap">${salaryLabel(point.date)}<b>${euro(-point.salaryHeld)}</b></div>`}
      <div class="spread wrap">Nach Reservierungen<b class="${afterReservations(point) < 0 ? 'negative' : ''}">${euro(afterReservations(point))}</b></div>
    </div>`}
    ${scenarios(point)}
    <b>Geplante Buchungen</b>
    ${events.map((e) => h`<div class="dayFlow">${icon(flowIcons[e.kind], 17)}
      <span class="grow">${e.name}${e.bucket && ' · ' + e.bucket}${e.overdue && ' · ' + paymentDate(e)}</span>
      <b class="${e.cents > 0 ? 'plus' : ''}">${e.cents > 0 ? '+' : ''}${euro(e.cents)}</b></div>`)}
    ${!events.length && h`<small>Für diesen Tag sind keine Buchungen geplant.</small>`}
    ${btn('variableDetails', h`${icon(flowIcons.variable, 17)}<span class="grow">Variable Ausgaben${point.planned ? ' laut Plan' : ' (geschätzt)'}</span>
      <b>${euro(point.variable)}</b>${icon('chevron-right', 16)}`, 'dayFlow dayEstimate', point.date)}`
}

function bindTimeline(chart) {
  const plot = $('.forecast .plot')
  if (!plot) return
  const { balances, points } = chart
  const toggle = $('.availableToggle input')
  let scale
  const panel = $('#forecastDay')
  const hint = $('.dayHint')
  const prev = $('.prevDay')
  const next = $('.nextDay')
  let index = 1
  function draw() {
    scale = plotScale(chart)
    plot.classList.toggle('withMinus', scale.low < 0)
    plot.innerHTML = plotContent(chart, scale)
    updateCursor()
  }
  function updateCursor() {
    const point = balances[index]
    const { x, y, available } = scale
    const cursor = $('.dayCursor')
    cursor.hidden = panel.hidden
    cursor.style.left = x(index) / 7 + '%'
    cursor.firstElementChild.classList.toggle('red', point.balance < 0)
    cursor.firstElementChild.style.top = y(point.balance) / 1.4 + '%'
    const marker = cursor.lastElementChild
    marker.hidden = !available.length || !point.reserved
    if (!marker.hidden) marker.style.top = y(available[index]) / 1.4 + '%'
    plot.setAttribute('aria-valuenow', index)
    plot.setAttribute('aria-valuetext', long(point.date) + ' · Kontostand ' + euro(point.balance) +
      (available.length ? ' · Nach Reservierungen ' + euro(available[index]) : ''))
    if (toggle) {
      const selected = panel.hidden ? points.at(-1) : point
      const value = $('.availableToggle b')
      value.textContent = euro(afterReservations(selected))
      value.classList.toggle('negative', afterReservations(selected) < 0)
      $('.availableToggle span').textContent = 'Nach Reservierungen am\u00a0' + short(selected.date)
    }
  }
  if (toggle) toggle.onchange = () => {
    showAvailable = toggle.checked
    draw()
  }
  draw()
  function selectDay(value, reveal = true) {
    const target = Math.max(1, Math.min(points.length, value))
    if (!panel.hidden && target === index) return
    index = target
    const point = points[index - 1]
    panel.hidden = false
    hint.hidden = true
    updateCursor()
    prev.disabled = index === 1
    next.disabled = index === points.length
    $('.dayNav b').textContent = new Date(point.date + 'T12:00:00').toLocaleDateString('de-DE', {
      weekday: 'short', day: 'numeric', month: 'short', year: 'numeric',
    })
    $('.dayBody').innerHTML = dayDetails(point)
    if (reveal) panel.scrollIntoView({ block: 'nearest' })
  }
  function hideDay() {
    panel.hidden = true
    updateCursor()
    hint.hidden = false
    plot.focus({ preventScroll: true })
  }
  function dayAt(event) {
    const box = plot.getBoundingClientRect()
    return scale.day((event.clientX - box.left) / box.width)
  }
  plot.onclick = (event) => selectDay(event.target.dataset.day ?? dayAt(event))
  let start
  plot.onpointerdown = (event) => {
    if (event.isPrimary) start = event
  }
  plot.onpointermove = (event) => {
    if (!start || !event.isPrimary || event.buttons !== 1) return
    // Let a vertical swipe scroll the page without opening the inspector.
    const dx = Math.abs(event.clientX - start.clientX)
    if (dx > 4 && dx > Math.abs(event.clientY - start.clientY)) selectDay(dayAt(event), false)
  }
  plot.onpointerup = plot.onpointercancel = () => {
    start = null
  }
  $('.forecast .axis').onclick = (event) => {
    if (event.target.dataset.day != null) selectDay(Number(event.target.dataset.day))
  }
  hint.onclick = () => {
    selectDay(index)
    plot.focus({ preventScroll: true })
  }
  prev.onclick = () => selectDay(index - 1)
  next.onclick = () => selectDay(index + 1)
  $('.closeDay').onclick = hideDay
  panel.onkeydown = (event) => {
    if (event.key === 'Escape') hideDay()
  }
  plot.onkeydown = (event) => {
    const target = {
      ArrowLeft: index - 1, ArrowDown: index - 1, ArrowRight: index + 1, ArrowUp: index + 1,
      Home: 1, End: points.length, Enter: index, ' ': index,
    }[event.key]
    if (event.key === 'Escape') hideDay()
    if (target == null) return
    event.preventDefault()
    selectDay(target)
  }
}
const defaultHorizon = () => (d.payday?.source ? 'period' : 'month')
function forecastPoints(horizon = defaultHorizon()) {
  const { points } = d.forecast
  // Point zero is today. The next payday belongs to the following period.
  if (horizon === 'period') return points.slice(0, Math.max(0, d.payday.days))
  if (horizon === 'month') return points.filter((p) => p.date.startsWith(current()))
  return points.slice(0, Number(horizon) + 1)
}
function minusDetails(point, previous) {
  const changes = d.forecast.events
    .filter((e) => e.date === point.date)
    .map((e) => e.name + ' ' + euro(e.cents))
  if (point.variable) changes.push('Variable Ausgaben ' + euro(point.variable))
  return h`<div class="minusDetails red">
    <div class="spread"><b>Kontostand am ${long(point.date)}</b><b>${euro(point.balance)}</b></div>
    <small>${previous.date ? 'Vortag' : 'Letzter Saldo'} ${euro(previous.balance)} · ${changes.join(' · ')}</small>
  </div>`
}
function forecastCard(chart) {
  const { points, balances, firstMinus, opening } = chart
  const last = points.at(-1)
  if (!last)
    return h`<article class="forecast">
      ${header('Kontoprognose')}
      <p>Das erwartete Gehalt steht noch aus. Nach dem Eingang berechnen wir das neue Zeitraumende.</p>
      ${btn('go', 'Prognose bis Monatsende', 'secondary', 'forecast')}
    </article>`
  const gap = opening && !d.safetyBuffer ? null : bufferGap(last)
  const sums = Object.keys(flowNames).map((key) => [key, sum(points, (p) => p[key] || 0)])
  const accounts = household()
  const stale = accounts.filter((a) => a.asof !== d.today)
  const subject = accounts.length > 1 ? 'Gesamtsaldo' : 'Konto'
  const warning = firstMinus >= 0
  const status = opening && firstMinus === 0 ? 'Startsaldo im Minus' : warning
    ? subject + (firstMinus ? ' am ' + short(balances[firstMinus].date) + ' erstmals im Minus' : ' bereits im Minus')
    : opening && !d.safetyBuffer ? 'Vorschau bis ' + short(last.date) : gapLabel(gap)
  const missingSalary = opening && d.income.sources.some((s) => s.kind === 'salary' && s.status === 'suggested' &&
    s.due <= last.date && (!s.endDate || s.endDate >= points[0].date))
  const caution = missingSalary || gap < 0
  return h`<article class="forecast">
    ${header(
      'Kontoprognose',
      h`<div class="line"><span class="pill ${warning ? 'red' : caution ? 'orange' : 'green'}">
      ${icon(warning || caution ? 'triangle-alert' : 'check', 17)}${status}</span>${ui.page === 'home' && ib('go', 'chevron-right', 'Prognose öffnen', 'forecast')}</div>`,
    )}
    ${opening && h`<small>${long(points[0].date)} – ${long(last.date)} · Start mit der Prognose vom ${short(opening.date)}</small>`}
    ${missingSalary && btn('go', 'Unbestätigtes Gehalt fehlt in der Prognose · Einnahmen prüfen', 'row alert', 'income')}
    ${timeline(chart)}
    ${scenarios(last, points, balances[0].balance)}
    ${ui.page === 'forecast' && firstMinus > 0 && minusDetails(balances[firstMinus], balances[firstMinus - 1])}
    <div class="legend">${sums.filter(([k, v]) => v || k === 'variable' || k === 'fixed' || (k === 'saving' && !opening)).map(([k, v]) => {
      const label = h`${dot(flowIcons[k])}<span>${flowNames[k]} <b>${euro(v)}</b>
        ${k === 'variable' && points.some((p) => p.planned) && h`<small>Schätzung ${euro(sum(points, (p) => p.estimateVariable))}</small>`}</span>`
      return k === 'variable'
        ? btn('variableDetails', h`${label}${icon('chevron-right', 16)}`, 'line variableLink', points[0].date + '/' + last.date,
            'Variable Ausgaben ' + euro(v) + ' · Berechnung anzeigen')
        : h`<div class="line">${label}</div>`
    })}</div>
    ${d.safetyBuffer > 0 ? h`<small>Nach Reservierungen bleiben ${euro(afterReservations(last))} am ${long(last.date)}. Dein Sicherheitspuffer beträgt ${euro(d.safetyBuffer)}.</small>`
      : last.salaryHeld > 0 && gap != null && h`<small>Nach Abzug von ${euro(last.salaryHeld)} ${salaryLabel(last.date)} bleiben ${euro(last.balance - last.salaryHeld)} für den Vergleich mit dem Puffer.</small>`}
    ${stale.length > 0 && btn('balances', h`${icon('calendar-clock', 17)}${stale.length === 1 ? (stale[0].asof ? 'Saldo vom ' + long(stale[0].asof) : 'Saldo ohne Stichtag') : stale.length + ' Kontostände prüfen'} · Details`, 'textbtn')}
  </article>`
}
function pendingPayments(items) {
  if (!items.length) return ''
  return h`<details class="pendingPayments"><summary>Offene Zahlungen · ${euro(-sum(items, (e) => e.cents))}</summary>
    ${items.map((e) => h`<div class="row"><span class="grow">${e.name}
      <small>${e.bucket} · ${paymentDate(e)}${e.suggested && ' · unbestätigt'}</small></span><b>${euro(e.cents)}</b></div>`)}
  </details>`
}

function allowanceSteps({ left, pending = 0, days, usable, ceiling }) {
  const remaining = left - pending
  const field = (name, value) => h`<div class="spread"><span>${name}</span><b>${euro(value)}</b></div>`
  return h`<div class="allowanceSteps">
    ${field('Budget für den Zeitraum', sum(Object.values(d.budgetLimits)))}
    ${field('Bereits ausgegeben', -sum(Object.values(d.spending)))}
    ${pending > 0 && field('Im Budget übrig', left)}
    ${pending > 0 && field('Für offene Zahlungen reserviert', -pending)}
    ${field(pending ? 'Für Einkäufe im Plan übrig' : 'Im Budget übrig', remaining)}
    ${days > 0 && usable < remaining && h`<div class="coverageGap">
      ${field(d.safetyBuffer ? 'Nach Abzügen nicht verfügbar' : 'Davon nicht durch das Konto gedeckt', usable - remaining)}
      <small>${ceiling < 0 ? 'Es fehlen ' + euro(-ceiling) + ' für die geplanten Zahlungen' + (d.safetyBuffer ? ' und den Puffer.' : '.') :
        'Nach allen geplanten Kontobewegungen bleiben für Einkäufe nur ' + euro(usable) + '.'}</small>
    </div>`}
    ${remaining < 0 && h`<small class="negative">${euro(-remaining)} über Plan</small>`}
  </div>`
}

actions.allowanceDetails = () => {
  const { ceiling, usable, days, daily } = d.allowance
  const p = d.payday
  const row = (label, amount) => h`<div class="row spread"><span>${label}</span><b>${euro(amount)}</b></div>`
  function coverage() {
    if (!days) return note('Das erwartete Gehalt ist noch offen. Aktualisiere die Umsätze, um den neuen Zeitraum zu starten.', 'amber')
    if (p) return h`<div>
      ${row(p.shortfall ? 'Engpass am ' + long(p.lowDate) : 'Frei verfügbar bis ' + long(d.budgetPeriod.end), ceiling)}
      ${btn('paydayDetails', 'Eingänge und Abzüge anzeigen', 'textbtn')}
    </div>`
    const salary = d.income.salaryHeld
    const virtual = d.forecast.openingReserved - salary
    const payments = d.balance - d.forecast.openingReserved - d.safetyBuffer - ceiling
    return h`<div>
      ${row('Kontostand Haushalt', d.balance)}
      ${salary > 0 && row(salaryLabel(d.today), -salary)}
      ${virtual > 0 && row('Virtuell reserviert', -virtual)}
      ${d.safetyBuffer > 0 && row('Sicherheitspuffer', -d.safetyBuffer)}
      ${payments > 0 && row('Für offene Zahlungen', -payments)}
      ${row('Nach Abzügen', ceiling)}
      <small>Ohne Gehaltstermin rechnen wir bis Monatsende mit bestätigten Zahlungen.</small>
    </div>`
  }
  show(
    'Alltagsbudget',
    h`<div class="stack">
      <div>
        <b>${budgetDates()}</b>
        ${allowanceSteps(d.allowance)}
        ${d.budgetPeriod.prorated && h`<small>Grundbeträge zählen anteilig nach Tagen. Bestätigte Raten zählen vollständig im Zeitraum ihrer Fälligkeit.</small>`}
        ${pendingPayments(d.allowance.payments || [])}
      </div>
      ${coverage()}
      ${days > 0 && h`<div class="costSummary">
        <div class="spread"><b>Für den Alltag verfügbar</b><strong>${euro(usable)}</strong></div>
        <div class="spread"><span>${days} ${days === 1 ? 'Tag' : 'Tage'} inkl. heute</span><b>${euro(daily)} pro Tag</b></div>
      </div>
      <small>Es gilt der kleinere Betrag aus dem restlichen Plan und dem verfügbaren Geld, mindestens 0 €. Der Tagesbetrag berücksichtigt, wann das Geld auf dem Konto ist.</small>`}
      ${btn('go', 'Monatsbudget öffnen', 'primary full', 'budget')}
    </div>`,
  )
}
function allDay({ left, payments = [], days, usable, daily }) {
  const limits = d.budgetLimits
  const active = !d.budgetPeriod.offset
  const future = d.budgetPeriod.offset > 0
  const amount = future ? left - (d.allowance.pending || 0) : left
  const first = new Set([...Object.keys(limits), ...Object.keys(d.spending), ...payments.map((e) => e.bucket)])
  return h`<article class="day">
    ${tiles('Alltagsbudget', 'budget')}${periodLabel()}
    ${active && days > 0 && h`<b>Für weitere Einkäufe</b>`}
    <div class="line allowance"><strong class="${amount < 0 ? 'negative' : ''}">${active && days > 0 ? euro(usable) + ' verfügbar' : amount < 0 ? euro(-amount) + ' über Plan' : euro(amount) + (future ? ' für Einkäufe geplant' : ' im Plan übrig')}</strong></div>
    ${active && days > 0 ? allowanceSteps(d.allowance) : h`<small>von ${euro(sum(Object.values(limits)))}${future && payments.length > 0 && ' · ' + euro(d.allowance.pending) + ' für fällige Zahlungen abgezogen'}</small>`}
    ${active && h`<div class="line wrap">${btn('allowanceDetails', 'Berechnung anzeigen', 'textbtn')}${scenarioButton()}</div>`}
    ${first.size > 0 && h`<b class="allowanceHeading">${future ? 'Geplant je Kategorie' : 'Frei je Kategorie'}</b>`}
    ${Array.from(first).map((k) => {
      const { full, spent, open, remain } = categoryBalance(k)
      const tone = remain < 0 ? 'red' : remain === 0 ? 'muted' : percent(remain, full) <= 20 ? 'orange' : 'green'
      const label = remain < 0 ? euro(-remain) + ' über Plan' : euro(remain) + (future ? ' geplant' : ' frei')
      return btn(
        open || future ? 'limitDetails' : 'bucket',
        h`${glyph(k, tone)}<span class="grow">
          <span class="spread wrap"><b>${k}</b><b class="remaining ${tone}">${label}</b></span>
          <span class="bar ${tone}" aria-hidden="true">
            <span style="width:${percent(remain, full)}%"></span>
            ${open > 0 && h`<i style="width:${percent(Math.min(open, full - spent), full)}%"></i>`}
          </span>
          <small class="meterAmounts"><span>${future ? euro(full) + ' Budget' : euro(spent) + ' gebucht'}</span>
            ${open > 0 && h`<span>${euro(open)} reserviert</span>`}
          </small>
        </span>`,
        'meter row',
        k,
        k + ' · ' + euro(full) + ' geplant · ' + euro(spent) + ' gebucht · ' +
          (open ? euro(open) + ' reserviert · ' : '') + label,
      )
    })}
    ${active && !d.payday && d.income.salaryHeld > 0 && btn('go', h`${dot('calendar-days', 'blue')}<span class="grow">${salaryLabel(d.today)}<small>Im Kontostand reserviert</small></span><b>${euro(d.income.salaryHeld)}</b>${icon('chevron-right', 16)}`, 'row', 'income')}
    ${active && days > 0 && h`<div class="callout spread"><span class="line">${icon('calendar-days')} Noch ${days} ${days === 1 ? 'Tag' : 'Tage'}</span><b>${euro(daily)} pro Tag</b></div>`}
  </article>`
}
function savingsCard() {
  const movements = d.movements.filter(inBudget)
  const upcoming = d.payday?.events?.filter((e) => e.kind === 'saving')
  const items = d.goals.map((g) => ({
    ...g,
    warning: g.kind !== 'plan' && goalWarning(g),
    paid: sum(movements.filter((m) => m.goal === g.id && m.cents > 0), (m) => m.cents),
    open: g.account && upcoming
      ? sum(upcoming.filter((e) => e.goal === g.id), (e) => -e.cents)
      : g.open - (g.virtualPending || 0),
  }))
  function group(kind) {
    const goals = items.filter((g) => g.kind === kind)
    if (!goals.length && kind === 'reserve') return ''
    const paid = euro(sum(goals, (g) => g.paid))
    return h`${header(savingNames[kind], btn('budgetGoal', paid + (kind === 'reserve' ? ' zurückgelegt' : ' gespart'), 'textbtn', kind))}
      ${goals.slice(0, 3).map((g) => btn('goalDetail', h`${art(g.art)}<b class="grow">${g.name}</b><b>${euro(g.paid)}</b>${g.warning ? h`<span class="pill red">gefährdet</span>` : statusIcon(!g.open)}`, 'row', g.id))}
      ${!goals.length && btn('goalAdd', 'Sparziel anlegen', 'secondary full', 'goal')}`
  }
  return h`<article class="miniGoals">
    ${group('goal')}
    ${group('reserve')}
    ${items.filter((g) => g.kind === 'plan' && g.open > 0).map((g) => btn('goalDetail', h`${art(g.art)}<b class="grow">${g.name} · ${euro(g.open)} offen</b>${icon('chevron-right', 17)}`, 'row alert', g.id))}
  </article>`
}
function fixedCard(paid) {
  const open = (d.payday?.events || d.forecast.events).filter(
    (e) => e.kind === 'fixed' && e.date <= (d.budgetPeriod.end || d.today),
  )
  return h`<article class="fixed">
    ${header('Fixkosten', btn('go', euro(paid) + (d.budgetPeriod.prorated ? ' bezahlt' : ' von ' + euro(d.budgetFixed.housing + d.budgetFixed.fixed)), 'textbtn', 'fixed'))}
    ${open.length ? open.slice(0, 3).map((e) => btn('go', h`${logo(d.entries.find((x) => x.shop === e.name) || { shop: e.name })}<b class="grow">${e.name} · ${short(e.date)}</b><b>${euro(-e.cents)} offen</b>`, 'row alert', 'fixed')) : btn('go', 'Keine offene Zahlung im Zeitraum', 'callout full', 'fixed')}
  </article>`
}
function metrics({ left, usable, daily, days }, end) {
  const period = defaultHorizon() === 'period'
  function metric(label, shortLabel, value, detail, ic, page, action = 'go') {
    return btn(
      action,
      h`<span class="spread metricTitle"><span>${label}</span>${icon('chevron-right', 18)}</span><span class="shortTitle">${shortLabel}</span>
      <strong class="${value < 0 ? 'negative' : ''}">${value == null ? '–' : euro(value)}</strong><small>${detail}</small>${icon(ic, 39)}`,
      'metric',
      page,
    )
  }
  const child = sum(
    d.income.sources.filter((s) => s.kind === 'child'),
    (s) => s.monthly,
  )
  return h`<div class="metrics">
    ${balanceTile()}
    ${metric('Monatseinkommen', 'Einkommen', d.plan.income, child && d.plan.income === d.income.monthly ? 'Plan inkl. ' + euro(child) + ' Kindergeld' : 'Im Budget geplant', 'banknote', 'income')}
    ${metric(days ? 'Für Einkäufe verfügbar' : 'Rest im Plan', days ? 'Verfügbar' : 'Rest im Plan', days ? usable : left, days ? euro(daily) + ' pro Tag' : 'Gehalt ausstehend', 'shopping-basket', '', 'allowanceDetails')}
    ${metric(
      period ? (end ? 'Prognose zum ' + short(end.date) : 'Zeitraumende offen') : 'Monatsendprognose',
      period ? (end ? 'Bis ' + short(end.date) : 'Prognose') : 'Monatsende',
      end?.balance,
      end ? gapLabel(bufferGap(end)) : 'Gehalt ausstehend',
      'chart-line',
      'forecast',
    )}
  </div>`
}
function budgetCard() {
  const bonuses = d.income.bonuses || []
  const raises = d.income.raises
  return h`<article class="allocation">
    ${tiles('Monatsbudget', 'budget')}
    ${d.budgetPeriod.prorated ? h`<small class="budgetDates">Monatsbeträge für ${monthName(d.budgetPeriod.month)}</small>` : periodLabel()}
    ${planSummary(false)}
    ${bonuses.length > 0 && btn('bonusReview', h`${icon('gift', 18)}<span class="grow">Sonderzahlung prüfen</span><b>+${euro(bonuses[0].extra)}</b>${icon('chevron-right', 15)}`, 'row alert', bonuses[0].id)}
    ${raises.length > 0 && btn('go', h`${icon('chart-line', 18)}<span class="grow">Gehaltserhöhung prüfen</span>${icon('chevron-right', 15)}`, 'row callout', 'income')}
    ${!bonuses.length && !raises.length && btn('go', h`${icon('banknote', 18)}<span class="grow">Einnahmen prüfen</span>${icon('chevron-right', 16)}`, 'row callout', 'income')}
  </article>`
}
function draftHint() {
  if (d.automaticFrom)
    return h`<small class="draftHint">Automatisch aus ${monthName(d.automaticFrom)} übernommen
      ${ui.page === 'home' && btn('go', 'Budget anpassen', 'textbtn', 'budget')}</small>`
  if (d.planSaved) return ''
  const source = d.planSource ? 'Grundbeträge aus ' + monthName(d.planSource) : 'Automatischer Vorschlag'
  return h`<small class="draftHint">Entwurf für ${monthName(d.budgetPeriod.month)} · ${source}
    ${ui.page === 'home' && btn('go', 'Budget prüfen', 'textbtn', 'budget')}</small>`
}
function budgetUpdateBanner() {
  const report = d.budgetUpdate
  if (!report) return ''
  const pending = report.items.some((item) => !item.applied)
  return btn(
    'budgetUpdate',
    h`${icon('repeat-2')}<span class="grow">
      <b>${pending ? 'Frühere Zuordnungen prüfen' : 'Monatsplan beim Update angepasst'}</b>
      <small>${monthName(report.month)} · ${pending ? 'Auswahl prüfen' : 'Verschobene Beträge ansehen'}</small>
    </span>${icon('chevron-right', 17)}`,
    'row full ' + (pending ? 'alert' : 'callout'),
  )
}

actions.budgetUpdate = () => {
  const { month, items, amounts } = d.budgetUpdate
  const pending = items.some((item) => !item.applied)
  const applied = items.some((item) => item.applied)
  show(
    'Frühere Zuordnungen',
    h`<form id="budgetUpdate" class="stack">
      <b>Monatsplan für ${monthName(month)}</b>
      ${pending && h`<small>Bei „Noch zu prüfen“ ist unklar, ob der Betrag schon im Plan enthalten ist. Setze dort nur dann ein Häkchen, wenn er noch verschoben werden soll.</small>`}
      ${applied && h`<small>Die App hat die markierten Beträge bereits verschoben. Entferne das Häkchen, um eine Verschiebung rückgängig zu machen.</small>`}
      <div>${items.map((item) => h`<label class="row">
        <input type="checkbox" name="series" value="${item.id}" ${checked(item.applied)}>
        <span class="grow"><b>${item.name}</b>
          <small>${budgetName(item.source)} → ${budgetName(item.target)}</small>
          <small>${item.applied ? 'Automatisch verschoben' : 'Noch zu prüfen'}</small>
        </span><b>${euro(item.monthly)}</b>
      </label>`)}</div>
      <div class="costSummary" aria-live="polite"></div>
      ${submit('Prüfung abschließen')}
    </form>`,
  )
  const selected = () => new FormData(f).getAll('series')
  const f = form('budgetUpdate', () => save('budget-update', { month, selected: selected() }, 'Prüfung abgeschlossen'))
  f.onchange = () => {
    const ids = new Set(selected())
    const plan = { ...amounts }
    for (const item of items) {
      const change = (Number(ids.has(item.id)) - Number(item.applied)) * item.monthly
      plan[item.source] -= change
      plan[item.target] += change
    }
    const invalid = Object.values(plan).some((amount) => amount < 0)
    f.querySelector('.costSummary').innerHTML = h`
      ${Object.entries(plan).map(([key, amount]) => h`<div class="spread wrap">
        <span>${budgetName(key)}</span><b class="${amount < 0 ? 'negative' : ''}">${amount !== amounts[key] && euro(amounts[key]) + ' → '}${euro(amount)}</b>
      </div>`)}
      ${invalid && h`<small>Der bisherige Planbetrag reicht für diese Auswahl nicht aus.</small>`}`
    f.querySelector('[type=submit]').disabled = invalid
  }
  f.onchange()
}

function planCard(preview) {
  return h`<article class="plan">
    ${header('Monatsplan', h`<div class="line">${historyButton()}${ib('go', 'chevron-right', 'Details zu Monatsplan', 'budget')}</div>`)}
    ${draftHint()}
    ${d.budgetPeriod.prorated && h`<small>Anteiliges Grundbudget und alle fälligen Zahlungen</small>`}
    ${d.budgetPeriod.offset > 0 && btn('go', h`${glyph('Einkommen')}<span class="grow">Geplantes Einkommen</span><b>${euro(d.plan.income)}</b>${icon('chevron-right', 16)}`, 'row', 'income')}
    ${planRows(preview)}
  </article>`
}

function futureOverview() {
  const chart = futureChart()
  getMain().innerHTML = h`
    ${title('Übersicht', budgetPicker())}
    <div class="line wrap switchBack">${btn('today', 'Zum aktuellen Zeitraum', 'secondary')}</div>
    <div class="homegrid">
      ${chart ? h`${forecastSummary(chart)}${forecastCard(chart)}`
        : h`<article class="forecast">${header('Kontoprognose')}
          <p>${!d.activePeriod.end
            ? 'Dein Gehalt steht noch aus. Sobald der Eingang gebucht ist, lässt sich der nächste Zeitraum bestimmen.'
            : 'Die Vorschau braucht einen vollständigen Budgetzeitraum. Die Kontoprognose reicht bis zum ' + long(d.forecast.points.at(-1).date) + '.'}</p>
        </article>`}
      ${planCard(chart)}
      ${chart && h`${allDay(d.allowance)}<div class="side">${plannedEvents(chart.events)}</div>`}
    </div>`
  if (chart) bindTimeline(chart)
}

pages.home = () => {
  if (d.budgetPeriod.offset > 0) return futureOverview()
  const past = d.budgetPeriod.offset < 0
  const chart = forecastChart(forecastPoints())
  const available = d.allowance
  const pending = budgetRows().filter((r) => r.household && r.cents < 0 && !r.category && !r.goal)
  const ranked = ranking().slice(0, 5)
  const totals = ledgerTotals()
  getMain().innerHTML = h`
    ${title('Übersicht', h`${info.demo && h`<small class="stamp">${stamp()}</small>`}${budgetPicker()}`)}
    ${budgetUpdateBanner()}
    ${watchBanner()}
    ${!past && reminderBanner()}
    ${!d.accounts.length && h`<article class="emptyIntro"><h2>Dein erstes Konto</h2><p>Importiere deine Umsätze per CSV oder erfasse Buchungen von Hand.</p><div class="line wrap">${btn('csv', 'CSV importieren', 'primary')}${btn('account', 'Konto anlegen', 'secondary')}</div></article>`}
    ${past ? h`<div class="line wrap switchBack">${btn('today', 'Zum aktuellen Zeitraum', 'secondary')}${btn('balances', h`${icon('landmark', 16)} Letzte Kontostände`, 'textbtn')}</div>` : metrics(available, chart.points.at(-1))}
    ${!past && paydayCard()}
    ${!past && household().length > 0 && householdSummary()}
    ${!past && costChangeBanner()}
    <div class="homegrid">
      ${
        past
          ? h`<article class="hero">${btn('go', h`<h2>Geplantes Einkommen</h2>${icon('chevron-right')}`, 'incomeLink', 'income', 'Einnahmen anzeigen')}<div class="spread amount"><strong>${euro(d.plan.income)}</strong>${icon('wallet', 66)}</div>
        ${planSummary(true)}
      </article>`
          : budgetCard()
      }
      ${
        past
          ? h`<article class="forecast">${header('Monatsvergleich', btn('showEntries', 'Umsätze', 'secondary', 'budget'))}
          ${d.monthlyReviews.at(-1).count ? reviewBody(d.monthlyReviews.at(-1)) : empty('Keine Buchungen in diesem Zeitraum.')}</article>`
          : forecastCard(chart)
      }
      ${planCard()}
      ${allDay(available)}
      <div class="side">${past ? h`<article>${header('Fixkosten')}${totals.fixed.map((x) => btn('bookingEdit', h`${logo(x)}<b class="grow">${x.shop}</b>${euro(-x.cents)}`, 'row', x.id))}</article>` : h`${fixedCard(totals.paid)}${savingsCard()}`}</div>
    </div>
    <div class="grid two bottom">
      <article>${tiles('Top-Zahlungsempfänger', 'top')}${ranked.map((item, n) => rankRow(item, n))}${!ranked.length && empty('Noch keine Ausgaben.')}</article>
      <article>${header('Zu prüfen')}
        ${btn('openEntries', h`${dot('inbox')}<span class="grow">Buchungen ohne Kategorie</span><b>${pending.length}</b>${icon('chevron-right', 16)}`, 'row')}
        ${btn('go', h`${dot('repeat-2', 'blue')}<span class="grow">Mögliche Wiederholungen</span><b>${d.series.filter((x) => x.status === 'suggested').length}</b>${icon('chevron-right', 16)}`, 'row', 'fixed')}
        ${btn('go', h`${dot('store', 'purple')}Händler & Zuordnungsregeln`, 'row', 'rules')}
        ${d.accounts.some((a) => a.csv) && btn('sync', h`${icon('file-up')} CSV aktualisieren`, 'secondary full')}
        ${d.accounts.some((a) => !a.iban) && btn('newBooking', h`${icon('plus')} Buchung erfassen`, 'secondary full')}
      </article>
    </div>`
  bindTimeline(chart)
}
actions.today = () => actions.budgetStep(0)
actions.budgetStep = async (step) => {
  ui.budgetOffset = step ? d.budgetPeriod.offset + Number(step) : 0
  await reload()
  render()
}
function forecastBudget({ points, budgetEnd }) {
  const end = points.filter((p) => p.date <= budgetEnd).at(-1)
  const left = end?.estimateLeft ?? d.forecast.budgetLeft
  return h`<div class="row spread forecastBudget ${left < 0 ? 'orange' : ''}">
    <span>${end ? 'Geschätzter Budgetrest am ' + short(end.date) : 'Aktueller Rest im Alltagsbudget'}</span>
    <b>${euro(left)}</b>
  </div>`
}
function plannedEvents(events) {
  return h`<article class="plannedEvents">${header('Geplante Kontobewegungen', ui.page === 'forecast' && stamp())}
    ${events.map((e) => h`<div class="row">${dot(flowIcons[e.kind])}<div class="grow"><b>${e.name}</b><small>${paymentDate(e)} · ${e.bucket || flowNames[e.kind]}</small></div><b>${euro(e.cents)}</b></div>`)}
    ${!events.length && empty('Noch keine bestätigte Zahlung im Zeitraum.')}</article>`
}
function forecastSummary(chart) {
  const { points, opening } = chart
  const last = points.at(-1)
  const low = points.reduce((a, p) => (a.balance <= p.balance ? a : p))
  const virtual = last.reserved - last.salaryHeld
  const buffer = activeBuffer()
  const after = afterReservations(last)
  return h`<article class="forecastSummary">${header('Prognose für den ' + long(last.date))}
      <div class="spread wrap"><strong class="big ${last.balance < 0 ? 'negative' : ''}">${euro(last.balance)}</strong>
        <small>${household().length > 1 ? 'Kontostand Haushalt' : 'Kontostand'}</small></div>
      ${opening && h`<div class="row spread">Startsaldo am ${short(points[0].date)}<b class="${opening.balance < 0 ? 'negative' : ''}">${euro(opening.balance)}</b></div>
        ${opening.estimateBalance !== opening.balance && h`<small>Die blaue Schätzung startet mit ihrem eigenen Vortageswert von ${euro(opening.estimateBalance)}.</small>`}`}
      <div class="row spread">${opening ? 'Niedrigster Tagesendstand am ' : 'Tiefstand am '}${short(low.date)}<b class="${low.balance < 0 ? 'negative' : ''}">${euro(low.balance)}</b></div>
      <div class="row spread">Virtuelle Reservierungen <b>${euro(virtual)}</b></div>
      ${last.salaryHeld > 0 && h`<div class="row spread">${salaryLabel(last.date)} <b>${euro(last.salaryHeld)}</b></div>`}
      <div class="row spread">Nach Reservierungen <b class="${after < 0 ? 'negative' : ''}">${euro(after)}</b></div>
      ${d.safetyBuffer > 0 && h`<div class="row spread">Sicherheitspuffer <b>${euro(d.safetyBuffer)}</b></div>
        <div class="row spread">Abstand zum Mindestbetrag <b class="${after < d.safetyBuffer ? 'negative' : ''}">${euro(after - d.safetyBuffer)}</b></div>`}
      ${!opening && d.activeOpening && h`<div class="row spread">${buffer < 0 ? 'Fehlbetrag im Monatsplan' : d.safetyBuffer ? 'Unverplantes Einkommen' : 'Puffer aus unverplantem Einkommen'} <b class="${buffer < 0 ? 'negative' : ''}">${euro(buffer)}</b></div>
        <small>${deficit(d.activeOpening) > 0 && 'Das Minus zu Beginn von ' + euro(deficit(d.activeOpening)) + ' ist im Plan berücksichtigt. '}Die Prognose rechnet ab dem aktuellen Kontostand.</small>`}
      ${forecastBudget(chart)}
      ${opening ? h`<small>Der Startsaldo gilt vor den ersten Buchungen. Die Prognose berücksichtigt bestätigte Zahlungstermine und Sparraten.</small>` : scenarioButton()}
    </article>`
}
pages.forecast = () => {
  const period = defaultHorizon() === 'period' && d.payday.days > 0
  const preview = futureChart()
  const selected = preview && d.budgetPeriod.offset > 0
  const horizons = [
    ...(preview ? [['preview', selected ? 'Gewählter Zeitraum' : 'Nächster Zeitraum']] : []),
    ...(period ? [['period', 'Zeitraumende']] : []),
    ['month', 'Monatsende'],
    ['30', '30 Tage'],
    ['90', '90 Tage'],
    ['365', '1 Jahr'],
  ]
  const initial = selected ? 'preview' : period ? 'period' : 'month'
  const horizon = horizons.some(([key]) => key === ui.sub) ? ui.sub : initial
  const chart = horizon === 'preview' ? preview : forecastChart(forecastPoints(horizon))
  const { points, events } = chart
  const last = points.at(-1)
  const separate = d.goals.filter((g) => g.account && g.next && g.next <= last.date &&
    (!chart.opening || g.next >= points[0].date))
  getMain().innerHTML = h`${title(
    'Kontoprognose',
    h`<div class="seg">${horizons.map(([key, name]) => btn('horizon', name, key === horizon ? 'chosen' : '', key))}</div>`,
    'home',
  )}
    <div class="grid forecastGrid">${forecastCard(chart)}${forecastSummary(chart)}</div>
    ${forecastDetails(points)}
    ${accountPanel(points)}
    ${
      horizon === '365' &&
      d.income.seasonal?.length > 0 &&
      h`<article class="seasonal">
      ${header('Mögliche Sonderzahlungen')}
      <small>Ähnliche Zahlungen im selben Monat in zwei aufeinanderfolgenden Jahren. Diese Beträge sind unsicher und bleiben außerhalb der Prognose.</small>
      ${d.income.seasonal.map((s) => h`<div class="row">${dot('gift', 'orange')}<span class="grow"><b>${d.income.types[s.kind]}</b><small>${s.name} · ${monthName(s.month)}</small></span><b>ca. ${euro(s.amount)}</b></div>`)}
    </article>`
    }
    ${separate.map((g) => note(g.name + ' am ' + short(g.next) + ' · ' + euro(g.target) + ' vom separaten Konto rechtzeitig bereitstellen. Rücküberweisungen sind nicht eingerechnet.', 'amber'))}
    ${plannedEvents(events)}`
  bindTimeline(chart)
  bindBreakdown()
  bindAccounts(points)
}
actions.horizon = (k) => {
  ui.sub = k
  render()
}

function budgetLink(action, key, name, detail, editable = true) {
  const bills = periodCosts(key)
  return btn(
    action,
    h`${glyph(name)}<span class="grow"><b>${name}</b><small>${detail}</small>
      ${bills.map((item) => h`<small>${euro(item.amount)} · ${billLabel(item)}</small>`)}
      ${adjustment(key)}
      ${editable && allDue(key) > 0 && h`<small class="periodBase"></small>`}
    </span>${icon('chevron-right', 17)}`,
    'line grow budgetLink',
    key,
  )
}

const budgetField = (key, total) => cash(key, allDue(key) ? 'Gesamt in €' : '', total)

function costRow(key, value, proposed) {
  const calculated = periodCost(key)
  const groups = costSeries(key).filter(visibleCost)
  const singles = singleCosts(key)
  const count = groups.length === 1 ? '1 Zahlung' : groups.length + ' Zahlungen'
  const pending = groups.some((s) => s.status === 'suggested')
  // Fill empty positions in the draft only. The saved plan still applies until submission.
  const fill = !value && calculated > 0 && d.budgetPeriod.offset >= 0 &&
    (proposed || !d.planSaved || (!scheduled(key) && !d.plan[key]))
  let detail = groups.length
    ? (pending ? 'Vorschlag' : count) + ' · ' + euro(calculated)
    : periodCosts(key).length ? 'Monatsbetrag' : 'Keine Serie erkannt'
  if (singles.length)
    detail = (groups.length ? detail + ' · ' : '') + 'Einzeln gebucht ' + euro(sum(singles, (r) => -r.cents))
  return h`<div class="row">
    ${budgetLink('costDetails', key, costNames[key], detail + (fill ? ' · bisher 0 €' : ''))}
    ${budgetField(key, (fill ? calculated : value) + draftBills(key, proposed))}
  </div>`
}

function costItem(s) {
  const row = entry(s.last)
  const items = instalments(s)
  const frequency = s.period === 'week' ? euro(-row.cents) + ' pro Woche' : periodName(s.period)
  const status = s.ended ? 'Beendet' : s.status === 'confirmed' ? 'Bestätigt' : 'Vorschlag'
  return h`<section class="costItem"><div class="line">${btn(
    'costBookings',
    h`${logo(row)}<span class="grow"><b>${row.shop}</b>
      <small>${frequency}${row.category && ' · ' + row.category} · ${status}${s.costGroup && ' · Manuell zugeordnet'}</small>
      ${items
        ? h`<small>${items.map((item) => short(item.date) + ' ' + billStatus(item) + (items.length > 1 ? ' ' + euro(item.amount) : '')).join(' · ') || 'Kein Termin im Zeitraum'}</small>`
        : h`<small>${s.count === 1 ? '1 Buchung' : s.count + ' Buchungen'} · zuletzt ${long(row.date)}</small>`}
    </span><b>${euro(items ? billTotal(items) : s.monthly)}</b>${icon('chevron-right', 16)}`,
    'row grow',
    s.id,
  )}
    ${ib('assignCost', 'pencil', 'Zuordnung ändern für ' + row.shop, s.id)}
  </div></section>`
}

function transferHint(select, source, target, monthly) {
  select.setCustomValidity('')
  if (!monthly || source === target) return ''
  const budget = $('#budget')
  const draftAmount = (key) => {
    const field = budget.elements.namedItem(key)
    return field ? inputAmount(field) : 0
  }
  if (budget) {
    for (const key of [source, target]) {
      const value = draftAmount(key)
      if (value === null || value < 0) {
        const warning = 'Bitte zuerst den Betrag für „' + budgetName(key) + '“ im Budgetentwurf vervollständigen.'
        select.setCustomValidity(warning)
        return warning
      }
    }
  }
  const planned = Object.hasOwn(costNames, source) ? d.plan[source] : d.plan.limits[source] || 0
  const amount = Math.min(monthly, planned)
  const when = monthName(d.budgetPeriod.month)
  let hint = amount
    ? 'Für ' + when + ' verschiebt die App ' + euro(amount) + ' von „' + budgetName(source) + '“ nach „' + budgetName(target) + '“.'
    : 'Für „' + budgetName(source) + '“ sind 0 € eingeplant. Die Planbeträge bleiben gleich.'
  if (amount && amount < monthly)
    hint += ' Für den vollen Monatsbetrag von ' + euro(monthly) + ' reicht der bisherige Planbetrag nicht aus.'
  if (budget) {
    const draft = Math.min(monthly, Math.max(0, draftAmount(source) - scheduled(source) - rateChange(source)))
    if (draft !== amount) hint += ' Im offenen Entwurf werden ' + euro(draft) + ' verschoben.'
  }
  return hint
}

function movedAutomaticRates(before, after, source, target) {
  // Creating a limit can also change the automatic assignment of unrelated series.
  const moved = new Set(after.filter((s) => s.monthlyKey === target).map((s) => s.id))
  return monthlyTotal(before.filter((s) => s.periodCost && s.monthlyKey === source && moved.has(s.id)))
}

export async function changeBudgetItem(action, params) {
  const budget = $('#budget')
  const draft = budget && new FormData(budget)
  const previous = d.suggested
  const previousSeries = d.series
  const limitKeys = budget ? Array.from(budget.querySelectorAll('#limitRows input'), (el) => el.name) : []
  const proposed = ui.sub === 'suggest' || ui.setup === 5
  const unchanged = new Set(limitKeys.filter((key) => inputAmount(budget.elements[key]) === draftLimit(key, proposed)))
  const stored = {}
  if (draft) {
    // Keep dated charges out of transfers. Restoring the new schedule below
    // also handles a booking that moved to another category during this edit.
    for (const key of [...Object.keys(costNames), ...limitKeys]) {
      const value = inputAmount(budget.elements[key])
      if (value === null) continue
      const base = value - scheduled(key) - rateChange(key)
      draft.set(key, cashValue(base))
      if (Object.hasOwn(costNames, key) && base >= 0) stored[key] = storedCost(key, base)
    }
  }
  const { transfer } = await api(action, { ...params, budgetOffset: d.budgetPeriod.offset })
  await reload()
  if (!budget) {
    render()
    return transfer
  }
  // Keep the draft, including partially typed values and added or removed limits.
  if (transfer) {
    // A rate leaving Auto was already budgeted by date, even if the saved
    // fixed amount was zero. In reverse it will now be counted by date.
    const { source, target, monthly } = transfer
    const debit = draft.has(source) ? cents(draft.get(source)) : 0
    const credit = draft.has(target) ? cents(draft.get(target)) : 0
    const fromAuto = movedAutomaticRates(previousSeries, d.series, source, target)
    const toAuto = movedAutomaticRates(d.series, previousSeries, target, source)
    const amount = Math.min(monthly, debit + fromAuto)
    if (amount > 0) {
      if (!draft.has(target)) limitKeys.push(target)
      draft.set(source, cashValue(debit + fromAuto - amount))
      draft.set(target, cashValue(credit + Math.max(0, amount - toAuto)))
    }
  }
  pages.budget(limitKeys)
  const updated = $('#budget')
  for (const [key, value] of draft) {
    if (!transfer && Object.hasOwn(stored, key)) {
      const amount = stored[key] === previous[key] ? d.suggested[key] : stored[key]
      updated.elements[key].value = cashValue(Math.max(0, amount - includedRates()[key] + rateChange(key)) + scheduled(key))
      continue
    }
    // Editing a booking may change the recurring total in an untouched field.
    if (!transfer && unchanged.has(key)) continue
    const old = budget.elements.namedItem(key)
    updated.elements[key].value = key === 'income' || (old && inputAmount(old) === null)
      ? value : cashValue(Math.max(0, cents(value) + scheduled(key) + rateChange(key)))
  }
  updated.oninput()
  return transfer
}

actions.categoryBudget = (selected) => {
  const categories = alphabetical(Object.keys(d.categoryDefaults))
  const selectedCategory = selected || (categories.includes('Wohnen') ? 'Wohnen' : categories[0])
  const targets = (key) => [['', 'Auto · ' + budgetName(key)], ...Object.entries(costNames), ...limitNames()]
  show(
    'Kategorien zuordnen',
    h`<form id="categoryBudget" class="stack">
      ${select('category', 'Ausgabenkategorie', categories, selectedCategory)}
      <div id="categoryTargets" class="stack"></div>
      <small id="transferHint" aria-live="polite" hidden></small>
      <small>Die Zuordnung gilt für alle Zeiträume und Haushaltskonten. Manuell zugeordnete Serien behalten ihren Budgetposten. Alle anderen Planbeträge bleiben gleich.</small>
      ${submit('Zuordnung speichern')}
    </form>
    ${
      Object.keys(d.categoryAssignments).length > 0 &&
      h`<h3 class="smalltitle">Eigene Zuordnungen</h3>
      ${alphabetical(Object.keys(d.categoryAssignments)).map((category) => {
        const { single, recurring } = d.categoryAssignments[category]
        return btn(
          'categoryBudget',
          h`${glyph(category)}<span class="grow"><b>${category}</b>
          ${single && h`<small>Einzeln · ${budgetName(single)}</small>`}
          ${recurring && h`<small>Regelmäßig · ${budgetName(recurring)}</small>`}</span>${icon('pencil', 16)}`,
          'row',
          category,
        )
      })}`
    }`,
  )
  const f = form('categoryBudget', async (values) => {
    const transfer = await changeBudgetItem('assign-category', values)
    close()
    toast(transfer
      ? 'Zuordnung gespeichert · ' + euro(transfer.amount) + ' verschoben'
      : 'Zuordnung für „' + values.category + '“ gespeichert')
  })
  const category = f.elements.category
  category.onchange = () => {
    const defaults = d.categoryDefaults[category.value]
    const current = d.categoryAssignments[category.value] || {}
    const single = defaults.single.find((key) => Object.hasOwn(d.plan.limits, key)) || 'Sonstiges'
    $('#categoryTargets').innerHTML = h`
      ${select('single', 'Einzelbuchungen', targets(single), current.single)}
      ${select('recurring', 'Wiederkehrende Zahlungen', targets(defaults.recurring), current.recurring)}
      <small>Bei „Auto“ zählen bestätigte Zahlungen zu „${budgetName(defaults.recurring)}“. Beim passenden Kategorienlimit kommt jede Zahlung am jeweiligen Termin zum Grundbetrag hinzu.</small>`
    const source = current.recurring || defaults.source
    const groups = d.series.filter((s) =>
      s.monthlyKey === source && !s.costGroup && s.costCategory === category.value)
    const monthly = monthlyTotal(groups)
    const recurring = f.elements.recurring
    const hint = $('#transferHint')
    recurring.onchange = () => {
      hint.textContent = transferHint(recurring, source, recurring.value || defaults.source, monthly)
      if (hint.textContent && groups.some((s) => s.periodCost) && recurring.validity.valid)
        hint.textContent = 'Die automatische Aufrechnung entfällt. Der Monatsbetrag von ' + euro(monthly) +
          ' wird bei der manuellen Zuordnung im Grundbetrag berücksichtigt.'
      hint.hidden = !hint.textContent
    }
    recurring.onchange()
  }
  category.onchange()
}

actions.assignCost = (id, button) => {
  const group = d.series.find((s) => s.id === id)
  const manual = group.costGroup
  const selected = manual && !Object.hasOwn(costNames, manual) ? 'limit:' + manual : manual || 'auto'
  const singleTarget = d.categoryAssignments[entry(group.last).category]?.single
  const singleCost = Object.hasOwn(costNames, singleTarget)
  const item = button.closest('.costItem')
  const expanded = item.querySelector('#assignment')
  $('#assignment')?.remove()
  if (expanded) return
  item.insertAdjacentHTML(
    'beforeend',
    h`<form class="stack" id="assignment">
    ${select(
      'assignment',
      'Budgetposten für diese Serie',
      [
        ['auto', 'Automatisch · ' + budgetName(group.automaticKey)],
        ...Object.entries(costNames),
        ...limitNames().map((key) => ['limit:' + key, key]),
        ['variable', singleCost ? 'Als Einzelbuchungen behandeln' : 'Variable Ausgabe'],
      ],
      selected,
    )}
    <small aria-live="polite"></small>
    <div class="line wrap">${submit('Zuordnung speichern')}${btn('cancelAssignment', 'Abbrechen', 'textbtn')}</div>
    ${btn('editCostBooking', h`Letzte Buchung bearbeiten ${icon('chevron-right', 16)}`, 'textbtn', id)}
  </form>`,
  )
  const f = form('assignment', async ({ assignment }) => {
    const transfer = await changeBudgetItem('assign-cost', { id, last: group.last, assignment })
    const row = entry(group.last)
    const target = row.costKey || (row.monthlyCost && row.assignedBucket)
    actions.costDetails(group.budgetKey)
    const message =
      target && target !== group.budgetKey
        ? btn(
            'costDetails',
            h`${row.shop} jetzt unter „${budgetName(target)}“ ${icon('chevron-right', 16)}`,
            'textbtn',
            target,
          )
        : target
          ? 'Zuordnung gespeichert.'
          : row.shop + ' zählt jetzt zu den variablen Ausgaben.'
    const detail = transfer && h`<small>${euro(transfer.amount)} im Monatsplan verschoben</small>`
    $('#dialog .costSummary').insertAdjacentHTML('afterend', note(h`${message}${detail}`))
  })
  const selectGroup = f.elements.assignment
  selectGroup.onchange = () => {
    const source = group.automatic ? d.categoryDefaults[group.costCategory]?.source : group.automaticKey
    const target = selectGroup.value === 'auto'
      ? source || group.automaticKey
      : selectGroup.value.replace(/^limit:/, '')
    const monthly = selectGroup.value === 'variable' ? 0 : group.monthly
    const hint = transferHint(selectGroup, group.monthlyKey, target, monthly)
    f.querySelector('small').textContent =
      selectGroup.value === 'variable'
        ? singleCost
          ? 'Beendet die Wiederholung. Die letzte Buchung zählt dann einzeln zu „' +
            costNames[singleTarget] +
            '“.'
          : 'Beendet die Wiederholung für diese Serie. Die Buchungen zählen zu den variablen Ausgaben und künftige Termine entfallen in der Kontoprognose.'
        : hint || 'Gilt für diese Serie und künftige passende Buchungen. Kategorie und Bestätigungsstatus bleiben erhalten.'
  }
  selectGroup.onchange()
  selectGroup.focus({ preventScroll: true })
  f.scrollIntoView({ block: 'nearest' })
}
actions.cancelAssignment = () => {
  const f = $('#assignment')
  f.closest('.costItem').querySelector('[data-act=assignCost]').focus()
  f.remove()
}

const saveCostBooking = (group) => async (params) => {
  await changeBudgetItem('edit', params)
  actions.costDetails(d.series.find((s) => s.id === group.id)?.budgetKey || group.budgetKey)
}
actions.editCostBooking = (id) => {
  const group = d.series.find((s) => s.id === id)
  editBooking(group.last, saveCostBooking(group))
}
actions.costBookings = (id) => {
  const group = d.series.find((s) => s.id === id)
  actions.matches(
    d.entries.filter((r) => r.series === id),
    entry(group.last).shop,
    btn(
      'costDetails',
      h`${icon('arrow-left', 16)} ${budgetName(group.budgetKey)}`,
      'textbtn',
      group.budgetKey,
    ),
    saveCostBooking(group),
  )
}

function billDetails(items) {
  if (!items.length) return ''
  return h`<h3 class="smalltitle">Fällige Zahlungen im Zeitraum</h3>
    ${items.map((item) => {
      const row = entry(item.entry)
      return btn(item.booked ? 'editSingleCost' : 'seriesMatches',
        h`${logo(row)}<span class="grow"><b>${row.shop}</b>
          <small>${periodName(row.period)} · ${long(item.date)} · ${billStatus(item)}</small>
        </span><b>${euro(item.amount)}</b>${icon('chevron-right', 16)}`,
        'row periodCost', item.booked ? row.id : row.series)
    })}`
}

actions.costDetails = (key) => {
  if (!Object.hasOwn(costNames, key)) return actions.limitDetails(key)
  const groups = costSeries(key).filter(visibleCost).sort((a, b) => b.monthly - a.monthly)
  const singles = singleCosts(key)
  const bills = periodCosts(key)
  const total = periodCost(key) + billTotal(bills)
  const paid = sum(
    budgetRows().filter((r) => r.costKey === key),
    (r) => -r.cents,
  )
  const field = $('#budget')?.elements[key]
  const amount = field ? inputAmount(field) : d.budgetFixed[key]
  const pending = groups.some((s) => s.status === 'suggested')
  show(
    costNames[key],
    h`<div class="costSummary">
      <div class="spread"><b>Für den Zeitraum berechnet</b><strong>${euro(total)}</strong></div>
      ${amount !== null && amount !== total && h`<div class="spread"><span>${field ? 'Im Entwurf' : 'Im Monatsplan'}</span><b>${euro(amount)}</b></div>`}
      ${paid > 0 && h`<div class="spread wrap"><span>Gebucht · ${budgetDates()}</span><b>${euro(paid)}</b></div>`}
    </div>
    ${field && amount !== total && btn('useCost', euro(total) + ' einsetzen', 'secondary full', key)}
    ${groups.map(costItem)}
    ${billDetails(bills)}
    ${!groups.length && !singles.length && !bills.length && empty('Keine wöchentlichen oder monatlichen Ausgaben erkannt. Du kannst in einer Buchung die Wiederholung festlegen.')}
    ${groups.some((s) => s.period === 'week' && !s.firstBill) && h`<small>Wöchentliche Vorschläge rechnen wir mit 52 Wochen pro Jahr auf einen Monat um.</small>`}
    ${pending && note('Vorschläge sind mitgerechnet. Erst nach Bestätigung unter „Fixkosten“ erscheinen die Termine in der Kontoprognose.')}
    ${
      singles.length > 0 &&
      h`<div class="spread smalltitle"><b>Einzelbuchungen · ${budgetDates()}</b><b>${euro(sum(singles, (r) => -r.cents))}</b></div>
      ${singles.map((r) => btn(r.split ? 'bookingEdit' : 'editSingleCost', h`${logo(r)}<span class="grow"><b>${r.shop}</b><small>${long(r.date)} · ${r.category}</small></span><b>${euro(-r.cents)}</b>${icon('chevron-right', 16)}`, 'row', r.id))}
      <small>Einzelbuchungen erhöhen die laufenden Monatskosten nicht.</small>`
    }
    ${historyButton(key)}
    ${!field && btn('go', 'Monatsbudget öffnen', 'secondary full', 'budget')}`,
    true,
  )
}
actions.editSingleCost = (id) => {
  const key = entry(id).costKey
  editBooking(id, async (params) => {
    await changeBudgetItem('edit', params)
    actions.costDetails(entry(id).costKey || key)
  })
}

actions.limitDetails = (key) => {
  const draft = $('#limitRows')
  const keys = draft
    ? Array.from(draft.querySelectorAll('input'), (input) => input.name)
    : Object.keys(d.budgetLimits)
  const rows = budgetRows().filter(
    (r) => r.bucket && (r.assignedBucket || d.bucketChoices[r.category].find((k) => keys.includes(k))) === key,
  )
  const groups = regularSeries(key).filter(visibleCost)
  const regular = regularAmount(key)
  const total = regular + scheduled(key)
  const pending = monthlyTotal(groups.filter((s) => s.status === 'suggested'))
  const field = $('#budget')?.elements.namedItem(key)
  const automatic = costSeries(key).filter((s) => s.periodCost && visibleCost(s))
  const open = periodCosts(key).filter((item) => !item.booked && !entry(item.entry).monthlyCost)
  actions.matches(
    rows,
    key,
    h`${!draft && pendingPayments((d.allowance.payments || []).filter((e) => e.bucket === key))}
      ${groups.length > 0 && h`<div class="spread wrap smalltitle"><b>Regelmäßige Zahlungen im Zeitraum</b><b>${euro(regular)}</b></div>
      ${groups.map(costItem)}
      ${groups.some((s) => s.period === 'week' && !s.firstBill) && h`<small>Wöchentliche Vorschläge rechnen wir mit 52 Wochen pro Jahr auf einen Monat um.</small>`}
      ${pending > 0 && note('Davon ' + euro(pending) + ' aus unbestätigten Vorschlägen. Prüfe sie unter „Fixkosten“.')}`}
      ${automatic.length > 0 && h`<h3 class="smalltitle">Automatisch im Zeitraum eingeplant</h3>
      ${automatic.map(costItem)}`}
      ${billDetails(open)}
      ${field && total > 0 && inputAmount(field) !== total && btn('useCost', euro(total) + ' einsetzen', 'secondary full', key)}
      ${historyButton(key)} ${remainingButton(key)}
      ${(groups.length > 0 || automatic.length > 0 || open.length > 0) && h`<h3 class="smalltitle">Gebucht im Zeitraum</h3>`}
      <div class="costSummary spread wrap"><b>${budgetDates()}</b><strong>${euro(sum(rows, (r) => -r.cents))}</strong></div>`,
    async (params) => {
      await changeBudgetItem('edit', params)
      actions.limitDetails(key)
    },
  )
}

pages.budget = (limitKeys) => {
  const proposed = ui.sub === 'suggest' || ui.setup === 5
  const p = proposed ? d.suggested : d.plan
  const over = !proposed && d.allowance.left < 0
  // Initialise once. Rebuilding the rows after a manual edit must also keep a typed zero.
  const limits = Object.fromEntries((limitKeys || Object.keys(p.limits)).map((key) => [key, draftLimit(key, proposed)]))
  getMain().innerHTML = h`${title(proposed ? 'Dein Budgetvorschlag' : 'Monatsbudget', budgetPicker(), ui.setup ? '' : 'home')}
    <form id="budget" class="grid planGrid"><article>${header('Monatsplan', !ui.setup && btn('suggest', 'Vorschlag ansehen', 'secondary'))}
    ${!proposed && draftHint()}
    <div class="${over ? 'alert' : 'callout'} spread wrap budgetPeriod">
      <span><b>${budgetDates()}</b>
        ${!proposed && h`<small>Alltag · ${euro(sum(Object.values(d.spending)))} von ${euro(sum(Object.values(d.budgetLimits)))} ausgegeben</small>`}
        ${over && h`<b class="negative">${euro(-d.allowance.left)} über Plan</b>`}
      </span>
      ${remainingButton()}
      ${!ui.setup && historyButton()}
      ${!ui.setup && (!d.budgetPeriod.offset
        ? btn('showEntries', 'Umsätze ansehen', 'textbtn', 'budget')
        : btn('today', 'Zum aktuellen Zeitraum', 'textbtn'))}
      ${d.budgetPeriod.prorated && h`<small>Du bearbeitest die Grundbeträge für ${monthName(d.budgetPeriod.month)}. Im Zeitraum zählen diese anteilig nach Tagen und fällige Zahlungen in voller Höhe.</small>`}
    </div>
    <div class="budgetRows">
      <div class="row">${glyph('Einkommen')}<b class="grow">Nettoeinkommen</b>${cash('income', '', p.income)}</div>
      <div class="incomeBudget">${!ui.setup && btn('go', h`${icon('chart-line', 17)} Einnahmen prüfen ${icon('chevron-right', 16)}`, 'textbtn', 'income')}
      ${d.income.monthly > 0 && btn('incomeSuggestion', euro(d.income.monthly) + ' einsetzen', 'textbtn')}
      <small>${d.income.sources.length ? 'Aus regelmäßigen Einnahmen · ohne Sonderzahlungen und Erstattungen' : 'Noch keine Serie erkannt. Du kannst dein Einkommen selbst eintragen.'}</small></div>
      ${Object.keys(costNames).map((key) => costRow(key, proposed ? periodCost(key) : plannedBase(key), proposed))}
      <div id="limitRows"></div>
      <div class="line wrap">${btn('addLimit', h`${icon('plus')}Kategorie ergänzen`, 'textbtn')}
      ${btn('categoryBudget', h`${icon('tags')}Kategorien zuordnen`, 'textbtn')}</div>
      ${savingsRows()}
    </div></article>
    <div class="stack"><article class="hero" id="budgetSummary"></article>
    <article>${header('Wie entsteht dein Vorschlag?')}
    <p>Rechts bearbeitest du das Gesamtbudget. Die aufgeführten Zahlungen sind darin schon enthalten. Im nächsten Zeitraum zählen nur die dann fälligen Termine.</p>
    <p>Für bestätigte Serien zählt jeder Termin im Zeitraum. Fallen zwei Monatsraten an, planen wir beide ein. Eine passende Buchung ersetzt den offenen Termin. Tippe auf die Kategorie, um die Termine zu prüfen.</p>
    <p>Der Median zeigt die Einzelkäufe aus bis zu zwölf abgeschlossenen ${d.suggested.salaryPeriods ? 'Gehaltszeiträume' : 'Monaten'}. Ohne zugeordnete regelmäßige Zahlungen runden wir ihn für den Vorschlag auf die nächsten 50 € auf.</p>
    ${note(d.suggested.samples ? d.suggested.samples + ' vollständige Zeiträume in der Auswertung.' : 'Zu wenig Historie. Bitte die vorläufigen Werte prüfen.', 'amber')}
    <p>Unter „Kategorien zuordnen“ wählst du den Budgetposten. Bei automatischer Zuordnung haben eigene Limits Vorrang. Übrige variable Ausgaben zählen zu „Freizeit & Alltag“ oder „Sonstiges“.</p>
    ${submit('Budget übernehmen')}<small>Speichert deine Änderungen für ${monthName(d.budgetPeriod.month)}. Zu Beginn des nächsten Zeitraums übernimmt die App den Plan automatisch, sofern du noch keinen eigenen gespeichert hast.</small>
    ${ui.setup ? btn('step', 'Zurück', 'textbtn', '4') : proposed && btn('go', 'Änderungen verwerfen', 'textbtn', 'budget')}</article></div></form>`
  const readLimits = () =>
    Object.fromEntries(
      Array.from(document.querySelectorAll('#limitRows input'), (input) => [input.name, cents(input.value)]),
    )
  function update() {
    try {
      const income = cents(f.elements.income.value)
      const totals = { ...readLimits(), housing: cents(f.elements.housing.value), fixed: cents(f.elements.fixed.value) }
      // Only payments without an editable row still need to be added.
      const separate = d.periodCosts.filter((item) => !Object.hasOwn(totals, item.key))
      const amount = sum(Object.values(totals)) + extra() + plannedBills(separate)
      const bills = billTotal(d.periodCosts) + billTotal(d.regularCosts)
      for (const label of f.querySelectorAll('.periodBase')) {
        const input = label.closest('.row').querySelector('input')
        const base = totals[input.name] - allDue(input.name)
        label.classList.toggle('negative', base < 0)
        label.textContent = base < 0
          ? euro(-base) + ' unter den fälligen Zahlungen'
          : 'Grundbetrag ' + euro(base)
      }
      const needed = deficit(d.budgetOpening)
      const left = income - amount - needed - topUp()
      $('#budgetSummary').innerHTML =
        h`<h2>Dein Budget im Überblick</h2><div class="row spread">Einnahmen<b>${euro(income)}</b></div><div class="row spread">Verplant<b>${euro(amount)}</b></div>
          ${bills > 0 && h`<small>Fällige Zahlungen im Zeitraum · ${euro(bills)}</small>`}
          ${needed > 0 && h`<div class="row spread">Ausgleich des Startminus<b>${euro(-needed)}</b></div>`}
          ${topUp() > 0 && h`<div class="row spread">Sicherheitspuffer auffüllen<b>${euro(-topUp())}</b></div>`}
          <div class="spread wrap"><b>${planLabel(left)}</b><strong class="big">${euro(left)}</strong></div>
          <small>${openingNote(d.budgetOpening)}</small>`
    } catch {
      $('#budgetSummary').textContent = 'Bitte Beträge prüfen.'
    }
  }
  function draw() {
    const additional = new Set(d.periodCosts.map((item) => item.key).filter(
      (key) => !Object.hasOwn(limits, key) && !Object.hasOwn(costNames, key),
    ))
    $('#limitRows').innerHTML = h`${Object.entries(limits).map(([key, v]) => {
      const detail = Object.hasOwn(d.suggested.medians, key)
        ? 'Median ' + euro(d.suggested.medians[key])
        : 'Eigenes Limit'
      const regular = regularAmount(key)
      const share = d.budgetPeriod.prorated && Object.hasOwn(d.budgetLimits, key)
        ? 'Im Zeitraum ' + euro(d.budgetLimits[key]) + ' laut Plan'
        : detail
      const previous = !proposed && d.planSource && Object.hasOwn(p.limits, key) &&
        v !== plannedBase(key) + plannedBills(periodCosts(key)) ? ' · bisher ' + euro(plannedBase(key)) : ''
      const info = regularSeries(key).length ? 'Regelmäßig im Zeitraum ' + euro(regular) + previous + ' · ' + share : share
      return h`<div class="row">${budgetLink('limitDetails', key, key, info)}
          ${budgetField(key, v)}${ib('delLimit', 'x', 'Limit entfernen', key)}</div>`
    })}
    ${Array.from(additional, (key) => h`<div class="row">
      ${budgetLink('limitDetails', key, key, 'Nur für diesen Zeitraum', false)}
      <b>${euro(plannedBills(periodCosts(key)))}</b>
    </div>`)}`
    for (const input of f.querySelectorAll('.budgetRows input')) {
      const name = input.closest('.row').querySelector('b').textContent
      input.setAttribute('aria-label', name + (allDue(input.name) ? ' Gesamtbudget in Euro' : ' in Euro'))
    }
    update()
  }
  actions.incomeSuggestion = () => {
    f.elements.income.value = cashValue(d.income.monthly)
    update()
  }
  actions.useCost = (key) => {
    const amount = Object.hasOwn(costNames, key) ? periodCost(key) : regularAmount(key)
    f.elements.namedItem(key).value = cashValue(amount + scheduled(key))
    close()
    update()
  }
  actions.delLimit = (k) => {
    Object.assign(limits, readLimits())
    delete limits[k]
    draw()
  }
  actions.addLimit = () => {
    Object.assign(limits, readLimits())
    show(
      'Eigenes Limit',
      h`<form class="stack" id="limit">${select(
        'category',
        'Kategorie',
        categoryOptions().filter((k) => !(k in limits) && !['Einkommen', 'Umbuchung'].includes(k)),
      )}${cash('amount', 'Gesamtbudget in €', 0)}${submit('Hinzufügen')}</form>`,
    )
    const add = form('limit', (v) => {
      if (!v.category) throw Error('Bitte eine Kategorie auswählen.')
      limits[v.category] = cents(v.amount)
      close()
      draw()
    })
    add.elements.category.onchange = () => {
      const key = add.elements.category.value
      add.elements.amount.value = cashValue(regularAmount(key) + scheduled(key))
    }
    add.elements.category.onchange()
  }
  const f = form('budget', async (v) => {
    // The existing plan format stores bases. A bill belongs only to its due
    // period, including when a total is edited and saved more than once.
    const billCaps = {}
    function base(key, total) {
      const due = allDue(key)
      if (total < due) billCaps[key] = total
      // Restore the reference share so a long period never raises the next base.
      return (d.regularRates[key] || 0) + Math.max(0, total - due)
    }
    const params = {
      month: d.budgetPeriod.month,
      income: cents(v.income),
      fixed: storedCost('fixed', base('fixed', cents(v.fixed))),
      housing: storedCost('housing', base('housing', cents(v.housing))),
      limits: Object.fromEntries(Object.entries(readLimits()).map(([k, total]) => [k, base(k, total)])),
    }
    if (Object.keys(billCaps).length) params.billCaps = billCaps
    const regular = Object.entries(d.suggested.regularLimits).filter(([key]) => Object.hasOwn(params.limits, key))
    if (regular.length) params.regularLimits = Object.fromEntries(regular)
    if (d.budgetPeriod.prorated) params.periodStart = d.budgetPeriod.start
    await api('budget', params)
    ui.setup = 0
    await reload()
    go('home')
    toast('Budget übernommen')
  })
  f.oninput = update
  draw()
}
actions.suggest = () => {
  ui.sub = 'suggest'
  render()
}
actions.budgetGoal = (key) => {
  ui.setup = 0
  go('saving', key)
}

let topNoFixed = false,
  topCat = '',
  topPeriod = 0
function eligible(r) {
  return (
    r.household &&
    r.cents < 0 &&
    !r.goal &&
    r.category !== 'Umbuchung' &&
    (!topNoFixed || !isFixedExpense(r)) &&
    (!topCat || r.category === topCat)
  )
}
function ranking() {
  const groups = new Map()
  const n = ui.page === 'top' ? topPeriod : 0
  const start = monthMove(d.month, 1 - n),
    before = monthMove(start, -n)
  for (const r of d.entries) {
    const m = r.date.slice(0, 7)
    if (
      (n ? m < before || m > d.month : !inBudget(r)) ||
      !r.household ||
      r.cents >= 0 ||
      r.goal ||
      r.category === 'Umbuchung' ||
      (ui.page === 'top' && !eligible(r))
    )
      continue
    if (!groups.has(r.shop)) groups.set(r.shop, { ...r, total: 0, previous: 0, rows: [] })
    const g = groups.get(r.shop)
    if (n && m < start) g.previous -= r.cents
    else {
      g.rows.push(r)
      g.total -= r.cents
    }
  }
  return [...groups.values()].filter((g) => g.rows.length).sort((a, b) => b.total - a.total)
}
function rankRow(item, n, high = 0) {
  return btn(
    'topSelect',
    h`<small>${n + 1}</small>${logo(item)}<div class="grow"><b>${item.shop}</b>${high > 0 && bar(item.total, high)}</div>
    <small>${item.rows.length}×</small><b>${euro(item.total)}</b>${icon('chevron-right', 16)}`,
    'row rank ' + (ui.sub === item.shop ? 'selected' : ''),
    item.shop,
  )
}
actions.topSelect = (key) => {
  if (ui.page === 'home') topPeriod = 0
  go('top', key)
}
pages.top = () => {
  const ranked = ranking()
  const item = ranked.find((x) => x.shop === ui.sub) || ranked[0]
  const names = [...new Set(item?.rows.map((r) => r.name))]
  const all = sum(ranked, (x) => x.total)
  getMain().innerHTML = h`${title('Top-Zahlungsempfänger', topPeriod ? monthPicker() : budgetPicker(), 'home')}<div class="grid planGrid">
    <article>
    <div class="filter">${select(
      'fixed',
      '',
      [
        ['on', 'Mit Fixkosten'],
        ['off', 'Ohne Fixkosten'],
      ],
      topNoFixed ? 'off' : 'on',
    )}
      ${select(
        'period',
        '',
        [
          ['0', 'Ausgabenzeitraum'],
          ['1', 'Monat'],
          ['3', '3 Monate'],
          ['12', '12 Monate'],
        ],
        String(topPeriod),
      )}
      ${select('cat', '', [['', 'Alle Kategorien'], ...categoryOptions()], topCat)}</div>
    <small>${topPeriod ? 'Bis einschließlich ' + monthName(d.month) : budgetDates()} · Ohne Umbuchungen und Sparraten</small>
    ${ranked.map((x, n) => rankRow(x, n, ranked[0].total))}${!item && empty('Keine Ausgaben für diese Auswahl.')}</article>
    ${
      item &&
      h`<div class="stack" id="rankDetail">
      <article class="hero"><div class="line">${logo(item)}<h2>${item.shop}</h2></div>
      <strong class="big">${euro(item.total)}</strong>${item.rows.length} Buchungen · ${Math.round(percent(item.total, all))} % der Auswahl
      ${topPeriod > 0 && h`<div class="row spread">Vorheriger Zeitraum <b>${euro(item.previous)}</b></div>`}</article>
      <article>${header('Zusammengefasste Händler', ib('merchant', 'pencil', 'Zuordnung bearbeiten', item.shop))}
        ${names.map(
          (n) =>
            h`<div class="row spread"><span>${n}</span><b>${euro(
              -sum(
                item.rows.filter((x) => x.name === n),
                (x) => x.cents,
              ),
            )}</b></div>`,
        )}
        ${btn('topMatches', item.rows.length + ' Buchungen anzeigen', 'primary full')}
        ${shopWatch(item.rows[0])}</article>
    </div>`
    }</div>`
  actions.topMatches = () => actions.matches(item.rows)
  $('.filter').onchange = () => {
    topNoFixed = $('[name=fixed]').value === 'off'
    topCat = $('[name=cat]').value
    topPeriod = +$('[name=period]').value
    ui.sub = ''
    render()
  }
  if (ui.sub && window.innerWidth < 780) $('#rankDetail')?.scrollIntoView()
}
