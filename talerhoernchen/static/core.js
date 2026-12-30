// HTML fragments only compose with other fragments. All external strings are text.
class Markup {
  constructor(value) {
    this.value = value
  }
  toString() {
    return this.value
  }
}
function escape(value) {
  if (value == null || typeof value === 'boolean') return ''
  if (value instanceof Markup) return value.value
  if (Array.isArray(value)) return value.map(escape).join('')
  return String(value).replace(
    /[&<>"']/g,
    (ch) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[ch],
  )
}
export function h(pieces, ...args) {
  return new Markup(pieces.reduce((a, x, n) => a + escape(args[n - 1]) + x, ''))
}
export const $ = (sel) => document.querySelector(sel)
export const app = $('#app'),
  dialog = $('#dialog')
export const actions = {},
  pages = {}
export let info, d
export const ui = { page: 'home', month: '', budgetOffset: 0, sub: '', setup: 0, busy: false }
let token = '',
  expires = 0,
  lastActive = 0,
  timeout,
  generation = 0

export const icon = (name, size = 20) =>
  h`<svg class="icon" width="${size}" height="${size}" aria-hidden="true"><use href="#kb-${name}"></use></svg>`
const styles = {
  'Wohnen & Nebenkosten': ['house', 'green'],
  Wohnen: ['house', 'green'],
  'Sonstige Fixkosten': ['repeat-2', 'blue'],
  'Lebensmittel & Drogerie': ['shopping-basket', 'green'],
  Lebensmittel: ['shopping-basket', 'green'],
  Drogerie: ['shopping-bag', 'purple'],
  Mobilität: ['tram-front', 'blue'],
  'Freizeit & Alltag': ['ticket', 'orange'],
  Freizeit: ['ticket', 'orange'],
  Rücklagen: ['shield', 'purple'],
  Kinderkonten: ['users', 'blue'],
  Sparziele: ['target', 'green'],
  Sparpläne: ['repeat-2', 'blue'],
  Einkommen: ['banknote', 'green'],
  Umbuchung: ['arrow-left-right', 'blue'],
  Energie: ['zap', 'orange'],
  Versicherungen: ['shield', 'purple'],
  Einkäufe: ['shopping-bag', 'purple'],
  Gastronomie: ['utensils', 'orange'],
  Gesundheit: ['pill', 'green'],
  Digitales: ['monitor', 'blue'],
  'Telefon & Internet': ['smartphone', 'blue'],
}
export const color = (key) => (styles[key] || ['tag', 'purple'])[1]
export const dot = (name, c = 'green') => h`<span class="dot ${c}">${icon(name, 21)}</span>`
export const glyph = (key, c = color(key)) => dot((styles[key] || ['tag'])[0], c)
export const art = (id) =>
  ['beach', 'umbrella', 'bike', 'fox', 'koala'].includes(id)
    ? h`<svg class="art" aria-hidden="true"><use href="#art-${id}"></use></svg>`
    : dot({ car: 'car-front', kids: 'users' }[id] || id, 'blue')
export function logo(row) {
  const name = row.shop || row.name
  const slug = row.logo
  if (slug?.startsWith('data:image/png;base64,')) return h`<img class="brand" alt="" src="${slug}">`
  const brand = d.logos[slug]
  if (brand) return h`<img class="brand" data-logo="${slug}" alt="" src="static/logos/${brand.file}">`
  if (/hausverwaltung/i.test(name)) return dot('house')
  if (/kinderkonto/i.test(name)) return art(/mia/i.test(name) ? 'fox' : 'koala')
  return h`<span class="brand initials">${
    name
      ?.split(' ')
      .slice(0, 2)
      .map((s) => s[0])
      .join('')
      .toUpperCase() || '?'
  }</span>`
}
const fmt = new Intl.NumberFormat('de-DE', { style: 'currency', currency: 'EUR' })
const whole = new Intl.NumberFormat('de-DE', {
  style: 'currency',
  currency: 'EUR',
  maximumFractionDigits: 0,
  minimumFractionDigits: 0,
})
export const euro = (v) => (v % 100 ? fmt : whole).format(v / 100)
export const sum = (arr, f = (x) => x) => arr.reduce((n, x) => n + f(x), 0)
export function categoryBalance(key) {
  const full = d.budgetLimits[key] || 0
  const spent = d.spending[key] || 0
  const open = -sum(d.allowance.payments || [], (payment) => payment.bucket === key ? payment.cents : 0)
  return { full, spent, open, remain: full - spent - open }
}
export const short = (v) =>
  new Date(v + 'T12:00:00').toLocaleDateString('de-DE', { day: '2-digit', month: '2-digit' })
export const long = (v) => new Date(v + 'T12:00:00').toLocaleDateString('de-DE')
export const monthName = (m) =>
  new Date(m + '-01T12:00:00').toLocaleDateString('de-DE', { month: 'long', year: 'numeric' })
export const monthMove = (m, n) =>
  new Date(Date.UTC(+m.slice(0, 4), +m.slice(5) - 1 + n, 1)).toISOString().slice(0, 7)
export const current = () => d.today.slice(0, 7)
export const monthRows = () => d.entries.filter((x) => x.date.startsWith(d.month))
export const entry = (id) => d.entries.find((x) => x.id === id)
export const percent = (v, base) => (base ? Math.max(0, Math.min(100, (v * 100) / base)) : 0)
export const bar = (v, base, c = 'green') =>
  h`<span class="bar ${c}"><span style="width:${percent(v, base)}%"></span></span>`
export const btn = (act, title, css = '', key = '', aria = '') =>
  h`<button type="button" class="${css}" data-act="${act}" data-key="${key}" ${aria ? h`aria-label="${aria}" title="${aria}"` : ''}>${title}</button>`
export const ib = (act, ic, txt, key = '') => btn(act, icon(ic), 'square', key, txt)
export const header = (text, extra = '') => h`<div class="section"><h2>${text}</h2>${extra}</div>`
export const title = (text, extra = '', back = '') =>
  h`<div class="heading"><div class="line">${back && ib('go', 'arrow-left', 'Zurück', back)}<h1>${text}</h1></div><div class="line controls">${extra}</div></div>`
export const empty = (txt) => h`<div class="empty">${txt}</div>`
export const note = (txt, cls = '') => h`<p class="note ${cls}">${icon('info', 18)}<span>${txt}</span></p>`
export const checked = (val) => (val ? h`checked` : '')
export const field = (name, txt, value = '', type = 'text', extra = '') =>
  h`<label class="field">${txt}<input type="${type}" name="${name}" value="${value}" ${extra}></label>`
export const noteField = (value = '') =>
  h`<label class="field">Notiz (optional)<textarea name="note" rows="2" maxlength="1000" placeholder="z. B. Geschenk für Mia">${value}</textarea></label>`
export const notePreview = (value) =>
  value && h`<small class="bookingNote">${icon('file-text', 15)} ${value}</small>`
export const cashValue = (v) => (v == null ? '' : (v / 100).toFixed(2).replace('.', ','))
export const cash = (name, txt, v, negative = false) =>
  field(
    name,
    txt,
    cashValue(v),
    'text',
    h`inputmode="decimal" required maxlength="15" ${negative ? '' : h`data-positive="1"`}`,
  )
export function cents(value) {
  let s = String(value).replace(/\s|€/g, '')
  if (/^-?\d{1,3}(\.\d{3})+(,\d{1,2})?$/.test(s)) s = s.replaceAll('.', '')
  if (!/^-?\d+([,.]\d{1,2})?$/.test(s))
    throw Error('Bitte Beträge in Euro mit höchstens zwei Nachkommastellen eingeben.')
  return Math.round(Number(s.replace(',', '.')) * 100)
}
export function inputAmount(field) {
  try {
    return cents(field.value)
  } catch {
    return null
  }
}
const collator = new Intl.Collator('de-DE', { sensitivity: 'base', numeric: true })
const optionLabel = (v) => (Array.isArray(v) ? v[1] : v)
// Sort only the named choices. Callers place defaults and actions around them.
export const alphabetical = (values) =>
  [...values].sort((a, b) => collator.compare(optionLabel(a), optionLabel(b)))
export const categoryOptions = () => alphabetical(d.categories)
export const namedOptions = (items) => alphabetical(items.map((item) => [item.id, item.name]))
export const option = (v, txt, sel) => h`<option value="${v}" ${v === sel ? h`selected` : ''}>${txt}</option>`
export const options = (values, sel) =>
  values.map((v) => (Array.isArray(v) ? option(v[0], v[1], sel) : option(v, v, sel)))
export const select = (name, txt, values, sel = '') =>
  h`<label class="field">${txt}<select name="${name}">${options(values, sel)}</select></label>`
export const check = (name, txt, on = false) =>
  h`<label class="checkbox"><input type="checkbox" name="${name}" ${checked(on)}>${txt}</label>`
export const submit = (txt, ic = 'check') =>
  h`<button type="submit" class="primary">${icon(ic)}${txt}</button>`
export const roles = [
  ['budget', 'Haushaltsbudget'],
  ['child', 'Kinderkonto'],
  ['other', 'Nur beobachten'],
  ['reserve', 'Rücklagen'],
  ['loan', 'Kreditkonto'],
]
export const loanNote = 'Die Restschuld mindert nur das Nettovermögen. Kontostand und verfügbares Geld im Haushalt bleiben unverändert. Erfasse dasselbe Darlehen nur einmal.'
export const periods = [
  ['week', 'Wöchentlich'],
  ['month', 'Monatlich'],
  ['quarter', 'Vierteljährlich'],
  ['half', 'Halbjährlich'],
  ['year', 'Jährlich'],
]
export const periodName = (key) => periods.find((x) => x[0] === key)?.[1]
export const monthPicker = (label = monthName(d.month), action = 'month') =>
  h`<div class="picker">${ib(action, 'chevron-left', 'Vorheriger Zeitraum', '-1')}<span>${label}</span>${ib(action, 'chevron-right', 'Nächster Zeitraum', '1')}</div>`

export function download(blob, name) {
  const el = document.createElement('a')
  el.href = URL.createObjectURL(blob)
  el.download = name
  document.body.append(el)
  el.click()
  el.remove()
  setTimeout(() => URL.revokeObjectURL(el.href), 10000)
}

export function toast(text) {
  const el = $('#toast')
  clearTimeout(timeout)
  el.textContent = text
  el.hidden = false
  timeout = setTimeout(() => {
    el.hidden = true
  }, 3800)
}
export function show(name, body, wide = false) {
  dialog.className = wide ? 'wide' : ''
  dialog.innerHTML = h`<div class="section"><h2 id="modal-title">${name}</h2>${ib('close', 'x', 'Schließen')}</div>${body}`
  if (!dialog.open) dialog.showModal()
  dialog.scrollTop = 0
}
export function close() {
  dialog.oncancel = null
  dialog.close()
  dialog.replaceChildren()
}
dialog.addEventListener('close', () => {
  if (!dialog.open) dialog.replaceChildren()
})
export function confirmAction(text, callback) {
  show(
    'Bestätigen',
    h`<p>${text}</p><div class="line">${btn('close', 'Abbrechen', 'secondary')}${btn('confirm', 'Bestätigen', 'primary')}</div>`,
  )
  actions.confirm = callback
}
export function form(id, fn) {
  const el = $('#' + id)
  el.onsubmit = async (ev) => {
    ev.preventDefault()
    if (ui.busy) return
    const buttons = el.querySelectorAll('button[type=submit]')
    try {
      ui.busy = true
      buttons.forEach((b) => (b.disabled = true))
      const values = Object.fromEntries(new FormData(el))
      for (const field of el.querySelectorAll('[data-positive]:enabled')) {
        if (cents(field.value) < 0) throw Error('Bitte einen positiven Betrag angeben.')
      }
      await fn(values, el)
    } catch (e) {
      failure(e)
    } finally {
      ui.busy = false
      buttons.forEach((b) => (b.disabled = false))
    }
  }
  return el
}
export function failure(e) {
  if (e.name === 'AbortError') return
  const msg = e.message || 'Die Anfrage ist fehlgeschlagen.'
  if (dialog.open) {
    dialog.querySelector('.error')?.remove()
    const el = document.createElement('p')
    el.className = 'error'
    el.textContent = msg
    dialog.append(el)
    el.scrollIntoView({ block: 'nearest' })
  } else toast(msg)
}
export const bankOptions = () => alphabetical(Object.entries(info.banks).map(([id, b]) => [id, b.name]))
export async function api(path, body = {}, account = '', bank = 'dkb') {
  const n = generation
  const file = body instanceof Blob
  const response = await fetch('api/' + path, {
    method: 'POST',
    headers: {
      'X-Talerhoernchen': '1',
      'X-Vault': token,
      ...(file
        ? { 'Content-Type': 'application/octet-stream', 'X-Account': account, 'X-Bank': bank }
        : { 'Content-Type': 'application/json' }),
    },
    body: file ? body : JSON.stringify(body),
  })
  if (
    path === 'vault-backup' &&
    response.ok &&
    response.headers.get('Content-Type') === 'application/octet-stream'
  ) {
    const blob = await response.blob()
    if (n !== generation) throw new DOMException('Abgelaufen', 'AbortError')
    return blob
  }
  const payload = await response
    .json()
    .catch(() => ({ error: 'Anfrage fehlgeschlagen. Bitte Auswahl und Verbindung prüfen.' }))
  if (n !== generation) throw new DOMException('Abgelaufen', 'AbortError')
  if (response.status === 401) clear()
  if (file && response.status === 413)
    throw Error('Die Datei ist zu groß. Bitte exportiere einen kürzeren Zeitraum.')
  if (!response.ok || payload.error) throw Error(payload.error)
  if (path !== 'status') expires = Date.now() + info.idle * 1000
  return payload
}
export async function reload(state) {
  d = state ?? (await api('state', { month: ui.month, budgetOffset: ui.budgetOffset }))
  ui.month = d.month === current() ? '' : d.month
}
export async function save(action, body, message = 'Gespeichert', page = '') {
  await api(action, body)
  await reload()
  close()
  if (page) go(page)
  else render()
  if (message) toast(message)
}
export function go(page, key = '') {
  close()
  ui.page = page
  ui.sub = key
  render()
  window.scrollTo(0, 0)
}
export function render() {
  if (!d) return pages.lock()
  if (ui.setup) return pages.wizard()
  pages.frame()
  pages[ui.page]()
}

function clear() {
  generation++
  token = ''
  d = null
  ui.month = ''
  ui.budgetOffset = 0
  ui.page = 'home'
  ui.setup = 0
  ui.sub = ''
  close()
  $('#toast').hidden = true
  actions.clear?.()
  render()
}
export async function unlock(password, create, options = {}) {
  const result = await api('unlock', { password, create, ...options })
  token = result.token
  info.exists = true
  info.passkeyScope = result.passkeyScope
  $('#toast').hidden = true
  await actions.retryOverview()
}
actions.retryOverview = async () => {
  try {
    await reload()
    info.keyfile = d.vault.keyfile
    ui.setup = d.setup ? 0 : 2
    render()
  } catch (e) {
    // A previous session may have expired or been locked during the request.
    if (!token || e.name === 'AbortError') return
    d = null
    ui.month = ''
    pages.overviewError()
  }
}
export async function rotateVault(options) {
  const result = await api('vault-rotate', options)
  info.keyfile = result.keyfile
  info.passkeyScope = result.passkeyScope
  clear()
  toast('Tresor aktualisiert. Bitte erneut entsperren.')
}
export async function init() {
  // Load both local symbol sets once. Re-rendering a screen must never
  // require additional icon requests via Ingress.
  await Promise.all(
    ['icons', 'art'].map(async (name) => {
      const raw = await (await fetch('static/' + name + '.svg')).text()
      const symbols = new DOMParser().parseFromString(raw, 'image/svg+xml').documentElement
      symbols.style.display = 'none'
      symbols
        .querySelectorAll('symbol')
        .forEach((el) => (el.id = (name === 'icons' ? 'kb-' : 'art-') + el.id))
      document.body.prepend(symbols)
    }),
  )
  info = await (await fetch('api/info')).json()
  if (info.demo) await reload()
  render()
}
actions.go = (page) => go(page)
actions.close = close
actions.month = async (key) => {
  ui.month = monthMove(d.month, Number(key))
  await reload()
  render()
}
actions.lock = () => {
  if (info.demo) return actions.demo()
  const req = api('lock').catch(() => {})
  clear()
  return req
}
document.addEventListener('click', async (ev) => {
  const el = ev.target.closest('[data-act]')
  if (!el || el.disabled) return
  const fn = actions[el.dataset.act]
  if (!fn) return
  ev.preventDefault()
  el.disabled = true
  try {
    await fn(el.dataset.key, el)
  } catch (e) {
    failure(e)
  } finally {
    el.disabled = false
  }
})
function activity() {
  if (!token) return
  if (Date.now() >= expires) return actions.lock()
  if (Date.now() - lastActive > 30000) {
    lastActive = Date.now()
    api('ping').catch(failure)
  }
}
for (const event of ['pointerdown', 'keydown', 'scroll'])
  document.addEventListener(event, activity, { passive: true })
setInterval(() => {
  if (token && Date.now() >= expires) actions.lock()
}, 1000)
document.addEventListener('visibilitychange', () => {
  if (token && Date.now() >= expires) actions.lock()
})
window.addEventListener('pagehide', () => {
  if (token) actions.lock()
})
