import {
  h,
  $,
  app,
  dialog,
  actions,
  pages,
  d,
  ui,
  info,
  icon,
  dot,
  logo,
  btn,
  ib,
  header,
  title,
  note,
  empty,
  entry,
  long,
  euro,
  cents,
  field,
  check,
  select,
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
  periodName,
  roles,
  init,
  unlock,
} from './core.js'
import './overview.js'
import './bookings.js'
import './savings.js'
import './rules.js'
import { csvStatus } from './csv.js'

const nav = [
  ['home', 'layout-dashboard', 'Übersicht'],
  ['budget', 'chart-pie', 'Budget'],
  ['fixed', 'calendar-days', 'Fixkosten'],
  ['saving', 'piggy-bank', 'Sparen'],
  ['entries', 'arrow-left-right', 'Umsätze'],
]
const brand = h`<span class="word"><img width="43" height="43" alt="" src="static/taler.svg">Talerhörnchen</span>`
const steps = (n) =>
  h`<div class="section">${brand}<small>Schritt ${n} von 5</small></div><div class="steps">${[1, 2, 3, 4, 5].map((i) => h`<span class="${i <= n ? 'done' : ''}"></span>`)}</div>`
const top = (el) => h`<div class="frame"><div class="box auth">${el}</div></div>`
let polling
actions.demo = () =>
  show(
    'Demomodus',
    h`<p>Fiktiver Familienhaushalt am 27. Dezember 2026. Änderungen bleiben bis zum Neustart im Arbeitsspeicher. Bitte nur Beispieldaten verwenden.</p>
<div class="stack">${btn('walk', 'Einrichtung mit Beispielen ansehen', 'primary')}${btn('reset', 'Beispieldaten zurücksetzen', 'secondary')}</div>`,
  )
actions.reset = () =>
  confirmAction('Alle Änderungen an der Demo verwerfen?', async () => {
    actions.clear()
    ui.month = ''
    await save('reset-demo', {}, 'Demo zurückgesetzt', 'home')
  })
