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
function savingsGroup(kind, txt) {
  const goals = list(kind)
  const target = sum(goals, (x) => x.monthly)
  const status = kind === 'plan'
  return h`<article class="savingGroup ${ui.sub === kind ? 'picked' : ''}">
    ${header(txt, ib('goalAdd', 'plus', name[kind] + ' hinzufügen', kind))}
    <div class="summary spread"><b>${status ? euro(sum(goals, (g) => g.paid)) + ' von ' + euro(target) : euro(sum(goals, (g) => g.saved)) + (kind === 'reserve' ? ' reserviert' : ' gespart')}</b>
      ${!status && h`<small>${euro(target)} / Monat</small>`}</div>
    ${goals.map((g) => {
      const history = d.movements.filter((m) => m.goal === g.id && m.date.startsWith(d.today.slice(0, 4)))
      return btn(
        'goalDetail',
        h`${art(g.art)}
        <div class="grow">
          <div class="spread"><b>${g.name}</b>${status ? h`<span class="pill ${g.open ? 'orange' : 'green'}">${g.open ? euro(g.open) + ' offen' : 'Gebucht'}</span>` : h`<small>${euro(g.monthly)}/Monat</small>`}</div>
          ${
            status
              ? h`<small>${euro(g.monthly)} monatlich · ${euro(sum(history, (m) => m.cents))} im Jahr</small>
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
      <small>Einzahlungen abzüglich Entnahmen, ohne Rücklagen für Rechnungen.</small></article></div>`
}
pages.saving = () => {
  if (!ui.sub) ui.sub = 'reserve'
  $('#main').innerHTML =
    h`${title('Sparen', h`${monthPicker()}${btn('goalAdd', h`${icon('plus', 17)} Neu`, 'primary', ui.sub === 'stats' ? 'goal' : ui.sub)}`)}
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
  const eta =
    g.monthly && remaining
      ? monthName(monthMove(current(), Math.max(0, Math.ceil((remaining + g.paid) / g.monthly) - 1)))
      : ''
  show(
    g.name,
    h`<div class="stack">
    <div class="line">${art(g.art)}<div><b>${name[g.kind]} · ${account(g)}</b><small>${g.due ? 'Zieltermin ' + long(g.next || g.due) : 'Ohne Frist'}</small></div></div>
    <article class="hero"><strong class="big">${euro(g.saved)}</strong>${g.target > 0 && h` von ${euro(g.target)}${bar(g.saved, g.target)}`}
    <div class="row spread">Diesen Monat<b>${euro(g.paid)} von ${euro(g.monthly)}</b></div></article>
    ${g.kind === 'goal' && eta && note('Voraussichtlich erreicht im ' + eta)}
    ${g.kind === 'reserve' && note('Reguläre Rücklage ' + euro(Math.round(g.target / periodMonths[g.period])) + ' pro Monat. Der aktuelle Bedarf berücksichtigt die verbleibende Zeit und den angesparten Betrag.')}
    ${g.kind === 'reserve' && g.account && note('Rechtzeitig vor dem ' + long(g.next) + ' Geld vom Zielkonto bereitstellen. Talerhörnchen führt keine Überweisung aus.', 'amber')}
    <div class="line wrap">${btn('move', 'Einzahlung', 'primary', id)}${btn('withdraw', 'Entnahme', 'secondary', id)}${ib('goalEdit', 'pencil', 'Bearbeiten', id)}${ib('deleteGoal', 'trash-2', 'Löschen', id)}</div>
    ${header('Bewegungen')}
    ${moves.map((x) => h`<div class="row"><span class="grow">${long(x.date)}<small>${x.booked ? 'Aus Buchung' : 'Manuell'}</small></span><b>${euro(x.cents)}</b>${x.booked ? ib('bookingEdit', 'chevron-right', 'Buchung öffnen', x.id) : ib('deleteMove', 'trash-2', 'Entfernen', x.id)}</div>`)}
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

function reserveSuggestion(g, fields) {
  const due = fields.due.value
  if (!due || !fields.due.validity.valid) return
  const target = inputAmount(fields.target)
  const opening = inputAmount(fields.opening)
  if (target === null || target <= 0 || opening === null || opening < 0) return

  // Match planning.goals_at: use the next occurrence and save before the due month.
  const monthIndex = (date) => Number(date.slice(0, 4)) * 12 + Number(date.slice(5, 7))
  let months = monthIndex(due) - monthIndex(d.today)
  while (months < 0 || (months === 0 && due.slice(8) < d.today.slice(8)))
    months += periodMonths[fields.period.value]
  months = Math.max(1, months)
  // This month's deposits count towards the suggested instalment.
  const prior = g.id ? g.saved - g.opening - g.paid : 0
  const remaining = Math.max(0, target - opening - prior)
  return { months, remaining, rate: Math.ceil(remaining / months) }
}

function editor(g) {
  const accountOptions = [
    ['', 'Virtuell im Haushaltsbudget'],
    ['external', 'Externes Konto ohne Abruf'],
    ...namedOptions(d.accounts.filter((a) => a.role !== 'budget')),
  ]
  const bills = d.series
    .filter((s) => s.status === 'confirmed' && entry(s.last).cents < 0)
    .map((s) => [s.id, entry(s.last).shop + ' · ' + euro(-entry(s.last).cents)])
  show(
    g.id ? 'Bearbeiten' : name[g.kind] + ' anlegen',
    h`<form id="goal" class="stack">
    ${select('kind', 'Art', alphabetical(Object.entries(name)), g.kind)}
    ${field('name', 'Name', g.name, 'text', h`required maxlength="80"`)}
    <div class="pair"><div id="target">${cash('target', 'Zielbetrag in €', g.target || 0)}</div>${cash('opening', 'Anfangsbestand in €', g.opening || 0)}</div>
    <div class="pair" id="due">${field('due', 'Zieldatum', g.due, 'date', h`min="1900-01-01" max="2200-12-31"`)}<div id="period">${select('period', 'Fälligkeit', periods.slice(1), g.period || 'year')}</div></div>
    <div id="reserveSuggestion" class="callout" hidden>
      <div id="rateEstimate" role="status"></div>
      ${check('autoRate', 'Rate automatisch anpassen', !g.rate)}
    </div>
    <div class="pair">${cash('rate', 'Monatsrate in €', g.rate || 0)}${field('day', 'Tag der Rate', g.day || 1, 'number', h`min="1" max="31" required`)}</div>
    <small id="rateHint"></small>
    ${select('account', 'Aufbewahrung', accountOptions, g.account)}
    <div id="bill">${select('bill', 'Bereits als Fixkosten erfasst?', [['', 'Separate Rechnung'], ...alphabetical(bills)], g.bill)}</div>
    <div class="line" id="art">${art(g.art || 'target')}${select('art', 'Illustration', alphabetical(Object.entries(titles)), g.art || 'target')}</div>
    ${field('match', 'Buchung automatisch erkennen (optional)', g.match, 'text', h`maxlength="120" placeholder="z. B. Kinderkonto Leo"`)}
    <small>Alle passenden Ausgänge in Name oder Verwendungszweck zählen als Einzahlung, auch rückwirkend. Anfangsbestand ohne diese Einzahlungen angeben.</small>
    ${submit('Speichern')}</form>`,
  )
  const f = form('goal', ({ autoRate, ...v }) => {
    if (v.kind === 'goal' && !v.due && !cents(v.rate))
      throw Error('Bitte eine Rate oder ein Zieldatum wählen.')
    ui.sub = v.kind
    return save('goal', {
      ...v,
      id: g.id,
      day: Number(v.day),
      opening: cents(v.opening),
      // Zero keeps the rate adaptive as the balance and deadline change.
      rate: v.kind === 'reserve' && autoRate ? 0 : cents(v.rate),
      due: v.kind === 'plan' ? '' : v.due,
      bill: v.kind === 'reserve' ? v.bill : '',
      target: v.kind === 'plan' ? 0 : cents(v.target),
    })
  })
  const fields = f.elements
  function updateRate() {
    const suggestion = fields.kind.value === 'reserve' && reserveSuggestion(g, fields)
    $('#reserveSuggestion').hidden = !suggestion
    $('#rateHint').hidden = !!suggestion || fields.kind.value === 'plan'
    if (fields.autoRate.checked) fields.rate.value = cashValue(suggestion?.rate || 0)
    if (!suggestion) return
    const { months, remaining, rate } = suggestion
    const detail = !remaining
      ? 'Der Zielbetrag ist bereits gedeckt.'
      : months === 1
        ? 'Für die Rücklage bleibt nur dieser Monat.'
        : `${euro(remaining)} verteilt auf ${months} Monate bis Ende ${monthName(monthMove(current(), months - 1))}.`
    $('#rateEstimate').innerHTML = h`<div class="spread wrap"><b>Vorschlag</b><strong>${euro(rate)} pro Monat</strong></div>
      <small>${detail} ${g.paid > 0 && h`Diesen Monat hast du schon ${euro(g.paid)} eingezahlt.`}</small>`
  }
  fields.rate.oninput = () => {
    fields.autoRate.checked = inputAmount(fields.rate) === 0
  }
  fields.rate.onchange = updateRate
  for (const field of [fields.target, fields.opening, fields.due, fields.period, fields.autoRate])
    field.oninput = updateRate
  const toggle = () => {
    const k = fields.kind.value
    $('#target').hidden = $('#due').hidden = k === 'plan'
    $('#period').hidden = $('#bill').hidden = k !== 'reserve'
    fields.due.required = k === 'reserve'
    fields.due.disabled = k === 'plan'
    $('#rateHint').textContent = k === 'reserve'
      ? 'Gib Zielbetrag und Zieldatum ein, um die vorgeschlagene Monatsrate zu sehen.'
      : 'Bei Zieldatum berechnet eine Rate von 0 € den monatlichen Bedarf automatisch.'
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
