import { partsOf } from './splits.js'
import {
  $, actions, btn, d, dialog, empty, entry, euro, glyph, h, icon, logo, long,
  monthName, note, notePreview, options, percent, periodName, short, show, sum,
} from './core.js'

export const costNames = { housing: 'Wohnen & Nebenkosten', fixed: 'Sonstige Fixkosten' }
export const budgetName = (key) => Object.hasOwn(costNames, key) ? costNames[key] : key
export const savingNames = { reserve: 'Rücklagen', plan: 'Sparpläne', goal: 'Sparziele' }
export const historyButton = (key = '') =>
  btn('budgetHistory', h`${icon('chart-no-axes-combined', 17)} Plan & Ist`, 'textbtn historyLink', key)

// Prefix the choices so a custom limit may have the same name as a savings group.
const expense = (key) => 'expense:' + key
const saving = (kind) => 'saving:' + kind
const total = (amounts) => sum(Object.values(amounts))
const value = (amounts, key, fallback = 0) => Object.hasOwn(amounts, key) ? amounts[key] : fallback
function amounts(p, scope) {
  let plan, actual
  if (scope.startsWith('saving:')) {
    const kind = scope.slice(7)
    plan = p.savingPlan && value(p.savingPlan, kind)
    actual = value(p.saved, kind)
  } else if (scope.startsWith('expense:')) {
    const key = scope.slice(8)
    plan = p.plan && value(p.plan, key)
    actual = value(p.spent, key)
  } else {
    plan = p.plan && total(p.plan) + (scope ? 0 : total(p.savingPlan))
    actual = total(p.spent) + (scope ? 0 : total(p.saved))
  }
  if (!p.hasData) actual = null
  return { plan, actual, delta: plan == null || actual == null ? null : actual - plan }
}
const money = (n) => n == null ? '–' : euro(n)
const difference = (n) => (n > 0 ? '+' : '') + money(n)
const dates = (p) => long(p.start) + ' – ' + (p.end ? long(p.end) : 'heute')
const periodLabel = (p) => p.prorated ? short(p.start) : monthName(p.month).split(' ')[0].slice(0, 3)

function chart(periods, scope, selected) {
  const values = periods.map((p) => amounts(p, scope))
  const max = Math.max(1, ...values.flatMap(({ plan, actual }) => [plan, actual]))
  const savingOnly = scope.startsWith('saving:')
  const bar = (amount, type) =>
    h`<i class="${type}" style="height:${percent(amount, max)}%"></i>`
  return h`<div class="historyLegend line wrap">
      <span><i class="planned"></i>Plan</span><span><i class="actual"></i>Ist</span>
      ${!savingOnly && h`<span><i class="above"></i>Über Plan</span>`}
    </div>
    <div class="historyChart" role="group" aria-label="Zeitraum auswählen">
      <div class="historyScale"><span>${euro(max)}</span><span>0 €</span></div>
      <div class="historyBars">${periods.map((p, index) => {
        const { plan, actual, delta } = values[index]
        const above = !savingOnly && delta > 0 ? delta : 0
        const title = dates(p) + ' · Plan ' + money(plan) + ' · Ist ' + money(actual)
        return h`<button type="button" class="historyColumn" data-offset="${p.offset}"
            aria-pressed="${String(p === selected)}" aria-label="${title}" title="${title}">
          <span class="historyPair">
            <span>${bar(plan, 'planned')}${plan == null && '–'}</span>
            <span>${above > 0 && bar(above, 'above')}${bar(actual - above, 'actual')}${actual == null && '–'}</span>
          </span>
          <small>${periodLabel(p)}</small>
        </button>`
      })}</div>
    </div>`
}

function categoryRows(p, scope) {
  const categories = [...new Set([...Object.keys(p.plan || {}), ...Object.keys(p.spent)])]
    .map((key) => [expense(key), budgetName(key)])
  if (!scope) {
    for (const [kind, label] of Object.entries(savingNames)) {
      if (p.savingPlan?.[kind] || p.saved[kind]) categories.push([saving(kind), label])
    }
  }
  const items = categories.map(([id, name]) => ({ id, name, ...amounts(p, id) }))
  items.sort((a, b) => Math.max(0, b.delta) - Math.max(0, a.delta) || b.actual - a.actual)
  if (!items.length) return empty('Keine Kategorien für diesen Zeitraum.')
  const scale = Math.max(...items.map((item) => Math.abs(item.delta)))
  return h`<div class="spread smalltitle"><b>Kategorien</b><span>Abweichung</span></div>
    ${items.map(({ id, name, plan, actual, delta }) => {
      const over = delta > 0 && id.startsWith('expense:')
      return h`<button class="row historyCategory" type="button" data-scope="${id}">
        ${glyph(name)}<span class="grow"><b>${name}</b>
          <small>${money(actual)} Ist · ${plan == null ? 'kein Plan' : plan || !actual ? money(plan) + ' geplant' : 'ohne Budget'}</small>
        </span>
        ${delta != null && h`<span class="historyDeviation" aria-hidden="true">
          <i class="${over ? 'red' : delta > 0 ? 'green' : 'blue'}" style="${delta > 0 ? 'left' : 'right'}:50%;width:${percent(Math.abs(delta), scale) / 2}%"></i>
        </span>`}
        <b class="${over ? 'negative' : ''}">${difference(delta)}</b>${icon('chevron-right', 16)}
      </button>`
    })}`
}