actions.walk = () => {
  close()
  ui.setup = 1
  render()
}
actions.step = (n) => {
  close()
  ui.setup = +n
  render()
}
actions.clear = () => {
  clearTimeout(polling)
  actions.resetRules?.()
  actions.resetEntries?.()
  actions.confirm = actions.topMatches = actions.more = actions.addLimit = actions.delLimit = null
}
pages.frame = () => {
  app.innerHTML = h`<header><div class="shell">
    ${btn('go', brand, 'wordbtn', 'home')}
    <nav>${nav.map(([page, ic, name]) => btn('go', h`${icon(ic)}${name}`, ui.page === page ? 'active' : '', page))}</nav>
    <div class="tools">${info.demo && btn('demo', 'Demo', 'demo')}
      ${ib('sync', 'refresh-cw', 'Umsätze aktualisieren')}
      ${ib('go', 'settings', 'Einstellungen', 'settings')}
      ${!info.demo && ib('lock', 'lock', 'Tresor sperren')}
    </div></div></header><main class="shell" id="main"></main>`
}
pages.lock = () => {
  const create = !info.exists
  app.innerHTML = top(h`${create ? steps(1) : brand}
    <div class="safe">${icon('vault', 66)}</div>
    <h1>${create ? 'Tresor einrichten' : 'Tresor öffnen'}</h1>
    <p>${create ? 'Deine Finanzdaten werden lokal verschlüsselt. Wähle ein eigenes Passwort mit mindestens 12 Zeichen.' : 'Gib dein Tresorpasswort ein, um deine Daten zu öffnen.'}</p>
    <form class="stack" id="unlock" autocomplete="off">
    ${field('password', 'Tresorpasswort', '', 'password', h`required minlength="12" maxlength="1024" autocomplete="off"`)}
    ${create && field('again', 'Passwort wiederholen', '', 'password', h`required autocomplete="off"`)}
    ${create && note('Ohne dieses Passwort kannst du auch eine Sicherung nicht mehr öffnen.', 'amber')}
    ${submit(create ? 'Tresor erstellen' : 'Entsperren', create ? 'lock' : 'key-round')}</form>`)
  form('unlock', async (v, f) => {
    if (create && v.again !== v.password) throw Error('Die Passwörter stimmen nicht überein.')
    f.reset()
    await unlock(v.password, create)
  })
}
pages.settings = () => {
  $('#main').innerHTML = h`${title('Einstellungen', '', 'home')}<div class="grid two">
    <article>${header('Konten', btn('account', h`${icon('plus', 18)}Konto`, 'secondary'))}
    ${d.accounts.map((a) => btn('account', h`${dot('landmark', 'blue')}<span class="grow"><b>${a.name}</b><small>${roles.find((x) => x[0] === a.role)[1]} · ${a.iban ? 'DKB ·· ' + a.iban.slice(-4) : 'Manuell'}</small></span><b>${euro(a.balance)}</b>${icon('chevron-right', 17)}`, 'row', a.id))}
    ${!d.accounts.length && empty('Importiere deine erste CSV-Datei oder lege ein manuelles Konto an.')}
    ${btn('csv', h`${icon('file-up')} DKB-CSV importieren`, 'row')}
    ${info.fints && btn('bankSync', 'DKB per FinTS abrufen', 'secondary full')}</article>
    <article>${header('Zuordnungen & Zugriff')}
    ${btn('go', h`${dot('store')}<b class="grow">Händler & Zuordnungsregeln</b>${icon('chevron-right')}`, 'row', 'rules')}
    ${btn('walk', h`${dot('list-checks', 'blue')}<b class="grow">Einrichtung ansehen</b>${icon('chevron-right')}`, 'row')}
    ${
      info.demo
        ? btn('demo', h`${dot('refresh-cw', 'orange')}Demo verwalten`, 'row')
        : h`
      ${d.login && btn('forget', 'DKB-Anmeldenamen vergessen', 'row')}
      ${btn('lock', h`${dot('lock')}Tresor sperren`, 'row')}${note('Der Tresor sperrt sich nach 15 Minuten ohne Aktivität. Nur eine Sitzung kann gleichzeitig geöffnet sein.')}`
    }
    </article></div>`
}
actions.forget = () => save('forget', {}, 'Anmeldename entfernt')
actions.account = (key) => {
  const a = d.accounts.find((x) => x.id === key)
  show(
    a ? 'Konto bearbeiten' : 'Manuelles Konto',
    h`<form id="account" class="stack">
    ${field('name', 'Kontoname', a?.name || 'Girokonto', 'text', h`required maxlength="80"`)}
    ${select('role', 'Verwendung', roles, a?.role)}
    ${a?.csv && h`<div>${csvStatus(a)}</div>${btn('csv', h`${icon('file-up')} Neue CSV importieren`, 'secondary', a.id)}`}
    ${!a?.iban ? cash('balance', a ? 'Aktueller Saldo in €' : 'Startsaldo vor der ersten Buchung in €', a?.balance || 0, true) : !a.csv && note('Saldo ' + euro(a.balance) + (a.asof ? ' vom ' + long(a.asof) : ''))}
    ${note('Nur Haushaltskonten fließen in Budget und Kontoprognose ein.')}
    ${submit('Konto speichern')}</form>`,
  )
  form('account', async (v) => {
    await save('account', { ...v, id: key, balance: v.balance ? cents(v.balance) : 0 })
    if (ui.setup) actions.step('3')
  })
}
function complete() {
  ui.setup = 0
  go('home')
}
actions.exitSetup = async () => {
  if (!info.demo) await api('setup')
  complete()
}
pages.wizard = () => {
  const n = ui.setup
  if (n === 5) {
    app.innerHTML = h`<main class="shell wizard"><article>${steps(n)}</article><div id="main"></div></main>`
    pages.budget()
    return
  }
  const recurring = d.series.filter((g) => g.status === 'suggested' && entry(g.last).household)
  const bills = d.series.filter(
    (g) =>
      g.status === 'confirmed' &&
      entry(g.last).household &&
      entry(g.last).cents < 0 &&
      !['month', 'week'].includes(g.period) &&
      !d.goals.some((goal) => goal.bill === g.id),
  )
  const seen = new Set()
  const multiple = d.entries.filter(
    (x) =>
      x.logo &&
      !seen.has(x.shop) &&
      seen.add(x.shop) &&
      new Set(d.entries.filter((y) => y.shop === x.shop).map((y) => y.name)).size > 1,
  )
  const screens = {
    1: h`<div class="safe">${icon('vault', 60)}</div><h1>Tresor einrichten</h1>
      ${note(info.demo ? 'In der Demo brauchst du kein Passwort. Persönliche Finanzdaten liegen später in einem eigenen verschlüsselten Tresor.' : 'Dein Tresor ist eingerichtet und entsperrt.')}
      ${btn('step', 'Weiter zur Kontoauswahl', 'primary full', '2')}`,
    2: h`<h1>Konto verbinden</h1><p>${info.demo ? 'Im Demomodus sind drei Beispielkonten vorbereitet.' : 'Du kannst direkt mit einer DKB-CSV starten. Das Konto wird beim ersten Import angelegt. Dafür brauchst du keine Banking-PIN.'}</p>
      ${
        info.demo
          ? btn('step', 'Beispielkonten ansehen', 'primary full', '3')
          : h`
      ${btn('csv', h`${icon('file-up')} DKB-CSV importieren`, 'primary full')}
      ${info.fints && btn('bankSync', 'DKB per FinTS verbinden', 'secondary full')}
      ${btn('account', 'Manuelles Konto anlegen', 'secondary full')}
      ${d.accounts.length > 0 && btn('step', 'Vorhandene Konten verwenden', 'primary full', '3')}`
      }`,
    3: h`<h1>Konten auswählen</h1><p>Tippe auf ein Konto, um seine Rolle festzulegen.</p>
      ${d.accounts.map((a) => btn('account', h`${dot('wallet')}<span class="grow"><b>${a.name}</b><small>${roles.find((r) => r[0] === a.role)[1]}</small></span>${icon('chevron-right')}`, 'row', a.id))}
      ${note('Eigene Umbuchungen zählen nicht als Ausgaben.')}
      ${!info.demo && btn('csv', 'Weitere CSV importieren', 'secondary full')}
      ${btn('step', 'Umsätze auswerten', 'primary full', '4')}`,
    4: h`<h1>Vorschläge prüfen</h1>
      ${note(d.entries.length + ' Buchungen · ' + d.suggested.samples + ' vollständige Monate in der Auswertung')}
      ${multiple.slice(0, 2).map((x) => btn('merchant', h`${logo(x)}<span class="grow"><b>${x.shop}</b><small>Händlernamen prüfen</small></span>${icon('chevron-right')}`, 'row', x.shop))}
      ${recurring.slice(0, 6).map((g) => btn('bookingEdit', h`${logo(entry(g.last))}<span class="grow"><b>${entry(g.last).shop}</b><small>${periodName(g.period)} · ${g.count} Buchungen</small></span>${icon('chevron-right')}`, 'row', g.last))}
      ${bills.map((g) => btn('reserveFrom', h`${dot('shield', 'purple')}<span class="grow"><b>Rücklage für ${entry(g.last).shop}</b><small>${euro(-entry(g.last).cents)} · ${periodName(g.period)} · ${long(g.due)}</small></span>${icon('plus')}`, 'row', g.id))}
      ${!d.entries.length && h`<p>Du kannst den Plan jetzt selbst ausfüllen und später aus deinen Buchungen neu berechnen.</p>`}
      ${btn('step', 'Budget vorschlagen', 'primary full', '5')}`,
  }
  app.innerHTML = top(
    h`${steps(n)}<div class="stack">${screens[n]}${btn('exitSetup', 'Zur Übersicht', 'textbtn')}</div>`,
  )
}

