import './reports.js'
import { paymentTarget } from './debts.js'
import { costChangeBanner } from './cost-changes.js'
import { reminderBanner, reminderButton } from './cancellations.js'
import { partsOf } from './splits.js'
import {
  h,
  $,
  actions,
  pages,
  d,
  icon,
  color,
  logo,
  btn,
  header,
  title,
  note,
  noteField,
  notePreview,
  check,
  empty,
  monthName,
  monthRows,
  monthPicker,
  entry,
  short,
  long,
  sum,
  euro,
  cents,
  field,
  options,
  select,
  alphabetical,
  categoryOptions,
  namedOptions,
  cash,
  submit,
  form,
  show,
  confirmAction,
  go,
  api,
  save,
  render,
  periodName,
  periods,
} from './core.js'
import { bonusTypes } from './income.js'
import { rulePreview } from './rules.js'
import { announceBookings, watchBanner, watchChanges, watchFields, watchMark } from './watches.js'

let account = '',
  filter = '',
  category = '',
  term = '',
  range = '',
  dateFrom = '',
  dateTo = '',
  bucket = ''
actions.resetEntries = (period = '') => {
  account = filter = category = term = dateFrom = dateTo = bucket = ''
  range = period
}
function budgetFilter() {
  const { start, end } = d.budgetPeriod
  if (!d.budgetPeriod.offset && d.payday?.start) return actions.resetEntries('payday')
  if (!d.budgetPeriod.salary && d.budgetPeriod.month === d.month) return actions.resetEntries('month')
  actions.resetEntries('custom')
  dateFrom = start
  dateTo = end
}
actions.showEntries = (key) => {
  if (key === 'budget') budgetFilter()
  else actions.resetEntries(['month', 'payday'].includes(key) ? key : 'all')
  if (key === 'salary' || key === 'alerts') filter = key
  go('entries')
}
actions.bucket = (key) => {
  budgetFilter()
  bucket = key
  go('entries')
}
export const isFixedExpense = (r) => r.cents < 0 && (r.costKey || (r.status === 'confirmed' && !r.bucket))
actions.openEntries = () => {
  budgetFilter()
  filter = 'open'
  go('entries')
}
function booking(r, edit = 'bookingEdit') {
  return btn(
    edit,
    h`${logo(r)}<div class="grow"><b>${watchMark(r)}${r.shop}</b>
    <small>${long(r.date)} · ${r.oneOff && 'Sonderausgabe · '}${r.card && 'Kartenkauf · '}${r.debt && paymentTarget(r.debt).name + ' · '}${r.periodCost && periodName(r.period) + ' · '}${r.purpose || r.name}</small>${notePreview(r.note)}</div>
    ${r.status === 'confirmed' && icon('repeat-2', 17)}
    <span class="tag ${r.goal ? 'blue' : !r.category ? 'orange' : color(r.category)}">${r.parts ? r.parts.length + ' Teile' : r.goal ? 'Sparrate' : r.incomeType && r.incomeType !== 'other' && r.category === 'Einkommen' ? d.income.types[r.incomeType] : r.category || 'Zuordnen'}</span>
    <b class="amountText ${r.cents > 0 ? 'plus' : ''}">${euro(r.cents)}</b>${icon(edit === 'editMatch' ? 'pencil' : 'chevron-right', 16)}`,
    'row booking',
    r.id,
  )
}
function bookingSummary(rows, withDates = false) {
  const count = rows.length === 1 ? '1 Buchung' : rows.length + ' Buchungen'
  if (!withDates || !rows.length) return count
  const first = rows.at(-1).date
  const last = rows[0].date
  return count + ' · ' + (first === last ? long(first) : long(first) + ' – ' + long(last))
}
function periodRows() {
  if (range === 'month') return monthRows()
  if (range === 'payday')
    return d.entries.filter((r) => r.date >= d.payday.start && r.date <= d.today)
  if (range === 'custom')
    return d.entries.filter((r) => (!dateFrom || r.date >= dateFrom) && (!dateTo || r.date <= dateTo))
  return d.entries
}
function paydayRange() {
  const start = d.payday?.start
  const change = btn('paydaySettings', 'Zeitraum ändern', 'textbtn')
  if (!start)
    return h`<div class="spread wrap alert" id="paydayRange">
      <span>${d.paydayChoice === 'missing' ? 'Das gewählte Gehalt ist nicht mehr verfügbar.' : 'Kein regelmäßiger Gehaltseingang für diesen Zeitraum gefunden.'}</span>${change}
    </div>`
  const employer = d.income.sources.find((s) => s.id === d.payday.source)?.name
  const label = d.paydayChoice === 'month'
    ? 'Seit Monatsbeginn'
    : d.paydayChoice === 'next'
      ? 'Seit dem letzten Gehalt'
      : (d.paydayChoice === 'auto' ? 'Seit dem letzten Hauptgehalt' : 'Seit dem gewählten Gehalt') + ' · ' + employer
  return h`<div class="spread wrap callout" id="paydayRange">
    <span><b>${label}</b><small>${start === d.today ? '' : long(start) + ' – '}Heute, ${long(d.today)}</small></span>${change}
  </div>`
}
function emptyList(matches) {
  if (!d.entries.length)
    return empty('Noch keine Buchungen gespeichert. Importiere eine CSV-Datei oder erfasse eine Buchung.')
  const allMatches = range === 'all' ? [] : d.entries.filter(matches)
  if (allMatches.length)
    return empty(h`<div class="stack">
      <b>Keine Treffer im ${range === 'month' ? monthName(d.month) : 'gewählten Zeitraum'}</b>
      <span>${bookingSummary(allMatches, true)}</span>
      <div>${btn('allMonths', 'Alle Monate anzeigen', 'secondary')}</div>
    </div>`)
  return empty(
    h`Keine Buchungen in dieser Auswahl.<div>${btn('resetFilter', 'Filter zurücksetzen', 'textbtn')}</div>`,
  )
}
actions.matches = (rows, heading = 'Passende Buchungen', summary = '', saveMatch) => {
  if (saveMatch) actions.editMatch = (id) => editBooking(id, saveMatch)
  const items = rows.map((r) => booking(r, saveMatch ? 'editMatch' : 'bookingEdit'))
  show(heading, h`${summary}${items}${!rows.length && empty('Keine passenden Buchungen.')}`, true)
}
pages.entries = () => {
  // Only choose a default on first opening. Respect deliberate month changes.
  if (!range) range = d.entries.length && !monthRows().length ? 'all' : 'month'
  const dateBounds = h`min="1900-01-01" max="2200-12-31"`
  $('#main').innerHTML =
    h`${title('Umsätze', h`${range === 'month' && monthPicker()}${btn('csv', h`${icon('file-up', 18)}CSV importieren`, 'secondary')}${btn('newBooking', h`${icon('plus', 18)}Buchung`, 'primary')}`)}
  ${watchBanner()}
  <article>
    ${btn('go', h`${icon('chart-line', 17)} Eigene Auswertungen`, 'textbtn', 'reports')}
    <div class="filter"><input type="search" id="query" placeholder="Händler, Buchungstext oder Notiz" value="${term}">
      ${select(
        'range',
        '',
        [
          ['month', 'Monat'],
          ['payday', 'Ausgabenzeitraum'],
          ['all', 'Alle Monate'],
          ['custom', 'Zeitraum'],
        ],
        range,
      )}
      ${select('account', '', [['', 'Alle Konten'], ...namedOptions(d.accounts)], account)}
      ${select(
        'type',
        '',
        [
          ['', 'Alle Umsätze'],
          ['expense', 'Ausgaben'],
          ['oneOff', 'Sonderausgaben'],
          ['income', 'Einnahmen'],
          ['fixed', 'Fixkosten'],
          ['salary', 'Gehalt'],
          ['saving', 'Sparraten'],
          ['noted', 'Mit Notiz'],
          ['unnoted', 'Ohne Notiz'],
          ['watched', 'Beobachtete Umsätze'],
          ['alerts', 'Offene Warnungen'],
          ['open', 'Zu prüfen'],
        ],
        filter,
      )}
      ${select('category', '', [['', 'Alle Kategorien'], ...(d.accounts.some((a) => a.role === 'loan') ? loanCategories() : categoryOptions())], category)}
    </div>
    ${range === 'payday' && paydayRange()}
    ${range === 'custom' && h`<div id="bookingDates" class="line" role="group" aria-label="Buchungszeitraum">
      ${field('from', 'Von', dateFrom, 'date', dateBounds)}
      ${field('to', 'Bis', dateTo, 'date', dateBounds)}
    </div>`}
    ${bucket && btn('resetFilter', h`${bucket} ${icon('x', 15)}`, 'secondary')}
    <div id="bookings"></div>
  </article>`
  const dates = $('#bookingDates')
  function list() {
    if (range === 'payday' && !d.payday?.start) return
    if (dates) {
      const invalid = dates.querySelector(':invalid')
      if (invalid || (dateFrom && dateTo && dateFrom > dateTo)) {
        const message = invalid
          ? 'Bitte ein gültiges Datum zwischen 1900 und 2200 eingeben.'
          : 'Das Startdatum darf nicht nach dem Enddatum liegen.'
        $('#bookings').innerHTML = h`<p class="error" role="alert">${message}</p>`
        return
      }
    }
    const query = term.trim().toLowerCase()
    const matches = (r) => {
      if (
        (account && r.account !== account) ||
        (category && r.category !== category) ||
        (bucket && r.bucket !== bucket)
      )
        return false
      if (r.loanAccount && ['income', 'expense'].includes(filter)) return false
      if (filter === 'open' && (r.parts || r.category || r.goal || !r.household || r.cents >= 0)) return false
      if (filter === 'fixed' && !isFixedExpense(r)) return false
      if (filter === 'oneOff' && !r.oneOff) return false
      if (filter === 'saving' && !r.goal) return false
      if (filter === 'noted' && !r.note) return false
      if (filter === 'unnoted' && r.note) return false
      if (filter === 'watched' && !r.watchIds) return false
      if (filter === 'alerts' && !r.watchAlert) return false
      if (filter === 'salary' && r.incomeType !== 'salary') return false
      if (filter === 'expense' && (r.cents >= 0 || r.goal || (!r.parts && r.category === 'Umbuchung'))) return false
      if (
        filter === 'income' &&
        (r.cents <= 0 || r.category === 'Umbuchung' || ['transfer', 'excluded'].includes(r.incomeGroup))
      )
        return false
      return (
        !query ||
        [r.shop, r.name, r.purpose, r.peer, d.income.types[r.incomeType], r.note.replace(/\s+/g, ' ')]
          .join(' ')
          .toLowerCase()
          .includes(query)
      )
    }
    const source = periodRows()
    const rows = (category || bucket || filter === 'fixed' ? source.flatMap(partsOf) : source).filter(matches)
    $('#bookings').innerHTML =
      h`<div class="spread smalltitle wrap"><span>${bookingSummary(rows, range === 'all' || range === 'custom')}</span><span>Summe ${euro(sum(rows, (x) => x.cents))}</span></div>
      ${rows.map((r) => booking(r))}
      ${!rows.length && emptyList(matches)}`
  }
  $('#query').oninput = (e) => {
    term = e.target.value
    list()
  }
  if (dates) {
    dates.oninput = () => {
      dateFrom = dates.querySelector('[name=from]').value
      dateTo = dates.querySelector('[name=to]').value
      list()
    }
  }
  $('.filter').onchange = (e) => {
    if (e.target.nodeName !== 'SELECT') return
    range = $('[name=range]').value
    account = $('[name=account]').value
    filter = $('[name=type]').value
    category = $('[name=category]').value
    render()
  }
  list()
}
actions.allMonths = () => {
  range = 'all'
  render()
}
actions.resetFilter = () => {
  actions.resetEntries(range)
  render()
}
const scope = (name, title) => h`<fieldset class="assignmentScope ${name}" hidden disabled>
  <legend>${title} anwenden auf</legend>
  <label class="checkbox"><input type="radio" name="${name}" value="single" checked>Nur diese Buchung</label>
  <label class="checkbox"><input type="radio" name="${name}" value="future">Diese und künftige Buchungen</label>
  <label class="checkbox"><input type="radio" name="${name}" value="all">Alle bisherigen und künftigen Buchungen</label>
  <small aria-live="polite"></small>
</fieldset>`

