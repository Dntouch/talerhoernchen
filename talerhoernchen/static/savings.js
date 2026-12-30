import { wealthLink } from './wealth.js'
import {
  h,
  $,
  actions,
  pages,
  d,
  ui,
  icon,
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
  long,
  sum,
  euro,
  cents,
  field,
  select,
  options,
  alphabetical,
  namedOptions,
  cash,
  cashValue,
  inputAmount,
  check,
  submit,
  form,
  show,
  confirmAction,
  reload,
  save,
  render,
  periods,
} from './core.js'

const tabs = [
  ['reserve', 'Rücklagen'],
  ['goal', 'Sparziele'],
  ['plan', 'Sparpläne'],
  ['stats', 'Statistik'],
]
const name = { reserve: 'Rücklage', goal: 'Sparziel', plan: 'Sparplan' }
const periodMonths = { month: 1, quarter: 3, half: 6, year: 12 }
const titles = {
  beach: 'Urlaub',
  umbrella: 'Notgroschen',
  bike: 'Fahrrad',
  car: 'Auto',
  kids: 'Kinder',
  users: 'Verein',
  fox: 'Fuchs',
  koala: 'Koala',
  house: 'Haus',
  gift: 'Geschenk',
  shield: 'Schutz',
  plane: 'Reise',
  dog: 'Haustier',
  'graduation-cap': 'Bildung',
  heart: 'Herz',
  target: 'Ziel',
  'piggy-bank': 'Sparschwein',
  droplet: 'Wasser',
}
const byId = (id) => d.goals.find((g) => g.id === id)
const account = (g) =>
  g.account === 'external' ? 'Externes Konto' : d.accounts.find((x) => x.id === g.account)?.name || 'Virtuell'
const list = (kind) => d.goals.filter((g) => g.kind === kind)
const monthIndex = (date) => Number(date.slice(0, 4)) * 12 + Number(date.slice(5, 7))
const nextMonth = () => monthName(monthMove(current(), 1))
const periodDates = ({ start, end }) => end ? long(start) + ' – ' + long(end) : 'seit ' + long(start)
const salaryRate = (g) => !g.account && d.savingsBySalary
const nextRateLabel = (g) => salaryRate(g) ? 'im nächsten Budgetzeitraum' : 'im ' + nextMonth()

function savingsGap(g) {
  const goals = [g, ...d.goals.filter((other) => other.id !== g.id)]
  for (const key of ['current', 'next']) {
    const period = d.savingsPeriods[key]
    if (period.available == null || !(key === 'current' ? g.open : g.nextRate)) continue
    const total = sum(goals, (x) => key === 'current' ? x.monthly : x.nextRate ?? x.monthly)
    const gap = total - period.available
    if (gap > 0) return { ...period, total, gap }
  }
}

export function goalWarning(g, months, gap = savingsGap(g)) {
  const remaining = g.target - g.saved
  if (remaining <= 0) return ''
  const due = g.next || g.due
  if (due) {
    if (g.kind !== 'reserve' && due < d.today) return `Das Zieldatum ist vorbei. Es fehlen noch ${euro(remaining)}.`
    const later = Math.max(0, (months ?? monthIndex(due) - monthIndex(g.rateStart || d.today)) - 1)
    const missing = remaining - g.open - later * g.monthly
    if (missing > 0) return `Mit dieser Rate fehlen ${g.kind === 'reserve' ? 'zur Fälligkeit' : 'zum Zieldatum'} ${euro(missing)}.`
  }
  if (gap) return `Für alle Sparraten zusammen fehlen im Budgetzeitraum ${periodDates(gap)} insgesamt ${euro(gap.gap)}.`
  return ''
}

