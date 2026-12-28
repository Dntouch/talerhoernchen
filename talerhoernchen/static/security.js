import {
  h,
  $,
  d,
  ui,
  info,
  actions,
  field,
  check,
  select,
  btn,
  icon,
  submit,
  note,
  show,
  close,
  confirmAction,
  form,
  api,
  unlock,
  rotateVault,
  toast,
} from './core.js'
import * as passkeys from './passkey.js'

const vaultHelp = (question, answer) => h`<details class="vaultHelp">
  <summary>${icon('circle-help', 16)}${question}${icon('chevron-down', 16)}</summary>
  <div>${answer}</div>
</details>`
const withHelp = (control, question, answer) => h`<div>${control}${vaultHelp(question, answer)}</div>`

function settings(profile = 'standard', cipher = 1) {
  const options = Object.entries(info.profiles).map(([id, opt]) => [
    id,
    opt.memory + ' MiB · ' + opt.passes + ' Durchläufe' + (id === 'standard' ? ' (Standard)' : ''),
  ])
  return h`${withHelp(
    select('cipher', 'Verschlüsselung', Object.entries(info.ciphers), String(cipher)),
    'Was bedeuten AES und ChaCha20?',
    h`<p>Beide Verfahren verschlüsseln deine Daten mit einem 256-Bit-Schlüssel. Wenn du unsicher bist, behalte die aktuelle Auswahl.</p>
      <p><b>AES-256-GCM (Standard)</b><br>
      AES steht für „Advanced Encryption Standard“. Mit GCM erkennt Talerhörnchen beim Öffnen, ob die verschlüsselten Daten verändert wurden.</p>
      <p><b>ChaCha20-Poly1305</b><br>
      ChaCha20 arbeitet mit 20 Rechenrunden. Poly1305 prüft die Daten auf Veränderungen. Auf Geräten ohne spezielle Unterstützung für AES kann ChaCha20 schneller sein.</p>`,
  )}
    ${withHelp(
      select('profile', 'Argon2id beim Öffnen', options, profile),
      'Was macht Argon2id?',
      h`<p>Argon2id berechnet aus deinem Passwort den Schlüssel für den Tresor. Wenn du eine Schlüsseldatei nutzt, fließt auch ihr Inhalt ein.</p>
        <p>Die Angabe in <b>MiB</b> (Mebibyte) zeigt, wie viel Arbeitsspeicher Argon2id dafür braucht. Bei drei <b>Durchläufen</b> nutzt es denselben Speicher dreimal.</p>
        <p>Höhere Werte erschweren es, viele Passwörter auszuprobieren. Auch das Öffnen deines Tresors kann dann länger dauern.</p>`,
    )}
    <small>Wähle nur so viel Arbeitsspeicher, wie auf dem Gerät mit Talerhörnchen frei ist.</small>`
}
// Autofill only. Home Assistant and the vault share a host, but use different logins.
const username = field(
  'username',
  'Benutzername im Passwortmanager',
  'Talerhörnchen',
  'text',
  h`id="username" autocomplete="username" autocapitalize="none" spellcheck="false"`,
)
const hiddenUsername = h`<div hidden>${username}</div>`
function password(name, label, create = false) {
  const purpose = create ? 'new-password' : 'current-password'
  return field(
    name,
    label,
    '',
    'password',
    h`id="${name === 'again' ? 'confirm-password' : purpose}" autocomplete="${purpose}" required maxlength="1024" minlength="${create ? 12 : 1}"`,
  )
}
const keyInput = (name, label) => field(name, label, '', 'file', h`required accept=".talerkey"`)
const meter =
  () => h`<div class="pwMeter"><meter id="pwMeter" min="0" max="4" low="2" high="3" optimum="4" value="0" aria-label="Passwortstärke"></meter>
  <small id="pwLabel" aria-live="polite">Lokale Schätzung · Am besten 24 zufällige Zeichen oder sechs zufällige Wörter.</small></div>`

function watch(input) {
  const el = $('#pwMeter'),
    label = $('#pwLabel')
  const prompt = label.textContent
  let timer
  function update() {
    clearTimeout(timer)
    if (!input.value) {
      el.value = 0
      label.textContent = prompt
      return
    }
    timer = setTimeout(async () => {
      try {
        const { strength } = await import('./vendor/strength.min.js')
        if (!input.isConnected || !input.value) return
        const score = strength(input.value)
        el.value = score
        label.textContent =
          Array.from(input.value).length < 12
            ? 'Zu kurz · mindestens 12 Zeichen'
            : 'Lokale Schätzung · ' + ['Sehr schwach', 'Schwach', 'Mittel', 'Stark', 'Sehr stark'][score]
      } catch {
        label.textContent = 'Lokale Schätzung derzeit nicht verfügbar.'
      }
    }, 160)
  }
  input.addEventListener('input', update)
  input.form.addEventListener('reset', () => {
    el.value = 0
    label.textContent = prompt
  })
}

