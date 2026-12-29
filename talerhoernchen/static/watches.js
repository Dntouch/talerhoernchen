import { dueReminders, reminderBanner } from './cancellations.js'
import {
  h,
  actions,
  d,
  ui,
  icon,
  logo,
  btn,
  ib,
  check,
  checked,
  field,
  note,
  entry,
  long,
  euro,
  show,
  confirmAction,
  save,
  toast,
} from './core.js'

const labels = {
  name: 'Zahlungspartner',
  shop: 'Händlergruppe',
  peer: 'Gegenkonto',
  purpose: 'Verwendungszweck enthält',
}
const reason = (item) => labels[item.kind] + ' · ' + item.value
const matching = (row) => d.watches.filter((w) => row.watchIds?.includes(w.id))
const openAlerts = () => d.entries.filter((r) => r.watchAlert)
const countText = (n) => (n === 1 ? '1 offene Warnung' : n + ' offene Warnungen')

export function watchBell() {
  const alerts = openAlerts().length
  const reminders = dueReminders().length
  const count = alerts + reminders
  return btn(
    'watches',
    h`${icon('bell')}${count > 0 && h`<span>${count > 99 ? '99+' : count}</span>`}`,
    'square watchBell',
    '',
    reminders ? 'Umsatzwarnungen und Kündigungsfristen · ' + count : 'Umsatzwarnungen' + (alerts ? ' · ' + countText(alerts) : ''),
  )
}

export function watchBanner() {
  const count = openAlerts().length
  return (
    count > 0 &&
    btn(
      'watches',
      h`${icon('triangle-alert')}<span class="grow">${count === 1 ? '1 offene Umsatzwarnung' : count + ' offene Umsatzwarnungen'}</span>${icon('chevron-right', 17)}`,
      'watchBanner full',
    )
  )
}

export function watchMark(row) {
  if (!row.watchIds && !row.watchAlert) return ''
  const text = row.watchAlert ? 'Offene Warnung' : 'Warnung aktiv'
  return h`<span role="img" aria-label="${text}" title="${text}" class="${row.watchAlert ? 'negative' : 'plus'}">${icon(row.watchAlert ? 'triangle-alert' : 'bell', 16)}</span> `
}

export function watchFields(row) {
  const active = matching(row)
  function choice(kind, value, watch) {
    return h`<label class="checkbox"><input type="checkbox" data-watch="${kind}" value="${watch?.id}" ${checked(watch)}>
      <span class="grow">${labels[kind]}<small>${value}</small></span></label>`
  }
  return h`${
    row.watchAlert &&
    h`<div class="watchReview">
      <b>${icon('triangle-alert', 17)} Umsatzwarnung</b>
      <small>${reason(row.watchAlert)}</small>
      ${check('reviewAlert', 'Als geprüft markieren')}
    </div>`
  }
    <details class="watchFields">
      <summary>${icon('bell', 17)} ${active.length ? 'Umsatzwarnung bearbeiten' : 'Bei neuen Umsätzen warnen'}</summary>
      <p>Für Ein- und Ausgänge auf allen Konten. Es reicht, wenn eine Angabe passt.</p>
      ${['name', 'shop', 'peer'].map(
        (kind) =>
          row[kind] &&
          choice(
            kind,
            row[kind],
            active.find((w) => w.kind === kind),
          ),
      )}
      ${active.filter((w) => w.kind === 'purpose').map((w) => choice('purpose', w.value, w))}
      ${
        row.purpose &&
        h`${field('watchPurpose', 'Text aus dem Verwendungszweck', '', 'text', h`maxlength="200" placeholder="Optional, z. B. Vertragsnummer"`)}
        <small>Für einen einzelnen Händler bei PayPal oder Klarna gib nur seinen Namen aus dem Verwendungszweck ein.</small>`
      }
    </details>`
}

export function watchChanges(form) {
  const add = [],
    remove = []
  for (const box of form.querySelectorAll('[data-watch]')) {
    if (box.checked === box.defaultChecked) continue
    if (box.checked) add.push(box.dataset.watch)
    else remove.push(box.value)
  }
  const purpose = form.elements.watchPurpose?.value.trim()
  if (purpose) add.push('purpose')
  if (add.length || remove.length) return { add, remove, purpose }
}

