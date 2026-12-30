import {
  $,
  h,
  actions,
  d,
  info,
  bankOptions,
  ui,
  dialog,
  show,
  form,
  select,
  alphabetical,
  field,
  cash,
  roles,
  loanNote,
  submit,
  btn,
  icon,
  logo,
  note,
  notePreview,
  api,
  close,
  reload,
  render,
  go,
  cents,
  inputAmount,
  euro,
  long,
  current,
  monthMove,
} from './core.js'
import { announceBookings } from './watches.js'
import { previewCheck } from './reconciliation.js'

export const csvStatus = (
  a,
) => h`<small>Letzter CSV-Import am ${long(a.csv.imported.slice(0, 10))} · ${a.csv.added} neu</small>
  <small>Saldo${a.asof ? ' vom ' + long(a.asof) : ' ohne Stichtag'} · ${euro(a.balance)}</small>`

actions.csv = (target = '') => {
  const selected = d.accounts.find((a) => a.id === target)
  if (info.demo) {
    show(
      'CSV importieren',
      h`<div class="stack">
      ${note('Echte Umsätze gehören in deinen persönlichen Tresor. Der Import ist in der geteilten Demo gesperrt.')}
      <p>Schalte in Home Assistant den Demomodus aus. Starte die App neu und öffne den Tresor. Lokal kannst du den Startmodus --offline verwenden.</p>
      ${btn('close', 'Verstanden', 'primary')}</div>`,
    )
    return
  }
  show(
    'CSV importieren',
    h`<form id="csvFile" class="stack" autocomplete="off">
    ${
      selected?.csv
        ? h`<div><b>${selected.name}</b>${csvStatus(selected)}
      <small>Letzte Datei mit Buchungen vom ${long(selected.csv.first)} bis ${long(selected.csv.last)}</small></div>
      ${note('Der neue Zeitraum darf sich mit dem letzten überschneiden. Bereits erfasste Buchungen werden übersprungen.')}`
        : h`<p>Wähle die Umsatzliste eines Giro-, Tagesgeld- oder Kreditkontos aus dem Webbanking deiner Bank.</p>`
    }
    ${select('bank', 'Bank der Umsatzliste', bankOptions(), selected?.bank || 'dkb')}
    <label class="field">CSV-Datei
      <input type="file" name="file" required accept=".csv,text/csv">
      <small>Bis 4 MiB und 10.000 Umsätze · ein Konto pro Datei</small>
    </label>
    ${
      d.accounts.length > 0 &&
      select(
        'target',
        'Zielkonto',
        [
          ['', 'Automatisch anhand der IBAN'],
          ...alphabetical(d.accounts.map((a) => [a.id, a.name + (a.iban ? ' · ' + a.iban.slice(-4) : '')])),
          ['new', 'Neues Konto'],
        ],
        target,
      )
    }
    ${note('Die Prüfung erfolgt lokal. Erst nach deiner Bestätigung werden die Umsätze verschlüsselt im Tresor gespeichert.')}
    ${submit('Vorschau anzeigen', 'eye')}
  </form>`,
  )
  const formEl = form('csvFile', async (v, f) => {
    if (!v.file.size || v.file.size > 4 * 1024 * 1024)
      throw Error('Bitte eine CSV-Datei mit höchstens 4 MiB wählen.')
    const result = await api('csv-preview', v.file, v.target || '', v.bank)
    if (!dialog.open || !f.isConnected) {
      await api('csv-cancel', { token: result.token }).catch(() => {})
      return
    }
    preview(result)
  })
  const targetField = formEl.elements.namedItem('target')
  if (targetField)
    targetField.onchange = () => {
      const account = d.accounts.find((a) => a.id === targetField.value)
      if (account?.bank || account?.csv || account?.iban) formEl.elements.bank.value = account.bank || 'dkb'
    }
}

