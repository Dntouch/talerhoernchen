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
  bankOptions,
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
  failure,
  go,
  api,
  reload,
  save,
  render,
  periodName,
  roles,
  loanNote,
  init,
} from './core.js'
import { setupFields, bindUnlock } from './security.js'
import './overview.js'
import './debts.js'
import { balanceStatus, loanAccounts, loanRow } from './balances.js'
import { checkStatus, previewCheck, reviewButton } from './reconciliation.js'
import './bookings.js'
import './savings.js'
import './rules.js'
import { csvStatus } from './csv.js'
import { sourceRow } from './income.js'
import { announceBookings, watchBell } from './watches.js'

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
    ui.budgetOffset = 0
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
  actions.resetFixed?.()
  actions.addPart = actions.fillPart = actions.dropPart = null
  actions.confirm = actions.topMatches = actions.addLimit = actions.delLimit = null
}
pages.frame = () => {
  app.innerHTML = h`<header><div class="shell">
    ${btn('go', brand, 'wordbtn', 'home')}
    <nav>${nav.map(([page, ic, name]) => btn('go', h`${icon(ic)}${name}`, ui.page === page ? 'active' : '', page))}</nav>
    <div class="tools">${info.demo && btn('demo', 'Demo', 'demo')}
      ${watchBell()}
      ${ib('sync', 'refresh-cw', 'Umsätze aktualisieren')}
      ${ib('go', 'settings', 'Einstellungen', 'settings')}
      ${!info.demo && ib('lock', 'lock', 'Tresor sperren')}
    </div></div></header><main class="shell" id="main"></main>`
}
pages.lock = () => {
  const create = !info.exists
  if (create) {
    app.innerHTML = top(h`${steps(1)}
      <div class="safe">${icon('vault', 66)}</div>
      <h1>Tresor einrichten</h1>
      <p>Deine Finanzdaten werden lokal verschlüsselt. Wähle ein eigenes Passwort mit mindestens 12 Zeichen.</p>
      <form class="stack" id="unlock" method="post" autocomplete="on">
      ${setupFields()}
      ${submit('Tresor erstellen', 'lock')}</form>`)
  } else if (!$('#unlock[name="login"]')) {
    // Keep the original password field and any early autofill. Re-lock with a clean copy.
    app.replaceChildren($('#vaultLogin').content.cloneNode(true))
  }
  bindUnlock(create)
}
pages.overviewError = () => {
  app.innerHTML = top(h`${brand}
    <h1>Tresor entsperrt</h1>
    <p role="alert">Die Übersicht konnte nicht geladen werden. Du kannst es erneut versuchen oder deinen Tresor verschlüsselt sichern.</p>
    <div class="stack">
      ${btn('retryOverview', 'Übersicht erneut laden', 'primary')}
      ${btn('backup', h`${icon('file-down')} Verschlüsselte Sicherung herunterladen`, 'secondary')}
      ${btn('lock', h`${icon('lock')} Tresor sperren`, 'secondary')}
    </div>`)
}
pages.settings = () => {
  $('#main').innerHTML = h`${title('Einstellungen', '', 'home')}<div class="grid two">
    <article>${header('Konten', btn('account', h`${icon('plus', 18)}Konto`, 'secondary'))}
    ${d.accounts.map((a) => a.role === 'loan' ? loanRow(a) : btn('account', h`${dot('landmark', 'blue')}<span class="grow"><b>${a.name}</b><small>${roles.find((x) => x[0] === a.role)[1]} · ${a.iban || a.csv ? info.banks[a.bank || 'dkb'].name + (a.iban ? ' ·· ' + a.iban.slice(-4) : ' · CSV') : 'Manuell'}</small>${balanceStatus(a, true)}</span><b>${euro(a.balance)}</b>${icon('chevron-right', 17)}`, 'row', a.id))}
    ${d.debts.filter((item) => item.kind === 'loan').map((item) => btn('debtDetails', h`
      ${dot('landmark', 'orange')}<span class="grow"><b>${item.name}</b>
        <small>Kredit · über Raten erfasst</small></span><b>${item.activity.some((v) => v.estimated) && 'ca. '}${euro(-item.remaining || 0)}</b>
      ${icon('chevron-right', 17)}`, 'row', item.id))}
    ${!d.accounts.length && empty('Importiere deine erste CSV-Datei oder lege ein manuelles Konto an.')}
    ${btn('go', h`${icon('credit-card')} Vermögen & Kredite`, 'row', 'wealth')}
    ${btn('csv', h`${icon('file-up')} CSV importieren`, 'row')}
    ${info.fints && btn('bankSync', 'Per FinTS abrufen', 'secondary full')}</article>
    <article>${header('Zuordnungen & Zugriff')}
    ${btn('paydaySettings', h`${dot('calendar-days')}<span class="grow"><b>Zeitraum für Ausgaben</b><small>Hauptgehalt oder Kalendermonat wählen</small></span>${icon('chevron-right')}`, 'row')}
    ${btn('categoryBudget', h`${dot('tags', 'blue')}<b class="grow">Kategorien zuordnen</b>${icon('chevron-right')}`, 'row')}
    ${btn('go', h`${dot('store')}<b class="grow">Händler & Zuordnungsregeln</b>${icon('chevron-right')}`, 'row', 'rules')}
    ${btn('watches', h`${dot('bell', 'orange')}<span class="grow"><b>Umsatzwarnungen</b><small>Beobachtungsliste verwalten</small></span>${icon('chevron-right')}`, 'row')}
    ${info.haCalendar && btn('calendarSettings', h`${dot('calendar-clock', 'blue')}
      <span class="grow"><b>Home-Assistant-Kalender</b><small>${d.calendarLinked ? 'Webhook testen oder trennen' : 'Kündigungsfristen lokal übertragen'}</small></span>
      ${icon('chevron-right')}`, 'row')}
    ${btn('walk', h`${dot('list-checks', 'blue')}<b class="grow">Einrichtung ansehen</b>${icon('chevron-right')}`, 'row')}
    ${
      info.demo
        ? btn('demo', h`${dot('refresh-cw', 'orange')}Demo verwalten`, 'row')
        : h`
      ${btn('security', h`${dot('shield-check')}<span class="grow"><b>Tresorsicherheit</b><small>Format ${d.vault.version} · ${d.vault.algorithm}</small></span>${d.vault.upgrade && h`<span class="pill orange">Update</span>`}${icon('chevron-right')}`, 'row')}
      ${Object.keys(d.logins).length > 0 && btn('forget', 'Alle Bank-Anmeldenamen vergessen', 'row')}
      ${btn('lock', h`${dot('lock')}Tresor sperren`, 'row')}${note('Der Tresor sperrt sich nach 15 Minuten ohne Aktivität. Nur eine Sitzung kann gleichzeitig geöffnet sein.')}`
    }
    </article></div>`
}
actions.forget = () =>
  confirmAction('Alle gemerkten Bank-Anmeldenamen aus dem Tresor entfernen?', () =>
    save('forget', {}, 'Anmeldenamen entfernt'),
  )
