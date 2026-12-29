import { h, d, ui, actions, btn, checked, icon, euro, long, note, show, sum, form, submit, save } from './core.js'
import { household } from './balances.js'

const salaries = () =>
  d.income.sources.filter((s) => s.kind === 'salary' && ['month', 'week'].includes(s.period))
const calendarMonth = () => d.paydayChoice === 'month'
function heading() {
  if (calendarMonth()) return 'Bis zum Monatsende'
  if (d.paydayChoice !== 'next' && salaries().length > 1) return 'Bis zum nächsten Hauptgehalt'
  return 'Bis zum nächsten Gehalt'
}
const gap = (p) => 'Am ' + long(p.lowDate) + ' fehlen ' + euro(p.shortfall) + (d.safetyBuffer ? ' für Zahlungen und Puffer' : '')
const stale = () => household().some((a) => a.asof !== d.today)
const duration = (p) => p.days === 1 ? 'heute' : p.days + ' Tage'
export const paymentDate = (event) =>
  event.overdueSince ? 'Überfällig seit ' + long(event.overdueSince) : long(event.date)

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
        ${option('next', 'Jeweils nächstes Gehalt', 'Jedes Gehalt beginnt einen neuen Zeitraum. Grundbeträge zählen anteilig nach Tagen, bestätigte Raten in voller Höhe am jeweiligen Termin.')}
        ${option('month', 'Vom 1. bis zum 1.', 'Bis einschließlich Monatsende zählen alle erwarteten Eingänge, auch spätes Gehalt.')}
      </div>
      ${!sources.length && btn('go', 'Noch kein regelmäßiges Gehalt erkannt · Einnahmen prüfen', 'textbtn', 'income')}
      <small>Der Zeitraum gilt für Übersicht, Budget und den Umsatzfilter „Ausgabenzeitraum“. Er bestimmt den Startsaldo und welche Zahlungen in den Plan gehören. Gespeicherte Monatsbeträge bleiben erhalten.</small>
      ${submit('Zeitraum speichern')}
    </form>`,
  )
  form('paydaySettings', (values) => {
    ui.budgetOffset = 0
    return save('payday', values, 'Zeitraum gespeichert')
  })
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
  const total = (matches) => sum(p.events.filter(matches), (e) => e.cents)
  const fixed = -total((e) => e.kind === 'fixed')
  const recurring = -total((e) => e.kind === 'recurring')
  const savings = p.reserved - total((e) => e.kind === 'saving')
  const child = total((e) => e.incomeType === 'child')
  const salary = total((e) => e.incomeType === 'salary')
  const other = total((e) => e.kind === 'income') - child - salary
  const included = [
    child && euro(child) + ' Kindergeld',
    salary && euro(salary) + ' Gehalt',
    other && euro(other) + ' weitere Eingänge',
  ].filter(Boolean)
  const item = (text) => h`<small>${icon('check', 16)}${text}</small>`
  return btn(
    'paydayDetails',
    h`<span class="paydayInfo grow">
      <span><b>${heading()}</b><small>${calendarMonth() ? 'Neuer Monat ab ' : 'Erwartet am '}${long(p.date)}</small>
        ${stale() && h`<small>Kontostand prüfen</small>`}
      </span>
      <span class="paydayAmount">
        <b>Frei verfügbar für ${duration(p)}</b>
        <span><strong>${euro(p.shortfall ? 0 : p.total)}</strong>
          ${p.shortfall
            ? h`<b class="negative">${gap(p)}</b>`
            : p.days > 1 && h`<span>${euro(p.daily)} pro Tag</span>`}
        </span>
      </span>
      <span class="paydayIncluded">
        ${fixed ? item(euro(fixed) + ' Fixkosten abgezogen') : h`<small>Keine offenen Fixkosten erkannt</small>`}
        ${recurring > 0 && item(euro(recurring) + ' aus Monatslimits abgezogen')}
        ${savings > 0 && item(euro(savings) + ' fürs Sparen abgezogen')}
        ${d.safetyBuffer > 0 && item(euro(d.safetyBuffer) + ' Sicherheitspuffer abgezogen')}
        ${included.length > 0 && item(included.join(' und ') + ' eingerechnet')}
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
            paymentDate(e),
            label ? e.name : e.bucket || names[e.kind],
          ]
          if (e.suggested) detail.push('Automatisch erkannt')
          return row(label || e.name, e.cents, detail.join(' · '))
        })}
        ${p.reserved > 0 && row('Weiterhin virtuell reserviert', -p.reserved)}
        ${d.safetyBuffer > 0 && row('Sicherheitspuffer', -d.safetyBuffer)}
      </div>
      <div class="costSummary">
        <div class="spread wrap"><b>${p.shortfall ? 'Nach allen Zahlungen' : 'Frei verfügbar für ' + duration(p)}</b><strong>${euro(p.total)}</strong></div>
        ${p.days > 1 && h`<div class="spread wrap"><span>Gleichmäßig verteilt</span><b>${euro(p.daily)} pro Tag</b></div>`}
      </div>
      ${p.shortfall
        ? note(gap(p) + ' schon ohne weitere Alltagsausgaben.', 'amber')
        : p.available < p.total && note('Von den ' + euro(p.total) + ' sind ' + euro(p.available) + ' schon heute verfügbar. Der Rest kommt mit den erwarteten Eingängen. Der Tagesbetrag berücksichtigt das.')}
      <small>Die Schätzung berücksichtigt die bekannten Zahlungen der Haushaltskonten. Die Zahlungstage können sich verschieben.</small>
      ${p.start && btn('showEntries', 'Umsätze im Ausgabenzeitraum', 'primary full', 'payday')}
      ${btn('go', 'Regelmäßige Zahlungen prüfen', 'secondary full', 'fixed')}
    </div>`,
  )
}
