import {
  h,
  $,
  d,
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
  form,
  api,
  unlock,
  rotateVault,
  toast,
} from './core.js'

function settings(profile = 'standard', cipher = 1) {
  const options = Object.entries(info.profiles).map(([id, opt]) => [
    id,
    opt.memory + ' MiB · ' + opt.passes + ' Durchläufe' + (id === 'standard' ? ' (Standard)' : ''),
  ])
  return h`${select('cipher', 'Verschlüsselung', Object.entries(info.ciphers), String(cipher))}
    ${select('profile', 'Argon2id beim Öffnen', options, profile)}
    <small>Wähle nur so viel Arbeitsspeicher, wie auf dem Gerät mit Talerhörnchen frei ist. Ein höherer Wert braucht mehr Speicher bei jedem Öffnen.</small>`
}
const password = (name, label, create = false) =>
  field(
    name,
    label,
    '',
    'password',
    h`required maxlength="1024" minlength="${create ? 12 : 1}" autocomplete="${create ? 'new-password' : 'current-password'}"`,
  )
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
  return h`${select('fileAction', 'Schlüsseldatei', [
    ['keep', hasFile ? 'Bisherige Datei behalten' : 'Nur Passwort'],
    ['replace', hasFile ? 'Neue Datei erzeugen' : 'Passwort und Schlüsseldatei'],
    ...(hasFile ? [['remove', 'Schlüsseldatei entfernen']] : []),
  ])}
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
  return h`${password('password', 'Tresorpasswort', create)}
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
}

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
    h`<form id="security" class="stack" autocomplete="off">
    <div class="vaultStatus"><div class="line">${icon('shield-check')}<b>Tresorformat ${s.version} · ${s.algorithm}</b></div>
    <div>${s.kdf} · ${s.memory} MiB · ${s.passes} Durchläufe</div>
    <div>${s.keyfile ? 'Passwort und Schlüsseldatei' : 'Nur Passwort'}</div></div>
    ${s.upgrade && note('Format ' + s.current + ' ist verfügbar. Du kannst dein bisheriges Passwort behalten. Ältere App-Versionen können das neue Format nicht öffnen.', 'amber')}
    ${btn('backup', h`${icon('file-down')} Verschlüsselte Sicherung herunterladen`, 'secondary')}
    <small>Sichere den aktuellen Stand vor dem Wechsel. Frühere Sicherungen benötigen die damals gültigen Zugangsdaten.</small>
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
  const f = form('security', async (v, f) => {
    if (v.change && v.newPassword !== v.again) throw Error('Die neuen Passwörter stimmen nicht überein.')
    const keyfile = s.keyfile ? await readKey(v.keyfile) : undefined
    const newKeyfile = await getNew(v)
    if (!f.isConnected) return
    f.elements.password.value = ''
    await rotateVault({
      password: v.password,
      keyfile,
      newKeyfile,
      fileAction: v.fileAction,
      newPassword: v.change ? v.newPassword : undefined,
      profile: v.profile,
      cipher: Number(v.cipher),
    })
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
