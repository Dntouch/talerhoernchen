import {
  $, actions, alphabetical, api, bar, btn, close, confirmAction, d, empty, euro, field, form,
  go, h, header, icon, monthMove, monthName, note, pages, reload, save, select,
  show, submit, sum, title, ui,
} from './core.js'
import { partsOf } from './splits.js'
import { trend } from './outlook.js'

const modes = [['category', 'Kategorien vergleichen'], ['month', 'Monate vergleichen'], ['line', 'Zeitverlauf']]
const dataFor = (v) => {
  const rows = d.entries.filter((r) =>
    r.household && r.date >= v.from && r.date <= v.to && r.cents < 0 && !r.goal && (r.parts || r.category !== 'Umbuchung'),
  ).flatMap(partsOf).filter((r) => !v.category || r.category === v.category)
  const groups = new Map()
  if (v.mode !== 'category') {
    for (let m = v.from.slice(0, 7); m <= v.to.slice(0, 7); m = monthMove(m, 1)) groups.set(m, [])
  }
  for (const row of rows) {
    const key = v.mode === 'category' ? row.category || 'Ohne Kategorie' : row.date.slice(0, 7)
    if (!groups.has(key)) groups.set(key, [])
    groups.get(key).push(row)
  }
  const values = Array.from(groups, ([key, items]) => ({
    items, label: v.mode === 'category' ? key : monthName(key), value: sum(items, (r) => -r.cents),
  }))
  if (v.mode === 'category') values.sort((a, b) => b.value - a.value)
  return values
}

pages.reports = () => {
  const saved = d.reports.find((r) => r.id === ui.sub)
  const v = saved || { from: monthMove(d.today.slice(0, 7), -5) + '-01', to: d.today }
  const bounds = h`required min="1900-01-01" max="${d.today}"`
  $('#main').innerHTML = h`${title('Eigene Auswertungen', '', 'entries')}
    <div class="grid two"><article>
      ${header('Ausgaben im Haushalt')}
      <form class="stack" id="report">
        ${select('mode', 'Ansicht', modes, v.mode)}
        <div class="pair">${field('from', 'Von', v.from, 'date', bounds)}${field('to', 'Bis', v.to, 'date', bounds)}</div>
        <div id="reportCategory">${select('category', 'Kategorie', [['', 'Alle Kategorien'], ...alphabetical(d.categories.filter((c) => !['Umbuchung', 'Einkommen'].includes(c)))], v.category)}</div>
        ${submit('Ansicht speichern', 'plus')}
      </form>
      ${d.reports.length > 0 && h`<h3 class="smalltitle">Gespeichert</h3>${d.reports.map((r) => h`
        <div class="row">${btn('reportOpen', r.name, 'textbtn grow', r.id)}${btn('reportRemove', 'Löschen', 'textbtn', r.id)}</div>`)}`}
    </article>
    <article id="reportResult" aria-live="polite"></article></div>`
  const f = form('report', (values) => {
    if (values.from > values.to) throw Error('Bitte den Zeitraum prüfen.')
    show('Ansicht speichern', h`<form id="reportName" class="stack">
      ${field('name', 'Name', '', 'text', h`required maxlength="60" placeholder="z. B. Urlaubskosten"`)}
      <small>Der gewählte Zeitraum bleibt fest. Neue Buchungen im Zeitraum zählen automatisch mit.</small>
      ${submit('Speichern')}</form>`)
    form('reportName', async ({ name }) => {
      await api('report', { ...values, name })
      await reload()
      close()
      go('reports', d.reports.at(-1).id)
    })
  })
  const update = () => {
    $('#reportCategory').hidden = f.elements.category.disabled = f.elements.mode.value === 'category'
    const fields = Object.fromEntries(new FormData(f))
    const result = $('#reportResult')
    if (!f.checkValidity() || fields.from > fields.to) {
      result.innerHTML = note('Bitte einen gültigen Zeitraum bis heute wählen.', 'amber')
      return
    }
    const values = dataFor(fields)
    const high = Math.max(1, ...values.map((p) => p.value))
    result.innerHTML = h`${header('Gesamt', euro(sum(values, (p) => p.value)))}
      ${fields.mode === 'line' && trend(values, 'Ausgaben pro Monat')}
      ${values.map((p, index) => btn('reportItems', h`<span class="grow">
        <span class="spread wrap"><b>${p.label}</b>${euro(p.value)}</span>
        ${fields.mode !== 'line' && bar(p.value, high)}</span>${icon('chevron-right', 16)}`, 'row', index))}
      ${!values.length && empty('Keine Ausgaben im Zeitraum.')}
      <small>Ohne Sparraten und Umbuchungen. Tippe auf eine Zeile für die einzelnen Beträge.</small>`
  }
  f.oninput = update
  update()
}
actions.reportOpen = (key) => go('reports', key)
actions.reportRemove = (id) => confirmAction('Gespeicherte Auswertung löschen?', () => save('delete-report', {id}, 'Gelöscht', 'reports'))
actions.reportItems = (i) => {
  const value = dataFor(Object.fromEntries(new FormData($('#report'))))[i]
  actions.matches(value.items, value.label, h`<b>${euro(value.value)}</b>`)
}
