import {
  h,
  $,
  d,
  ui,
  pages,
  actions,
  entry,
  icon,
  dot,
  btn,
  header,
  title,
  note,
  empty,
  euro,
  cents,
  cash,
  check,
  form,
  submit,
  show,
  save,
  current,
  long,
  monthName,
  monthPicker,
  periodName,
  render,
} from './core.js'

const incomeIcon = (kind) =>
  ({
    salary: ['banknote', 'green'],
    child: ['baby', 'blue'],
    rent: ['house', 'purple'],
    support: ['users', 'blue'],
    pension: ['landmark', 'purple'],
    bonus: ['gift', 'orange'],
    christmas: ['gift', 'orange'],
    holiday: ['tree-palm', 'orange'],
    special: ['sparkles', 'orange'],
    tax: ['landmark', 'blue'],
    refund: ['arrow-down-left', 'blue'],
  })[kind] || ['hand-coins', 'green']

const sourceTitle = (s) => (s.kind === 'other' ? s.name : d.income.types[s.kind])
const sourceDetail = (s) => (s.kind === 'other' ? '' : s.name + ' · ') + periodName(s.period)
const sourceById = (id) => d.income.sources.find((s) => s.id === id)
const offerById = (id) => d.income.raises.find((o) => o.id === id)

export function sourceRow(s) {
  const confirmed = s.status === 'confirmed'
  return h`<section class="incomeSource">
    ${btn(
      'editIncome',
      h`${dot(...incomeIcon(s.kind))}
      <span class="grow"><b>${sourceTitle(s)}</b><small>${sourceDetail(s)}</small>
      <small>${confirmed ? 'Nächster Termin ' + long(s.due) : 'Vorschlag · ' + s.count + ' Buchungen'}</small></span>
      <b>${euro(s.expected)}</b>${icon('chevron-right', 16)}`,
      'row',
      s.id,
    )}
    ${
      !confirmed &&
      h`<div class="line wrap">
      ${btn('approveSeries', 'Bestätigen', 'secondary', s.id)}
      ${btn('ignoreSeries', 'Ablehnen', 'textbtn', s.id)}</div>`
    }</section>`
}

function raiseCard(o) {
  return h`<article class="raiseCard">
    <div class="line">${dot('chart-no-axes-combined')}<div class="grow"><h2>Mögliche Gehaltserhöhung</h2>
      <small>${o.name} · seit ${monthName(o.since)}</small></div></div>
    <div class="payLevels"><div><small>Bisher</small><b>${euro(o.old)}</b></div>${icon('arrow-right')}
      <div><small>Seit ${o.months} Monaten</small><b>${euro(o.new)}</b></div></div>
    <b class="raiseDelta">+${euro(o.delta)} im Monat · +${euro(o.delta * 12)} im Jahr</b>
    <div class="line wrap">${btn('raiseReview', 'Budget anpassen', 'primary', o.id)}
      ${btn('raiseIgnore', 'Ignorieren', 'textbtn', o.id)}</div></article>`
}

actions.raiseReview = (id) => {
  const o = offerById(id)
  const s = sourceById(o.series)
  const plan = d.income.budget
  const difference = o.new - s.expected
  const updated = plan === d.income.monthly + difference ? plan : Math.max(0, plan + difference)
  show(
    'Gehalt übernehmen',
    h`<form class="stack" id="raiseReview">
    <p>${o.name} · ${monthName(o.since)} bis heute</p>
    <div class="row spread">Gehalt für die Prognose<b>${euro(o.new)}</b></div>
    <div class="row spread">Bisheriges Monatsbudget<b>${euro(plan)}</b></div>
    ${cash('income', 'Gesamteinkommen ab ' + monthName(current()) + ' in €', updated)}
    ${note('Du bestätigst die monatliche Gehaltsserie. Der neue Gesamtbetrag gilt ab diesem Monat bis zum nächsten gespeicherten Budget. Ausgaben und Sparziele bleiben unverändert.')}
    ${submit('Änderung übernehmen')}</form>`,
  )
  form('raiseReview', (v) =>
    save(
      'income-decision',
      { id, decision: 'accept', amount: o.new, previous: plan, income: cents(v.income) },
      'Gehalt und Budget aktualisiert',
    ),
  )
}
actions.raiseIgnore = (id) =>
  save(
    'income-decision',
    { id, decision: 'ignore' },
    'Vorschlag ignoriert. Der bisherige Planwert bleibt erhalten.',
  )

actions.editIncome = (id) => {
  const s = sourceById(id)
  const account = d.accounts.find((a) => a.id === s.account)
  const confirmed = s.status === 'confirmed'
  show(
    'Einnahme planen',
    h`<form id="sourceEdit" class="stack">
    <div class="line">${dot(...incomeIcon(s.kind))}<div class="grow"><h3>${sourceTitle(s)}</h3><small>${s.name} · ${account.name}</small></div></div>
    <div><div class="row spread">Letzter Eingang<b>${euro(entry(s.last).cents)}</b></div>
    <div class="row spread">${periodName(s.period)} · nächster Termin<b>${long(s.due)}</b></div>
    ${s.variable && h`<div class="row spread">Letzte ${Math.min(s.count, 6)} Zahlungen<b>${euro(s.minimum)} – ${euro(s.maximum)}</b></div>`}</div>
    ${btn('seriesMatches', s.count + ' Buchungen ansehen', 'secondary', id)}
    ${check('custom', 'Eigenen Planwert festlegen', s.manual)}
    <div id="sourceAmount">${cash('expected', 'Betrag pro Zahlung in €', s.expected)}</div>
    <small>Automatischer Vorschlag je Zahlung · ${euro(s.estimate)}. Änderungen gelten für die Prognose und künftige Budgetvorschläge. Gespeicherte Monatsbudgets bleiben bestehen.</small>
    ${submit(confirmed ? 'Planwert speichern' : 'Für Prognose bestätigen')}
    ${btn('bookingEdit', 'Art oder Wiederholung ändern', 'textbtn', s.last)}
    ${btn('ignoreSeries', confirmed ? 'Wiederholung beenden' : 'Vorschlag ablehnen', 'textbtn', id)}
  </form>`,
  )
  const f = form('sourceEdit', (v) =>
    save(
      'edit',
      { id, period: s.period, status: 'confirmed', expected: v.custom ? cents(v.expected) : null },
      'Einnahme bestätigt',
    ),
  )
  const update = () => {
    $('#sourceAmount').hidden = f.elements.expected.disabled = !f.elements.custom.checked
  }
  f.elements.custom.onchange = update
  update()
}