function assignments(row) {
  return h`${scope('categoryScope', 'Kategorie')}
    ${noteField(row?.note)}
    ${row?.noteRule && check('autoNote', 'Notiz aus Regel übernehmen', !row.manualNote)}
    ${scope('noteScope', 'Notiz')}
    <fieldset id="assignmentFilter" hidden disabled>
      ${field('assignmentPurpose', 'Verwendungszweck enthält (optional)', '', 'text', h`maxlength="200" placeholder="z. B. Vertragsnummer"`)}
      <small></small>
      ${btn('previewAssignment', h`${icon('eye', 17)} Passende Buchungen prüfen`, 'textbtn', row?.id)}
      <div id="assignmentPreview" aria-live="polite"></div>
    </fieldset>
    ${row?.noteRule && row.noteRule !== row.rule && btn('merchantRule', h`${icon('file-text', 17)}Notizregel bearbeiten`, 'textbtn', row.noteRule)}`
}

actions.previewAssignment = async (id, button) => {
  const { name, purpose, direction, assignmentPurpose } = button.form.elements
  const params = id ? { id } : { name: name.value, purpose: purpose.value, direction: direction.value }
  const target = $('#assignmentPreview')
  const result = document.createElement('div')
  target.replaceChildren(result)
  try {
    const { matches } = await api('preview-assignment', {
      ...params,
      assignmentPurpose: assignmentPurpose.value,
    })
    if (result.isConnected) result.innerHTML = rulePreview(matches)
  } catch (error) {
    if (result.isConnected) {
      result.className = 'negative'
      result.textContent = error.message
    }
  }
}

