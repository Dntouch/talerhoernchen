import {
  $, actions, bar, btn, cash, categoryOptions, cents, check, confirmAction, d, entry, euro,
  field, form, h, header, icon, info, inputAmount, long, monthName, namedOptions, note, save, select, show, submit, sum,
} from './core.js'
import { checkStatus, reviewButton } from './reconciliation.js'
import { balanceStatus, household, loanAccounts, loanRow } from './balances.js'

const find = (id) => d.debts.find((item) => item.id === id)
export const paymentTarget = (id) => find(id) || d.accounts.find((a) => a.role === 'loan' && a.id === id)
const types = [['loan', 'Kredit'], ['card', 'Kreditkarte']]
const rateValue = (value) => {
  const text = value.trim().replace(',', '.')
  if (!text) return null
  if (!/^\d{1,3}(\.\d{1,3})?$/.test(text) || Number(text) > 100)
    throw Error('Bitte den jährlichen Sollzins mit bis zu drei Nachkommastellen eingeben.')
  return Math.round(Number(text) * 1000)
}
const bounds = () => h`required min="1900-01-01" max="${d.today}"`
const remaining = (debt) => debt.remaining < 0 ? euro(-debt.remaining) + ' Guthaben'
  : (debt.activity.some((v) => v.estimated) ? 'ca. ' : '') + euro(debt.remaining) + ' offen'

actions.debtList = () => {
  const loans = loanAccounts()
  $('#debts').innerHTML = h`${header('Kredite & Kreditkarten', btn('newDebt', h`${icon('plus', 16)} Neu`, 'secondary'))}
    ${!loans.length && !d.debts.length && note('Für ein Darlehen mit eigenen Umsätzen wähle unter „Einstellungen“ ein Kreditkonto. Ohne eigenen Kontoauszug kannst du hier die Restschuld über die Raten verfolgen.')}
    ${loans.map(loanRow)}
    ${d.debts.map((debt) => btn('debtDetails', h`
      ${icon(debt.kind === 'card' ? 'credit-card' : 'landmark')}
      <span class="grow"><b>${debt.name}</b><small>${remaining(debt)}</small>
        ${debt.kind === 'loan' && bar(debt.repaid, debt.opening)}</span>${icon('chevron-right', 16)}`, 'row', debt.id))}`
}

function loanMonths(id) {
  const months = new Map()
  for (const row of d.entries) {
    if (row.account !== id) continue
    const month = row.date.slice(0, 7)
    if (!months.has(month)) months.set(month, [])
    months.get(month).push(row)
  }
  if (!months.size) return note('Erfasse Gutschriften und Zinsen einzeln oder importiere die Umsätze des Kreditkontos.')
  return h`<div>${[...months].map(([month, rows]) => {
    const credits = sum(rows, (r) => Math.max(0, r.cents))
    const interest = sum(rows, (r) => r.category === 'Zinsen' ? Math.min(0, r.cents) : 0)
    const change = sum(rows, (r) => r.cents)
    const other = change - credits - interest
    return btn('loanMonth', h`<span class="grow">
      <span class="spread wrap"><b>${monthName(month)}</b><b>${change > 0 ? '+' : ''}${euro(change)}</b></span>
      <small>Gutschriften ${euro(credits)} · Zinsen ${euro(Math.abs(interest))}${other < 0 && ' · Weitere Belastungen ' + euro(-other)}</small>
    </span>${icon('chevron-right', 16)}`, 'row', id + ':' + month)
  })}</div>`
}

actions.loanMonth = (key) => {
  const [id, month] = key.split(':')
  const rows = d.entries.filter((r) => r.account === id && r.date.startsWith(month))
  actions.matches(rows, monthName(month), btn('loanDetails', 'Zurück zum Kreditkonto', 'textbtn', id))
}

function ruleInfo({ id, rule }) {
  if (!rule) return ''
  return h`<div class="callout">
    <b>Automatische Zuordnung</b><small>${rule.payee} · ${d.accounts.find((a) => a.id === rule.account).name}
      ${rule.contains && ' · ' + rule.contains}
    </small>
    ${btn('stopDebtRule', 'Automatik beenden', 'textbtn', id)}</div>`
}