const groups = [
  ['regular', 'Regelmäßige Einnahmen'],
  ['special', 'Sonderzahlungen'],
  ['other', 'Weitere Eingänge'],
  ['excluded', 'Erstattungen'],
]

function chart() {
  const span = Number(ui.sub) || 6
  const values = d.stats.slice(-span)
  const high = Math.max(1, ...values.map((s) => s.income))
  return h`<article class="incomeHistory">
    ${header('Einkommensverlauf', h`<div class="seg">${[6, 12].map((n) => btn('incomeSpan', n + ' M.', n === span ? 'chosen' : '', String(n)))}</div>`)}
    <div class="incomeBars">${values.map((s) =>
      btn(
        'incomeMonth',
        h`<small>${euro(s.income)}</small>
      <span class="incomeBar" style="height:${Math.max(1, (s.income / high) * 105)}px">
        ${['regular', 'other', 'special'].map((k) => h`<i class="${k}" style="flex:${s[k]}"></i>`)}</span>
      <small>${monthName(s.month).slice(0, 3)} ${s.month.slice(2, 4)}</small>`,
        'incomeColumn',
        s.month,
        monthName(s.month) + ' · ' + euro(s.income),
      ),
    )}</div>
    <div class="line wrap incomeLegend">${groups.slice(0, 3).map(([k, name]) => h`<small><i class="${k}"></i>${name}</small>`)}</div></article>`
}

actions.incomeSpan = (n) => {
  ui.sub = n
  render()
}
actions.incomeMonth = (m) =>
  actions.matches(
    d.entries.filter((r) => r.incomeType && r.date.startsWith(m) && r.incomeGroup !== 'excluded'),
  )

function incomingRows(group) {
  const rows = d.entries.filter(
    (r) =>
      r.incomeType &&
      r.date.startsWith(d.month) &&
      (r.incomeGroup === group || (group === 'special' && r.incomeExtra)),
  )
  return rows.map((r) => {
    const split = group === 'special' && r.incomeExtra
    return btn(
      'bookingEdit',
      h`${dot(...incomeIcon(split ? 'special' : r.incomeType))}<span class="grow"><b>${split ? 'Sonderanteil aus Gehalt' : d.income.types[r.incomeType]}</b>
    <small>${r.shop} · ${long(r.date)}${r.incomeMixed ? ' · Aufteilung prüfen' : ''}</small></span><b>${euro(split ? r.incomeExtra : r.cents - (r.incomeExtra || 0))}</b>${icon('chevron-right', 16)}`,
      'row',
      r.id,
    )
  })
}

pages.income = () => {
  const x = d.income,
    month = d.stats.at(-1)
  $('#main').innerHTML = h`${title('Einnahmen', monthPicker(), 'home')}
    <div class="grid two incomeGrid">
      <article class="hero">${header('Eingegangen im ' + monthName(d.month))}
        <div class="spread amount"><strong>${euro(month.income)}</strong>${icon('banknote', 55)}</div>
        <div class="pair"><span>Regelmäßig<b>${euro(month.regular)}</b></span><span>Sonderzahlungen<b>${euro(month.special)}</b></span></div>
        ${month.other > 0 && h`<small>Weitere Eingänge · ${euro(month.other)}</small>`}
      </article>
      ${chart()}
    </div>
    <div class="grid two bottom incomeDetails">
      <div class="stack">${x.raises.map(raiseCard)}
      <article>${header('Monatlich planbar', h`<strong>${euro(x.monthly)}</strong>`)}
      <small>Aktueller Vorschlag · im Budget für ${monthName(current())} stehen ${euro(x.budget)}.</small>
      ${x.sources.map(sourceRow)}
      ${!x.sources.length && empty('Noch keine regelmäßigen Einnahmen. Öffne eine Buchung und lege die Wiederholung fest.')}
      ${btn('go', 'Monatsbudget öffnen', 'secondary full', 'budget')}
      <small class="incomeHint">Nur bestätigte Serien fließen in die Prognose ein. Für schwankende Beträge verwenden wir einen vorsichtigen Wert aus bis zu sechs Zahlungen. Sonderzahlungen und Erstattungen bleiben außerhalb des Monatsplans.</small>
      </article></div>
      <article>${header('Eingänge im ' + monthName(d.month))}
        ${groups.map(([k, label]) => month[k] > 0 && h`<div class="spread incomeDivider"><b>${label}</b><b>${euro(month[k])}</b></div>${incomingRows(k)}`)}
        ${!month.income && !month.excluded && empty('Keine Eingänge auf den Haushaltskonten in diesem Monat.')}
        <small class="incomeHint">Tippe einen Eingang an, um die Zuordnung zu korrigieren. Erstattungen zählen weder zum Einkommen noch zur Sparquote.</small>
        ${btn('go', 'Alle Umsätze', 'secondary full', 'entries')}
      </article>
    </div>`
  $('.incomeBars').scrollLeft = $('.incomeBars').scrollWidth
}
