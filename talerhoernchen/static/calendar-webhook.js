import {
  $, actions, api, btn, confirmAction, d, dialog, h, icon, long, note, reload, render, save, show,
} from './core.js'

const blueprint = h`<a class="calendarFile secondary" href="static/blueprints/kuendigung.yaml" download="kuendigung.yaml">
  ${icon('file-down', 17)} Blueprint herunterladen</a>`
const instructions = h`<details class="calendarHelp"><summary>Wie richte ich den Blueprint ein?</summary>
  <p>Lege die Datei im Home-Assistant-Konfigurationsordner unter <code>blueprints/automation/talerhoernchen/</code> ab und lade die Automationen neu.</p>
  <p>Alternativ kannst du unter „Einstellungen → Automationen &amp; Szenen → Blaupausen“ die öffentliche Vorlage von GitHub importieren. Kopiere dafür diesen Link.</p>
  <input type="text" readonly aria-label="Importlink für Home Assistant" value="https://github.com/Dntouch/talerhoernchen/blob/main/talerhoernchen/static/blueprints/kuendigung.yaml">
  <p>Öffne unter „Blaupausen“ die Vorlage „Talerhörnchen · Kündigungsfristen“.
  Erstelle daraus eine Automation, wähle einen beschreibbaren Kalender und füge die geheime Webhook-ID ein.</p>
  <p>Speichere die Automation und sende hier einen Test. Die Bestätigung findest du in den Benachrichtigungen von Home Assistant.</p>
</details>`

export function calendarControls(s) {
  if (!d.calendarLinked) {
    return btn('calendarSettings', h`${icon('calendar-days', 17)} Home-Assistant-Kalender einrichten`, 'secondary', s.id)
  }
  const { deadline, remindOn } = s.cancellation
  return h`<div class="calendarSend">
    ${remindOn >= d.today && remindOn < deadline && h`<label class="checkbox"><input type="checkbox" id="calendarEarly">
      Zusätzlich am ${long(remindOn)} einen Erinnerungstermin anlegen</label>`}
    ${btn('haCalendar', h`${icon('calendar-check', 17)} In Kalender eintragen`, 'primary full', s.id)}
    <small>Der Kalender aus deiner Automation erhält Anbieter, Datum und eine Kennung zur Duplikatprüfung.
      Änderungen und Löschungen werden nicht synchronisiert.</small>
  </div>`
}

const back = (id) => id ? btn('cancellation', 'Zurück zur Kündigungsfrist', 'textbtn', id) : btn('close', 'Fertig', 'textbtn')

actions.calendarSettings = (id) => {
  show('Home-Assistant-Kalender', h`<div class="stack" id="calendarSettings">
    ${d.calendarLinked ? h`
      <b>Webhook-ID im Tresor gespeichert</b>
      <small>Der Test sendet keine Vertragsdaten und legt keinen Termin an. Prüfe danach die Benachrichtigungen in Home Assistant.</small>
      ${btn('testWebhook', 'Test senden', 'primary', id)}
      ${blueprint}${instructions}
      ${btn('removeWebhook', 'Verbindung trennen', 'textbtn')}`
    : h`<p>Mit der Vorlage für Home Assistant wählst du einmal den Kalender für deine Kündigungsfristen.</p>
      ${blueprint}${instructions}
      ${note('Der Webhook nimmt nur lokale Anfragen an. Über Nabu Casa lässt er sich nicht auslösen. Talerhörnchen braucht keine Administratorrechte.')}
      ${btn('createWebhook', 'Geheime Webhook-ID erstellen', 'primary', id)}
      <small>Die ID wird verschlüsselt im Tresor gespeichert. Kopiere sie im nächsten Schritt in die Automation.</small>`}
    ${back(id)}
  </div>`)
}

actions.createWebhook = async (id, button) => {
  const bytes = crypto.getRandomValues(new Uint8Array(24))
  const webhook = 'talerhoernchen_' + Array.from(bytes, (b) => b.toString(16).padStart(2, '0')).join('')
  await api('calendar-webhook', { webhook })
  await reload()
  render()
  if (!button.isConnected || !dialog.open) return
  show('Webhook-ID kopieren', h`<div class="stack">
    <small>Die ID ist gespeichert. Kopiere sie jetzt und füge sie in die Automation ein. Danach kannst du sie in Talerhörnchen nur noch neu erstellen.</small>
    <label class="field">Geheime Webhook-ID<input id="webhookId" type="password" autocomplete="off" readonly></label>
    ${btn('copyWebhook', 'ID kopieren', 'primary')}
    <small id="copyStatus" role="status"></small>
    ${instructions}
    ${btn('calendarSettings', 'Weiter zum Verbindungstest', 'secondary', id)}
  </div>`)
  $('#webhookId').value = webhook
}

actions.copyWebhook = async () => {
  const input = $('#webhookId')
  const status = $('#copyStatus')
  try {
    await navigator.clipboard.writeText(input.value)
    status.textContent = 'Kopiert. Halte die ID wie ein Passwort geheim.'
  } catch {
    input.type = 'text'
    input.focus()
    input.select()
    status.textContent = 'Bitte kopiere die markierte ID von Hand. Halte sie wie ein Passwort geheim.'
    input.onblur = () => { input.type = 'password' }
  }
}

actions.removeWebhook = () => confirmAction(
  'Die ID aus dem Tresor löschen? Deaktiviere oder lösche auch die Automation in Home Assistant. Bisherige Termine bleiben erhalten.',
  () => save('calendar-webhook', { remove: true }, 'Verbindung getrennt'),
)

actions.testWebhook = async (id, button) => {
  await api('calendar-test')
  if (button.isConnected && dialog.open) calendarSent([], id)
}

export function calendarSent(dates, id = '') {
  show(dates.length ? 'Anfrage gesendet' : 'Test gesendet', h`<div class="stack">
    ${dates.length > 0 && h`<b>${dates.map(long).join(' und ')}</b>`}
    <p>Prüfe die Benachrichtigungen in Home Assistant. Dort bestätigt die Automation ${dates.length ? 'die Kalendereinträge' : 'die Verbindung'}.</p>
    <small>Keine Rückmeldung? Prüfe, ob die Automation aktiv ist und die Webhook-ID stimmt.</small>
    ${back(id)}
  </div>`)
}
