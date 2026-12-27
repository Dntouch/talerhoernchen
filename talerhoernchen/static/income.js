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
  select,
  alphabetical,
  check,
  form,
  submit,
  show,
  save,
  current,
  long,
  monthName,
  monthMove,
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
export const bonusTypes = () =>
  alphabetical(['christmas', 'holiday', 'bonus', 'special'].map((k) => [k, d.income.types[k]]))

const budgetIncome = (source) => (source.budgetFrom ? d.income.nextBudget : d.income.budget)
function adjustedPlan(source, amount) {
  const plan = budgetIncome(source)
  const difference = amount - source.expected
  return plan === d.income.monthly + difference ? plan : Math.max(0, plan + difference)
}

function bonusCard(o) {
  const r = entry(o.id)
  return h`<article class="bonusCard">
    <div class="line">${dot('gift', 'orange')}<div class="grow"><h2>Mögliche Sonderzahlung</h2>
    <small>${r.shop} · ${long(r.date)} · ${euro(r.cents)}</small></div></div>
    <div class="payLevels"><div><small>Übliches Gehalt</small><b>${euro(o.base)}</b></div>${icon('plus', 18)}
    <div><small>Zur Prüfung</small><b>${euro(o.extra)}</b></div></div>
    ${o.prior && h`<small>Ähnlicher Betrag im Vorjahr am ${long(o.prior)}.</small>`}
    ${btn('bonusReview', 'Aufteilung prüfen', 'secondary', o.id)}
  </article>`
}

actions.bonusReview = (id) => {
  const o = d.income.bonuses.find((x) => x.id === id)
  const r = entry(id)
  const source = d.income.sources.find((s) => s.last === id && s.period === 'month')
  const choices = [...bonusTypes(), ['salary', 'Nur für diesen Monat als Gehalt zählen']]
  if (source) choices.push(['raise', 'Dauerhafte Gehaltserhöhung'])
  const account = d.accounts.find((a) => a.id === r.account)
  show(
    'Mögliche Sonderzahlung',
    h`<form class="stack" id="bonusReview">
    <div class="spread wrap"><div class="grow"><b>${r.shop}</b><small>${long(r.date)} · ${account.name}</small></div><strong>${euro(r.cents)}</strong></div>
    <div class="bonusReason">
      <p>In den drei Vormonaten lag das Gehalt bei rund <b>${euro(o.base)}</b>. Dieser Eingang ist <b>${euro(o.extra)}</b> höher.</p>
      ${o.prior && h`<p>Am ${long(o.prior)} gab es bereits einen ähnlichen Mehrbetrag.</p>`}
      <small>Die Ursache ist unklar. Prüfe den Vorschlag anhand deiner Abrechnung.</small>
    </div>
    ${select('kind', 'Wie möchtest du den Mehrbetrag zuordnen?', choices, o.kind)}
    <div id="bonusParts" class="stack">
      <div class="spread wrap"><span>Reguläres Gehalt</span><strong id="bonusBase"></strong></div>
      <div class="spread wrap"><span>Einmaliger Anteil</span><strong>${euro(o.extra)}</strong></div>
      ${btn('changeBonus', h`${icon('pencil', 16)} Beträge bearbeiten`, 'secondary')}
      <div id="bonusAmount" hidden>${cash('extra', 'Einmaliger Anteil in €', o.extra)}</div>
    </div>
    ${
      source &&
      h`<div id="bonusRaise" class="stack" hidden>
      ${note('Du bestätigst ' + euro(r.cents) + ' als neues Monatsgehalt für die Prognose.')}
      ${cash('income', 'Gesamteinkommen ab ' + monthName(source.budgetFrom || current()) + ' in €', adjustedPlan(source, r.cents))}
    </div>`
    }
    <small id="bonusNotice"></small>
    ${submit('Aufteilung bestätigen')}
  </form>`,
  )
  const f = form('bonusReview', (v) => {
    const params = { id, base: o.base, kind: v.kind }
    if (v.kind === 'raise')
      Object.assign(params, { amount: r.cents, previous: budgetIncome(source), income: cents(v.income) })
    else if (v.kind !== 'salary') {
      const extra = cents(v.extra)
      if (extra <= 0 || extra >= r.cents)
        throw Error('Der Sonderanteil muss größer als null und kleiner als der Eingang sein.')
      params.extra = extra
    }
    return save(
      'bonus-decision',
      params,
      v.kind === 'raise'
        ? 'Gehalt und Budget aktualisiert'
        : v.kind === 'salary'
          ? 'Als Gehalt übernommen'
          : 'Aufteilung gespeichert',
    )
  })
  const update = () => {
    const kind = f.elements.kind.value
    const split = !['raise', 'salary'].includes(kind)
    $('#bonusParts').hidden = f.elements.extra.disabled = !split
    if (source) $('#bonusRaise').hidden = f.elements.income.disabled = kind !== 'raise'
    $('#bonusNotice').textContent =
      kind === 'salary'
        ? 'Der gesamte Eingang zählt als Gehalt. Dein gespeichertes Budget bleibt gleich.'
        : kind === 'raise'
          ? 'Ausgabenlimits und Sparziele bleiben erhalten.'
          : 'Der einmalige Anteil erhöht dein regelmäßiges Budget nicht. Die Buchung und der Kontostand bleiben unverändert.'
    f.querySelector('[type=submit]').textContent = split
      ? 'Aufteilung bestätigen'
      : kind === 'raise'
        ? 'Gehalt und Budget übernehmen'
        : 'Als Gehalt übernehmen'
    try {
      const amount = cents(f.elements.extra.value)
      $('#bonusBase').textContent = amount > 0 && amount < r.cents ? euro(r.cents - amount) : '–'
    } catch {
      $('#bonusBase').textContent = '–'
    }
  }
  f.oninput = update
  update()
}
actions.changeBonus = (_, button) => {
  button.hidden = true
  button.previousElementSibling.hidden = true
  $('#bonusAmount').hidden = false
  $('#bonusAmount input').select()
}

