import {
  actions, btn, d, entry, euro, h, icon, logo, long, periodName, save, show, sum,
} from './core.js'

const rateText = (a) => euro(-entry(a.previous).cents) + '\u00a0→\u00a0' + euro(-entry(a.id).cents)
const signed = (amount) => (amount < 0 ? '−' : '+') + euro(Math.abs(amount))
const percent = new Intl.NumberFormat('de-DE', { style: 'percent', maximumSignificantDigits: 3 })
const reviewTitle = (a) => a.delta < 0 ? 'Preissenkung prüfen' : 'Kostensteigerung prüfen'

export function costChangeBanner() {
  const items = d.costChanges
  if (!items.length) return ''
  const higher = sum(items, (a) => Math.max(0, a.annual))
  const lower = sum(items, (a) => Math.max(0, -a.annual))
  const single = items.length === 1
  const mixed = higher > 0 && lower > 0
  const first = items[0]
  const title = single ? reviewTitle(first) : items.length + ' Preisänderungen'
  const text = single ? entry(first.id).shop + ' · ' + rateText(first)
    : mixed ? 'Auf ein Jahr gerechnet' : higher ? 'Höhere Abbuchungen prüfen' : 'Niedrigere Abbuchungen prüfen'
  return btn('costChanges', h`${icon(higher ? 'chart-line' : 'piggy-bank')}
    <span class="grow"><b>${title}</b><small>${text}</small></span>
    <b>${mixed ? h`${euro(higher)} mehr<br><span class="plus">${euro(lower)} weniger</span>`
      : signed(higher - lower) + ' im Jahr'}</b>${icon('chevron-right', 17)}`,
    'costChangeBanner full ' + (higher ? 'alert' : 'callout'))
}

actions.costChanges = () => {
  const items = d.costChanges
  if (items.length === 1) return actions.reviewCostChange(items[0].id)
  show('Preisänderungen prüfen', h`<div class="stack">
    <small>So viel zahlst du mehr oder weniger, wenn die neuen Beträge ein Jahr lang gleich bleiben.</small>
    <div>${items.map((a) => {
      const row = entry(a.id)
      return btn('reviewCostChange', h`${logo(row)}<span class="grow"><b>${row.shop}</b>
          <small>${periodName(a.period)} · ${rateText(a)}</small></span>
          <b class="${a.annual < 0 ? 'plus' : ''}">${signed(a.annual)} im Jahr</b>${icon('chevron-right', 16)}`,
        'row costChangeItem', a.id)
    })}</div>
  </div>`)
}

actions.reviewCostChange = (id) => {
  const a = d.costChanges.find((item) => item.id === id)
  const before = entry(a.previous)
  const after = entry(id)
  const cheaper = a.delta < 0
  const account = d.accounts.find((item) => item.id === after.account)
  const payment = (label, row) => h`<div class="row spread wrap">
    <span class="grow"><b>${label}</b><small>${long(row.date)}</small>
      ${row.purpose && h`<small class="costChangePurpose">${row.purpose}</small>`}</span><b>${euro(-row.cents)}</b>
  </div>`
  const explanation = a.linked ? 'Die Prognose verwendet den neuen Betrag bereits.'
    : a.confirmed ? 'Wenn du die Rate bestätigst, gehört die Abbuchung zur bisherigen Serie. Die Prognose rechnet dann mit dem neuen Betrag.'
      : 'Mit deiner Bestätigung wird daraus eine feste Wiederholung für die Prognose.'
  show(reviewTitle(a), h`<div class="stack" id="costChangeReview">
    <div class="line">${logo(after)}<span class="grow"><b>${after.shop}</b>
      <small>${periodName(a.period)} · ${account.name}</small></span></div>
    <div>
      ${payment('Bisher', before)}
      ${payment(a.count > 1 ? 'Neuer Betrag seit' : 'Neue Abbuchung', after)}
      ${a.count > 1 && h`<small>${a.count} Mal in Folge · zuletzt am ${long(entry(a.last).date)}</small>`}
    </div>
    <div class="costChangeImpact ${cheaper ? 'callout' : 'alert'}">
      <div class="spread wrap"><b>Je Abbuchung</b><b>${signed(a.delta)} · ${cheaper ? '−' : '+'}${percent.format(Math.abs(a.delta) / -before.cents)}</b></div>
      <div class="spread wrap"><b>${cheaper ? 'Mögliche Ersparnis im Jahr' : 'Auf ein Jahr gerechnet'}</b>
        <strong>${cheaper ? euro(-a.annual) : signed(a.annual)}</strong></div>
    </div>
    <small>${cheaper
      ? 'Prüfe, ob die neue Rate dauerhaft gilt oder ob du einmalig einen Rabatt bekommen hast.'
      : 'Prüfe, ob der Betrag dauerhaft steigt. Auch eine Nachzahlung kann die Abbuchung erhöhen.'}</small>
    ${btn('costChangeBookings', 'Buchungen vergleichen', 'secondary', id)}
    <small>${explanation} Deine gespeicherten Budgetlimits bleiben erhalten.</small>
    ${btn('acceptCostChange', a.confirmed ? 'Neue Rate bestätigen' : 'Wiederholung bestätigen', 'primary', id)}
    ${btn('dismissCostChange', 'Nur den Hinweis ausblenden', 'textbtn', id)}
    ${d.costChanges.length > 1 && btn('costChanges', 'Alle Preisänderungen', 'textbtn')}
  </div>`)
}

actions.costChangeBookings = (id) => {
  const item = d.costChanges.find((a) => a.id === id)
  const keys = new Set([item.previous, id, item.last])
  actions.matches(Array.from(keys, entry), 'Buchungen vergleichen',
    btn('reviewCostChange', 'Zurück zur Preisänderung', 'textbtn', id))
}

function decide(id, decision) {
  const { previous, last, period, anchor, confirmed } = d.costChanges.find((item) => item.id === id)
  return save('cost-change', { id, previous, last, period, anchor, confirmed, decision },
    decision === 'confirm' ? 'Neue Rate bestätigt' : 'Hinweis ausgeblendet')
}
actions.acceptCostChange = (id) => decide(id, 'confirm')
actions.dismissCostChange = (id) => decide(id, 'dismiss')