actions.loanDetails = (id) => {
  const a = d.accounts.find((item) => item.id === id)
  const payments = d.entries.filter((r) => r.debt === id)
  show(a.name, h`<div class="stack">
    <article class="hero"><b>${a.balance > 0 ? 'Guthaben' : 'Restschuld'}</b>
      <strong class="big">${euro(Math.abs(a.balance))}</strong>
      <small>Kreditkonto · Außerhalb des Haushaltsbudgets</small>
    </article>
    <div>${balanceStatus(a)}${checkStatus(a)}${reviewButton(a)}</div>
    <div class="line wrap">
      ${!a.iban && btn('newBooking', 'Buchung erfassen', 'secondary', id)}
      ${!info.demo && btn('csv', 'CSV importieren', 'secondary', id)}
      ${info.fints && btn('bankSync', 'Per FinTS abrufen', 'secondary')}
      ${btn('account', 'Konto bearbeiten', 'textbtn', id)}
    </div>
    <div><b>Saldoänderung pro Monat</b>
      <small>Gutschriften verringern die Restschuld. Zinsen und andere Belastungen erhöhen sie.</small>
      ${loanMonths(id)}
    </div>
    ${ruleInfo(a)}
    <div><b>Zugeordnete Raten vom Girokonto</b>
      <small>${payments.length ? 'Diese Zuordnungen ändern die Restschuld nicht.' :
        'Öffne unter „Umsätze“ eine Abbuchung und wähle „Kredit oder Karte zuordnen“.'}</small>
      ${payments.map((r) => btn('debtPayment', h`<span class="grow"><b>${r.shop}</b>
        <small>${long(r.date)} · ${d.accounts.find((account) => account.id === r.account).name}
          ${r.autoDebt && ' · Automatisch zugeordnet'}</small>
        </span><b>${euro(r.cents)}</b>${icon('chevron-right', 16)}`, 'row', r.id))}
    </div>
  </div>`)
}

actions.debtDetails = (id) => {
  const debt = find(id)
  const card = debt.kind === 'card'
  show(debt.name, h`<div class="stack">
    <article class="hero"><strong class="big">${remaining(debt)}</strong>
      ${!card && bar(debt.repaid, debt.opening)}
      <small>Am ${long(debt.start)} vor der ersten Zahlung · ${euro(debt.opening)}</small>
      <div class="spread wrap">${card ? 'Abgerechnet' : 'Getilgt'}<b>${euro(debt.repaid)}</b></div>
      ${!card && h`<div class="spread wrap">Zinsen und Gebühren<b>${euro(debt.interest)}</b></div>`}
    </article>
    ${card && h`${btn('cardPurchase', 'Kartenkauf erfassen', 'primary', id)}
      <small>Die Prognose rechnet am nächsten ${debt.day}. mit dem vollen offenen Betrag. Ordne die Abbuchung unter „Umsätze“ als Abrechnung zu. Sie senkt den offenen Betrag und zählt als Umbuchung.</small>`}
    ${debt.pending > 0 && note('Noch zu prüfen · ' + debt.pending + ' Zahlung(en) ohne Tilgung. Tippe auf die Rate und trage den Zinsanteil ein.', 'amber')}
    ${!card && debt.rateMilli != null && note('Schätzung mit ' + (debt.rateMilli / 1000).toLocaleString('de-DE') + ' % Sollzins pro Jahr. Tippe auf eine Rate, um die Bankabrechnung zu übernehmen.')}
    ${ruleInfo(debt)}
    <div><b>Bewegungen</b>
      ${!debt.activity.length && h`<small>Öffne eine Abbuchung unter „Umsätze“ und wähle „Kredit oder Karte zuordnen“.</small>`}
      ${[...debt.activity].reverse().map((item) => {
        const row = entry(item.id)
        return btn(row.card ? 'bookingEdit' : 'debtPayment', h`
          <span class="grow"><b>${row.shop}</b><small>${long(item.date)} · ${row.card ? 'Kauf' : card ? 'Abrechnung' : item.pending ? 'Zinsanteil prüfen' : 'Tilgung ' + euro(-item.delta) + ' · Zinsen und Gebühren ' + euro(item.interest)}</small>
          ${item.estimated && h`<small>Zinsanteil geschätzt</small>`}
          ${row.autoDebt && h`<small>Automatisch zugeordnet</small>`}
          ${item.extra > 0 && h`<small class="negative">${euro(item.extra)} über der Restschuld · bitte prüfen</small>`}
          <small>Danach · ${euro(item.remaining)}</small></span><b>${euro(item.amount)}</b>${icon('chevron-right', 16)}`, 'row', row.id)
      })}
    </div>
    <div class="spread">${btn('editDebt', 'Bearbeiten', 'secondary', id)}${btn('deleteDebt', 'Löschen', 'danger', id)}</div>
  </div>`)
}
actions.stopDebtRule = (id) => confirmAction('Automatik beenden? Bisherige Zuordnungen bleiben bestehen.',
  () => save('stop-debt-rule', {id}, 'Automatik beendet'))