function download(blob, name) {
  const el = document.createElement('a')
  el.href = URL.createObjectURL(blob)
  el.download = name
  document.body.append(el)
  el.click()
  el.remove()
  setTimeout(() => URL.revokeObjectURL(el.href), 10000)
}

function fileFields(hasFile) {
  return h`${withHelp(
    select('fileAction', 'Schlüsseldatei', [
      ['keep', hasFile ? 'Bisherige Datei behalten' : 'Nur Passwort'],
      ['replace', hasFile ? 'Neue Datei erzeugen' : 'Passwort und Schlüsseldatei'],
      ...(hasFile ? [['remove', 'Schlüsseldatei entfernen']] : []),
    ]),
    'Wozu dient die Schlüsseldatei?',
    h`<p>Die Schlüsseldatei enthält einen zufällig erzeugten Code. Wenn du diese Option wählst, brauchst du bei jedem Öffnen dein Passwort und die Datei.</p>
      <p>Bewahre eine Kopie getrennt vom Tresor auf. Ohne die Datei bleiben der Tresor und alle damit geschützten Sicherungen gesperrt.</p>`,
  )}
  <div class="stack" id="newKey" hidden>
    ${note('Bei jedem Öffnen brauchst du Passwort und Datei. Sicherst du die Datei nicht separat, kannst du bei Verlust den Tresor nicht mehr öffnen.', 'amber')}
    <button class="secondary" type="button" id="makeKey">${icon('file-down')} Datei erzeugen und speichern</button>
    ${keyInput('newKeyfile', 'Gespeicherte Datei zur Kontrolle auswählen')}
  </div>
  <div id="removeKey" hidden>${note('Der aktualisierte Tresor lässt sich dann allein mit dem Passwort öffnen. Alte Sicherungen benötigen weiterhin die bisherige Datei.', 'amber')}</div>`
}
async function readKey(file) {
  if (!(file instanceof File) || file.size !== 69)
    throw Error('Bitte die passende Talerhörnchen-Schlüsseldatei auswählen.')
  const text = await file.text()
  if (!/^THK1:[0-9a-f]{64}$/.test(text)) throw Error('Ungültige Schlüsseldatei.')
  return text
}
function bindKey(f) {
  let expected
  const picker = f.elements.newKeyfile
  const mode = f.elements.fileAction
  function toggle() {
    expected = null
    picker.value = ''
    picker.disabled = $('#newKey').hidden = mode.value !== 'replace'
    $('#removeKey').hidden = mode.value !== 'remove'
  }
  toggle()
  mode.onchange = toggle
  $('#makeKey').onclick = () => {
    picker.value = ''
    const bytes = crypto.getRandomValues(new Uint8Array(32))
    expected = 'THK1:' + Array.from(bytes, (b) => b.toString(16).padStart(2, '0')).join('')
    bytes.fill(0)
    download(
      new Blob([expected], { type: 'application/octet-stream' }),
      'Talerhoernchen-' + Date.now() + '.talerkey',
    )
  }
  return async (v) => {
    if (v.fileAction !== 'replace') return undefined
    const text = await readKey(v.newKeyfile)
    if (!expected || text !== expected) throw Error('Bitte genau die eben erzeugte Datei auswählen.')
    return text
  }
}