actions.sync = () => {
  const csvAccounts = d.accounts.filter((a) => a.csv)
  show(
    'Umsätze aktualisieren',
    h`<div class="stack">${info.demo && note('Beispieldaten vom 27.12.2026. Die Demo nimmt keine Verbindung zur Bank auf.')}
      ${csvAccounts.map((a) => btn('csv', h`${dot('file-up')}<span class="grow"><b>${a.name}</b>${csvStatus(a)}</span>${icon('chevron-right')}`, 'row', a.id))}
      ${!info.demo && btn('csv', h`${icon('file-up')} DKB-CSV importieren`, 'primary')}
      ${info.fints && btn('bankSync', 'DKB per FinTS abrufen', 'secondary')}
      ${d.accounts.some((a) => !a.iban) && btn('newBooking', 'Buchung erfassen', info.demo ? 'primary' : 'secondary')}
      ${btn('account', 'Manuelles Konto anlegen', 'secondary')}
      ${info.demo && btn('walk', 'Einrichtung ansehen', 'secondary')}</div>`,
  )
}
actions.bankSync = () => {
  if (!info.fints) return
  show(
    'DKB verbinden',
    h`<form class="stack" id="sync" autocomplete="off">
    ${note('Nur Lesezugriff. Bestätige gegebenenfalls den Abruf in der DKB-App.')}
    ${field('login', 'Anmeldename', d.login, 'text', h`required maxlength="128"`)}
    ${check('remember', 'Anmeldename im Tresor merken', !!d.login)}
    ${field('product', 'FinTS-Produkt-ID', d.product, 'text', h`required maxlength="128"`)}
    ${field('pin', 'Banking-PIN', '', 'password', h`required maxlength="128" autocomplete="off"`)}
    <small>Nur für diesen Abruf. Die PIN wird nicht gespeichert.</small>
    ${submit('Konten abrufen', 'arrow-right')}</form>`,
  )
  form('sync', async (v, f) => {
    f.elements.pin.value = ''
    await api('sync', { ...v, remember: !!v.remember })
    monitor()
  })
}
function monitor() {
  show(
    'DKB-Abruf',
    h`<div id="stage" class="stack">Verbindung wird aufgebaut …</div>${btn('cancelBank', 'Abruf abbrechen', 'secondary full')}`,
  )
  dialog.oncancel = (ev) => {
    ev.preventDefault()
    actions.cancelBank()
  }
  dialog.querySelector('[data-act=close]').dataset.act = 'cancelBank'
  async function poll() {
    try {
      const state = await api('status')
      if (!$('#stage')) return
      if (state.stage === 'selection') {
        $('#stage').innerHTML = h`<form class="stack" id="selectAccounts"><h3>Konten auswählen</h3>
          ${state.accounts.map((iban) => select(iban, 'DKB ·· ' + iban.slice(-4), [['', 'Nicht importieren'], ...roles], d.accounts.find((x) => x.iban === iban)?.role || ''))}
          <small>Zeitraum je Konto bis zu ${info.days} Tage. Die Bank kann diesen Zeitraum begrenzen.</small>
          ${submit('Umsätze abrufen')}</form>`
        form('selectAccounts', async (v) => {
          await api('select', { selected: Object.fromEntries(Object.entries(v).filter((pair) => pair[1])) })
          monitor()
        })
        return
      }
      if (state.stage === 'done') {
        dialog.oncancel = null
        close()
        await reload()
        if (ui.setup) ui.setup = 3
        render()
        return toast(state.count + ' neue Buchungen')
      }
      if (state.stage === 'error' || state.stage === 'idle') throw Error(state.message || 'Abruf beendet')
      $('#stage').textContent =
        state.stage === 'approval' ? 'Bitte jetzt in der DKB-App bestätigen.' : 'Daten werden abgerufen …'
      polling = setTimeout(poll, 1600)
    } catch (e) {
      failure(e)
    }
  }
  poll()
}
actions.cancelBank = async () => {
  dialog.oncancel = null
  clearTimeout(polling)
  close()
  await api('cancel')
}
init().catch(failure)
