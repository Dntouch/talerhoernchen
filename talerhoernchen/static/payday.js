import { h, d, actions, btn, icon, euro, long, note, show, sum } from './core.js'
import { household } from './balances.js'

const heading = 'Bis zum nächsten Gehalt'
const gap = (p) => 'Am ' + long(p.lowDate) + ' fehlen ' + euro(p.shortfall)
const stale = () => household().some((a) => a.asof !== d.today)

export function paydayCard() {
  const p = d.payday
  if (!p && !household().length) return ''
  if (!p || p.days <= 0) {
    const hint = !p
      ? 'Noch kein regelmäßiges Gehalt erkannt · Einnahmen prüfen'
      : (p.days === 0 ? 'Heute erwartet' : 'Seit ' + long(p.date) + ' erwartet') + ' · Umsätze aktualisieren'
    return btn(
      p ? 'sync' : 'go',
      h`<span class="grow"><b>${heading}</b><small>${hint}</small></span>${icon('chevron-right', 18)}`,
      'payday full pending',
      p ? '' : 'income',
    )
  }
  const child = sum(
    p.events.filter((e) => e.incomeType === 'child'),
    (e) => e.cents,
  )
  return btn(
    'paydayDetails',
    h`<span class="paydayInfo grow">
      <span><b>${heading}</b><small>Erwartet am ${long(p.date)} · ${p.days} ${p.days === 1 ? 'Tag' : 'Tage'}</small></span>
      <span><strong>${euro(p.shortfall ? 0 : p.total)}</strong> ${p.available < p.total && !p.shortfall ? 'insgesamt' : 'verfügbar'}
        ${child > 0 && h`<small>inkl. ${euro(child)} Kindergeld</small>`}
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
  const row = (label, amount, detail = '') =>
    h`<div class="row"><span class="grow">${label}${detail && h`<small>${detail}</small>`}</span><b>${euro(amount)}</b></div>`
  show(
    heading,
    h`<div class="stack">
      <p>${salary.name} · Gehalt voraussichtlich am ${long(p.date)}. Die Rechnung endet am Vortag und enthält das neue Gehalt noch nicht.</p>
      ${stale() && btn('balances', 'Kontostand prüfen · Stand älter oder unbekannt', 'alert full')}
      <div>
        ${row('Kontostand Haushalt', d.balance)}
        ${p.events.map((e) => {
          const label = e.incomeType === 'child' ? 'Kindergeld' : e.name
          const detail = [
            e.overdue ? 'Überfällig' : long(e.date),
            e.incomeType === 'child' ? e.name : names[e.kind],
          ]
          if (e.suggested) detail.push('Automatisch erkannt')
          return row(label, e.cents, detail.join(' · '))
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
