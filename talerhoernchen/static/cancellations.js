import {
  $, actions, api, btn, confirmAction, d, dialog, download, entry, euro, field, form, h, icon,
  info, logo, long, note, periodName, reload, render, save, show, submit,
} from './core.js'
import { calendarControls, calendarSent } from './calendar-webhook.js'

const series = (id) => d.series.find((s) => s.id === id)
const active = (s) => s.cancellation && s.cancellation.remindOn <= d.today
export const dueReminders = () => d.series.filter(active)
  .sort((a, b) => a.cancellation.deadline.localeCompare(b.cancellation.deadline))

function timing({ deadline, daysLeft }, withDate = true) {
  if (daysLeft < 0) return 'Frist verstrichen' + (withDate ? ' am ' + long(deadline) : '')
  if (daysLeft === 0) return 'Frist endet heute'
  if (daysLeft === 1) return 'Frist endet morgen'
  return 'Noch ' + daysLeft + ' Tage' + (withDate ? ' · bis ' + long(deadline) : '')
}

function contract(s) {
  const row = entry(s.last)
  const account = d.accounts.find((item) => item.id === row.account)
  return h`<div class="row">${logo(row)}<span class="grow"><b>${row.shop}</b>
    <small>${periodName(s.period)} · ${account.name}</small>
    ${row.purpose && h`<small class="costChangePurpose">${row.purpose}</small>`}</span><b>${euro(-row.cents)}</b></div>`
}

export function reminderButton(s) {
  if (s.cancellation === undefined) return ''
  const text = s.cancellation ? 'Kündigungsfrist · ' + long(s.cancellation.deadline) : 'Kündigungserinnerung'
  return btn('cancellation', h`${icon('bell', 16)} ${text}`, active(s) ? 'pill orange' : 'textbtn', s.id)
}

export function reminderBanner() {
  const due = dueReminders()
  if (!due.length) return ''
  const first = due[0]
  const title = due.length === 1 ? 'Kündigungsfrist prüfen' : due.length + ' Kündigungsfristen prüfen'
  return btn('dueReminders', h`${icon('calendar-clock')}
      <span class="grow"><b>${title}</b><small>${entry(first.last).shop} · ${timing(first.cancellation)}</small></span>
      ${icon('chevron-right', 17)}`, 'deadlineBanner alert full')
}

actions.dueReminders = () => {
  const due = dueReminders()
  if (due.length === 1) return actions.cancellation(due[0].id)
  show('Kündigungsfristen', h`<div>${due.map((s) => {
    const row = entry(s.last)
    return btn('cancellation', h`${logo(row)}<span class="grow"><b>${row.shop}</b>
      <small>${timing(s.cancellation)}</small></span>${icon('chevron-right', 16)}`, 'row', s.id)
  })}</div>`)
}

function reference(s) {
  const r = s.cancellation
  return { id: s.id, last: s.last, previous: r && { deadline: r.deadline, leadDays: r.leadDays } }
}

actions.cancellation = (id) => {
  const s = series(id)
  const r = s.cancellation
  if (!r) return actions.editCancellation(id)
  const copy = s.calendarCopy
  show('Kündigungserinnerung', h`<div class="stack">
    ${contract(s)}
    <div class="alert deadlineInfo"><div class="spread wrap"><b>Kündigen bis</b><strong>${long(r.deadline)}</strong></div>
      <small>${active(s) ? timing(r, false) : 'Erinnerung ab ' + long(r.remindOn)}</small></div>
    <small>${r.daysLeft < 0 ? 'Prüfe den nächsten möglichen Termin bei deinem Anbieter.' :
      'Wenn du kündigen möchtest, wende dich direkt an den Anbieter.'} Talerhörnchen verschickt keine Kündigung.</small>
    ${btn('editCancellation', 'Erinnerung ändern', 'secondary', id)}
    ${copy && h`<small>${copy.via === 'webhook' ? 'Zuletzt an Home Assistant gesendet' : 'Zuletzt übertragen an „' + copy.name + '“'} · ${copy.dates.map(long).join(' und ')}.
      Änderungen und Löschungen bitte auch im Kalender vornehmen.</small>`}
    ${r.daysLeft >= 0 && info.haCalendar && calendarControls(s)}
    ${r.daysLeft >= 0 && btn('deadlineCalendar', h`${icon('file-down', 17)} Kalenderdatei (.ics) speichern`, 'textbtn', id)}
    ${btn('seriesEnd', 'Serienende eintragen', 'secondary', id)}
    <small>Trage das Ende der Zahlungen erst ein, wenn du es kennst. Bis dahin läuft die Prognose weiter.</small>
    ${btn('removeCancellation', active(s) ? 'Als erledigt markieren' : 'Erinnerung entfernen', 'textbtn', id)}
  </div>`)
}