function largestIncrease(p, key, bySeq) {
  const previous = d.budgetHistory.filter((item) => item.offset < p.offset).slice(-3)
  if (previous.length < 3 || previous.some((item) =>
    !item.hasData || item.prorated !== p.prorated || !item.plan || !Object.hasOwn(item.plan, key))) return ''
  const singles = (periods) => {
    const shops = new Map()
    for (const period of periods) {
      for (const seq of value(period.bookings, key, [])) {
        const row = bySeq.get(seq)
        if (row.monthlyCost || row.status === 'confirmed') continue
        shops.set(row.shop, (shops.get(row.shop) || 0) - row.cents)
      }
    }
    return shops
  }
  const before = singles(previous)
  const changes = Array.from(singles([p]), ([shop, amount]) => ({
    shop, amount, average: Math.round((before.get(shop) || 0) / previous.length),
  }))
  const top = changes.sort((a, b) => (b.amount - b.average) - (a.amount - a.average))[0]
  if (!top || top.amount <= top.average) return ''
  return h`<div class="historyIncrease">
    <b>Größter Anstieg bei Einzelkäufen</b>
    <div class="spread"><span class="grow">${top.shop}</span><b>+${euro(top.amount - top.average)}</b></div>
    <small>${euro(top.amount)} gegenüber Ø ${euro(top.average)} in den drei vorherigen Zeiträumen</small>
  </div>`
}

function expenseRows(p, key, { plan, delta }) {
  const bySeq = new Map(d.entries.flatMap(partsOf).map((r) => [r.seq, r]))
  const rows = value(p.bookings, key, []).map((seq) => bySeq.get(seq))
  const costs = p.costs.filter((c) => c.key === key)
  const included = new Map(costs.filter((c) => c.booked).map((c) => [c.entry, c.planned ?? c.amount]))
  const open = costs.filter((c) => !c.booked)
  const extra = sum(costs, (c) => c.planned ?? c.amount)
  // Only the share actually budgeted for a bill is covered.
  let over = Math.max(0, delta)
  const list = rows.map((r) => {
    const part = Math.min(Math.max(0, -r.cents - (included.get(r.id) || 0)), over)
    over -= part
    return h`<details class="historyBooking">
      <summary class="row">${logo(r)}
        <span class="grow"><b>${r.shop}</b>
          <small>${long(r.date)} · ${r.category || 'Ohne Kategorie'}</small>
          ${included.has(r.id) && h`<small>${periodName(r.period)} · ${included.get(r.id) === -r.cents ? 'automatisch eingeplant' : euro(included.get(r.id)) + ' eingeplant'}</small>`}
          ${part > 0 && h`<small class="negative">${!plan ? 'Ohne Budget' : (part < -r.cents ? 'Davon ' : '') + euro(part) + ' über Plan'}</small>`}
        </span><b>${euro(-r.cents)}</b>${icon('chevron-right', 16)}
      </summary>
      <div><b>${r.name}</b><small>${d.accounts.find((a) => a.id === r.account).name}</small>
        <p>${r.purpose}</p>${notePreview(r.note)}</div>
    </details>`
  })
  return h`${plan != null && extra > 0 && h`<small>${euro(plan - extra)} Grundbetrag + ${euro(extra)} für fällige Zahlungen</small>`}
    ${open.map((c) => h`<div class="row"><span class="grow">${entry(c.entry).shop}
      <small>${long(c.date)} · ${c.overdue ? 'überfällig' : 'offen'}</small></span><b>${euro(c.amount)}</b></div>`)}
    ${delta > 0 && largestIncrease(p, key, bySeq)}
    <div class="spread smalltitle"><b>Gebuchte Ausgaben</b><span>${rows.length}</span></div>
    ${delta > 0 && note(plan
      ? 'Rot markiert ist der Betrag, der bei den letzten Buchungen nicht mehr ins Budget passte.'
      : 'Für diese Ausgaben war kein Betrag eingeplant.', 'amber')}
    ${list}${!rows.length && empty('Keine Ausgaben in diesem Zeitraum.')}`
}