export function sourceRow(s) {
  const confirmed = s.status === 'confirmed'
  return h`<section class="incomeSource">
    ${btn(
      'editIncome',
      h`${dot(...incomeIcon(s.kind))}
      <span class="grow"><b>${sourceTitle(s)}</b><small>${sourceDetail(s)}</small>
      ${s.salaryMonth && h`<small>Budget · ${s.forNextMonth ? 'Folgemonat' : 'Eingangsmonat'}${s.salaryMonth === 'auto' ? ' (automatisch)' : ''}</small>`}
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
  const plan = budgetIncome(s)
  const updated = adjustedPlan(s, o.new)
  show(
    'Gehalt übernehmen',
    h`<form class="stack" id="raiseReview">
    <p>${o.name} · ${monthName(o.since)} bis heute</p>
    <div class="row spread">Gehalt für die Prognose<b>${euro(o.new)}</b></div>
    <div class="row spread">Bisheriges Monatsbudget<b>${euro(plan)}</b></div>
    ${cash('income', 'Gesamteinkommen ab ' + monthName(s.budgetFrom || current()) + ' in €', updated)}
    ${note('Du bestätigst die monatliche Gehaltsserie. Der neue Gesamtbetrag gilt bis zum nächsten gespeicherten Budget. Ausgaben und Sparziele bleiben unverändert.')}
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
    ${
      s.salaryMonth &&
      h`${select(
        'salaryMonth',
        'Budgetmonat für das Gehalt',
        [
          ['auto', 'Automatisch'],
          ['current', 'Eingangsmonat'],
          ['next', 'Folgemonat'],
        ],
        s.salaryMonth,
      )}
    <small>Liegt der übliche Zahltag am ${d.income.nextMonthPayday}. oder später, wählt die Automatik den Folgemonat. Bestimmt dieses Gehalt den Ausgabenzeitraum, beginnt der Plan bereits am Buchungstag. Die Kontoprognose reserviert das reguläre Gehalt für den Puffervergleich bis zum Ersten.</small>`
    }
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
      {
        id,
        period: s.period,
        status: 'confirmed',
        expected: v.custom ? cents(v.expected) : null,
        salaryMonth: v.salaryMonth,
      },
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
  ['pending', 'Noch zu prüfen'],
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
        ${['regular', 'other', 'special', 'pending'].map((k) => h`<i class="${k}" style="flex:${s[k] || 0}"></i>`)}</span>
      <small>${monthName(s.month).slice(0, 3)} ${s.month.slice(2, 4)}</small>`,
        'incomeColumn',
        s.month,
        monthName(s.month) + ' · ' + euro(s.income),
      ),
    )}</div>
    <div class="line wrap incomeLegend">${groups.slice(0, values.some((s) => s.pending) ? 4 : 3).map(([k, name]) => h`<small><i class="${k}"></i>${name}</small>`)}</div></article>`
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
      (r.incomeGroup === group ||
        (group === 'special' && r.incomeExtra) ||
        (group === 'pending' && r.incomeProposal)),
  )
  return rows.map((r) => {
    const split = group === 'special' && r.incomeExtra
    const pending = group === 'pending'
    const kind = split ? r.incomeExtraKind || 'special' : r.incomeType
    const amount = pending
      ? r.incomeProposal
      : split
        ? r.incomeExtra
        : r.cents - (r.incomeExtra || r.incomeProposal || 0)
    return btn(
      pending ? 'bonusReview' : 'bookingEdit',
      h`${pending ? dot('gift', 'orange') : dot(...incomeIcon(kind))}<span class="grow"><b>${pending ? 'Mögliche Sonderzahlung' : split && kind === 'special' ? 'Sonderanteil aus Gehalt' : d.income.types[kind]}</b>
    <small>${r.shop} · ${long(r.date)}${r.incomeMixed || r.incomeProposal ? ' · Aufteilung prüfen' : split ? ' · im Gehalt' : ''}</small>
    ${group === 'regular' && r.forNextMonth && h`<small>Für ${monthName(monthMove(d.month, 1))} eingeplant</small>`}</span><b>${euro(amount)}</b>${icon('chevron-right', 16)}`,
      'row',
      r.id,
    )
  })
}

pages.income = () => {
  const x = d.income,
    month = d.stats.at(-1)
  const bonuses = x.bonuses || []
  const lastSalary = d.entries.find((r) => r.incomeType === 'salary')
  const noSalarySeries = lastSalary && !x.sources.some((s) => s.kind === 'salary')
  $('#main').innerHTML = h`${title('Einnahmen', monthPicker(), 'home')}
    <div class="grid two incomeGrid">
      <article class="hero">${header('Eingegangen im ' + monthName(d.month))}
        <div class="spread amount"><strong>${euro(month.income)}</strong>${icon('banknote', 55)}</div>
        <div class="pair"><span>Regelmäßig<b>${euro(month.regular)}</b></span><span>Sonderzahlungen<b>${euro(month.special)}</b></span></div>
        ${month.other > 0 && h`<small>Weitere Eingänge · ${euro(month.other)}</small>`}
        ${month.pending > 0 && h`<small>Noch zu prüfen · ${euro(month.pending)}</small>`}
      </article>
      ${chart()}
    </div>
    <div class="grid two bottom incomeDetails">
      <div class="stack">${bonuses.slice(0, 1).map(bonusCard)}
      ${bonuses.length > 1 && h`<details><summary>Weitere Vorschläge (${bonuses.length - 1})</summary>${bonuses.slice(1).map(bonusCard)}</details>`}
      ${x.raises.map(raiseCard)}
      <article>${header('Monatlich planbar', h`<strong>${euro(x.monthly)}</strong>`)}
      <small>Aktueller Vorschlag · im Budget für ${monthName(current())} stehen ${euro(x.budget)}.</small>
      ${x.sources.map(sourceRow)}
      ${
        noSalarySeries &&
        h`<div class="incomeHint">
        ${note('Letztes erkanntes Gehalt am ' + long(lastSalary.date) + '. Für die aktuelle Planung gibt es keine Gehaltsserie. Prüfe den Buchungszeitraum und die Wiederholung.')}
        ${btn('showEntries', 'Gehaltseingänge ansehen', 'textbtn', 'salary')}
      </div>`
      }
      ${!x.sources.length && !lastSalary && empty('Noch keine regelmäßigen Einnahmen. Öffne eine Buchung und lege die Wiederholung fest.')}
      ${btn('go', 'Monatsbudget öffnen', 'secondary full', 'budget')}
      <small class="incomeHint">Nur bestätigte Serien fließen in die Prognose ein. Für schwankende Beträge verwenden wir einen vorsichtigen Wert aus bis zu sechs Zahlungen. Sonderzahlungen und Erstattungen bleiben außerhalb des Monatsplans.</small>
      </article></div>
      <article>${header('Eingänge im ' + monthName(d.month))}
        ${groups.map(([k, label]) => month[k] > 0 && h`<div class="spread incomeDivider"><b>${label}</b><b>${euro(month[k])}</b></div>${incomingRows(k)}`)}
        ${!month.income && !month.excluded && empty('Keine Eingänge auf den Haushaltskonten in diesem Monat.')}
        <small class="incomeHint">Tippe einen Eingang an, um die Zuordnung zu korrigieren. Erstattungen zählen weder zum Einkommen noch zur Sparquote.</small>
        ${btn('showEntries', 'Alle Umsätze', 'secondary full', 'all')}
      </article>
    </div>`
  $('.incomeBars').scrollLeft = $('.incomeBars').scrollWidth
}
