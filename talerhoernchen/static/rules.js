import {
  h,
  $,
  actions,
  pages,
  d,
  ui,
  icon,
  dot,
  logo,
  btn,
  ib,
  title,
  empty,
  long,
  euro,
  cents,
  field,
  noteField,
  notePreview,
  check,
  select,
  alphabetical,
  categoryOptions,
  namedOptions,
  cash,
  submit,
  form,
  show,
  confirmAction,
  close,
  toast,
  failure,
  go,
  api,
  reload,
  save,
  render,
} from './core.js'
import { exportPayees } from './logo-export.js'

let filter = 'all',
  search = '',
  chosen = '',
  uploaded = '',
  origin = ''
const fields = [
  ['direction', 'Buchungsart'],
  ['name', 'Empfänger enthält'],
  ['exact', 'Empfänger ist'],
  ['shop', 'Erkannter Händler ist'],
  ['max', 'Höchstens (€)'],
  ['iban', 'IBAN ist'],
  ['account', 'Konto'],
  ['min', 'Mindestens (€)'],
  ['purpose', 'Verwendungszweck enthält'],
]
actions.resetRules = () => {
  filter = 'all'
  search = chosen = uploaded = origin = ''
}
function merchants() {
  const groups = new Map()
  for (const row of d.entries) {
    if (!row.household || row.category === 'Umbuchung' || row.goal) continue
    if (!groups.has(row.shop))
      groups.set(row.shop, { ...row, rows: [], name: row.shop, key: 's:' + row.shop, rule: null })
    const item = groups.get(row.shop)
    item.rows.push(row)
    if (!row.category) item.unresolved = true
  }
  for (const rule of [...d.rules].sort((a, b) => a.priority - b.priority)) {
    const group = groups.get(rule.name)
    const key = group?.rule ? rule.id : rule.name
    groups.set(key, {
      ...group,
      key: 'r:' + rule.id,
      rule,
      rows: group?.rows || [],
      name: rule.name,
      shop: rule.name,
      category: rule.category,
      logo: rule.logo === 'auto' ? group?.logo : rule.logo,
    })
  }
  return [...groups.values()].sort(
    (a, b) => Number(!!b.rule) - Number(!!a.rule) || a.shop.localeCompare(b.shop, 'de'),
  )
}
function missingLogos() {
  // Count each booking once, even if several rules share the same name.
  const groups = new Map()
  for (const row of d.entries) {
    if (!row.missingLogo || row.category === 'Umbuchung' || row.goal) continue
    const key = 'm:' + row.missingLogo
    if (!groups.has(key))
      groups.set(key, { key, shop: row.shop, name: row.shop, logo: row.logo, rows: [], missing: true })
    groups.get(key).rows.push(row)
  }
  const rules = new Map(d.rules.map((r) => [r.id, r]))
  for (const item of groups.values()) {
    const rule = rules.get(item.rows[0].rule)
    if (rule?.active && !rule.assignmentOnly && !rule.categoryOnly &&
        rule.name === item.shop && item.rows.every((r) => r.rule === rule.id))
      item.rule = rule
  }
  return [...groups.values()].sort(
    (a, b) => b.rows.length - a.rows.length || a.shop.localeCompare(b.shop, 'de'),
  )
}
actions.merchant = (name) => openMerchant(merchants().find((x) => x.shop === name))
actions.merchantRule = (id) => openMerchant(merchants().find((x) => x.rule?.id === id))
function openMerchant(item) {
  chosen = item?.key || 'new'
  search = ''
  filter = 'all'
  if (ui.setup) {
    show('Händler & Zuordnungsregeln', h`<div id="editor"></div>`, true)
    editor(item)
  } else go('rules')
}
function merchantRow(x) {
  if (x.missing) {
    const count = x.rows.length
    return btn(
      'pickMerchant',
      h`${logo(x)}
      <div class="grow"><b>${x.name}</b><small>Zuletzt ${long(x.rows[0].date)}</small></div>
      <span class="pill blue">${count} ${count === 1 ? 'Buchung' : 'Buchungen'}</span>${icon('chevron-right', 17)}`,
      'row ' + (chosen === x.key ? 'selected' : ''),
      x.key,
    )
  }
  const status = x.rule
    ? x.rule.active
      ? 'Eigene Regel'
      : 'Inaktiv'
    : x.unresolved
      ? 'Zu prüfen'
      : 'Automatisch'
  const cls = x.rule ? 'green' : x.unresolved ? 'orange' : 'muted'
  return btn(
    'pickMerchant',
    h`${logo(x)}
    <div class="grow"><b>${x.name}</b><small>${x.category || (x.rule?.note ? 'Notizregel' : 'Offen')}</small>${notePreview(x.rule?.note)}
      ${x.rule?.conditions.filter((c) => c.field === 'purpose').map((c) => h`<small>Verwendungszweck enthält „${c.value}“</small>`)}
    </div>
    <span class="pill ${cls}">${status}</span>${icon('chevron-right', 17)}`,
    'row ' + (chosen === x.key ? 'selected' : ''),
    x.key,
  )
}
pages.rules = () => {
  const items = merchants()
  const missing = missingLogos()
  const byLogo = filter === 'missing'
  const candidates = byLogo ? missing : items
  const item = candidates.find((x) => x.key === chosen)
  const isNew = chosen === 'new'
  $('#main').innerHTML =
    h`${title('Händler & Zuordnungsregeln', btn('pickMerchant', h`${icon('plus', 18)} Händler`, 'primary', 'new'), 'settings')}
    <div class="grid two rules ${chosen ? 'editing' : ''}">
      <article class="directory">
        <input type="search" value="${search}" placeholder="Händler, Buchungstext oder Notiz" id="ruleSearch">
        <div class="tabs">${[
          ['all', 'Alle', items.length],
          ['own', 'Eigene', d.rules.length],
          ['open', 'Zu prüfen', items.filter((i) => i.unresolved).length],
          ['missing', 'Ohne Logo', missing.length],
        ].map(([k, t, n]) => btn('ruleTab', t + ' ' + n, filter === k ? 'active' : '', k))}</div>
        ${byLogo && h`<div class="spread">
          <small>Häufigste zuerst · Alle Konten und Monate</small>
          <button type="button" class="textbtn" id="exportPayees" aria-label="Empfänger exportieren">${icon('file-down', 17)} Export</button>
        </div>
        <small>Gezählt werden Buchungen mit Initialen, allgemeinen Symbolen oder PayPal als Ersatzlogo.</small>`}
        <div id="merchantRows"></div>
      </article>
      <article id="editor"></article>
    </div>`
  function list() {
    const visible = candidates.filter(
      (x) =>
        (byLogo || filter === 'all' || (filter === 'own' ? x.rule : x.unresolved)) &&
        [
          x.name,
          x.rule?.note,
          ...(x.rule?.conditions.map((c) => c.value) || []),
          ...x.rows.map((r) => r.name + ' ' + r.purpose + ' ' + r.note),
        ]
          .join(' ')
          .toLowerCase()
          .includes(search.toLowerCase()),
    )
    $('#merchantRows').innerHTML =
      h`${visible.map(merchantRow)}${!visible.length && empty(byLogo && !missing.length ? 'Keine fehlenden Händlerlogos.' : 'Keine passenden Händler.')}`
    if (byLogo) {
      $('#exportPayees').disabled = !visible.length
      $('#exportPayees').onclick = () => exportPayees(visible)
    }
    return visible[0]
  }
  $('#ruleSearch').oninput = (e) => {
    search = e.target.value
    list()
  }
  const first = list()
  if (byLogo && !isNew && !item && !first) $('#editor').innerHTML = empty('Kein Händler ausgewählt.')
  else editor(isNew ? null : item || first)
}
actions.pickMerchant = (key) => {
  chosen = key
  render()
  if (innerWidth < 800) window.scrollTo(0, 0)
}
actions.ruleTab = (k) => {
  filter = k
  chosen = ''
  render()
}
function inputFor(field, value = '') {
  if (field === 'direction')
    return select(
      'val',
      '',
      [
        ['out', 'Ausgabe'],
        ['in', 'Einnahme'],
      ],
      value,
    )
  if (field === 'account') return select('val', '', namedOptions(d.accounts), value || d.accounts[0]?.id)
  if (field === 'min' || field === 'max') return cash('val', '', Number(value))
  return h`<input name="val" value="${value}" required maxlength="${['exact', 'shop'].includes(field) ? 500 : 200}" placeholder="Suchbegriff" list="counterparties">`
}
function condition(c, n) {
  return h`<div class="condition">
    ${
      n > 0 &&
      select(
        'join',
        '',
        [
          ['or', 'ODER'],
          ['and', 'UND'],
        ],
        c.join,
      )
    }
    <div class="line">${select('kind', '', fields, c.field)}<div class="conditionVal">${inputFor(c.field, c.value)}</div>
      ${ib('removeCondition', 'x', 'Bedingung entfernen')}</div></div>`
}
function addCondition(c = { field: 'name', value: '' }) {
  const slot = $('#conditions')
  slot.insertAdjacentHTML('beforeend', String(condition(c, slot.children.length)))
  const box = slot.lastElementChild
  box.querySelector('[name=kind]').onchange = (e) =>
    (box.querySelector('.conditionVal').innerHTML = inputFor(e.target.value))
}
function payload() {
  const f = $('#rule')
  const conditions = Array.from(f.querySelectorAll('.condition'), (box) => {
    const field = box.querySelector('[name=kind]').value
    const val = box.querySelector('[name=val]')?.value
    return {
      field,
      join: box.querySelector('[name=join]')?.value || 'or',
      value: ['min', 'max'].includes(field) ? cents(val) : val,
    }
  })
  const values = Object.fromEntries(new FormData(f))
  return {
    id: origin,
    conditions,
    name: values.shop,
    logo: values.logo === 'upload' ? uploaded : values.logo,
    category: values.category,
    note: values.note,
    active: !!values.active,
    retro: !!values.retro,
  }
}
function editor(x) {
  const rule = x?.rule
  origin = rule?.id || ''
  uploaded = rule?.logo.startsWith('data:') ? rule.logo : ''
  const box = $('#editor')
  const matchShop = x?.missing
  const values = x?.rows.map((r) => (matchShop ? r.detectedShop || x.shop : r.name))
  const conditions = rule?.conditions ||
    [...new Set(values)].slice(0, 16).map((value) => ({ field: matchShop ? 'shop' : 'exact', value }))
  const logos = alphabetical(Object.entries(d.logos).map(([id, { name }]) => [id, name]))
  const counterparties = alphabetical(new Set(d.entries.flatMap((r) => [r.name, r.detectedShop || r.shop])))
  box.innerHTML = h`
    ${!ui.setup && btn('pickMerchant', h`${icon('arrow-left')} Zur Händlerliste`, 'textbtn mobile')}
    <div class="editorTop"><div class="line">${x ? logo(x) : dot('store')}<h2>${x?.shop || 'Neuer Händler'}</h2></div>${ib('editLogo', 'image', 'Logo ändern')}</div>
    <form class="stack" id="rule">
      ${(rule?.categoryOnly || rule?.assignmentOnly) && h`<small>Diese Regel lässt Händler und Logo unverändert. Wenn du hier den Anzeigenamen oder das Logo änderst, gilt das auch für alle Treffer der Regel.</small>`}
      ${field('shop', 'Anzeigename', x?.shop || '', 'text', h`required maxlength="80"`)}
      <details id="logos" ${x?.missing && h`open`}><summary>Logo ändern</summary>
      ${select('logo', 'Logo', [['auto', 'Automatisch'], ['', 'Initialen'], ...logos, ['upload', 'Eigenes Bild']], uploaded ? 'upload' : (rule?.logo ?? 'auto'))}
      <label class="field">Eigenes Bild<input id="file" type="file" accept="image/png,image/jpeg,image/webp"></label><div id="logoPreview"></div></details>
      ${check('active', 'Eigene Regel aktiv', rule?.active ?? true)}
      <datalist id="counterparties">${counterparties.map((s) => h`<option value="${s}"></option>`)}</datalist>
      <div id="conditions"></div>
      ${btn('addCondition', h`${icon('plus')} Bedingung ergänzen`, 'textbtn')}
      ${select('category', 'Dann zuordnen zu', [['', 'Keine Kategorie vorgeben'], ...categoryOptions()], rule?.category ?? x?.category)}
      ${noteField(rule?.note)}
      ${btn('preview', h`${icon('eye')} Passende Buchungen prüfen`, 'callout')}
      <div id="preview" hidden></div>
      ${check('retro', 'Auch auf bestehende Buchungen anwenden', rule ? !rule.after : !!x?.missing)}
      <small>Manuelle Kategorien und Notizen bleiben erhalten. UND wird vor ODER geprüft. Für jedes Feld gilt die zuletzt gespeicherte passende Regel.</small>
      ${submit('Regel speichern')}
      ${rule && btn('deleteRule', 'Regel löschen', 'danger', rule.id)}
    </form>`
  if (conditions.length) conditions.forEach((c) => addCondition(c))
  else addCondition()
  const f = form('rule', async () => {
    const v = payload()
    if (f.elements.logo.value === 'upload' && !uploaded) throw Error('Bitte ein Bild wählen.')
    await api('rule', v)
    await reload()
    if (filter === 'missing') chosen = ''
    else chosen = v.id ? 'r:' + v.id : merchants().find((x) => x.name === v.name)?.key || ''
    close()
    render()
    toast('Regel gespeichert')
  })
  f.oninput = () => ($('#preview').hidden = true)
  const display = () => {
    const value = f.elements.logo.value
    $('#logoPreview').innerHTML = logo({
      shop: f.elements.shop.value,
      logo: value === 'upload' ? uploaded : value === 'auto' ? x?.logo : value,
    })
  }
  f.elements.logo.onchange = display
  display()
  $('#file').onchange = async (e) => {
    try {
      const file = e.target.files[0]
      if (!file) return
      if (file.size > 5e6 || !['image/png', 'image/jpeg', 'image/webp'].includes(file.type))
        throw Error('Bitte JPG, WebP oder PNG bis 5 MB wählen.')
      const img = await createImageBitmap(file)
      const canvas = document.createElement('canvas')
      const size = 128
      const padding = 8
      canvas.width = canvas.height = size
      const scale = (size - 2 * padding) / Math.max(img.width, img.height)
      const w = img.width * scale,
        ht = img.height * scale
      const ctx = canvas.getContext('2d')
      ctx.fillStyle = 'white'
      ctx.fillRect(0, 0, size, size)
      ctx.imageSmoothingQuality = 'high'
      ctx.drawImage(img, (size - w) / 2, (size - ht) / 2, w, ht)
      img.close()
      uploaded = canvas.toDataURL()
      f.elements.logo.value = 'upload'
      display()
    } catch (e) {
      failure(e)
    }
  }
}
actions.editLogo = () => {
  $('#logos').open = true
  $('#logos').scrollIntoView({ block: 'nearest' })
}
export function rulePreview(ids) {
  const matches = new Set(ids)
  const rows = d.entries.filter((x) => matches.has(x.id))
  return h`<b>${rows.length} Treffer</b> unter den bisherigen Buchungen
    <div class="ruleMatches">${rows.map((r) => h`<div class="row">
      <small class="grow">${long(r.date)} · ${r.name}
        ${r.purpose && h`<br>${r.purpose}`}
        ${r.manual && h`<br>Kategorie manuell`}${r.manualNote && h`<br>Notiz manuell`}
      </small>${euro(r.cents)}
    </div>`)}</div>`
}
actions.preview = async () => {
  const { matches } = await api('preview', payload())
  $('#preview').hidden = false
  $('#preview').innerHTML = rulePreview(matches)
}
actions.addCondition = () => addCondition()
actions.removeCondition = (_, e) => {
  if ($('#conditions').children.length < 2) throw Error('Eine Bedingung ist erforderlich.')
  e.closest('.condition').remove()
  $('#conditions').firstElementChild.querySelector('[name=join]')?.closest('label').remove()
  $('#preview').hidden = true
}
actions.deleteRule = (id) =>
  confirmAction('Eigene Regel entfernen und automatische Zuordnung verwenden?', () => {
    chosen = ''
    return save('delete-rule', { id }, 'Regel gelöscht')
  })