function bindAssignments(f, row) {
  const fields = f.elements
  const cat = fields.cat || fields.category
  const filter = $('#assignmentFilter')
  const preview = $('#assignmentPreview')
  function updateScope(key, enabled) {
    const box = f.querySelector('.' + key)
    box.hidden = box.disabled = !enabled || row?.cents === 0
    if (box.disabled) fields[key].value = 'single'
    const hint = box.querySelector('small')
    const name = row ? row.name : fields.name.value.trim()
    const incoming = row ? row.cents > 0 : fields.direction.value === 'in'
    const selection = fields[key].value
    hint.hidden = selection === 'single' || !name
    hint.textContent = `Gilt auf allen Konten für ${incoming ? 'Eingänge von' : 'Ausgaben an'} „${name}“.`
    if (/\b(paypal|klarna)\b/i.test(name)) hint.textContent += ' Das kann mehrere Händler betreffen.'
    if (selection === 'all') hint.textContent += ' Andere manuelle Zuordnungen bleiben erhalten.'
    return selection !== 'single'
  }
  function update() {
    if (row) $('#newCat').hidden = cat.value !== '+'
    const category = updateScope('categoryScope', !row?.parts && !row?.settlement && cat.value && cat.value !== '*')
    const note = updateScope('noteScope', fields.note.value.trim() && !fields.autoNote?.checked)
    filter.hidden = filter.disabled = !category && !note
    preview.replaceChildren()
    if (filter.disabled) return
    // Both rules use the same restriction, even when their time ranges differ.
    const last = f.querySelector(note ? '.noteScope' : '.categoryScope')
    if (filter.previousElementSibling !== last) last.after(filter)
    const what = category && note ? 'Kategorie und Notiz' : category ? 'Kategorie' : 'Notiz'
    filter.querySelector('small').textContent =
      `Die Bedingung gilt für ${what}. Lass das Feld leer, wenn alle Zahlungen gemeint sind.`
  }
  fields.assignmentPurpose.oninput = () => {
    preview.replaceChildren()
    f.parentElement.querySelector('.error')?.remove()
  }
  fields.note.oninput = () => {
    if (fields.autoNote) fields.autoNote.checked = false
    update()
  }
  if (fields.autoNote) {
    fields.autoNote.onchange = () => {
      if (fields.autoNote.checked) fields.note.value = row.autoNote ?? row.note
    }
  }
  f.onchange = update
  if (!row) {
    fields.name.oninput = update
    fields.purpose.oninput = () => preview.replaceChildren()
  }
  update()
}