function preview(p) {
  const modes = []
  if (p.existing) modes.push(['keep', 'Bisherigen Saldo behalten · ' + euro(p.previous)])
  if (p.fileBalanceOk) modes.push(['file', 'Saldo aus CSV · ' + euro(p.balance)])
  modes.push(['manual', 'Aktuellen Saldo eingeben'])
  const canSave = p.added + p.duplicates > 0
  show(
    p.bank + ' · Import prüfen',
    h`<form id="csvReview" class="stack" autocomplete="off">
    <div class="csvSummary">
      <div class="spread"><b>${p.existing ? p.account : 'Neues Konto'}</b><span>${p.suffix ? 'IBAN ·· ' + p.suffix : 'Ohne IBAN'}</span></div>
      ${p.first && h`<small>${long(p.first)} bis ${long(p.last)}</small>`}
      <div class="csvCounts">${[
        [p.added, 'Neu'],
        [p.duplicates, 'Schon erfasst'],
        [p.pending, 'Vorgemerkt'],
      ].map(([n, txt]) => h`<div><b>${n}</b><small>${txt}</small></div>`)}</div>
      ${p.added > 0 && h`<div class="spread wrap"><span>Eingänge <b>${euro(p.incoming)}</b></span><span>Ausgänge <b>${euro(p.outgoing)}</b></span></div>`}
    </div>
    ${p.last && p.last.slice(0, 7) < monthMove(current(), -1) && note('Die letzte Buchung in dieser Datei ist vom ' + long(p.last) + '. Prüfe, ob der Export den gewünschten Zeitraum abdeckt.', 'amber')}
    ${!p.suffix && note('Die Datei enthält keine vollständige Konto-IBAN. Prüfe bitte das Zielkonto.', 'amber')}
    ${p.linkIban && note('Beim Import wird dieses Kreditkonto mit der IBAN ·· ' + p.suffix + ' verbunden. Prüfe das Konto und mögliche Überschneidungen mit manuellen Buchungen. Danach werden neue Umsätze importiert.', 'amber')}
    ${p.added === 0 && note(canSave ? 'Alle gebuchten Umsätze sind bereits vorhanden.' : 'Es gibt keine gebuchten Umsätze. Vorgemerkte Zahlungen werden ausgelassen.')}
    ${
      canSave &&
      !p.existing &&
      h`<div class="csvTarget">
      ${field('name', 'Kontoname', p.account, 'text', h`required maxlength="80"`)}
      ${select('role', 'Verwendung', roles, p.role)}
    </div>`
    }
    ${
      canSave &&
      h`<div class="stack">
      <div id="loanHint" hidden>${note('Eine offene Restschuld hat im Kontosaldo ein Minuszeichen. ' + loanNote)}</div>
      ${select(
        'mode',
        'Kontostand nach dem Import',
        modes,
        p.fileBalanceOk && p.suffix && p.asof && p.previousDate && p.asof > p.previousDate ? 'file' : '',
      )}
      ${p.existing && h`<small>Bisheriger Saldo${p.previousDate ? ' vom ' + long(p.previousDate) : ''} · ${euro(p.previous)}</small>`}
      ${p.balance !== null && h`<small>CSV-Saldo${p.asof ? ' vom ' + long(p.asof) : ' ohne Stichtag'} · ${euro(p.balance)}${!p.fileBalanceOk ? ' · Datum passt nicht zum aktuellen Stand.' : ''}</small>`}
      <div id="csvBalance">${cash('balance', 'Aktueller gebuchter Saldo in €', null, true)}</div>
      <small>Die Umsatzsumme wird dem Saldo nicht noch einmal hinzugerechnet.</small>
    </div>`
    }
    ${
      p.sample.length > 0 &&
      h`<details class="csvRows"><summary>Neue Buchungen ansehen (${p.sample.length} von ${p.added})</summary>
      ${p.sample.map((r) => h`<div class="row">${logo(r)}<span class="grow"><b>${r.shop}</b><small>${long(r.date)} · ${r.category || 'Zu prüfen'}</small>${notePreview(r.note)}</span><b>${euro(r.cents)}</b></div>`)}
    </details>`
    }
    ${canSave && h`<div id="csvCheck" aria-live="polite"></div>`}
    <div class="csvButtons">
      ${btn('close', 'Abbrechen', 'secondary')}
      ${canSave && submit(p.added === 1 ? '1 Buchung importieren' : p.added + ' Buchungen importieren', 'file-up')}
    </div>
  </form>`,
    true,
  )
  let done = false
  dialog.addEventListener(
    'close',
    () => {
      if (!done && d) api('csv-cancel', { token: p.token }).catch(() => {})
    },
    { once: true },
  )
  const f = form('csvReview', async (v) => {
    if (!canSave || (!p.added && v.mode === 'keep' && !p.linkIban)) return close()
    const result = await api('csv-import', {
      token: p.token,
      month: ui.month,
      budgetOffset: ui.budgetOffset,
      name: v.name,
      role: v.role,
      mode: v.mode,
      balance: v.mode === 'manual' ? cents(v.balance) : undefined,
    })
    done = true
    close()
    actions.resetEntries('all')
    const previous = d.sequence
    await reload(result.state)
    if (ui.setup) {
      ui.setup = 3
      render()
    } else go('entries')
    announceBookings(
      previous,
      result.count === 0
        ? 'Saldo aktualisiert'
        : result.count === 1
          ? '1 Buchung importiert'
          : result.count + ' Buchungen importiert',
    )
  })
  if (!canSave) return
  const submitLabel = f.querySelector('[type=submit]').lastChild
  const normal = submitLabel.textContent
  const toggle = () => {
    const mode = f.elements.mode.value
    $('#loanHint').hidden = (f.elements.role?.value || p.role) !== 'loan'
    $('#csvBalance').hidden = f.elements.balance.disabled = mode !== 'manual'
    const { body, warn } = previewCheck(p.checks[mode], mode, inputAmount(f.elements.balance))
    $('#csvCheck').innerHTML = body
    submitLabel.textContent = !p.added && mode === 'keep' ? (p.linkIban ? 'IBAN verbinden' : 'Fertig')
      : warn ? 'Trotzdem übernehmen' : p.added ? normal : 'Nur Saldo aktualisieren'
  }
  f.elements.mode.onchange = toggle
  if (f.elements.role) f.elements.role.onchange = toggle
  f.elements.balance.oninput = toggle
  toggle()
}
