import {
  actions, api, btn, d, dialog, dot, empty, entry, euro, h, icon, logo, long, monthName,
  periodName, reload, render, save, show, sum,
} from './core.js'
import { partsOf } from './splits.js'

const labels = {
  trend: 'Alltagsausgaben vergleichen',
  recurring: 'Regelmäßige Kosten prüfen',
  leftover: 'Restbudget nutzen',
}

export function tipButton() {
  const tips = d.savingTips
  if (!tips.length || d.tipsHidden) return ''
  return btn('savingTips', h`${dot('sparkles', 'purple')}
    <span class="grow"><b>Sparvorschläge</b>
      <small>${tips.length === 1 ? labels[tips[0].kind] : tips.length + ' Ideen für dein Budget'}</small>
    </span>${icon('chevron-right', 18)}`, 'tipButton')
}

function evidence(values, heading) {
  const months = d.budgetHistory.slice(-1 - values.length, -1)
  return h`<details><summary>${heading}</summary>${months.map((p, i) => h`
    <div class="spread wrap reviewLine"><span>${p.salary ? long(p.start) + ' – ' + long(p.end) : monthName(p.month)}</span>
      <b>${euro(values[i])}</b></div>`)}
  </details>`
}

function pauseButton(key, name) {
  return btn('pauseTip', h`${icon('clock-3', 15)} Zurückstellen`, 'textbtn tipPause', key, name + ' zurückstellen')
}

function trend(tip) {
  return h`<div class="spread wrap"><b>${tip.category}</b><b class="plus">${euro(tip.difference)} pro Monat</b></div>
    <p>In den letzten zwei abgeschlossenen Monaten hast du hier im Schnitt ${euro(tip.after)} ausgegeben.
      In den beiden Monaten davor waren es ${euro(tip.before)}.</p>
    <p>Zurück beim früheren Schnitt würdest du auf ein Jahr gerechnet ${euro(12 * tip.difference)} weniger ausgeben.</p>
    ${evidence(tip.totals, 'Monatsbeträge vergleichen')}
    <div class="tipActions">${btn('tipBookings', 'Buchungen ansehen', 'textbtn')}
      ${pauseButton(tip.key, tip.category)}</div>`
}

function recurring(tip) {
  const annual = sum(tip.items, (item) => item.annual)
  return h`<div class="spread wrap"><b>Freizeit & Digitales</b><b>${euro(annual)} im Jahr</b></div>
    <p>Prüfe, was du noch nutzt. Tippe auf einen Anbieter, um dich vor Ablauf der Kündigungsfrist erinnern zu lassen.</p>
    ${tip.items.map((item) => {
      const s = d.series.find((group) => group.id === item.id)
      const row = entry(s.last)
      return h`<div class="tipContract">
        ${btn('cancellation', h`${logo(row)}<span class="grow"><b>${row.shop}</b>
          <small>${periodName(s.period)} · ${euro(-row.cents)}</small></span>
          <b>${euro(item.annual)} im Jahr</b>${icon('bell', 16)}`, 'row', item.id)}
        ${pauseButton(item.key, row.shop)}
      </div>`
    })}
    <small>Jahreskosten dieser Zahlungen bei gleichbleibenden Beträgen. Die App kennt deine Nutzung nicht.</small>`
}

function leftover(tip) {
  return h`<div class="spread wrap"><b>${tip.category}</b><b class="plus">Mind. ${euro(tip.minimum)} übrig</b></div>
    <p>In den letzten drei abgeschlossenen Monaten bist du jedes Mal unter deinem Limit geblieben.
      Du kannst den Rest weiter frei auf dem Konto lassen oder künftig einem Sparziel zuweisen.</p>
    ${evidence(tip.rests, 'Beträge unter dem Limit')}
    <div class="tipActions">${btn('restRule', 'Restbudget einstellen', 'textbtn', tip.category)}
      ${btn('budgetHistory', 'Plan & Ist', 'textbtn', tip.category)}
      ${pauseButton(tip.key, tip.category)}</div>`
}