function oneOffField(row) {
  return h`<div class="oneOff">
    ${check('oneOff', 'Einmalige Sonderausgabe', row?.oneOff)}
    <small>Der volle Betrag zählt im Budget. Die Kontoprognose lässt ${row?.parts ? 'alle Teile dieser Buchung' : 'diese Buchung'} bei der Schätzung künftiger Ausgaben aus.</small>
  </div>`
}

function bindOneOff(f) {
  const fields = f.elements
  if (!fields.oneOff) return
  const update = () => {
    const hide = fields.direction?.value === 'in' ||
      (fields.account && !d.accounts.some((a) => a.id === fields.account.value && a.role === 'budget')) ||
      (fields.cat || fields.category).value === 'Umbuchung' ||
      !['', 'no'].includes(fields.period?.value || '') ||
      !['', '*'].includes(fields.goal?.value || '')
    fields.oneOff.disabled = f.querySelector('.oneOff').hidden = hide
  }
  f.addEventListener('change', update)
  update()
}

const loanCategories = () => alphabetical(new Set([...d.categories, 'Gutschrift', 'Zinsen', 'Belastung']))

actions.newBooking = (key) => {
  const manual = d.accounts.filter((a) => !a.iban)
  if (!manual.length) return actions.account('')
  const defaultAccount = manual.find((a) => a.role !== 'loan') || manual[0]
  show(
    'Buchung erfassen',
    h`<form id="new" class="stack">
    ${select('account', 'Konto', namedOptions(manual), key || defaultAccount.id)}
    ${field('name', 'Zahlungspartner', '', 'text', h`required maxlength="200"`)}
    ${field('purpose', 'Verwendungszweck')}
    <div class="pair">${select('direction', 'Art', [])}${cash('amount', 'Betrag in €')}</div>
    ${field('date', 'Buchungstag', d.today, 'date', h`required max="${d.today}"`)}
    ${select('category', 'Kategorie', [])}
    ${assignments()}
    ${oneOffField()}
    ${submit('Buchung speichern')}</form>`,
  )
  const f = form('new', async (v) => {
    const previous = d.sequence
    await save('booking', { ...v, oneOff: !!v.oneOff, cents: cents(v.amount) * (v.direction === 'in' ? 1 : -1) }, '')
    if (key && key === v.account) actions.loanDetails(key)
    announceBookings(previous, 'Buchung erfasst')
  })
  const { account, direction, category } = f.elements
  account.onchange = () => {
    const loan = manual.find((a) => a.id === account.value).role === 'loan'
    direction.innerHTML = options([['out', loan ? 'Belastung' : 'Ausgabe'], ['in', loan ? 'Gutschrift' : 'Einnahme']], direction.value).join('')
    category.innerHTML = options([['', 'Automatisch erkennen'], ...(loan ? loanCategories() : categoryOptions())], category.value).join('')
  }
  account.onchange()
  bindAssignments(f)
  bindOneOff(f)
}
actions.bookingEdit = (id) => editBooking(id, (params) => save('edit', params))
export function editBooking(id, saveEdit) {
  const r = entry(id)
  const series = d.series.find((g) => g.id === r.series)
  const account = d.accounts.find((a) => a.id === r.account)
  const canSave = r.cents < 0 && r.household && !r.parts && !r.card && !r.debt
  const recurring = r.status === 'confirmed'
  const chosen = r.manual ? r.category : '*'
  const choices = [
    ['*', 'Automatisch' + (!r.manual && r.category ? ' · ' + r.category : '')],
    ['', 'Ohne Kategorie'],
    ...(r.loanAccount ? loanCategories() : categoryOptions()),
    ['+', 'Neue Kategorie …'],
  ]
  show(
    'Buchung bearbeiten',
    h`<form id="edit" class="stack">
    <div class="row">${logo(r)}<div class="grow"><h3>${r.shop}</h3><small>${long(r.date)} · ${account.name}</small></div><b>${euro(r.cents)}</b></div>
    <div class="wrap">${r.name !== r.shop && h`<b>${r.name}</b>`}<small>${r.purpose} ${r.peer}</small></div>
    ${watchFields(r)}
    ${r.debtConflict && note('Mehrere Kredite passen zu dieser Abbuchung. Bitte einzeln zuordnen.', 'amber')}
    ${r.cents < 0 && r.household && !r.goal && !r.parts && !r.card &&
      btn('debtPayment', h`${icon('credit-card', 17)} ${r.debt ? 'Zugeordnet · ' + paymentTarget(r.debt).name : 'Kredit oder Karte zuordnen'}`, 'textbtn', id)}
    ${r.card && note('Kartenkauf · ' + d.debts.find((item) => item.id === r.card).name)}
    ${r.incomeProposal > 0 && btn('bonusReview', h`${icon('gift', 17)} Mögliche Sonderzahlung · ${euro(r.incomeProposal)} prüfen`, 'alert', id)}
    ${r.cents < 0 && r.household && !recurring && !r.goal && !r.debt && (r.parts || r.category !== 'Umbuchung') && h`<div>
      ${r.parts?.map((part) => h`<div class="spread wrap">${part.category}<b>${euro(-part.cents)}</b></div>`)}
      ${btn('splitExpense', r.parts ? 'Aufteilung ändern' : 'Buchung aufteilen', 'textbtn', id)}
    </div>`}
    <div ${(r.parts || r.settlement) && 'hidden'}>${select('cat', 'Kategorie', choices, chosen)}</div>
    <div id="newCat" hidden>${field('custom', 'Neue Kategorie', '', 'text', h`maxlength="40"`)}</div>
    ${assignments(r)}
    ${r.incomeType && select('incomeKind', 'Art des Eingangs', [['', 'Automatisch' + (r.incomeKind ? '' : ' · ' + d.income.types[r.incomeType])], ...alphabetical(Object.entries(d.income.types))], r.incomeKind || '')}
    ${
      r.incomeType &&
      h`<div id="salaryExtra" class="stack">${cash('incomeExtra', 'Davon einmalige Sonderzahlung in €', r.incomeExtra || 0)}
    <div id="extraKind">${select('incomeExtraKind', 'Art der Sonderzahlung', bonusTypes(), r.incomeExtraKind || 'special')}</div>
    <small>Nur ausfüllen, wenn ein Bonus im selben Gehaltseingang enthalten ist.</small></div>`
    }
    ${r.incomeMixed && note(r.incomeExtra ? 'Aufteilung anhand der letzten drei Gehälter geschätzt. Prüfe den Sonderanteil.' : 'Mögliche Sammelzahlung. Wähle Gehalt, um den Sonderanteil selbst anzugeben.', 'amber')}
    ${r.incomeType && h`<small>Die Art des Eingangs gilt nur für diese Buchung. Sonderzahlungen und Erstattungen bleiben außerhalb der monatlichen Planung.</small>`}
    ${btn(r.rule ? 'merchantRule' : 'merchant', h`${icon('store', 17)}Logo und Händlerregel bearbeiten`, 'textbtn', r.rule || r.shop)}
    ${canSave && select('goal', 'Einem Sparziel zuweisen', [['*', 'Automatisch' + (r.goal ? ' · ' + d.goals.find((g) => g.id === r.goal)?.name : '')], ['', 'Keine Sparrate'], ...namedOptions(d.goals)], r.goal ?? '*')}
    ${!r.loanAccount && !r.parts && !r.card && !r.settlement && select('period', 'Wiederholung', [['', 'Unverändert'], ...periods, ['no', 'Keine Wiederholung']], recurring ? r.period : '')}
    ${series && note((recurring ? 'Bestätigt' : 'Vorschlag') + ' · ' + periodName(series.period) + ' · ' + series.count + ' passende Buchungen. ' + seriesDates(series))}
    ${series?.endDate && r.household && btn('seriesEnd', 'Serienende ändern', 'textbtn', series.id)}
    ${(r.oneOff || (r.cents < 0 && r.household && !recurring && !r.goal && !r.card && !r.settlement && !r.costKey && !r.monthlyCost)) && oneOffField(r)}
    ${submit('Speichern')}
    ${r.local && btn('deleteBooking', 'Buchung löschen', 'danger', id)}
    </form>`,
  )
  const f = form('edit', async (v) => {
    const params = {
      id,
      category: v.cat === '*' ? null : v.cat === '+' ? v.custom.trim() : v.cat,
      categoryScope: v.categoryScope,
      assignmentPurpose: v.assignmentPurpose,
      note: v.autoNote ? null : v.note.trim() || (r.noteRule ? '' : null),
      noteScope: v.noteScope,
      watch: watchChanges(f),
      reviewAlert: !!v.reviewAlert,
    }
    if (r.parts || r.settlement) delete params.category
    if (v.cat === '+' && !params.category) throw Error('Bitte eine Kategorie angeben.')
    if (!!v.oneOff !== !!r.oneOff) params.oneOff = !!v.oneOff
    // Saving a note must not turn a matched savings goal into a manual assignment.
    if (canSave && v.goal !== (r.goal ?? '*')) params.goal = v.goal === '*' ? null : v.goal
    if (r.incomeType && v.incomeKind !== (r.incomeKind || '')) params.incomeKind = v.incomeKind || null
    if (v.incomeExtra !== undefined) {
      const extra = cents(v.incomeExtra)
      if (extra < 0 || extra >= r.cents)
        throw Error('Der Sonderanteil muss kleiner als der Eingang und mindestens null sein.')
      if (
        extra !== (r.incomeExtra || 0) ||
        params.incomeKind === 'salary' ||
        (extra && v.incomeExtraKind !== r.incomeExtraKind)
      ) {
        params.incomeKind = 'salary'
        params.incomeExtra = extra
        if (extra) params.incomeExtraKind = v.incomeExtraKind
      }
    }
    if (v.period && (!recurring || v.period !== r.period)) {
      if ((v.goal && v.goal !== '*') || params.category === 'Umbuchung')
        throw Error('Sparraten und Umbuchungen sind keine Fixkosten.')
      params.period = v.period === 'no' ? r.period || 'month' : v.period
      params.status = v.period === 'no' ? 'ignored' : 'confirmed'
      params.anchor = r.series || id
    }
    await saveEdit(params)
  })
  bindAssignments(f, r)
  bindOneOff(f)
  if (r.incomeType) {
    const sync = () => {
      const kind = f.elements.incomeKind.value || (!r.incomeKind && r.incomeType)
      f.elements.period.disabled = ['tax', 'refund', 'special', 'holiday', 'bonus', 'christmas'].includes(
        kind,
      )
      $('#salaryExtra').hidden = f.elements.incomeExtra.disabled = kind !== 'salary'
      try {
        $('#extraKind').hidden = cents(f.elements.incomeExtra.value) <= 0
      } catch {
        $('#extraKind').hidden = true
      }
    }
    f.elements.incomeExtra.oninput = sync
    f.elements.incomeKind.onchange = sync
    sync()
  }
}
actions.deleteBooking = (id) =>
  confirmAction(entry(id).card ? 'Diesen Kartenkauf löschen?' : 'Diese manuelle Buchung löschen und den Kontostand korrigieren?', () =>
    save('delete-booking', { id }, 'Buchung gelöscht'),
  )