actions.deleteDebt = (id) => confirmAction('Eintrag und Zuordnungen löschen? Die Bankbuchungen bleiben erhalten.',
  () => save('delete-debt', {id}, 'Gelöscht'))

function paymentFields(row) {
  return h`<div class="costSummary"><div class="spread wrap"><b>${row.shop}</b><b>${euro(-row.cents)}</b></div>
    <small>${long(row.date)}${row.purpose && ' · ' + row.purpose}</small></div>
    <div id="interest">
      ${field('interest', 'Zinsen und Gebühren dieser Rate in €', row.interest == null ? '' : String(row.interest / 100).replace('.', ','), 'text', h`inputmode="decimal" maxlength="15" placeholder="Automatisch schätzen"`)}
      <small id="principal"></small>
    </div>
    <small id="settlement" hidden>Die Abrechnung zählt als Umbuchung. Erfasse die einzelnen Kartenkäufe bei der Kreditkarte.</small>
    <small id="loanReference" hidden>Die Rate zählt einmal auf dem Girokonto. Die Restschuld ergibt sich aus dem Saldo des Kreditkontos. Dort erfasst oder importierst du Gutschriften und Zinsen.</small>
    ${check('automatic', 'Weitere Abbuchungen automatisch zuordnen')}
    <div id="paymentRule" hidden>
      ${field('contains', 'Verwendungszweck enthält (optional)', '', 'text', h`maxlength="160" placeholder="z. B. Vertragsnummer"`)}
      ${note('Gilt für neue Abbuchungen an „' + row.name + '“ auf diesem Konto. Eine bisherige Regel für diesen Kredit wird ersetzt.', 'amber')}
    </div>`
}
function bindPayment(f, row, kind) {
  const update = () => {
    const type = kind()
    $('#interest').hidden = f.elements.interest.disabled = type !== 'loan'
    $('#settlement').hidden = type !== 'card'
    $('#loanReference').hidden = type !== 'account'
    $('#paymentRule').hidden = !f.elements.automatic.checked
    if (type !== 'loan') return
    const debt = f.elements.debt ? find(f.elements.debt.value) : null
    const input = f.elements.interest
    const automatic = !input.value.trim()
    let interest = inputAmount(input)
    if (automatic) {
      let rate
      try {
        rate = debt ? debt.rateMilli : rateValue(f.elements.rateMilli.value)
      } catch {
        rate = null
      }
      const prior = debt?.activity.filter((item) => item.date < row.date ||
        (item.date === row.date && entry(item.id).seq < row.seq))
      const balance = debt ? prior.at(-1)?.remaining ?? debt.opening : inputAmount(f.elements.opening)
      const duplicate = prior?.some((item) => item.date.slice(0, 7) === row.date.slice(0, 7) && (item.estimated || item.interest > 0))
      interest = rate == null || duplicate || balance == null ? null : Math.floor((balance * rate + 600000) / 1200000)
    }
    $('#principal').textContent = interest == null || interest < 0 || interest > -row.cents
      ? 'Ohne Aufteilung bleibt die Rate offen. Für eine reine Tilgung 0 eintragen.'
      : (automatic ? 'Geschätzt · Zinsen ' + euro(interest) + ' · ' : '') + 'Tilgung ' + euro(-row.cents - interest)
  }
  f.oninput = update
  update()
}
const params = (v, row) => ({
  booking: row.id, interest: v.interest?.trim() ? cents(v.interest) : null, automatic: !!v.automatic, contains: v.contains,
})
actions.debtPayment = (key) => {
  const row = entry(key)
  const choices = [
    ...d.debts.filter((debt) => debt.start <= row.date && (!debt.account || debt.account === row.account))
      .map((debt) => ({ id: debt.id, name: debt.name + (debt.kind === 'card' ? ' · Kreditkarte' : ' · Kredit') })),
    ...loanAccounts().map((a) => ({ id: a.id, name: a.name + ' · Kreditkonto' })),
  ]
  if (!choices.length) return editor(null, row)
  show('Zahlung zuordnen', h`<form id="debtPayment" class="stack">
    ${select('debt', 'Kredit, Kreditkonto oder Kreditkarte', namedOptions(choices), row.debt)}
    ${paymentFields(row)}
    ${submit('Zuordnung speichern')}
    ${row.debt && btn('unlinkDebt', 'Zuordnung aufheben', 'textbtn', key)}
    ${btn('newDebt', 'Neuen Kredit oder Karte anlegen', 'textbtn', key)}
  </form>`)
  const f = form('debtPayment', (v) => save('debt-link', {id: v.debt, ...params(v, row)}, 'Zugeordnet'))
  bindPayment(f, row, () => paymentTarget(f.elements.debt.value).kind || 'account')
}
actions.unlinkDebt = (booking) => save('debt-link', { booking, id: '' }, 'Zuordnung aufgehoben')
actions.editDebt = (id) => editor(find(id))
actions.newDebt = (key) => editor(null, key ? entry(key) : null)
function editor(debt, row) {
  show(debt ? 'Bearbeiten' : 'Kredit oder Karte anlegen', h`<form id="debt" class="stack">
    ${!debt && select('kind', 'Art', types)}
    ${field('name', 'Name', debt?.name, 'text', h`required maxlength="80" placeholder="z. B. Autokredit"`)}
    ${field('start', 'Erfassen ab', debt?.start || row?.date || d.today, 'date', bounds())}
    ${cash('opening', 'Offener Betrag vor der ersten Zahlung in €', debt?.opening)}
    <div id="loanFields">
      ${!debt && loanAccounts().length > 0 && note('Ist das Darlehen schon als Kreditkonto erfasst? Ein weiterer Eintrag würde die Schuld doppelt zählen.', 'amber')}
      ${field('rateMilli', 'Sollzins pro Jahr in % (optional)', debt?.rateMilli == null ? '' : String(debt.rateMilli / 1000).replace('.', ','), 'text', h`inputmode="decimal" placeholder="z. B. 3,75"`)}
      <small>Für Monatsraten schätzen wir die Zinsen aus der jeweiligen Restschuld. Gilt für alle Raten ohne eigenen Zinsbetrag.</small>
    </div>
    <div class="stack" id="cardFields" hidden>
      ${!debt && !row && select('account', 'Abrechnungskonto', namedOptions(household()))}
      ${field('day', 'Tag der monatlichen Abbuchung', debt?.day || 1, 'number', h`min="1" max="31" required`)}
      <small>Nur anlegen, wenn der offene Betrag nicht bereits als negativer Kontostand im Vermögen zählt.</small>
    </div>
    ${row && paymentFields(row)}
    ${submit(row ? 'Anlegen und zuordnen' : 'Speichern')}
  </form>`)
  const kind = () => debt?.kind || f.elements.kind.value
  const f = form('debt', (v) => save('debt', {
    id: debt?.id, kind: kind(), name: v.name, opening: cents(v.opening), start: v.start,
    rateMilli: rateValue(v.rateMilli || ''), day: Number(v.day), account: row?.account || debt?.account || v.account,
    ...(row ? params(v, row) : {}),
  }, 'Gespeichert'))
  if (row) bindPayment(f, row, kind)
  f.onchange = () => {
    $('#cardFields').hidden = f.elements.day.disabled = kind() !== 'card'
    $('#loanFields').hidden = f.elements.rateMilli.disabled = kind() === 'card'
    if (f.elements.account) f.elements.account.disabled = kind() !== 'card'
    f.oninput?.()
  }
  f.onchange()
}
actions.cardPurchase = (id) => {
  show('Kartenkauf', h`<form id="cardPurchase" class="stack">
    ${field('name', 'Händler', '', 'text', h`required maxlength="200"`)}
    ${field('date', 'Kaufdatum', d.today, 'date', bounds())}
    ${cash('amount', 'Betrag in €', null)}
    ${select('category', 'Kategorie', categoryOptions().filter((c) => !['Umbuchung', 'Einkommen'].includes(c)))}
    ${note('Der Kauf zählt sofort im Budget. Dein Girokonto ändert sich erst mit der Abrechnung.')}
    ${submit('Kauf erfassen')}
  </form>`)
  form('cardPurchase', (v) => save('card-purchase', {...v, id, amount: cents(v.amount)}, 'Kauf erfasst'))
}