function tipName(key) {
  const kind = key.split(':', 1)[0]
  const target = key.slice(kind.length + 1)
  if (kind !== 'recurring') return labels[kind] + ' · ' + target
  const series = d.series.find((s) => s.id === target)
  const row = entry(series?.last || target)
  return row ? row.shop + ' · ' + euro(-row.cents) : labels.recurring
}

function pausedTips() {
  const paused = Object.entries(d.tipPauses).sort((a, b) => a[1].localeCompare(b[1]))
  if (!paused.length) return ''
  return h`<details id="pausedTips" ${!d.savingTips.length && h`open`}>
    <summary>Zurückgestellt (${paused.length})</summary>
    ${paused.map(([key, until]) => h`<div class="row">
      <span class="grow"><b>${tipName(key)}</b><small>Wieder prüfen ab ${long(until)}</small></span>
      ${btn('resumeTip', 'Pause beenden', 'textbtn', key, 'Pause beenden für ' + tipName(key))}
    </div>`)}
  </details>`
}

actions.savingTips = async () => {
  if (d.budgetPeriod.offset) await actions.today()
  const tips = d.savingTips
  const body = { trend, recurring, leftover }
  show('Sparvorschläge', h`<div id="savingTips" class="stack">
    ${pausedTips()}
    ${tips.length ? h`
      <small>Diese Vorschläge basieren auf deinen Buchungen. Dein Budget und deine Sparraten bleiben unverändert.</small>
      ${tips.map((tip) => h`<section class="savingTip">
        <small>${labels[tip.kind]}</small>${body[tip.kind](tip)}
      </section>`)}
      ${btn('toggleTips', d.tipsHidden ? 'Wieder in der Übersicht anzeigen' : 'Für diesen Zeitraum in der Übersicht ausblenden', 'textbtn')}`
    : empty(Object.keys(d.tipPauses).length ? 'Zurzeit gibt es keine weiteren Sparvorschläge.'
      : 'Aktuell gibt es keinen passenden Vorschlag. Talerhörnchen prüft regelmäßige Ausgaben und vergleicht bis zu vier abgeschlossene Budgetmonate.')}
  </div>`)
}

actions.pauseTip = (key) => {
  show('Vorschlag zurückstellen', h`<div id="tipPause" class="stack" data-tip="${key}">
    <b>${tipName(key)}</b>
    <p>Wann soll Talerhörnchen diesen Vorschlag wieder prüfen?</p>
    ${d.tipPauseOptions.map(({ months, until }) => btn('setTipPause',
      h`<span>${months} ${months === 1 ? 'Monat' : 'Monate'}</span><small>ab ${long(until)}</small>`,
      'secondary spread', until))}
    <small>Unter „Sparen → Sparvorschläge → Zurückgestellt“ kannst du die Pause jederzeit beenden.</small>
    ${btn('savingTips', 'Abbrechen', 'textbtn')}
  </div>`)
}

async function updatePause(fields, button) {
  await api('tip-pause', fields)
  await reload()
  render()
  if (!dialog.open || !button.isConnected) return
  await actions.savingTips()
  const paused = dialog.querySelector('#pausedTips')
  if (paused && fields.resume) paused.open = true
}

actions.setTipPause = (until, button) => updatePause({ id: button.closest('#tipPause').dataset.tip, until }, button)
actions.resumeTip = (id, button) => updatePause({ id, resume: true, previous: d.tipPauses[id] }, button)

actions.tipBookings = () => {
  const tip = d.savingTips.find((t) => t.kind === 'trend')
  const ids = new Set(tip.bookings)
  const rows = d.entries.flatMap(partsOf).filter((row) => ids.has(row.seq))
  actions.matches(rows, tip.category, h`<small>Einzelkäufe ohne markierte Sonderausgaben und regelmäßige Zahlungen.</small>
    ${btn('savingTips', 'Zurück zu den Sparvorschlägen', 'textbtn')}`)
}

actions.toggleTips = () => save('saving-tips', { hide: !d.tipsHidden, start: d.activePeriod.start },
  d.tipsHidden ? 'Sparvorschläge wieder eingeblendet' : 'Weiter unter „Sparen“ erreichbar')