actions.approveSeries = (id) =>
  save(
    'edit',
    { id, period: d.series.find((s) => s.id === id).period, status: 'confirmed' },
    'Serie bestätigt',
  )
actions.ignoreSeries = (id) =>
  save(
    'edit',
    { id, period: d.series.find((s) => s.id === id).period, status: 'ignored' },
    'Vorschlag verworfen',
  )
actions.seriesMatches = (id) => actions.matches(d.entries.filter((x) => x.series === id))
function seriesDates(s) {
  if (s.ended) return 'Beendet am ' + long(s.endDate)
  const next = 'Nächster Termin ' + long(s.due)
  if (!s.endDate) return next
  return (s.due <= s.endDate ? next : 'Kein weiterer Termin') + ' · Endet am ' + long(s.endDate)
}

actions.seriesEnd = (id) => {
  const s = d.series.find((item) => item.id === id)
  const row = entry(s.last)
  const modes = [['now', 'Sofort'], ['date', 'Zum Datum']]
  if (s.endDate) modes.push(['resume', 'Ende aufheben'])
  const date = s.endDate || (s.due < d.today ? d.today : s.due)
  const linked = d.goals.find((g) => g.bill === id)
  show(s.endDate ? 'Serienende ändern' : 'Serie beenden', h`<form id="seriesEnd" class="stack">
    <div class="row">${logo(row)}<span class="grow"><b>${row.shop}</b>
      <small>${periodName(s.period)} · ${seriesDates(s)}</small></span><b>${euro(s.expected ?? row.cents)}</b></div>
    ${select('mode', 'Zeitpunkt', modes, s.ended ? 'resume' : s.endDate ? 'date' : 'now')}
    ${field('endDate', 'Letzter Tag der Serie', date, 'date', h`min="${row.date}" max="2200-12-31" required`)}
    <small id="endEffect" aria-live="polite"></small>
    ${s.cancellation && h`<small id="endReminder">Mit dem Serienende wird auch die Kündigungserinnerung entfernt.</small>`}
    ${linked && note('Die Rücklage „' + linked.name + '“ läuft separat weiter. Du kannst sie unter „Sparen“ anpassen.')}
    <small>Bisherige Buchungen bleiben erhalten. Über eine dieser Buchungen unter „Umsätze“ kannst du das Ende später ändern.</small>
    ${submit('Serie beenden')}
  </form>`)
  const f = form('seriesEnd', ({ mode, endDate }) => save('series-end', { id, last: s.last, mode, endDate },
    mode === 'resume' ? 'Serienende aufgehoben' : mode === 'now' || endDate < d.today ? 'Serie beendet' : 'Serienende gespeichert'))
  const update = () => {
    const { mode, endDate } = f.elements
    endDate.disabled = endDate.closest('label').hidden = mode.value !== 'date'
    if (s.cancellation) $('#endReminder').hidden = mode.value === 'resume'
    $('#endEffect').textContent = mode.value === 'now'
      ? 'Alle offenen und künftigen Termine entfallen sofort. Die Serie verschwindet aus den Fixkosten.'
      : mode.value === 'date'
        ? 'Termine bis einschließlich dieses Tages bleiben eingeplant. Danach verschwindet die Serie aus den Fixkosten.'
        : 'Die Serie läuft wieder ohne Enddatum. Auch überfällige Termine können wieder erscheinen.'
    f.querySelector('[type=submit]').textContent = mode.value === 'resume' ? 'Ende aufheben'
      : mode.value === 'now' ? 'Serie sofort beenden' : 'Enddatum speichern'
  }
  f.elements.mode.onchange = update
  update()
}