export function unlockFields(create) {
  const login = create
    ? hiddenUsername
    : vaultHelp(
        'Passwortmanager verwenden',
        h`<p>Tippe auf den Benutzernamen und wähle den Eintrag für <b>Talerhörnchen</b>. Der Name dient nur der Auswahl.</p>
        ${username}
        <small>Je nach Gerät bestätigst du per Fingerabdruck, Gesichtserkennung oder Gerätecode.</small>`,
      )
  return h`${login}
    ${password('password', 'Tresorpasswort', create)}
    ${
      create
        ? h`${meter()}${password('again', 'Passwort wiederholen', true)}
      <details class="securityOptions"><summary>Verschlüsselung und Schlüsseldatei</summary>
      <div class="stack">${settings()}${fileFields(false)}</div></details>
      ${note('Ohne dieses Passwort kannst du auch eine Sicherung nicht mehr öffnen.', 'amber')}`
        : info.keyfile && keyInput('keyfile', 'Schlüsseldatei des Tresors')
    }`
}
export function bindUnlock(create) {
  const f = form('unlock', async (v, f) => {
    if (create && v.again !== v.password) throw Error('Die Passwörter stimmen nicht überein.')
    const keyfile = create ? await getNew(v) : v.keyfile ? await readKey(v.keyfile) : undefined
    if (!f.isConnected) return
    f.elements.password.value = ''
    if (create) f.elements.again.value = ''
    await unlock(v.password, create, {
      keyfile,
      profile: v.profile,
      cipher: create ? Number(v.cipher) : undefined,
    })
  })
  const getNew = create ? bindKey(f) : null
  if (create) watch(f.elements.password)
  else {
    const scope = info.passkeyScope
    if (scope && passkeys.binding(scope)) {
      passkeys.available(scope).then((supported) => {
        if (!supported || !f.isConnected) return
        const passwordButton = f.querySelector('[type=submit]')
        passwordButton.className = 'secondary'
        passwordButton.innerHTML = h`${icon('key-round')} Mit Passwort entsperren`
        f.insertAdjacentHTML('afterbegin', btn('unlockPasskey', h`${icon('shield-check')} Mit Passkey entsperren`, 'primary'))
        if (f.elements.keyfile) f.prepend(f.elements.keyfile.closest('label'))
      })
    }
    const help = f.querySelector('.vaultHelp')
    help.ontoggle = () => {
      if (help.open && document.activeElement === help.querySelector('summary')) f.elements.username.focus()
    }
  }
}

actions.unlockPasskey = async (_, button) => {
  const f = button.form
  const scope = info.passkeyScope
  const saved = passkeys.binding(scope)
  if (!saved) throw Error('Verknüpfung fehlt. Bitte mit dem Tresorpasswort öffnen.')
  if (ui.busy || (f.elements.keyfile && !f.elements.keyfile.reportValidity())) return
  const submitButton = f.querySelector('[type=submit]')
  ui.busy = submitButton.disabled = true
  try {
    const file = f.elements.keyfile?.files[0]
    f.elements.password.value = ''
    const deviceKey = await passkeys.deviceKey(scope, saved.id)
    const keyfile = file ? await readKey(file) : undefined
    if (!f.isConnected || passkeys.binding(scope)?.wrapped !== saved.wrapped) return
    await unlock(undefined, false, { keyfile, passkey: { deviceKey, wrapped: saved.wrapped } })
  } finally {
    ui.busy = submitButton.disabled = false
  }
}

function showPasskeySettings(panel) {
  const scope = info.passkeyScope
  if (!scope) return
  if (passkeys.binding(scope)) {
    panel.innerHTML = btn('forgetPasskey', 'Passkey in diesem Browser entfernen', 'secondary')
    panel.hidden = false
    return
  }
  passkeys.available(scope, true).then((supported) => {
    if (!panel.isConnected) return
    panel.innerHTML = supported
      ? btn('setupPasskey', h`${icon('shield-check')} Passkey einrichten`, 'secondary')
      : h`<small>Passkeys sind in dieser Ansicht nicht verfügbar. Versuche es im Browser über eine HTTPS-Adresse mit Domainnamen.</small>`
    panel.hidden = false
  })
}

actions.setupPasskey = () => {
  const scope = info.passkeyScope
  show(
    'Passkey einrichten',
    h`<form id="passkeySetup" method="post" class="stack" autocomplete="on">
      <p>Bestätige dein Tresorpasswort und gib den Passkey auf deinem Gerät frei. Zur Kontrolle kann es zweimal nachfragen.</p>
      ${hiddenUsername}
      ${password('password', 'Tresorpasswort')}
      ${info.keyfile && keyInput('keyfile', 'Schlüsseldatei des Tresors')}
      ${note('Dieser Browser speichert den verschlüsselten Tresorschlüssel. Nutze das nur auf einem eigenen Gerät. Bewahre dein Passwort weiterhin sicher auf.' + (info.keyfile ? ' Die Schlüsseldatei bleibt bei jedem Öffnen erforderlich.' : ''))}
      ${submit('Passkey erstellen', 'shield-check')}
    </form>`,
  )
  let id
  form('passkeySetup', async (v, f) => {
    f.elements.password.value = ''
    const keyfile = v.keyfile ? await readKey(v.keyfile) : undefined
    if (!f.isConnected) return
    id ??= await passkeys.createPasskey()
    if (!f.isConnected) return
    const deviceKey = await passkeys.deviceKey(scope, id)
    if (!f.isConnected) return
    const { wrapped } = await api('vault-passkey', { password: v.password, keyfile, deviceKey })
    if (!f.isConnected) return
    passkeys.remember(scope, id, wrapped)
    close()
    toast('Passkey für diesen Browser eingerichtet')
  })
}