actions.account = (key) => {
  const a = d.accounts.find((x) => x.id === key)
  show(
    a ? 'Konto bearbeiten' : 'Manuelles Konto',
    h`<form id="account" class="stack">
    ${select('role', 'Verwendung', roles, a?.role)}
    ${field('name', 'Kontoname', a?.name || 'Girokonto', 'text', h`required maxlength="80"`)}
    ${a && h`<div>${balanceStatus(a)}${checkStatus(a)}${reviewButton(a)}</div>`}
    ${a?.csv && h`<div>${csvStatus(a)}</div>${btn('csv', h`${icon('file-up')} Neue CSV importieren`, 'secondary', a.id)}`}
    ${!a?.iban ? cash('balance', a ? 'Aktueller Saldo in €' : 'Startsaldo vor der ersten Buchung in €', a?.balance || 0, true) : !a.csv && note('Saldo ' + euro(a.balance) + (a.asof ? ' vom ' + long(a.asof) : ''))}
    ${a && !a.iban && check('verified', 'Saldo heute geprüft')}
    <div id="accountHint"></div>
    ${submit('Konto speichern')}</form>`,
  )
  const f = form('account', async (v) => {
    const balance = v.balance ? cents(v.balance) : 0
    await save('account', {
      ...v,
      id: key,
      balance: !a && v.role === 'loan' ? -Math.abs(balance) : balance,
      verified: !!v.verified,
    })
    if (ui.setup) actions.step('3')
  })
  const fields = f.elements
  fields.role.onchange = () => {
    const loan = fields.role.value === 'loan'
    if (!a) {
      if (['Girokonto', 'Privatdarlehen'].includes(fields.name.value))
        fields.name.value = loan ? 'Privatdarlehen' : 'Girokonto'
      fields.balance.parentElement.firstChild.textContent = loan
        ? 'Restschuld vor der ersten Buchung in €' : 'Startsaldo vor der ersten Buchung in €'
    }
    $('#accountHint').innerHTML = note(loan
      ? (a && !a.iban ? 'Trage die Restschuld als negativen Saldo ein. ' : '') + loanNote
      : 'Nur Haushaltskonten fließen in Budget und Kontoprognose ein.')
  }
  fields.role.onchange()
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
  const recurring = d.series.filter(
    (g) => g.status === 'suggested' && entry(g.last).household && entry(g.last).cents < 0,
  )
  const bills = d.series.filter(
    (g) =>
      g.status === 'confirmed' &&
      !g.ended &&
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
    2: h`<h1>Konto verbinden</h1><p>${info.demo ? 'Im Demomodus sind drei Beispielkonten vorbereitet.' : 'Du kannst direkt mit einer CSV-Datei starten. Das Konto wird beim ersten Import angelegt. Dafür brauchst du keine Banking-PIN.'}</p>
      ${
        info.demo
          ? btn('step', 'Beispielkonten ansehen', 'primary full', '3')
          : h`
      ${btn('csv', h`${icon('file-up')} CSV importieren`, 'primary full')}
      ${info.fints && btn('bankSync', 'Per FinTS verbinden', 'secondary full')}
      ${btn('account', 'Manuelles Konto anlegen', 'secondary full')}
      ${d.accounts.length > 0 && btn('step', 'Vorhandene Konten verwenden', 'primary full', '3')}`
      }`,
    3: h`<h1>Konten auswählen</h1><p>Tippe auf ein Konto, um seine Rolle festzulegen.</p>
      ${d.accounts.map((a) => btn('account', h`${dot('wallet')}<span class="grow"><b>${a.name}</b><small>${roles.find((r) => r[0] === a.role)[1]}</small></span>${icon('chevron-right')}`, 'row', a.id))}
      ${note('Eigene Umbuchungen zählen nicht als Ausgaben.')}
      ${!info.demo && btn('csv', 'Weitere CSV importieren', 'secondary full')}
      ${btn('step', 'Umsätze auswerten', 'primary full', '4')}`,
    4: h`<h1>Vorschläge prüfen</h1>
      ${note(d.entries.length + ' Buchungen · ' + d.suggested.samples + ' vollständige Zeiträume in der Auswertung')}
      ${d.entries.length > 0 && h`<small>Buchungszeitraum von ${long(d.entries.at(-1).date)} bis ${long(d.entries[0].date)}</small>`}
      ${
        (d.income.sources.length > 0 || d.income.candidates.length > 0) &&
        h`<div>${header('Einnahmen', euro(d.income.monthly) + ' / Monat')}
        ${d.income.sources.map(sourceRow)}
        ${d.income.candidates.map((key) => {
          const r = entry(key)
          return btn(
            'bookingEdit',
            h`${dot('banknote')}<span class="grow"><b>${d.income.types[r.incomeType]} · ${r.shop}</b><small>Wiederholung festlegen</small></span><b>${euro(r.cents)}</b>${icon('chevron-right', 16)}`,
            'row',
            key,
          )
        })}
        <small>Bestätige die Einnahmen für deine Kontoprognose. Sonderzahlungen und Erstattungen werden nicht fest eingeplant.</small></div>`
      }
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
      ${!info.demo && btn('csv', h`${icon('file-up')} CSV importieren`, 'primary')}
      ${info.fints && btn('bankSync', 'Per FinTS abrufen', 'secondary')}
      ${d.accounts.some((a) => !a.iban) && btn('newBooking', 'Buchung erfassen', info.demo ? 'primary' : 'secondary')}
      ${btn('account', 'Manuelles Konto anlegen', 'secondary')}
      ${info.demo && btn('walk', 'Einrichtung ansehen', 'secondary')}</div>`,
  )
}
actions.bankSync = () => {
  if (!info.fints) return
  show(
    'Bank per FinTS verbinden',
    h`<form class="stack" id="sync" autocomplete="off">
    ${note('Experimenteller Lesezugriff. Prüfe Bank und Server vor der Anmeldung. Bestätige ausschließlich deinen Kontenabruf.', 'amber')}
    ${select('bank', 'Bank', bankOptions(), d.accounts.find((a) => a.bank)?.bank || 'dkb')}
    <div id="routeChoice" class="stack"></div>
    ${field('blz', 'Bankleitzahl', '', 'text', h`required inputmode="numeric" pattern="[0-9]{8}" maxlength="8" autocomplete="off"`)}
    <small id="bankUrl"></small>
    ${field('login', 'Anmeldename / Benutzerkennung', '', 'text', h`required maxlength="128"`)}
    ${check('remember', 'Anmeldename im Tresor merken', false)}
    <details class="securityOptions"><summary>Optionale Angaben der Bank</summary><div class="stack">
    ${field('medium', 'Bezeichnung des TAN-Mediums', '', 'text', h`maxlength="128"`)}
    ${field('customer', 'Abweichende Kunden-ID', '', 'text', h`maxlength="128"`)}</div></details>
    ${!info.bundledProduct && field('product', 'FinTS-Produkt-ID', d.product, 'text', h`required maxlength="25"`)}
    ${field('pin', 'Banking-PIN', '', 'password', h`required maxlength="128" autocomplete="off"`)}
    <small>Nur für diesen Abruf. Die PIN wird nicht gespeichert.</small>
    ${submit('Konten abrufen', 'arrow-right')}</form>`,
  )
  const f = form('sync', async (v, f) => {
    f.elements.pin.value = ''
    await api('sync', { ...v, remember: !!v.remember })
    if (f.isConnected) monitor(info.banks[v.bank].name)
    else await api('cancel')
  })
  const fields = f.elements
  function resetLogin() {
    const saved = d.logins[fields.bank.value + ':' + fields.blz.value] || ''
    fields.login.value = saved
    fields.remember.checked = !!saved
    fields.pin.value = fields.medium.value = fields.customer.value = ''
  }
  function routeChanged() {
    const route = info.banks[fields.bank.value].routes[fields.route?.value ?? 'default']
    fields.blz.readOnly = !!route?.blz
    fields.blz.value = route?.blz || ''
    $('#bankUrl').textContent = route?.url || ''
    f.querySelector('[type=submit]').disabled = !route
    resetLogin()
  }
  function bankChanged() {
    const bank = info.banks[fields.bank.value]
    const routes = Object.entries(bank.routes).map(([key, v]) => [key, v.label])
    $('#routeChoice').innerHTML = h`${bank.hint && h`<small>${bank.hint}</small>`}
      ${routes.length > 1 && select('route', 'FinTS-Zugang', [['', 'Bitte auswählen'], ...routes])}`
    if (fields.route) {
      fields.route.required = true
      fields.route.onchange = routeChanged
    }
    routeChanged()
  }
  fields.bank.onchange = bankChanged
  fields.blz.oninput = resetLogin
  bankChanged()
}
function monitor(bankName) {
  show(
    bankName + ' · Abruf',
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
      if (state.stage === 'tan' || state.stage === 'method') {
        $('#stage').innerHTML = h`<form class="stack" id="bankStep" autocomplete="off">
          ${
            state.stage === 'method'
              ? select(
                  'method',
                  'Freigabeverfahren',
                  Object.entries(state.choices).map(([id, label]) => [id, label + ' · ' + id]),
                )
              : h`${note('Kontrolliere die Anfrage. Bestätige keine Zahlung oder Geräteaktivierung.', 'amber')}
              <p>${state.challenge}</p>${state.image && h`<img class="tanImage" src="${state.image}" alt="TAN-Code deiner Bank">`}
              ${field('tan', 'TAN für diesen Abruf', '', 'password', h`required minlength="4" maxlength="16" autocomplete="off"`)}`
          }
          ${submit('Weiter')}</form>`
        form('bankStep', async (v, f) => {
          if (f.elements.tan) f.elements.tan.value = ''
          await api('select', v)
          if (f.isConnected) monitor(bankName)
        })
        return
      }
      if (state.stage === 'selection') {
        const loans = loanAccounts()
          .filter((a) => !a.iban && (!a.bank || info.banks[a.bank].name === bankName))
          .map((a) => ['loan:' + a.id, 'Mit Kreditkonto verbinden · ' + a.name])
        $('#stage').innerHTML = h`<form class="stack" id="selectAccounts"><h3>Konten auswählen</h3>
          ${state.accounts.map((iban) => {
            const existing = d.accounts.find((a) => a.iban === iban)
            return select(iban, bankName + ' ·· ' + iban.slice(-4),
              [['', 'Nicht importieren'], ...roles, ...(existing ? [] : loans)], existing?.role || '')
          })}
          <small>Zeitraum je Konto bis zu ${info.days} Tage. Die Bank kann diesen Zeitraum begrenzen.</small>
          ${submit('Umsätze abrufen')}</form>`
        form('selectAccounts', async (v, f) => {
          await api('select', { selected: Object.fromEntries(Object.entries(v).filter((pair) => pair[1])) })
          if (f.isConnected) monitor(bankName)
        })
        return
      }
      if (state.stage === 'reconcile') {
        $('#stage').innerHTML = h`<form class="stack" id="bankCheck">
          <h3>Kontoabgleich · ${state.count} neue Buchungen</h3>
          ${state.accounts.map((a) => h`<div><b>${a.name}</b>${previewCheck(a.check, 'bank').body}</div>`)}
          ${submit('Trotzdem übernehmen')}</form>`
        form('bankCheck', async (_, f) => {
          await api('select', { token: state.token, accept: true })
          if (f.isConnected) monitor(bankName)
        })
        return
      }
      if (state.stage === 'done') {
        dialog.oncancel = null
        close()
        const previous = d.sequence
        await reload()
        if (ui.setup) ui.setup = 3
        render()
        return announceBookings(previous, state.count + ' neue Buchungen')
      }
      if (state.stage === 'error' || state.stage === 'idle') throw Error(state.message || 'Abruf beendet')
      $('#stage').textContent =
        state.stage === 'approval'
          ? 'Bitte in der Banking-App prüfen und nur den Abruf bestätigen.'
          : 'Daten werden abgerufen …'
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
