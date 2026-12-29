import {
  $, actions, btn, cash, cashValue, categoryOptions, cents, d, entry, euro, form, h,
  ib, inputAmount, save, select, show, submit, sum,
} from './core.js'

export const partsOf = (r) => r.parts
  ? r.parts.map((part) => ({ ...r, ...part, parts: undefined, split: true })) : [r]

actions.splitExpense = (id) => {
  const item = entry(id)
  const choices = categoryOptions().filter((v) => !['Umbuchung', 'Einkommen'].includes(v))
  const total = -item.cents
  show('Buchung aufteilen', h`<form id="splitExpense" class="stack">
    <div class="spread wrap"><b>${item.shop}</b><strong>${euro(total)}</strong></div>
    <div id="parts"></div>
    <div class="spread wrap">${btn('addPart', '+ Teilbetrag', 'textbtn')}<b id="partSum" aria-live="polite"></b></div>
    ${submit('Aufteilung speichern')}
    ${item.parts && btn('removeSplit', 'Aufteilung aufheben', 'textbtn', id)}
  </form>`)
  const rows = () => [...$('#parts').children]
  const amount = (line) => inputAmount(line.querySelector('input')) || 0
  const f = form('splitExpense', () => save('split', {
    id, parts: rows().map((line) => ({
      category: line.querySelector('select').value, amount: cents(line.querySelector('input').value),
    })),
  }, 'Buchung aufgeteilt'))
  const update = () => {
    const list = rows()
    const rest = total - sum(list, amount)
    $('#partSum').textContent = rest < 0 ? euro(-rest) + ' zu viel' : 'Offen · ' + euro(rest)
    $('#partSum').classList.toggle('negative', rest < 0)
    f.querySelector('[type=submit]').disabled = !!rest || list.some((line) => amount(line) <= 0)
    for (const line of list) {
      line.querySelector('.square').disabled = list.length <= 2
      line.querySelector('.textbtn').hidden = rest <= 0
    }
    f.querySelector('[data-act=addPart]').disabled = list.length >= 30
  }
  const add = (category, amount) => {
    const line = document.createElement('div')
    line.className = 'partLine'
    line.innerHTML = h`${select('part', 'Kategorie', choices, category)}
      ${cash('amount', 'Betrag in €', amount)}
      ${ib('dropPart', 'x', 'Teilbetrag entfernen')}
      ${btn('fillPart', 'Rest einsetzen', 'textbtn')}`
    $('#parts').append(line)
    update()
  }
  actions.addPart = () => add(null, null)
  actions.dropPart = (_, button) => { button.parentElement.remove(); update() }
  actions.fillPart = (_, button) => {
    const line = button.parentElement
    line.querySelector('input').value = cashValue(total - sum(rows().filter((r) => r !== line), amount))
    update()
  }
  for (const part of item.parts || [{category: item.category}, {}]) add(part.category, part.cents ? -part.cents : null)
  f.oninput = update
}
actions.removeSplit = (id) => save('split', { id, parts: [] }, 'Aufteilung aufgehoben')