actions.forgetPasskey = () =>
  confirmAction(
    'Verknüpfung in diesem Browser entfernen? Den Passkey selbst kannst du in der Passwortverwaltung deines Geräts löschen.',
    () => {
      if (!passkeys.forget(info.passkeyScope)) throw Error('Verknüpfung konnte nicht entfernt werden.')
      close()
      toast('Passkey-Verknüpfung entfernt')
    },
  )

actions.backup = async () => {
  const data = await api('vault-backup')
  if (!(data instanceof Blob)) throw Error('Sicherung nicht verfügbar.')
  download(data, 'Talerhoernchen-' + new Date().toISOString().slice(0, 10) + '.vault')
  toast('Verschlüsselte Sicherung angefordert')
}
actions.security = () => {
  const s = d.vault
  show(
    'Tresorsicherheit',
    h`<form id="security" class="stack" method="post" autocomplete="on">
    ${hiddenUsername}
    <div class="vaultStatus"><div class="line">${icon('shield-check')}<b>Tresorformat ${s.version} · ${s.algorithm}</b></div>
    <div>${s.kdf} · ${s.memory} MiB · ${s.passes} Durchläufe</div>
    <div>${s.keyfile ? 'Passwort und Schlüsseldatei' : 'Nur Passwort'}</div></div>
    ${s.upgrade && note('Format ' + s.current + ' ist verfügbar. Du kannst dein bisheriges Passwort behalten. Ältere App-Versionen können das neue Format nicht öffnen.', 'amber')}
    ${btn('backup', h`${icon('file-down')} Verschlüsselte Sicherung herunterladen`, 'secondary')}
    <small>Sichere den aktuellen Stand vor dem Wechsel. Frühere Sicherungen benötigen die damals gültigen Zugangsdaten.</small>
    <div id="passkeySettings" class="stack" hidden></div>
    <h3>Neue Einstellungen</h3>
    ${settings(s.profile, s.cipher)}
    ${fileFields(s.keyfile)}
    ${check('change', 'Passwort ändern')}
    <div id="changePassword" class="stack" hidden>
      ${password('newPassword', 'Neues Passwort', true)}${meter()}${password('again', 'Neues Passwort wiederholen', true)}
    </div>
    <h3>Änderung bestätigen</h3>
    ${password('password', 'Aktuelles Passwort')}
    ${s.keyfile && keyInput('keyfile', 'Aktuelle Schlüsseldatei')}
    ${note('Der neue Tresor wird geprüft, bevor er den bisherigen ersetzt. Danach musst du ihn erneut öffnen.')}
    ${submit(s.upgrade ? 'Auf Format ' + s.current + ' aktualisieren' : 'Tresor neu verschlüsseln', 'lock')}
  </form>`,
  )
  showPasskeySettings($('#passkeySettings'))
  const f = form('security', async (v, f) => {
    if (v.change && v.newPassword !== v.again) throw Error('Die neuen Passwörter stimmen nicht überein.')
    const keyfile = s.keyfile ? await readKey(v.keyfile) : undefined
    const newKeyfile = await getNew(v)
    if (!f.isConnected) return
    f.elements.password.value = ''
    const oldScope = info.passkeyScope
    await rotateVault({
      password: v.password,
      keyfile,
      newKeyfile,
      fileAction: v.fileAction,
      newPassword: v.change ? v.newPassword : undefined,
      profile: v.profile,
      cipher: Number(v.cipher),
    })
    if (oldScope) passkeys.forget(oldScope)
  })
  const getNew = bindKey(f)
  watch(f.elements.newPassword)
  function toggle() {
    const hidden = !f.elements.change.checked
    $('#changePassword').hidden = hidden
    for (const input of $('#changePassword').querySelectorAll('input')) {
      input.disabled = hidden
      if (hidden) input.value = ''
    }
  }
  toggle()
  f.elements.change.onchange = toggle
}