export function shopWatch(row) {
  const watch = matching(row).find((w) => w.kind === 'shop')
  return watch
    ? btn('removeWatch', h`${icon('bell', 17)} Warnung beenden`, 'secondary full', watch.id)
    : btn('watchShop', h`${icon('bell', 17)} Bei neuen Umsätzen warnen`, 'secondary full', row.id)
}
actions.watchShop = (id) =>
  confirmAction(
    'Bei neuen Ein- und Ausgängen der Händlergruppe „' + entry(id).shop + '“ auf allen Konten warnen?',
    () => save('edit', { id, watch: { add: ['shop'] } }, 'Warnung aktiviert'),
  )
actions.removeWatch = (id) =>
  confirmAction(
    '„' +
      reason(d.watches.find((w) => w.id === id)) +
      '“ von der Liste entfernen? Offene Warnungen bleiben erhalten.',
    () => save('delete-watch', { id }, 'Markierung entfernt'),
  )

function alertRow(row) {
  const account = d.accounts.find((a) => a.id === row.account)
  return h`<div class="watchHit">
    ${btn(
      'bookingEdit',
      h`${logo(row)}<span class="grow"><b>${row.shop}</b>
        <small>${long(row.date)} · ${account.name}</small>
        <small>${reason(row.watchAlert)}</small></span>
        <b>${euro(row.cents)}</b>${icon('chevron-right', 16)}`,
      'row',
      row.id,
    )}
    ${btn('reviewAlert', h`${icon('check', 16)} Als geprüft markieren`, 'textbtn', row.id)}
  </div>`
}
function showWatches(newCount = 0, message = '') {
  const alerts = openAlerts().sort((a, b) => b.seq - a.seq)
  const recent = alerts.slice(0, 20)
  const title = newCount
    ? newCount === 1
      ? '1 neuer Treffer'
      : newCount + ' neue Treffer'
    : countText(alerts.length)
  show(
    dueReminders().length ? 'Warnungen & Fristen' : 'Umsatzwarnungen',
    h`<div class="stack">
      ${reminderBanner()}
      ${
        alerts.length > 0 &&
        h`<section>
        <div class="watchBanner" role="alert">${icon('triangle-alert')}
          <span><b>${title}</b>${message && h`<small>${message}</small>`}</span>
        </div>
        ${recent.slice(0, newCount).map(alertRow)}
        ${newCount > 0 && newCount < recent.length && h`<h3 class="smalltitle">Frühere Warnungen</h3>`}
        ${recent.slice(newCount).map(alertRow)}
        ${alerts.length > 20 && !ui.setup && btn('showEntries', 'Alle ' + alerts.length + ' Warnungen ansehen', 'secondary full', 'alerts')}
        ${alerts.length > 1 && btn('reviewAll', 'Alle ' + alerts.length + ' als geprüft markieren', 'secondary full', d.sequence)}
      </section>`
      }
      ${!alerts.length && h`<div class="callout">${icon('circle-check', 18)} Keine offenen Umsatzwarnungen</div>`}
      <section>
        <h3>Beobachtungsliste</h3>
        ${d.watches.map(
          (w) => h`<div class="row">
          <span class="grow"><b>${w.value}</b><small>${labels[w.kind]}</small></span>
          ${ib('removeWatch', 'trash-2', 'Markierung entfernen für ' + w.value, w.id)}
        </div>`,
        )}
        ${!d.watches.length && h`<p>Öffne eine Buchung und wähle „Bei neuen Umsätzen warnen“.</p>`}
        ${note('Talerhörnchen prüft neue Buchungen beim CSV-Import und bei manueller Eingabe. Warnungen erscheinen nur hier in der App.')}
      </section>
      ${btn('close', 'Schließen', 'primary')}
    </div>`,
    true,
  )
}
actions.watches = () => showWatches()
actions.reviewAlert = async (id) => {
  await save('edit', { id, reviewAlert: true }, '')
  if (openAlerts().length) showWatches()
  else toast('Als geprüft markiert')
}
actions.reviewAll = (seq) =>
  confirmAction('Alle offenen Warnungen als geprüft markieren? Deine Markierungen bleiben aktiv.', () =>
    save('review-alerts', { through: Number(seq) }, 'Warnungen als geprüft markiert'),
  )

export function announceBookings(previousSequence, message) {
  const count = openAlerts().filter((r) => r.seq > previousSequence).length
  if (count) showWatches(count, message)
  else toast(message)
}
