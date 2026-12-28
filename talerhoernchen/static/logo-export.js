import { h, icon, check, submit, form, download, show, dialog, alphabetical } from './core.js'

// Allow short store and street numbers, but screen out common payment details.
function publicName(value) {
  return (
    value.length <= 100 &&
    /\p{L}/u.test(value) &&
    /^[\p{L}\p{M}\d &.'’()+,?/-]+$/u.test(value) &&
    !/\d[.,/-]\d|\b(?:unbekannt|iban|bic|eur|usd|chf|konto|karte|zahlung|lastschrift)\b/i.test(value) &&
    value.replace(/\D/g, '').length <= 4
  )
}

const reference = /\b(?:GIR|IBAN|BIC|EREF|MREF|KREF|REF|Referenz|Kundennummer|Bestellnummer|Terminal|TID)\b/i

function merchantName(value, purpose) {
  // With no counterparty, FinTS copies the purpose and CSV copies its first 160
  // characters. Check before shortening anything, including terminal suffixes.
  if (!value || value === purpose || (value.length >= 160 && purpose.startsWith(value))) return ''
  const name = value.split(reference, 1)[0].trim()
    .replace(/ +/g, ' ')
    .replace(/\/\d{5,}$/, '')
    .replace(/ \d{1,4}-\d{1,4}$/, '')
    .trim()
  return publicName(name) ? name : ''
}

function suggestions(groups) {
  const items = new Map()
  for (const { rows } of groups) {
    const names = new Set()
    for (const { cents, shop, detectedShop, name, purpose } of rows) {
      if (cents >= 0) continue
      // A local rule can group different payees. Keep the actual seller behind
      // a payment service, never its raw statement descriptor.
      const processor = /\b(?:pay ?pal|klarna)\b|^PP\s*\*/i.test(name)
      for (const value of [shop, detectedShop, processor ? '' : name]) {
        const candidate = merchantName(value, purpose)
        if (candidate) names.add(candidate)
      }
    }
    const [main, ...aliases] = names
    if (!main) continue
    if (!items.has(main)) items.set(main, new Set())
    for (const alias of aliases) items.get(main).add(alias)
  }
  return alphabetical(items.keys()).map((name) => ({ name, aliases: items.get(name) }))
}

function suggestion({ name, aliases }) {
  return h`<div class="logoSuggestion">
    ${check('payee', name)}
    ${alphabetical(aliases).map((alias) => h`<div class="line"><small class="grow">Auch als <b>${alias}</b></small>
      <button class="square" type="button" value="${alias}" aria-label="Schreibweise ${alias} entfernen">${icon('x', 16)}</button>
    </div>`)}
    <label class="field" hidden>Marke, Ort oder Domain (optional)
      <input type="text" maxlength="100" placeholder="z. B. EDEKA, edeka.de">
    </label>
  </div>`
}

function exportText(items, rows) {
  const blocks = []
  for (const [i, row] of rows.entries()) {
    if (!row.querySelector('[name=payee]').checked) continue
    const { name, aliases } = items[i]
    const input = row.querySelector('[type=text]')
    const hint = input.value.trim()
    if (hint && (!publicName(hint) || reference.test(hint) || /[/?]/.test(hint))) {
      input.focus()
      throw Error('Bitte nur Marke, Ort oder Domain wie edeka.de eingeben. Lass Zahlungsdaten und Links weg.')
    }
    const lines = [name]
    for (const alias of alphabetical(aliases)) lines.push('  Auch als · ' + alias)
    if (hint) lines.push('  Marke, Ort oder Domain · ' + hint)
    blocks.push(lines.join('\n'))
  }
  return blocks.join('\n\n')
}

export function exportPayees(groups) {
  const items = suggestions(groups)
  if (!items.length) {
    show('Empfänger exportieren', h`<p>Keine passenden Empfänger. Nur Ausgaben mit erkennbarem Händlernamen kommen für den Export infrage.</p>`)
    return
  }
  show(
    'Empfänger exportieren',
    h`<form id="payeeExport" class="stack" autocomplete="off" spellcheck="false">
      <p>Für welche Händler wünschst du dir ein Logo? Prüfe alle Schreibweisen und lass private Angaben weg.</p>
      <div>
        <div class="spread">${check('all', 'Alle auswählen')}<small><output></output></small></div>
        <div class="payeeList">${items.map(suggestion)}</div>
      </div>
      <small>Die Datei enthält nur die gewählten Namen und deine Ergänzungen. Die App verschickt nichts.</small>
      ${submit('TXT herunterladen', 'file-down')}
      <small>Du kannst die geprüfte Datei an ein
        <a href="https://github.com/Dntouch/talerhoernchen/issues/new" target="_blank" rel="noopener noreferrer">neues GitHub-Issue${icon('arrow-up-right', 15)}</a>
        anhängen. <b>Issue und Anhang sind öffentlich.</b></small>
    </form>`,
  )
  const f = form('payeeExport', () => {
    const text = exportText(items, rows)
    if (!text) return
    const file = new Blob([text + '\n'], { type: 'text/plain;charset=utf-8' })
    download(file, 'Talerhoernchen-Logowuensche.txt')
    f.querySelector('a').scrollIntoView({ block: 'nearest' })
  })
  const rows = [...f.querySelectorAll('.logoSuggestion')]
  const all = f.elements.all
  f.oninput = () => dialog.querySelector('.error')?.remove()
  for (const [i, row] of rows.entries()) {
    row.querySelectorAll('button').forEach((button) => {
      button.onclick = () => {
        items[i].aliases.delete(button.value)
        button.parentElement.remove()
      }
    })
  }
  function update(event) {
    let count = 0
    for (const row of rows) {
      const box = row.querySelector('[name=payee]')
      if (event?.target === all) box.checked = all.checked
      row.querySelector('.field').hidden = !box.checked
      if (box.checked) count++
    }
    all.checked = count === rows.length
    all.indeterminate = count > 0 && !all.checked
    f.querySelector('output').textContent = count + ' von ' + rows.length
    f.querySelector('[type=submit]').disabled = !count
  }
  f.onchange = update
  update()
}
