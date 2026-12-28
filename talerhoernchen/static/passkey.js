// WebAuthn PRF is a local key source. The server authenticates by unwrapping
// the vault key and verifying the snapshot, never by trusting a client flag.
const storageKey = (scope) => 'talerhoernchen.passkey.v1.' + scope
const random = () => crypto.getRandomValues(new Uint8Array(32))
const hex = (bytes) => Array.from(new Uint8Array(bytes), (b) => b.toString(16).padStart(2, '0')).join('')
const bytes = (id) => Uint8Array.from(id.match(/../g), (pair) => parseInt(pair, 16))
const encode = (text) => new TextEncoder().encode(text)
const unsupported = 'Dieser Passkey unterstützt die benötigte Verschlüsselung (PRF) nicht.'

export async function available(scope, setup = false) {
  try {
    if (
      !scope || !window.isSecureContext || !crypto.subtle || !navigator.credentials?.get ||
      !window.PublicKeyCredential || !navigator.credentials.create ||
      location.hostname.startsWith('[') || /^[\d.]+$/.test(location.hostname)
    ) return false
    const policy = document.permissionsPolicy || document.featurePolicy
    for (const operation of setup ? ['create', 'get'] : ['get']) {
      const feature = 'publickey-credentials-' + operation
      if (policy?.features?.().includes(feature) && !policy.allowsFeature(feature)) return false
    }
    if (!(await PublicKeyCredential.isUserVerifyingPlatformAuthenticatorAvailable())) return false
    const capabilities = await PublicKeyCredential.getClientCapabilities?.()
    if (capabilities?.['extension:prf'] === false) return false
    if (setup) {
      const probe = storageKey(scope) + '.probe'
      localStorage.setItem(probe, '1')
      localStorage.removeItem(probe)
    }
    return true
  } catch {
    return false
  }
}

export function binding(scope) {
  try {
    const data = JSON.parse(localStorage.getItem(storageKey(scope)))
    if (
      typeof data?.id === 'string' && /^(?:[a-f0-9]{2}){1,1024}$/.test(data.id) &&
      typeof data.wrapped === 'string' && /^[a-f0-9]{80}$/.test(data.wrapped)
    ) return data
  } catch {
    // Blocked or corrupt site storage must not prevent password entry.
  }
  return null
}

export function remember(scope, id, wrapped) {
  try {
    localStorage.setItem(storageKey(scope), JSON.stringify({ id, wrapped }))
  } catch {
    throw Error('Verknüpfung konnte in diesem Browser nicht gespeichert werden.')
  }
}

export function forget(scope) {
  try {
    localStorage.removeItem(storageKey(scope))
  } catch {
    return false
  }
  return true
}

async function request(operation, options) {
  try {
    return await navigator.credentials[operation]({
      publicKey: { ...options, challenge: random(), timeout: 60000 },
    })
  } catch (e) {
    if (e.name === 'NotAllowedError' || e.name === 'AbortError')
      throw Error('Passkey abgebrochen oder nicht verfügbar. Du kannst dein Passwort verwenden.')
    throw Error('Passkeys sind in dieser Ansicht nicht verfügbar. Bitte im Browser über HTTPS versuchen.')
  }
}

export async function createPasskey() {
  const credential = await request('create', {
    rp: { name: 'Talerhörnchen' },
    user: { id: random(), name: 'Talerhörnchen', displayName: 'Talerhörnchen · Tresor' },
    pubKeyCredParams: [{ type: 'public-key', alg: -7 }, { type: 'public-key', alg: -257 }],
    authenticatorSelection: {
      authenticatorAttachment: 'platform',
      residentKey: 'required',
      userVerification: 'required',
    },
    extensions: { prf: {} },
  })
  if (!credential.getClientExtensionResults().prf?.enabled) throw Error(unsupported)
  return hex(credential.rawId)
}

export async function deviceKey(scope, id) {
  // Test retrieval even during setup. Some authenticators only evaluate PRF on get().
  const credential = await request('get', {
    allowCredentials: [{ type: 'public-key', id: bytes(id) }],
    userVerification: 'required',
    extensions: { prf: { eval: { first: encode('Talerhoernchen/v1/' + scope) } } },
  })
  const flags = new Uint8Array(credential.response.authenticatorData)[32]
  if (hex(credential.rawId) !== id || (flags & 5) !== 5)
    throw Error('Die Passkey-Freigabe wurde nicht bestätigt.')
  const output = credential.getClientExtensionResults().prf?.results?.first
  if (output?.byteLength !== 32) throw Error(unsupported)
  // Only an origin- and vault-specific derived secret goes to the vault service.
  try {
    const key = await crypto.subtle.importKey('raw', output, 'HKDF', false, ['deriveBits'])
    return hex(await crypto.subtle.deriveBits({
      name: 'HKDF', hash: 'SHA-256', salt: encode(scope), info: encode('Talerhoernchen/v1/' + location.origin),
    }, key, 256))
  } finally {
    new Uint8Array(output).fill(0)
  }
}
