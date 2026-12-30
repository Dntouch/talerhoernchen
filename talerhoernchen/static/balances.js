import { wealthLink } from './wealth.js'
import { checkStatus, reviewButton } from './reconciliation.js'
import { h, d, btn, dot, icon, euro, sum, roles, show, actions, note, long } from './core.js'

const sources = { csv: 'CSV', fints: 'FinTS', manual: 'Manuell', demo: 'Beispiel' }
const stamp = (t) => long(t.slice(0, 10)) + ' · ' + t.slice(11, 16) + ' Uhr'
const age = (a) => (a.asof ? (Date.parse(d.today) - Date.parse(a.asof)) / 86400000 : null)

export function balanceStatus(a, compact = false, aggregate = false) {
  const days = age(a)
  const known = days !== null && days >= 0
  const tone = !known ? 'unknown' : days === 0 ? 'today' : days < 7 ? 'aging' : 'old'
  const updated = a.balanceUpdated
  const sameDay = known && updated?.slice(0, 10) === a.asof
  const timed = sameDay && ['demo', 'manual'].includes(a.balanceSource)
  const date = timed ? stamp(updated) : a.asof ? long(a.asof) : 'unbekannt'
  const detail = days > 0 ? ' · vor ' + days + (days === 1 ? ' Tag' : ' Tagen') : ''
  const origin = sources[a.balanceSource] || 'Quelle unbekannt'
  const updateText = updated ? 'Aktualisiert am ' + stamp(updated) : 'Aktualisierung unbekannt'
  return h`<small class="balanceStatus ${tone}"><i></i>${aggregate ? 'Ältester Stand' : 'Stand'} ${date}${detail}</small>
    ${!compact && h`<small>${origin}${timed ? '' : ' · ' + updateText}</small>`}
    ${compact && !timed && !aggregate && h`<small>${updateText}</small>`}`
}

export function household() {
  const accounts = d.accounts.filter((a) => a.role === 'budget')
  // A fresh account shouldn't mask another account's older or unknown balance.
  accounts.sort(
    (a, b) =>
      (a.asof || '').localeCompare(b.asof || '') ||
      (a.balanceUpdated || '').localeCompare(b.balanceUpdated || ''),
  )
  return accounts
}

export function balanceTile() {
  const accounts = household()
  const first = accounts[0]
  const review = d.accounts.some((a) => a.role !== 'loan' && d.reconciliations[a.id]?.status === 'difference')
  return btn(
    'balances',
    h`<span class="spread metricTitle"><span>${accounts.length > 1 ? 'Kontostand Haushalt' : 'Kontostand'}</span>${icon('chevron-right', 18)}</span>
    <strong>${first ? euro(d.balance) : '–'}</strong>
    ${first ? balanceStatus(first, true, accounts.length > 1) : h`<small>Kein Haushaltskonto</small>`}
    ${first && h`<small class="metricDetail">${review ? 'Kontoabgleich prüfen' : accounts.length > 1 ? accounts.length + ' Haushaltskonten' : first.name}</small>`}
    ${icon('landmark', 55)}`,
    'metric balanceTile',
  )
}

function accountRow(a) {
  return h`${btn(
    'account',
    h`<span class="grow">
    <span class="spread wrap"><b>${a.name}</b><b>${euro(a.balance)}</b></span>
    <small>${roles.find(([key]) => key === a.role)[1]}</small>
    ${balanceStatus(a)}
    ${checkStatus(a)}
    ${a.csv && a.csv.imported !== a.balanceUpdated && h`<small>Letzter CSV-Import am ${stamp(a.csv.imported)}</small>`}
    </span>${icon('chevron-right', 16)}`,
    'row',
    a.id,
  )}${reviewButton(a)}`
}

export const loanAccounts = () => d.accounts.filter((a) => a.role === 'loan')

export function loanRow(a) {
  return btn('loanDetails', h`${dot('landmark', 'orange')}
    <span class="grow"><b>${a.name}</b>
      <small>Kreditkonto${a.iban && ' ·· ' + a.iban.slice(-4)}</small>
      ${balanceStatus(a, true)}${checkStatus(a)}
    </span><b class="${a.balance < 0 && 'negative'}">${euro(a.balance)}</b>${icon('chevron-right', 17)}`, 'row', a.id)
}

actions.balances = () => {
  const accounts = household()
  const loans = loanAccounts()
  const others = d.accounts.filter((a) => a.role !== 'budget' && a.role !== 'loan')
  show(
    'Kontostände',
    h`<div class="balanceList">
    <div class="spread balanceTotal"><b>Haushaltskonten</b><strong>${accounts.length ? euro(d.balance) : '–'}</strong></div>
    ${accounts.map(accountRow)}
    ${!accounts.length && note('Wähle für dein Girokonto die Verwendung „Haushaltsbudget“.')}
    ${others.length > 0 && h`<div class="spread balanceTotal"><b>Weitere Konten</b><strong>${euro(sum(others, (a) => a.balance))}</strong></div>${others.map(accountRow)}`}
    ${accounts.length + others.length > 0 && h`<div class="spread balanceTotal totalAll"><b>${loans.length ? 'Konten ohne Kredite' : 'Alle Konten'}</b><strong>${euro(d.balance + sum(others, (a) => a.balance))}</strong></div>`}
    ${loans.length + d.debts.length > 0 && h`<div class="spread balanceTotal"><b>Kredite & Kreditkarten</b></div>
      ${loans.map(loanRow)}
      ${d.debts.map((debt) => btn('debtDetails', h`<span class="grow"><b>${debt.name}</b>
        <small>${debt.pending ? 'Zinsanteil prüfen' : debt.remaining < 0 ? 'Guthaben' : 'Offener Betrag'}</small></span>
        <b>${debt.activity.some((v) => v.estimated) && 'ca. '}${euro(Math.abs(debt.remaining))}</b>${icon('chevron-right', 16)}`, 'row', debt.id))}
      <div class="spread balanceTotal ${d.wealth.at(-1).net < 0 ? 'negative' : 'totalAll'}"><b>Nettovermögen</b><strong>${euro(d.wealth.at(-1).net)}</strong></div>`}
    ${wealthLink()}
    ${note('Die Prognose startet mit den zuletzt erfassten Salden der Haushaltskonten. Der Stichtag kann vor der Aktualisierung liegen.')}
    ${btn('sync', h`${icon('refresh-cw', 17)} Kontostände aktualisieren`, 'primary full')}
  </div>`,
  )
}
