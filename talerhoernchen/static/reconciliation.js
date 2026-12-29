import { actions, btn, d, euro, h, info, long, note, show } from './core.js'

const openChecks = (result) => result.latest?.difference
  ? [result.latest, ...result.earlier] : result.earlier
const dates = (first, last) => first === last ? long(first) : long(first) + ' – ' + long(last)
const difference = (check) => euro(Math.abs(check.difference)) + ' Differenz'
const title = (items) => items.length === 1 ? difference(items[0]) : items.length + ' offene Differenzen'

export function checkStatus(account) {
  const result = d.reconciliations[account.id]
  if (!result) return ''
  const open = openChecks(result)
  if (open.length) return h`<small class="checkWarning">${title(open)} · ${long(open[0].end)}</small>`
  if (result.status === 'matched') return h`<small class="checkOk">Abgeglichen bis ${long(result.latest.end)}</small>`
  if (result.status === 'outdated') return h`<small>Neuer Saldo für den Abgleich nötig</small>`
  if (result.status === 'undated') return h`<small>Abgleich ohne Stichtag nicht möglich</small>`
  return h`<small>${account.csv || account.balanceSource === 'fints' ? 'Erster Import' : 'Startsaldo'} · Zweiter Stichtag fehlt</small>`
}

export function reviewButton(account) {
  if (d.reconciliations[account.id]?.status !== 'difference') return ''
  return btn('reviewBalance', 'Differenz prüfen', 'textbtn', account.id)
}

function calculation(check, accountId) {
  const line = (label, amount) => h`<div class="spread wrap"><span>${label}</span><b>${euro(amount)}</b></div>`
  const { first, end, gap, similar } = check
  return h`<div class="checkDetails">
    <small>${check.count === 1 ? '1 Buchung' : check.count + ' Buchungen'} · ${dates(first, end)}</small>
    ${line('Startsaldo am ' + long(check.start), check.opening)}
    ${line('Eingänge', check.incoming)}
    ${line('Ausgänge', -check.outgoing || 0)}
    ${line('Berechneter Saldo', check.expected)}
    ${line('Angegebener Saldo am ' + long(end), check.balance)}
    ${similar.length > 0 && h`<b>Ähnliche Buchungen prüfen</b>
      ${similar.map((item) => h`<div>${item.name} · ${euro(item.cents)}
        <small>${long(item.date)} · gleicher Betrag${item.manual && ' · manuell erfasst'}${item.changed && ' · abweichender Buchungstext'}</small>
      </div>`)}
      <small>Auch zwei echte Zahlungen können gleich aussehen.</small>`}
    ${check.manual > 0 && h`<small>Prüfe, ob manuell erfasste Buchungen auch im Bankexport stehen.</small>`}
    ${gap && h`<small>${dates(gap.first, gap.last)} · Keine Buchungen erfasst. Prüfe, ob dein Export diese Tage abdeckt.</small>`}
    ${check.pending > 0 && h`<small>Vorgemerkte Umsätze wurden ausgelassen (${check.pending}).</small>`}
    <small>Vergleiche den gebuchten Saldo und den Stichtag mit deiner Bank. Prüfe auch, ob der Export gefiltert war.</small>
    ${accountId && check.count > 0 && btn('checkBookings', 'Buchungen ansehen', 'textbtn', accountId + ':' + end)}
  </div>`
}

function warning(check, accountId, expanded = false) {
  return h`<div class="balanceCheck alert">
    <b>${difference(check)}</b>
    <small>Am ${long(check.end)} sind ${euro(Math.abs(check.difference))} ${check.difference < 0 ? 'weniger' : 'mehr'} auf dem Konto als berechnet.</small>
    <details ${expanded && 'open'}><summary>Differenz prüfen</summary>${calculation(check, accountId)}</details>
  </div>`
}

export function previewCheck(result, mode, amount) {
  const manual = mode === 'manual'
  if (manual && amount === null) return { body: '', warn: false }
  const check = result.latest
  const latest = manual && check ? { ...check, balance: amount, difference: amount - check.expected } : check
  const open = openChecks({ ...result, latest })
  let message = ''
  if (result.status === 'undated') message = 'Ohne Stichtag ist kein neuer Abgleich möglich.'
  else if (result.status === 'outdated') message = 'Nach dem letzten Saldo liegen weitere Buchungen vor. Für sie fehlt ein neuer Saldo.'
  else if (mode === 'keep' && !latest) message = 'Ohne neuen Saldo ist noch kein Abgleich möglich.'
  else if (!latest) message = 'Für den ersten Abgleich brauchen wir einen zweiten Saldo von einem anderen Tag.'
  else if (!latest.difference) message = 'Abgeglichen bis ' + long(latest.end) + (open.length ? ' · Ältere Differenzen sind noch offen.' : ' · Saldo stimmt.')
  return {
    warn: open.length > 0,
    body: h`${message && (latest && !open.length && ['matched', 'pending'].includes(result.status)
      ? note(message) : h`<small>${message}</small>`)}
      ${open.length > 0 && warning(open[0])}
      ${open.length > 1 && h`<details class="csvRows"><summary>Weitere offene Differenzen (${open.length - 1})</summary>
        ${open.slice(1).map((item) => warning(item))}</details>`}
      ${open.length > 0 && h`<small>Beim Übernehmen bleibt die Differenz unter „Kontostand“ offen. Es wird keine Ausgleichsbuchung erstellt.</small>`}`,
  }
}

actions.reviewBalance = (id) => {
  const account = d.accounts.find((a) => a.id === id)
  const open = openChecks(d.reconciliations[id])
  show('Kontoabgleich', h`<div class="stack"><b>${account.name}</b>
    ${open.map((check, i) => warning(check, id, !i))}
    ${!info.demo && h`<small>Fehlende Buchungen kannst du mit einem vollständigen Export ergänzen. Bereits erfasste Umsätze werden beim Import erkannt.</small>
      ${btn('csv', 'CSV importieren', 'secondary', id)}`}
    ${btn('balances', 'Alle Kontostände', 'textbtn')}
  </div>`)
}
actions.checkBookings = (key) => {
  const [id, end] = key.split(':')
  const check = openChecks(d.reconciliations[id]).find((item) => item.end === end)
  const rows = d.entries.filter((r) => r.account === id && !r.card && r.date >= check.first && r.date <= end)
  actions.matches(rows, 'Buchungen im Abgleich', h`<small>${dates(check.first, end)}</small>
    ${btn('reviewBalance', 'Zurück zum Abgleich', 'textbtn', id)}`)
}
