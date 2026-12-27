import { h, d, actions, btn, checked, icon, euro, long, note, show, sum, form, submit, save } from './core.js'
import { household } from './balances.js'

const salaries = () =>
  d.income.sources.filter((s) => s.kind === 'salary' && ['month', 'week'].includes(s.period))
const calendarMonth = () => d.paydayChoice === 'month'
function heading() {
  if (calendarMonth()) return 'Bis zum Monatsende'
  if (d.paydayChoice !== 'next' && salaries().length > 1) return 'Bis zum nächsten Hauptgehalt'
  return 'Bis zum nächsten Gehalt'
}
const gap = (p) => 'Am ' + long(p.lowDate) + ' fehlen ' + euro(p.shortfall)
const stale = () => household().some((a) => a.asof !== d.today)

actions.paydaySettings = () => {
  const sources = salaries()
  const option = (value, label, detail) =>
    h`<label class="row"><input type="radio" name="choice" value="${value}" required ${checked(d.paydayChoice === value)}>
      <span class="grow"><b>${label}</b><small>${detail}</small></span></label>`
  show(
    'Zeitraum für Ausgaben',
    h`<form id="paydaySettings" class="stack">
      ${d.paydayChoice === 'missing' && note('Das gewählte Gehalt ist nicht mehr verfügbar. Bitte wähle den Zeitraum neu.', 'amber')}
      <div>
        ${option('auto', 'Automatisch · höchstes Gehalt', 'Das höchste regelmäßige Monatsgehalt bestimmt den Zeitraum.')}
        ${sources.map((s) => {
          const account = d.accounts.find((a) => a.id === s.account)
          return option(s.id, s.name, account.name + ' · ' + euro(s.monthly) + ' monatlich · erwartet am ' + long(s.due))
        })}
        ${option('next', 'Jeweils nächstes Gehalt', 'Der nächste Gehaltseingang zählt, unabhängig vom Betrag.')}
        ${option('month', 'Vom 1. bis zum 1.', 'Bis einschließlich Monatsende zählen alle erwarteten Eingänge, auch spätes Gehalt.')}
      </div>
      ${!sources.length && btn('go', 'Noch kein regelmäßiges Gehalt erkannt · Einnahmen prüfen', 'textbtn', 'income')}
      <small>Weitere Gehälter und Kindergeld zählen am erwarteten Zahlungstag. Dein Monatsplan bleibt unverändert.</small>
      ${submit('Zeitraum speichern')}
    </form>`,
  )
  form('paydaySettings', (values) => save('payday', values, 'Zeitraum gespeichert'))
}

export function paydayCard() {
  const p = d.payday
  if (!p && !household().length) return ''
  if (!p || p.days <= 0) {
    const hint = p
      ? (p.days === 0 ? 'Heute erwartet' : 'Seit ' + long(p.date) + ' erwartet') + ' · Umsätze aktualisieren'
      : d.paydayChoice === 'missing'
        ? 'Gewähltes Gehalt fehlt · Zeitraum ändern'
        : 'Noch kein regelmäßiges Gehalt erkannt · Zeitraum wählen'
    return btn(
      p ? 'sync' : 'paydaySettings',
      h`<span class="grow"><b>${heading()}</b><small>${hint}</small></span>${icon('chevron-right', 18)}`,
      'payday full pending',
    )
  }
  const included = ['child', 'salary'].flatMap((kind) => {
    const amount = sum(p.events.filter((e) => e.incomeType === kind), (e) => e.cents)
    return amount ? [euro(amount) + ' ' + d.income.types[kind]] : []
  })
  return btn(
    'paydayDetails',
    h`<span class="paydayInfo grow">
      <span><b>${heading()}</b><small>${calendarMonth() ? 'Neuer Monat ab ' : 'Erwartet am '}${long(p.date)} · ${p.days} ${p.days === 1 ? 'Tag' : 'Tage'}</small></span>
      <span><strong>${euro(p.shortfall ? 0 : p.total)}</strong> ${p.available < p.total && !p.shortfall ? 'insgesamt' : 'verfügbar'}
        ${included.length > 0 && h`<small>inkl. ${included.join(' und ')}</small>`}
      </span>
      <span>${p.shortfall
        ? h`<b class="negative">${gap(p)}</b>`
        : h`<b>${euro(p.daily)} pro Tag</b>
          ${p.available < p.total && h`<small>Heute höchstens ${euro(p.available)}</small>`}`}
        ${stale() && h`<small>Kontostand prüfen</small>`}
      </span>
    </span>${icon('chevron-right', 20)}`,
    'payday full' + (p.shortfall ? ' amber' : ''),
  )
}

actions.paydayDetails = () => {
  const p = d.payday
  const salary = d.income.sources.find((s) => s.id === p.source)
  const names = { fixed: 'Abbuchung', saving: 'Sparrate', income: 'Eingang' }
  const labels = { child: 'Kindergeld', salary: calendarMonth() ? 'Gehalt' : 'Weiteres Gehalt' }
  const row = (label, amount, detail = '') =>
    h`<div class="row"><span class="grow">${label}${detail && h`<small>${detail}</small>`}</span><b>${euro(amount)}</b></div>`
  show(
    heading(),
    h`<div class="stack">
      <div>
        ${calendarMonth()
          ? h`<p>Alle erwarteten Eingänge bis Monatsende zählen mit. Am ${long(p.date)} beginnt der neue Zeitraum.</p>`
          : h`<p>${salary.name} · Gehalt voraussichtlich am ${long(p.date)}. Die Rechnung endet am Vortag und enthält dieses Gehalt noch nicht.</p>`}
        ${btn('paydaySettings', h`${icon('calendar-days', 17)}Zeitraum ändern`, 'textbtn')}
      </div>
      ${stale() && btn('balances', 'Kontostand prüfen · Stand älter oder unbekannt', 'alert full')}
      <div>
        ${row('Kontostand Haushalt', d.balance)}
        ${p.events.map((e) => {
          const label = labels[e.incomeType]
          const detail = [
            e.overdue ? 'Überfällig' : long(e.date),
            label ? e.name : names[e.kind],
          ]
          if (e.suggested) detail.push('Automatisch erkannt')
          return row(label || e.name, e.cents, detail.join(' · '))
        })}
        ${p.reserved > 0 && row('Weiterhin virtuell reserviert', -p.reserved)}
      </div>
      <div class="costSummary">
        <div class="spread wrap"><b>Nach allen Zahlungen</b><strong>${euro(p.total)}</strong></div>
        <div class="spread wrap"><span>Heute verfügbar</span><b>${euro(p.available)}</b></div>
        <div class="spread wrap"><span>Gleichmäßig verteilt</span><b>${euro(p.daily)} pro Tag</b></div>
      </div>
      ${p.shortfall
        ? note(gap(p) + ' schon ohne weitere Alltagsausgaben.', 'amber')
        : p.available < p.total && note('Ein Teil des Geldes steht erst nach einem geplanten Eingang zur Verfügung. Der Tagesbetrag berücksichtigt das.')}
      <small>Die Schätzung berücksichtigt die bekannten Zahlungen der Haushaltskonten. Sie kann auch den Puffer aus dem Monatsplan enthalten. Die Zahlungstage können sich verschieben.</small>
      ${btn('go', 'Regelmäßige Zahlungen prüfen', 'secondary full', 'fixed')}
    </div>`,
  )
}