function savingsCalculation(period) {
  const line = (label, amount) => h`<div class="spread wrap"><span>${label}</span><b>${euro(amount)}</b></div>`
  return h`<details class="savingsCalculation">
    <summary>Berechnung für alle Sparraten</summary>
    <small>Budgetzeitraum · ${periodDates(period)}</small>
    ${line('Geplantes Einkommen', period.income)}
    ${line('Wohnen, Fixkosten und Limits', -period.expenses)}
    ${period.deficit > 0 && line('Ausgleich des Startminus', -period.deficit)}
    ${period.topUp > 0 && line('Sicherheitspuffer auffüllen', -period.topUp)}
    ${line('Vor den Sparraten übrig', period.available)}
    ${line('Alle geplanten Sparraten', -period.total)}
    ${line('Fehlbetrag im Plan', period.gap)}
  </details>`
}
function rateStatus(g, warning) {
  const reserve = g.kind === 'reserve'
  if (warning) return h`<span class="pill red">${reserve ? 'Rücklage' : 'Ziel'} gefährdet</span>`
  const completed = reserve ? 'Rücklage gedeckt' : 'Ziel erreicht'
  const text = g.saved >= g.target ? completed : instalmentStatus(g)
  return h`<span class="pill ${g.open ? 'orange' : 'green'}">${text}</span>`
}
function instalmentStatus(g) {
  if (g.virtualPending) return 'Automatisch am ' + long(g.virtualDate)
  if (g.open) return euro(g.open) + ' offen'
  if (!g.account) return 'Zurückgelegt'
  return g.kind === 'plan' ? 'Gebucht' : 'Rate erreicht'
}
function accountProgress(goals) {
  return d.accounts.map((a) => {
    const shared = goals.filter((g) => g.account === a.id && g.shareFrom)
    if (!shared.length) return
    const planned = sum(shared, (g) => g.monthly)
    const paid = sum(shared, (g) => g.paid)
    const open = sum(shared, (g) => g.open)
    const next = sum(shared, (g) => g.nextRate)
    return h`<div class="goalAccount">
      <div class="spread wrap"><b>${a.name}</b><span class="pill ${open ? 'orange' : 'green'}">${open ? euro(open) + ' offen' : 'Monatsziel erreicht'}</span></div>
      <div class="spread wrap"><small>${monthName(current())}</small><b>+${euro(paid)} von +${euro(planned)}</b></div>
      ${next > 0 && h`<small>Geht bis Monatsende nichts mehr ein, brauchst du im ${nextMonth()} insgesamt ${euro(next)}.</small>`}
    </div>`
  })
}
function savingsGroup(kind, txt) {
  const goals = list(kind)
  const target = sum(goals, (x) => x.monthly)
  const status = kind === 'plan'
  return h`<article class="savingGroup ${ui.sub === kind ? 'picked' : ''}">
    ${header(txt, ib('goalAdd', 'plus', name[kind] + ' hinzufügen', kind))}
    <div class="summary spread"><b>${status ? euro(sum(goals, (g) => g.paid)) + ' von ' + euro(target) : euro(sum(goals, (g) => g.saved)) + (kind === 'reserve' ? ' reserviert' : ' gespart')}</b>
      ${!status && h`<small>${euro(target)} / Monat</small>`}</div>
    ${!status && accountProgress(goals)}
    ${goals.map((g) => {
      const history = d.movements.filter((m) => m.goal === g.id && m.date.startsWith(d.today.slice(0, 4)))
      return btn(
        'goalDetail',
        h`${art(g.art)}
        <div class="grow">
          <div class="spread"><b>${g.name}</b>${status ? h`<span class="pill ${g.open ? 'orange' : 'green'}">${instalmentStatus(g)}</span>` : h`<small>${euro(g.monthly)}/Monat</small>`}</div>
          ${
            status
              ? h`<small>${g.monthly ? euro(g.monthly) + ' monatlich' : 'Ohne feste Rate'} · ${euro(sum(history, (m) => m.cents))} im Jahr</small>
            <div class="dots">${Array.from(
              { length: 12 },
              (_, i) =>
                h`<i class="${
                  sum(
                    history.filter((m) => Number(m.date.slice(5, 7)) === i + 1),
                    (m) => m.cents,
                  ) >= g.monthly
                    ? 'hit'
                    : ''
                }"></i>`,
            )}</div>`
              : h`<small>${euro(g.saved)} von ${euro(g.target)}</small>${bar(g.saved, g.target, g.art === 'umbrella' ? 'purple' : g.art === 'bike' ? 'orange' : 'green')}
            <div class="goalStatus spread wrap"><small>${euro(g.paid)} ${salaryRate(g) ? 'im Zeitraum' : 'diesen Monat'}</small>${rateStatus(g, goalWarning(g))}</div>
            <small>${account(g)}${g.due ? ' · ' + long(g.next || g.due) : ''}</small>`
          }
        </div>${icon('chevron-right', 17)}`,
        'row',
        g.id,
      )
    })}
    ${!goals.length && btn('goalAdd', name[kind] + ' anlegen', 'secondary full', kind)}
    ${
      kind === 'reserve' &&
      d.accounts
        .filter((a) => a.role === 'reserve')
        .map((a) => {
          const rest =
            a.balance -
            sum(
              d.goals.filter((g) => g.account === a.id),
              (g) => g.saved,
            )
          return note(
            a.name + ' · ' + euro(Math.abs(rest)) + (rest >= 0 ? ' noch frei' : ' über dem Kontostand'),
            rest < 0 ? 'amber' : '',
          )
        })
    }
  </article>`
}
let historyLength = 6
function stats() {
  const last = d.stats.at(-1),
    values = d.stats.slice(-historyLength),
    high = Math.max(1, ...values.map((x) => Math.abs(x.total)))
  const percent = last.income
    ? Intl.NumberFormat('de-DE', { style: 'percent', maximumFractionDigits: 1 }).format(
        last.total / last.income,
      )
    : '–'
  const target = sum(
    d.goals.filter((g) => g.kind !== 'reserve'),
    (g) => g.monthly,
  )
  return h`<div class="statwrap ${ui.sub === 'stats' ? 'picked' : ''}">
    <article class="hero">
      ${header('Gespart im ' + monthName(d.month))}
      <div class="spread"><strong class="big">${euro(last.total)}</strong><span class="pill green">${percent} Sparquote</span></div>
      <span>von ${euro(last.income)} Einnahmen</span>
      <div class="row spread">Sparziele<b>${euro(last.goal || 0)}</b></div>
      <div class="row spread">Sparpläne<b>${euro(last.plan || 0)}</b></div>
      ${d.month === current() && h`${bar(last.total, target)}<small>${last.total >= target ? 'Monatsziel erreicht' : 'Noch ' + euro(target - last.total) + ' bis zum Monatsziel'}</small>`}
    </article>
    <article>${header(
      'Sparverlauf',
      h`<select aria-label="Zeitraum" id="historyLength">${options(
        [
          [6, '6 Monate'],
          [12, '12 Monate'],
          [36, '3 Jahre'],
        ],
        historyLength,
      )}</select>`,
    )}
      <div class="columns">${values.map((x) => btn('statMonth', h`<small>${euro(x.total)}</small><span class="${x.total < 0 ? 'loss' : ''}" style="height:${Math.max(1, (Math.abs(x.total) * 70) / high)}%"></span><small>${monthName(x.month).slice(0, 3)} ${x.month.slice(2, 4)}</small>`, 'column', x.month, monthName(x.month) + ' · ' + euro(x.total)))}</div>
      <small>Einzahlungen abzüglich Entnahmen, ohne Rücklagen für Rechnungen.</small>
      ${wealthLink()}</article></div>`
}
pages.saving = () => {
  if (!ui.sub) ui.sub = 'reserve'
  $('#main').innerHTML =
    h`${title('Sparen', h`${monthPicker()}${btn('goalAdd', h`${icon('plus', 17)} Neu`, 'primary', ui.sub === 'stats' ? 'goal' : ui.sub)}`)}
    ${btn('savingTips', h`${icon('sparkles', 17)} Sparvorschläge`, 'textbtn savingsLink')}
    <div class="tabs mobile">${tabs.map(([k, t]) => btn('goSavings', t, ui.sub === k ? 'active' : '', k))}</div>
    ${d.month !== current() && note('Die Statistik zeigt den gewählten Monat. Die Sparziele, Raten und Kontostände zeigen den aktuellen Stand.')}
    <div class="savinggrid">${stats()}${savingsGroup('plan', 'Sparpläne')}${savingsGroup('reserve', 'Rücklagen')}${savingsGroup('goal', 'Sparziele')}</div>`
  $('#historyLength').onchange = (e) => {
    historyLength = Number(e.target.value)
    render()
  }
  $('.columns').scrollLeft = $('.columns').scrollWidth
}
actions.goSavings = (k) => {
  ui.sub = k
  render()
}
actions.statMonth = async (m) => {
  ui.month = m
  await reload()
  render()
}
actions.goalDetail = (id) => {
  const g = byId(id)
  const moves = d.movements.filter((x) => x.goal === id)
  const remaining = Math.max(0, g.target - g.saved)
  const gap = g.kind !== 'plan' && savingsGap(g)
  const warning = g.kind !== 'plan' && goalWarning(g, undefined, gap)
  const outlook = g.kind !== 'plan' && remaining > 0
  const eta =
    g.kind === 'goal' && g.rate && remaining
      ? monthName(monthMove(current(), Math.ceil(Math.max(0, remaining - g.open) / g.monthly)))
      : ''
  show(
    g.name,
    h`<div class="stack">
    <div class="line">${art(g.art)}<div><b>${name[g.kind]} · ${account(g)}</b><small>${g.next ? 'Nächste Fälligkeit ' + long(g.next) : g.due ? 'Zieltermin ' + long(g.due) : 'Ohne Frist'}</small></div></div>
    <article class="hero"><strong class="big">${euro(g.saved)}</strong>${g.target > 0 && h` von ${euro(g.target)}${bar(g.saved, g.target)}`}
    <div class="spread wrap">${salaryRate(g) ? periodDates(d.activePeriod) : 'Diesen Monat'}<b>${euro(g.paid)} von ${euro(g.monthly)}</b></div>
    ${g.kind !== 'plan' && h`<div>${rateStatus(g)}</div>`}</article>
    ${!g.account && !g.monthly && g.kind === 'plan' && note('Dieser Spartopf sammelt Restbudget ohne feste Monatsrate.')}
    ${!g.account && (g.virtualPending || g.paid > 0) && note(g.virtualPending
      ? `Am ${long(g.virtualDate)} legt Talerhörnchen automatisch ${euro(g.virtualPending)} im Haushaltsbudget zurück.`
      : 'Talerhörnchen legt deine Rate automatisch im Haushaltsbudget zurück. Das Geld bleibt auf dem Konto.')}
    ${!g.account && g.open > g.virtualPending && note('Im Budgetzeitraum ' + periodDates(d.activePeriod) + ' fehlen für dieses Ziel ' + euro(g.open - g.virtualPending) + '.', 'amber')}
    ${outlook && h`<div class="goalOutlook callout ${warning ? 'atRisk' : ''}">
      ${warning && h`<b>${warning}</b>`}
      ${gap && savingsCalculation(gap)}
      ${g.nextRate > 0
        ? h`<div class="spread wrap"><b>Rate ${nextRateLabel(g)}</b><strong>${euro(g.nextRate)}</strong></div>
            <small>${g.account ? 'Falls bis Monatsende nichts mehr eingeht.' : 'Unter Berücksichtigung der bisher gedeckten Rate.'}</small>`
        : !warning && h`<b>Letzte Rate</b><small>${g.virtualPending === remaining ? 'Die vorgemerkte Rate deckt den Restbetrag.' : 'Es fehlen noch ' + euro(remaining) + '.'}</small>`}
      ${btn('goalEdit', name[g.kind] + ' anpassen', 'secondary', id)}
    </div>`}
    ${eta && note('Voraussichtlich erreicht im ' + eta)}
    ${g.kind === 'reserve' && note('Reguläre Rücklage ' + euro(Math.round(g.target / periodMonths[g.period])) + ' pro Monat. Der aktuelle Bedarf berücksichtigt die verbleibende Zeit und den angesparten Betrag.')}
    ${g.kind === 'reserve' && g.account && note('Rechtzeitig vor dem ' + long(g.next) + ' Geld vom Zielkonto bereitstellen. Talerhörnchen führt keine Überweisung aus.', 'amber')}
    <div class="line wrap">${g.account && btn('move', 'Einzahlung', 'primary', id)}${btn('withdraw', 'Entnahme', 'secondary', id)}${!outlook && ib('goalEdit', 'pencil', 'Bearbeiten', id)}${ib('deleteGoal', 'trash-2', 'Löschen', id)}</div>
    ${header('Bewegungen')}
    ${moves.map((x) => x.shared || x.virtual
      ? h`<div class="row"><span class="grow">${x.virtual ? long(x.date) : monthName(x.date.slice(0, 7))}<small>${x.remainder ? 'Restbudget · ' + x.remainder : x.virtual ? 'Automatisch zurückgelegt' : 'Anteil am Kontozuwachs'}</small></span><b>${euro(x.cents)}</b></div>`
      : h`<div class="row"><span class="grow">${long(x.date)}<small>${x.booked ? 'Aus Buchung' : 'Manuell'}</small></span><b>${euro(x.cents)}</b>${x.booked ? ib('bookingEdit', 'chevron-right', 'Buchung öffnen', x.id) : ib('deleteMove', 'trash-2', 'Entfernen', x.id)}</div>`)}
    ${!moves.length && empty('Noch keine Einzahlungen oder Entnahmen.')}</div>`,
  )
}
actions.deleteMove = (id) => confirmAction('Diese Bewegung entfernen?', () => save('delete-movement', { id }))
actions.deleteGoal = (id) =>
  confirmAction('Ziel einschließlich manueller Bewegungen löschen? Die Bankbuchungen bleiben erhalten.', () =>
    save('delete-goal', { id }, 'Gelöscht'),
  )
function movement(id, sign) {
  show(
    sign === 1 ? 'Einzahlung erfassen' : 'Entnahme erfassen',
    h`<form id="movement" class="stack">
    ${field('date', 'Datum', d.today, 'date', h`required max="${d.today}"`)}
    ${cash('amount', 'Betrag in €', sign === 1 ? byId(id).open : 0)}
    ${note('Nur die Zuweisung zum Ziel ändert sich. Der Kontostand bleibt gleich. Bereits zugeordnete Umsätze nicht zusätzlich erfassen.')}
    ${submit('Erfassen')}</form>`,
  )
  form('movement', (v) => save('movement', { goal: id, date: v.date, cents: sign * cents(v.amount) }))
}
actions.move = (id) => movement(id, 1)
actions.withdraw = (id) => movement(id, -1)
actions.reserveFrom = (id) => {
  const s = d.series.find((x) => x.id === id),
    row = entry(s.last)
  editor({ kind: 'reserve', name: row.shop, period: s.period, due: s.due, target: -row.cents, bill: id })
}
actions.goalAdd = (kind) => editor({ kind })
actions.goalEdit = (id) => editor(byId(id))

function rateSuggestion(g, fields) {
  const due = fields.due.value
  if (fields.kind.value === 'plan' || !fields.due.validity.valid) return
  const target = inputAmount(fields.target)
  const opening = inputAmount(fields.opening)
  if (target === null || target <= 0 || opening === null || opening < 0) return

  // This month's deposits count towards the suggested instalment.
  const prior = g.id ? g.saved - g.opening - g.paid : 0
  const remaining = Math.max(0, target - opening - prior)
  if (!due) return { remaining }
  // Save before the due month. Only recurring bills have another occurrence.
  const start = !fields.account.value && fields.kind.value === 'goal' ? d.savingsStart : d.today
  let months = monthIndex(due) - monthIndex(start)
  if (fields.kind.value === 'reserve') {
    while (months < 0 || (months === 0 && due.slice(8) < d.today.slice(8)))
      months += periodMonths[fields.period.value]
  }
  months = Math.max(1, months)
  return { months, remaining, rate: Math.ceil(remaining / months) }
}

function editor(g) {
  const accountOptions = [
    ['', 'Virtuell im Haushaltsbudget'],
    ['external', 'Externes Konto ohne Abruf'],
    ...namedOptions(d.accounts.filter((a) => !['budget', 'loan'].includes(a.role))),
  ]
  const bills = d.series
    .filter((s) => s.status === 'confirmed' && (!s.ended || s.id === g.bill) && entry(s.last).cents < 0)
    .map((s) => [s.id, entry(s.last).shop + ' · ' + euro(-entry(s.last).cents)])
  show(
    g.id ? 'Bearbeiten' : name[g.kind] + ' anlegen',
    h`<form id="goal" class="stack">
    ${select('kind', 'Art', alphabetical(Object.entries(name)), g.kind)}
    ${field('name', 'Name', g.name, 'text', h`required maxlength="80"`)}
    <div class="pair"><div id="target">${cash('target', 'Zielbetrag in €', g.target || 0)}</div>${cash('opening', 'Anfangsbestand in €', g.opening || 0)}</div>
    <div class="pair" id="due">${field('due', 'Zieldatum', g.due, 'date', h`min="1900-01-01" max="2200-12-31"`)}<div id="period">${select('period', 'Fälligkeit', periods.slice(1), g.period || 'year')}</div></div>
    <div id="rateSuggestion" class="callout" hidden>
      <div id="rateEstimate" role="status"></div>
      ${check('autoRate', 'Rate automatisch anpassen', !g.rate)}
    </div>
    <div class="pair">${cash('rate', 'Monatsrate in €', g.rate || 0)}${field('day', 'Tag der Rate', g.day || 1, 'number', h`min="1" max="31" required`)}</div>
    <small id="rateHint"></small>
    <div id="goalPreview" class="goalOutlook callout" role="status" hidden></div>
    ${select('account', 'Aufbewahrung', accountOptions, g.account)}
    <small id="virtualHint" hidden>${d.savingsBySalary
      ? 'Talerhörnchen reserviert die Rate einmal je Budgetzeitraum am gewählten Tag. Fehlt dieser Tag, zählt der letzte Tag des Zeitraums.'
      : 'Talerhörnchen legt die Rate jeden Monat am gewählten Tag automatisch im Budget zurück. Ist der Tag schon vorbei, zählt die erste Rate heute.'} Das Geld bleibt auf dem Konto.</small>
    <small id="shareHint" hidden>Wähle ein erfasstes Sparkonto, um seinen Zuwachs automatisch auf Sparziele und Rücklagen zu verteilen.</small>
    <div id="shareGrowth" hidden>
      ${check('share', 'Kontozuwachs anteilig anrechnen', g.kind === 'plan' || !!g.shareFrom || !d.accounts.some((a) => a.id === g.account))}
      <small>Ab <span id="shareFrom"></span> zählt der monatliche Zuwachs nach Abzug der Ausgänge und zugeordneter Einzahlungen. Er deckt zuerst offene Raten der Sparziele, dann die der Rücklagen.</small>
    </div>
    <div id="bill">${select('bill', 'Bereits als Fixkosten erfasst?', [['', 'Separate Rechnung'], ...alphabetical(bills)], g.bill)}</div>
    <div class="line" id="art">${art(g.art || 'target')}${select('art', 'Illustration', alphabetical(Object.entries(titles)), g.art || 'target')}</div>
    ${field('match', 'Buchung automatisch erkennen (optional)', g.match, 'text', h`maxlength="120" placeholder="z. B. Kinderkonto Leo"`)}
    <small>Alle passenden Ausgänge in Name oder Verwendungszweck zählen als Einzahlung, auch rückwirkend. Anfangsbestand ohne diese Einzahlungen angeben.</small>
    ${submit('Speichern')}</form>`,
  )
  const f = form('goal', ({ autoRate, share, ...v }) => {
    if (v.kind === 'goal' && !v.due && !cents(v.rate))
      throw Error('Bitte eine Rate oder ein Zieldatum wählen.')
    ui.sub = v.kind
    return save('goal', {
      ...v,
      id: g.id,
      share: !!share,
      day: Number(v.day),
      opening: cents(v.opening),
      // Zero keeps the rate adaptive as the balance and deadline change.
      rate: v.due && autoRate ? 0 : cents(v.rate),
      due: v.kind === 'plan' ? '' : v.due,
      bill: v.kind === 'reserve' ? v.bill : '',
      target: v.kind === 'plan' ? 0 : cents(v.target),
    })
  })
  const fields = f.elements
  const automatic = sum(d.movements.filter((m) =>
    m.virtual && !m.remainder && m.goal === g.id && m.date >= d.savingsStart), (m) => m.cents)
  function preview(suggestion) {
    const box = $('#goalPreview')
    box.hidden = true
    const rate = inputAmount(fields.rate)
    if (!suggestion || !rate || rate < 0) return
    const { remaining, months } = suggestion
    const paid = (g.paid || 0) - automatic
    if (remaining <= paid) return
    const monthly = Math.min(rate, remaining)
    const virtual = !fields.account.value
    const rest = remaining - (virtual ? Math.max(paid, monthly) : paid)
    const nextRate = fields.autoRate.checked
      ? months > 1 ? Math.ceil(rest / (months - 1)) : 0
      : Math.min(rate, rest)
    const warning = goalWarning({
      id: g.id, kind: fields.kind.value, due: fields.due.value, target: remaining, saved: paid,
      monthly, open: Math.max(0, monthly - paid), nextRate,
    }, months)
    box.hidden = !warning && !nextRate
    box.classList.toggle('atRisk', !!warning)
    box.innerHTML = h`${nextRate > 0 && h`<span>${virtual ? 'Bei voller automatischer Rate' : 'Ohne weitere Einzahlung bis Monatsende'} beträgt die Rate ${nextRateLabel({ account: fields.account.value })} <b>${euro(nextRate)}</b>.</span>`}
      ${warning && h`<b>${warning}</b>`}`
  }
  function updateRate() {
    const suggestion = rateSuggestion(g, fields)
    $('#rateSuggestion').hidden = !suggestion?.months
    $('#rateHint').hidden = !!suggestion?.months || fields.kind.value === 'plan'
    if (fields.autoRate.checked) fields.rate.value = cashValue(suggestion?.rate || 0)
    preview(suggestion)
    if (!suggestion?.months) return
    const { months, remaining, rate } = suggestion
    const salary = fields.kind.value === 'goal' && !fields.account.value && d.savingsBySalary
    let detail = 'Der Zielbetrag ist bereits gedeckt.'
    if (remaining && salary)
      detail = months === 1 ? 'Der Restbetrag ist in diesem Budgetzeitraum fällig.'
        : `${euro(remaining)} verteilt auf ${months} Budgetzeiträume ab ${long(d.savingsStart)}.`
    else if (remaining)
      detail = months === 1 ? 'Der Restbetrag ist diesen Monat fällig.'
        : `${euro(remaining)} verteilt auf ${months} Monate bis Ende ${monthName(monthMove(current(), months - 1))}.`
    $('#rateEstimate').innerHTML = h`<div class="spread wrap"><b>Vorschlag</b><strong>${euro(rate)} pro Monat</strong></div>
      <small>${detail} ${g.paid > 0 && h`${salaryRate(g) ? 'Im Zeitraum' : 'Diesen Monat'} ${g.account ? 'eingezahlt' : 'zurückgelegt'} · ${euro(g.paid)}`}</small>`
  }
  fields.rate.oninput = () => {
    fields.autoRate.checked = inputAmount(fields.rate) === 0
    preview(rateSuggestion(g, fields))
  }
  fields.rate.onchange = updateRate
  for (const field of [fields.target, fields.opening, fields.due, fields.period, fields.autoRate])
    field.oninput = updateRate
  function toggleShare() {
    const linked = d.accounts.some((a) => a.id === fields.account.value)
    $('#shareGrowth').hidden = fields.share.disabled = fields.kind.value === 'plan' || !linked
    $('#virtualHint').hidden = !!fields.account.value
    $('#shareHint').hidden = fields.kind.value === 'plan' || fields.account.value !== 'external'
    $('#shareFrom').textContent = g.shareFrom && g.account === fields.account.value ? long(g.shareFrom) : 'heute'
  }
  fields.account.onchange = () => {
    toggleShare()
    updateRate()
  }
  const toggle = () => {
    const k = fields.kind.value
    $('#target').hidden = $('#due').hidden = k === 'plan'
    $('#period').hidden = $('#bill').hidden = k !== 'reserve'
    fields.due.required = k === 'reserve'
    fields.due.disabled = k === 'plan'
    toggleShare()
    $('#rateHint').textContent = k === 'reserve'
      ? 'Gib Zielbetrag und Zieldatum ein, um die vorgeschlagene Monatsrate zu sehen.'
      : 'Mit Zielbetrag und Zieldatum berechnet Talerhörnchen deine Monatsrate. Ohne Zieldatum gibst du sie selbst ein.'
    updateRate()
  }
  toggle()
  f.elements.kind.onchange = toggle
  function picture() {
    $('#art').firstElementChild.outerHTML = art(f.elements.art.value)
  }
  f.elements.art.onchange = picture
  if (!g.id)
    f.elements.name.oninput = (e) => {
      const a = [
        [/urlaub|strand/i, 'beach'],
        [/fahrrad|bike/i, 'bike'],
        [/auto|kfz/i, 'car'],
        [/kind/i, 'fox'],
        [/notgroschen/i, 'umbrella'],
        [/haus/i, 'house'],
        [/versicherung/i, 'shield'],
        [/weihnacht/i, 'gift'],
      ].find((pair) => pair[0].test(e.target.value))
      if (a) {
        f.elements.art.value = a[1]
        picture()
      }
    }
}