let fixedQuery = '', frequency = ''
actions.resetFixed = () => { fixedQuery = frequency = '' }
const searchText = (value) => value.toLowerCase().normalize('NFD').replace(/\p{M}/gu, '').replaceAll('ß', 'ss')
pages.fixed = () => {
  const { start, through, end } = d.activePeriod
  const rows = new Map()
  const texts = new Map()
  const booked = new Map()
  const open = new Map()
  for (const r of d.entries) {
    if (!r.series || !r.household) continue
    rows.set(r.id, r)
    if (!texts.has(r.series)) texts.set(r.series, [])
    texts.get(r.series).push(r.shop, r.name, r.category, r.bucket, r.purpose, r.note)
    if (r.date >= start && r.date <= through) {
      if (!booked.has(r.series)) booked.set(r.series, [])
      booked.get(r.series).push(short(r.date))
    }
  }
  for (const event of d.forecast.events) {
    if (!event.series || event.date < start || event.date > (end || through)) continue
    if (!open.has(event.series)) open.set(event.series, [])
    open.get(event.series).push(event.overdueSince ? 'seit ' + short(event.overdueSince) : short(event.date))
  }
  const active = d.series.filter((s) => !s.ended && rows.has(s.last))
  const index = new Map(active.map((s) => [s.id, searchText(texts.get(s.id).join(' '))]))
  function card(s) {
    const row = rows.get(s.last),
      suggestion = s.status === 'suggested'
    const paid = booked.get(s.id)
    const pending = open.get(s.id)
    const reserve =
      row.cents < 0 && !['month', 'week'].includes(s.period) && (!s.endDate || s.due <= s.endDate) &&
      !d.goals.some((g) => g.bill === s.id)
    return h`<section class="recurring">
      ${btn(
        'bookingEdit',
        h`${logo(row)}<div class="grow"><b>${row.shop}</b>
        <small>${periodName(s.period)} · ${seriesDates(s)}${row.cents < 0 && row.category && ' · ' + row.category}</small>
        ${row.bucket && h`<small>Monatslimit · ${row.bucket}</small>`}
        ${notePreview(row.note)}</div>
        <b class="${row.cents > 0 ? 'plus' : ''}">${euro(s.expected ?? row.cents)}</b>${icon('chevron-right', 16)}`,
        'row',
        row.id,
      )}
      <div class="line wrap">${btn('seriesMatches', s.count === 1 ? '1 Buchung' : s.count + ' Buchungen', 'textbtn', s.id)}
        ${
          suggestion
            ? h`${btn('approveSeries', 'Bestätigen', 'secondary', s.id)}${btn('ignoreSeries', 'Ablehnen', 'textbtn', s.id)}`
            : h`${paid && h`<span class="pill green">Gebucht am ${paid.join(', ')}</span>`}
              ${pending && h`<span class="pill orange">Offen ${pending.join(', ')}</span>`}
              ${!paid && !pending && h`<small>Kein Termin im Zeitraum</small>`}
              ${reserve && btn('reserveFrom', 'Rücklage bilden', 'secondary', s.id)}
              ${reminderButton(s)}
              ${btn('seriesEnd', s.endDate ? 'Serienende ändern' : 'Serie beenden', 'textbtn', s.id)}`
        }
      </div></section>`
  }
  $('#main').innerHTML = h`${title('Fixkosten', btn('go', 'Zur Kontoprognose', 'secondary', 'forecast'))}
    ${reminderBanner()}
    ${costChangeBanner()}
    <small>Aktueller Budgetzeitraum · ${end ? long(start) + ' – ' + long(end) : 'seit ' + long(start)}</small>
    <div class="filter" id="fixedFilters">
      <input type="search" aria-label="Fixkosten durchsuchen" placeholder="Name, Kategorie, Text, Notiz" value="${fixedQuery}">
      ${select('frequency', 'Frequenz', [['', 'Alle Frequenzen'], ...periods], frequency)}
      <div class="line wrap"><small id="fixedCount" role="status"></small>
        <button type="button" class="textbtn" id="clearFixed">Filter zurücksetzen</button></div>
    </div>
    <div id="fixedResults"></div>`
  const search = $('#fixedFilters input')
  const interval = $('#fixedFilters select')
  function list() {
    fixedQuery = search.value
    frequency = interval.value
    const words = searchText(fixedQuery).split(/\s+/).filter(Boolean)
    const group = active.filter((s) => (!frequency || s.period === frequency) &&
      words.every((word) => index.get(s.id).includes(word)))
    const filtered = !!(words.length || frequency)
    $('#fixedCount').textContent = group.length + ' von ' + active.length + ' Serien'
    $('#clearFixed').hidden = !filtered
    if (filtered && !group.length) {
      $('#fixedResults').innerHTML = h`<article>${empty('Keine Serien für diese Auswahl.')}</article>`
      return
    }
    const suggestions = group.filter((s) => s.status === 'suggested')
    const confirmed = group.filter((s) => s.status === 'confirmed')
    const inLimits = confirmed.filter((s) => rows.get(s.last).bucket)
    const expenses = confirmed.filter((s) => isFixedExpense(rows.get(s.last)))
    const income = confirmed.filter((s) => rows.get(s.last).cents > 0)
    $('#fixedResults').innerHTML = h`<div class="grid planGrid"><article>${header('Bestätigte Ausgaben')}
      ${expenses.map(card)}
      ${inLimits.length > 0 && h`<h3 class="smalltitle">Im Monatslimit</h3>${inLimits.map(card)}`}
      ${!expenses.length && !inLimits.length && empty(filtered ? 'Keine passenden Ausgaben.' : 'Öffne eine Buchung und lege die Wiederholung fest.')}
      ${btn('go', 'Umsätze öffnen', 'secondary full', 'entries')}</article>
    <div class="stack"><article>${header('Vorschläge', suggestions.length)}
      ${suggestions.map(card)}${!suggestions.length && empty(filtered ? 'Keine passenden Vorschläge.' : 'Keine offenen Vorschläge.')}
      ${note('Ähnlicher Betrag, gleicher Zahlungspartner und mindestens drei passende Termine. Bei jährlichen Zahlungen genügen zwei. Nur bestätigte Serien fließen in die Prognose ein.')}</article>
      <article>${header('Regelmäßige Einnahmen', btn('go', 'Details', 'textbtn', 'income'))}${income.map(card)}
        ${filtered && !income.length && empty('Keine passenden Einnahmen.')}</article>
    </div></div>`
  }
  search.oninput = interval.onchange = list
  $('#clearFixed').onclick = () => {
    search.value = interval.value = ''
    list()
    search.focus()
  }
  list()
}
