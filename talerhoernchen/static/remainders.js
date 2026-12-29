import {
  $, actions, alphabetical, btn, cash, cents, close, d, euro, field, form, glyph, h, icon,
  inputAmount, long, namedOptions, note, select, show, submit, toast, ui,
} from './core.js'
import { changeBudgetItem } from './overview.js'

const categories = () => alphabetical(Object.keys(d.plan.limits))
const goals = () => d.goals.filter((g) => !g.account)
const ruleFor = (key) => d.remainder.rules[key] || { mode: 'free' }
const label = (key) => {
  const { mode, target } = ruleFor(key)
  if (mode === 'carry') return 'In dieser Kategorie behalten'
  if (mode === 'other') return 'Weiter an ' + target
  if (mode === 'save') return 'Sparen für ' + goals().find((g) => g.id === target)?.name
  return 'Frei auf dem Konto lassen'
}

export function remainingButton(key = '') {
  if (ui.setup || ui.sub === 'suggest' || d.budgetPeriod.offset || !d.remainder || !categories().length) return ''
  if (key && !categories().includes(key)) return ''
  return btn(key ? 'restRule' : 'restBudget', h`${icon('wallet', 17)} Restbudget`, 'textbtn', key)
}

export function adjustment(key) {
  const delta = d.remainder?.delta[key]
  const carry = d.remainder?.carry[key] || 0
  if (!delta && !carry) return ''
  return h`<small>${carry > 0 && euro(carry) + ' Übertrag'}${carry > 0 && delta !== carry && ' · '}${delta !== carry && (delta > carry ? '+' : '') + euro(delta - carry) + ' verschoben'} · ${euro(d.budgetLimits[key])} im Zeitraum</small>`
}

async function apply(action, fields, message) {
  await changeBudgetItem(action, { ...fields, start: d.budgetPeriod.start })
  close()
  toast(message)
  actions.restBudget()
}

actions.restBudget = () => {
  const { available, shifts } = d.remainder
  const keys = categories()
  show('Restbudget', h`<div class="stack">
    <small>Wähle für jede Kategorie, was mit dem Rest passiert. Offene Zahlungen sind schon abgezogen.</small>
    <div>${keys.map((key) => btn('restRule', h`
      ${glyph(key)}<span class="grow"><b>${key}</b><small>${label(key)}</small>${adjustment(key)}</span>
      <b>${euro(available[key])}</b>${icon('chevron-right', 16)}`, 'row', key))}</div>
    ${keys.length > 1 && btn('shiftBudget', h`${icon('arrow-left-right')} Budget verschieben`, 'secondary full')}
    ${shifts.length > 0 && h`<div><b>Nur in diesem Zeitraum</b>${shifts.map((item) => h`
      <div class="row"><span class="grow">${item.source} → ${item.target}<small>${long(item.date)} · ${euro(item.amount)}</small></span>
      ${btn('undoShift', 'Rückgängig', 'textbtn', item.id)}</div>`)}</div>`}
    ${note('Das Geld bleibt auf dem Konto. Talerhörnchen führt keine Überweisung aus.')}
  </div>`)
}
actions.undoShift = (id) => apply('undo-shift', { id }, 'Verschiebung zurückgenommen')

actions.restRule = (key) => {
  const rule = ruleFor(key)
  const choices = [
    ['free', 'Frei auf dem Konto lassen'],
    ['carry', 'In diese Kategorie übertragen'],
    ...(categories().length > 1 ? [['other', 'In eine andere Kategorie übertragen']] : []),
    ['save', 'Automatisch sparen'],
  ]
  show(key, h`<form id="restRule" class="stack">
    <div class="costSummary spread wrap">Aktuell übrig<strong>${euro(d.remainder.available[key])}</strong></div>
    ${select('mode', 'Am Ende jedes Budgetzeitraums', choices, rule.mode)}
    <div id="restOptions"></div>
    <small id="restHint"></small>
    ${submit('Regel speichern')}
    ${btn('restBudget', 'Alle Kategorien', 'textbtn')}
  </form>`)
  const f = form('restRule', (v) => apply('remainder', {
    source: key, mode: v.mode, target: v.target || '', newPlan: v.newPlan?.trim(),
  }, 'Regel gespeichert'))
  function options() {
    const mode = f.elements.mode.value
    $('#restOptions').hidden = !['save', 'other'].includes(mode)
    $('#restOptions').innerHTML = mode === 'save'
      ? h`${select('target', 'Virtuell zurücklegen für', [...namedOptions(goals()), ['', 'Neuen Spartopf anlegen']], rule.target)}
        <div id="newPot">${field('newPlan', 'Name des Spartopfs', '', 'text', h`required maxlength="80" placeholder="z. B. Urlaub"`)}</div>`
      : mode === 'other' ? select('target', 'Zielkategorie', categories().filter((k) => k !== key), rule.target) : ''
    $('#restHint').textContent = {
      free: 'Übriges Geld bleibt frei verfügbar. Das nächste Budget startet mit dem normalen Betrag.',
      carry: 'Der positive Rest erhöht dein Budget im nächsten Zeitraum. Dein Grundbetrag bleibt gleich.',
      other: 'Der positive Rest erhöht im nächsten Zeitraum das Budget der Zielkategorie.',
      save: 'Der Rest wird zusätzlich zur Sparrate reserviert. Wenn das Ziel voll ist, bleibt der Überschuss frei. Ein neuer Spartopf hat keine feste Rate.',
    }[mode]
    if (mode === 'save') {
      const update = () => {
        $('#newPot').hidden = f.elements.newPlan.disabled = !!f.elements.target.value
      }
      f.elements.target.onchange = update
      update()
    }
  }
  f.elements.mode.onchange = options
  options()
}

actions.shiftBudget = () => {
  const keys = categories()
  const free = d.remainder.available
  show('Budget verschieben', h`<form id="shiftBudget" class="stack">
    ${select('source', 'Von', keys, keys.find((k) => free[k] > 0))}
    <div id="shiftTarget"></div>
    ${cash('amount', 'Betrag in €', null)}
    <div class="costSummary" id="shiftPreview" role="status"></div>
    <small>Gilt nur für diesen Zeitraum. Deine Grundbeträge bleiben gleich.</small>
    ${submit('Jetzt verschieben')}
  </form>`)
  const f = form('shiftBudget', (v) => apply('shift-budget', {
    source: v.source, target: v.target, amount: cents(v.amount),
  }, 'Budget verschoben'))
  const update = () => {
    const { source, target, amount } = f.elements
    const n = inputAmount(amount) || 0
    const left = (k) => d.budgetLimits[k] - (d.spending[k] || 0)
    $('#shiftPreview').innerHTML = h`<small>Verschiebbar · ${euro(free[source.value])}</small>
      ${[source.value, target.value].map((k, i) => h`<div class="spread wrap"><span>${k}</span><b>${euro(left(k))} → ${euro(left(k) + (i ? n : -n))}</b></div>`)}`
    amount.setCustomValidity(n > free[source.value] ? 'Dafür ist zu wenig Budget frei.' : n <= 0 ? 'Bitte einen positiven Betrag angeben.' : '')
  }
  f.elements.source.onchange = () => {
    const choices = keys.filter((k) => k !== f.elements.source.value)
    $('#shiftTarget').innerHTML = select('target', 'Nach', choices, choices.find((k) => d.spending[k] > d.budgetLimits[k]))
    update()
  }
  f.elements.source.onchange()
  f.oninput = update
}