function savingRows(p, kind) {
  const goals = new Map(d.goals.filter((g) => g.kind === kind).map((g) => [g.id, g]))
  const moves = d.movements.filter((m) =>
    goals.has(m.goal) && m.cents > 0 && m.date >= p.start && m.date <= p.through)
  return h`<b>Einzahlungen</b>
    ${moves.map((m) => h`<div class="row"><span class="grow">${goals.get(m.goal).name}
      <small>${long(m.date)} · ${m.virtual ? 'Virtuell' : m.shared ? 'Kontozuwachs' : m.booked ? 'Gebucht' : 'Manuell'}</small></span>
      <b>${euro(m.cents)}</b></div>`)}
    ${!moves.length && empty('Keine Einzahlungen in diesem Zeitraum.')}`
}

function details(p, scope) {
  const { plan, actual, delta } = amounts(p, scope)
  const deposits = scope.startsWith('saving:')
  const category = scope.startsWith('expense:')
  return h`<div class="historySummary">
      <div class="spread wrap"><b>${dates(p)}</b>
        ${!p.offset && h`<small>Laufend · Stand ${long(p.through)}</small>`}</div>
      <div class="historyFigures">
        <span><small>Plan</small><strong>${money(plan)}</strong></span>
        <span><small>Ist</small><strong>${money(actual)}</strong></span>
        <span><small>Abweichung</small><strong class="${delta > 0 && !deposits ? 'negative' : ''}">${difference(delta)}</strong></span>
      </div>
    </div>
    ${p.automatic && h`<small>Monatsplan automatisch übernommen</small>`}
    ${!p.plan && note('Für diesen Zeitraum fehlt ein gespeicherter Monatsplan. Die Statistik zeigt nur die Ist-Werte.')}
    ${!p.hasData && note('Für diesen Zeitraum sind keine Buchungen erfasst.')}
    ${p.prorated && h`<small>Monatsbeträge anteilig nach Tagen, fällige Zahlungen in voller Höhe.</small>`}
    ${!scope && h`<small>Gesamtbudget inkl. Fixkosten, Alltag, Rücklagen und Sparraten. Als Ist zählen Ausgaben und Einzahlungen.</small>`}
    ${(!scope || deposits) && p.estimatedSavings && h`<small>Frühere Sparraten sind geschätzt. Für diesen Monat wurden sie noch nicht separat gespeichert.</small>`}
    ${deposits ? savingRows(p, scope.slice(7)) : category ? expenseRows(p, scope.slice(8), { plan, delta }) : categoryRows(p, scope)}`
}

actions.budgetHistory = (key) => {
  const history = d.budgetHistory
  const keys = new Set(history.flatMap((p) => [...Object.keys(p.plan || {}), ...Object.keys(p.spent)]))
  if (key) keys.add(key)
  const choices = [
    ['', 'Gesamtbudget'], ['expenses', 'Ausgaben gesamt'],
    ...Array.from(keys, (k) => [expense(k), budgetName(k)]),
    ...Object.entries(savingNames).map(([k, name]) => [saving(k), name]),
  ]
  show('Plan & Ist', h`<div id="budgetHistory" class="stack">
    <div class="historyControls">
      <select aria-label="Budgetposten">${options(choices, key ? expense(key) : '')}</select>
      <div class="seg" role="group" aria-label="Anzahl der Zeiträume">
        ${[6, 12].map((n) => h`<button type="button" data-count="${n}">${n} Zeiträume</button>`)}
      </div>
    </div>
    <div id="historyPlot"></div>
    <div id="historyDetails" aria-live="polite"></div>
  </div>`, true)
  const root = $('#budgetHistory')
  const field = root.querySelector('select')
  let count = 6, selected = history.at(-1)
  function draw() {
    const periods = history.slice(-count)
    if (!periods.includes(selected)) selected = periods.at(-1)
    for (const button of root.querySelectorAll('[data-count]')) {
      const active = +button.dataset.count === count
      button.classList.toggle('chosen', active)
      button.setAttribute('aria-pressed', active)
    }
    $('#historyPlot').innerHTML = chart(periods, field.value, selected)
    $('#historyDetails').innerHTML = details(selected, field.value)
    const active = root.querySelector('.historyColumn[aria-pressed=true]')
    const bars = active.parentElement
    bars.scrollLeft = active.offsetLeft - (bars.clientWidth - active.offsetWidth) / 2
  }
  root.onclick = (event) => {
    const button = event.target.closest('button')
    if (!button) return
    const { offset, scope, count: length } = button.dataset
    if (offset != null) selected = history.find((p) => p.offset === +offset)
    if (length) count = +length
    if (scope) field.value = scope
    draw()
    if (scope) {
      dialog.scrollTop = 0
      field.focus({ preventScroll: true })
    }
    if (offset != null) root.querySelector('.historyColumn[aria-pressed=true]').focus({ preventScroll: true })
  }
  field.onchange = draw
  draw()
}