actions.haCalendar = async (id, button) => {
  const early = $('#calendarEarly')?.checked || false
  await api('ha-calendar-export', { ...reference(series(id)), early })
  await reload()
  render()
  if (button.isConnected && dialog.open) calendarSent(series(id).calendarCopy.dates)
}

actions.editCancellation = (id) => {
  const s = series(id)
  const r = s.cancellation
  show('Kündigungserinnerung', h`<form id="cancellation" class="stack">
    ${contract(s)}
    ${field('deadline', 'Kündigen bis', r?.deadline || '', 'date', h`min="${d.today}" max="${s.endDate || '2200-12-31'}" required`)}
    <small>Übernimm den letzten Kündigungstag aus deinem Vertrag. Das kann deutlich vor dem Vertragsende sein.</small>
    ${field('leadDays', 'Wie viele Tage vorher erinnern?', r?.leadDays ?? 14, 'number', h`min="0" max="365" required`)}
    <div id="reminderPreview" aria-live="polite"></div>
    ${submit('Erinnerung speichern')}
  </form>`)
  const f = form('cancellation', (v) => save('cancellation',
    { ...reference(s), deadline: v.deadline, leadDays: Number(v.leadDays) }, 'Erinnerung gespeichert'))
  f.oninput = () => {
    const { deadline, leadDays } = f.elements
    let when = 'Zum gewählten Termin'
    if (deadline.validity.valid && leadDays.validity.valid) {
      const start = new Date(deadline.valueAsNumber - leadDays.valueAsNumber * 86400000).toISOString().slice(0, 10)
      when = start <= d.today ? 'Ab heute' : 'Ab ' + long(start)
    }
    $('#reminderPreview').innerHTML = note(when + ' siehst du die Erinnerung beim Öffnen der App. Die Zahlungen laufen weiter.')
  }
  f.oninput()
}

actions.removeCancellation = (id) => {
  const s = series(id)
  return confirmAction('Erinnerung für „' + entry(s.last).shop + '“ entfernen? Die Zahlungen bleiben eingeplant.' +
    (s.calendarCopy ? ' Bereits übertragene Kalendertermine bleiben bestehen.' : ''),
    () => save('cancellation', { ...reference(s), remove: true }, 'Erinnerung entfernt'))
}

// Fold iCalendar lines by UTF-8 bytes, including the continuation space.
function fold(line) {
  const bytes = new TextEncoder()
  let text = '', size = 0
  for (const char of line) {
    const n = bytes.encode(char).length
    if (size + n > 75) {
      text += '\r\n '
      size = 1
    }
    text += char
    size += n
  }
  return text
}

actions.deadlineCalendar = (id) => {
  const s = series(id)
  const { deadline, leadDays } = s.cancellation
  const shop = entry(s.last).shop.replace(/[\r\n]+/g, ' ').replace(/[\\,;]/g, '\\$&')
  const stamp = new Date().toISOString().replace(/[-:]/g, '').slice(0, 15) + 'Z'
  const lines = [
    'BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//Talerhoernchen//DE', 'BEGIN:VEVENT',
    'UID:' + id + '@talerhoernchen.local', 'DTSTAMP:' + stamp,
    'DTSTART;VALUE=DATE:' + deadline.replaceAll('-', ''), 'SUMMARY:Kündigungsfrist · ' + shop,
    'BEGIN:VALARM', 'ACTION:DISPLAY', 'DESCRIPTION:Kündigungsfrist prüfen',
    'TRIGGER:' + (leadDays ? '-P' + leadDays + 'D' : 'PT0S'),
    'END:VALARM', 'END:VEVENT', 'END:VCALENDAR', '',
  ]
  download(new Blob([lines.map(fold).join('\r\n')], { type: 'text/calendar;charset=utf-8' }), 'Kuendigungsfrist.ics')
}
