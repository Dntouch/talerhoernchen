"""Versioned, authenticated snapshots. Migrations require explicit re-authentication."""

import fcntl
import hashlib
import json
import os
import secrets
import struct
import tempfile
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM, ChaCha20Poly1305
from cryptography.hazmat.primitives.kdf.argon2 import Argon2id
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from cryptography.hazmat.primitives.keywrap import InvalidUnwrap, aes_key_unwrap, aes_key_wrap

PREFIX = b"Talerhoernchen"
MAGIC = PREFIX + b"\x01"  # Original format (0.1 and 0.2).
CURRENT = 2
SALT = 16
NONCE = 12
TAG = 16
# KDF ID, cipher ID, flags, lanes, passes, memory in KiB, salt (network byte order).
OPTIONS = struct.Struct(">BBBBBI16s")
KDF_ARGON2ID = 1
# Wire identifiers and allowed costs are permanent. Add new entries, never redefine them.
CIPHERS = {1: ("AES-256-GCM", AESGCM), 2: ("ChaCha20-Poly1305", ChaCha20Poly1305)}
PROFILES = {"standard": (4, 3, 65536), "plus": (4, 3, 131072), "intensive": (4, 4, 262144)}
UNKNOWN = "Unbekanntes oder beschädigtes Tresorformat. Die Datei bleibt unverändert."
CHANGED = "Die Tresordatei wurde außerhalb dieser Sitzung geändert. Bitte neu öffnen."
PASSKEY_ERROR = "Passkey oder Schlüsseldatei passt nicht. Bitte mit dem Tresorpasswort öffnen."


def _from_hex(value, size):
    if not isinstance(value, str) or len(value) != 2 * size:
        raise VaultError(PASSKEY_ERROR)
    try:
        raw = bytes.fromhex(value)
    except ValueError:
        raise VaultError(PASSKEY_ERROR) from None
    if len(raw) != size:
        raise VaultError(PASSKEY_ERROR)
    return raw


class VaultError(Exception):
    pass


def password_bytes(password, *, new=False):
    if not isinstance(password, str) or not 1 <= len(password) <= 1024:
        raise VaultError("Bitte ein gültiges Tresorpasswort eingeben.")
    if new and (len(password) < 12 or not password.strip()):
        raise VaultError("Das Tresorpasswort braucht mindestens 12 Zeichen.")
    try:
        return password.encode("utf-8")
    except UnicodeError:
        raise VaultError("Das Passwort enthält ungültige Zeichen.") from None


def key_bytes(text):
    if text is None:
        return None
    if isinstance(text, str) and text.startswith("THK1:") and len(text) == 69:
        try:
            secret = bytes.fromhex(text[5:])
            if len(secret) == 32:
                return secret
        except ValueError:
            pass
    raise VaultError("Bitte eine gültige Talerhörnchen-Schlüsseldatei auswählen.")


@dataclass(frozen=True)
class Format:
    version: int
    profile: str
    cipher: int
    keyfile: bool
    header: bytes

    @classmethod
    def new(cls, profile, cipher, keyfile):
        if (
            not isinstance(profile, str)
            or profile not in PROFILES
            or type(cipher) is not int
            or cipher not in CIPHERS
        ):
            raise VaultError("Dieses Verschlüsselungsprofil wird nicht unterstützt.")
        header = (
            PREFIX
            + bytes([CURRENT])
            + OPTIONS.pack(
                KDF_ARGON2ID, cipher, int(keyfile), *PROFILES[profile], secrets.token_bytes(SALT)
            )
        )
        return cls(CURRENT, profile, cipher, keyfile, header)

    @classmethod
    def parse(cls, blob):
        if blob.startswith(MAGIC):
            size = len(MAGIC) + SALT
            if len(blob) < size:
                raise VaultError(UNKNOWN)
            return cls(1, "standard", 1, False, blob[:size])
        size = len(PREFIX) + 1 + OPTIONS.size
        if not blob.startswith(PREFIX + b"\x02") or len(blob) < size:
            raise VaultError(UNKNOWN)
        kdf, cipher, flags, lanes, passes, memory, _ = OPTIONS.unpack_from(blob, len(PREFIX) + 1)
        # This header is untrusted until AEAD verification. Never run arbitrary KDF costs.
        profile = next((k for k, v in PROFILES.items() if v == (lanes, passes, memory)), None)
        if kdf != KDF_ARGON2ID or cipher not in CIPHERS or flags not in (0, 1) or not profile:
            raise VaultError(UNKNOWN)
        return cls(2, profile, cipher, bool(flags), blob[:size])

    def check_file(self, file):
        if self.keyfile != (file is not None):
            raise VaultError(
                "Bitte die zugehörige Schlüsseldatei auswählen."
                if self.keyfile
                else "Dieser Tresor verwendet keine Schlüsseldatei."
            )

    def derive(self, password, file):
        self.check_file(file)
        lanes, passes, memory = PROFILES[self.profile]
        return Argon2id(
            salt=self.header[-SALT:],
            length=32,
            iterations=passes,
            lanes=lanes,
            memory_cost=memory,
            secret=file,
        ).derive(password_bytes(password))

    def passkey_scope(self, owner):
        # Stable across saves and changing Ingress URLs, fresh on every rotation.
        return hashlib.sha256(self.header + (owner or "").encode()).hexdigest()

    def wrapping_key(self, device_key, file, owner):
        self.check_file(file)
        return HKDF(
            algorithm=hashes.SHA256(),
            length=32,
            salt=self.header[-SALT:],
            info=b"Talerhoernchen/passkey/v1/" + self.passkey_scope(owner).encode(),
        ).derive(_from_hex(device_key, 32) + (file or b""))

    def describe(self):
        lanes, passes, memory = PROFILES[self.profile]
        return dict(
            version=self.version,
            current=CURRENT,
            upgrade=self.version < CURRENT,
            profile=self.profile,
            cipher=self.cipher,
            algorithm=CIPHERS[self.cipher][0],
            keyfile=self.keyfile,
            kdf="Argon2id",
            memory=memory // 1024,
            passes=passes,
            lanes=lanes,
        )


def _decode(blob, password, file, *, passkey=None, owner=None):
    spec = Format.parse(blob)
    offset = len(spec.header)
    if len(blob) < offset + NONCE + TAG:
        raise VaultError(UNKNOWN)
    if passkey is None:
        key = spec.derive(password, file)
    else:
        if not isinstance(passkey, dict) or password is not None:
            raise VaultError(PASSKEY_ERROR)
        wrapping_key = spec.wrapping_key(passkey.get("deviceKey"), file, owner)
        try:
            key = aes_key_unwrap(wrapping_key, _from_hex(passkey.get("wrapped"), 40))
        except InvalidUnwrap:
            raise VaultError(PASSKEY_ERROR) from None
    try:
        clear = CIPHERS[spec.cipher][1](key).decrypt(
            blob[offset : offset + NONCE], blob[offset + NONCE :], spec.header
        )
    except InvalidTag:
        raise VaultError("Passwort falsch, Schlüsseldatei unpassend oder Tresor beschädigt.") from None
    return spec, key, clear


def _seal(spec, key, clear):
    nonce = secrets.token_bytes(NONCE)
    return spec.header + nonce + CIPHERS[spec.cipher][1](key).encrypt(nonce, clear, spec.header)


@contextmanager
def _directory_lock(path):
    fd = os.open(path.parent, os.O_DIRECTORY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield fd
    finally:
        os.close(fd)


def _stamp(path):
    stat = path.stat()
    return stat.st_dev, stat.st_ino, stat.st_mtime_ns, stat.st_size


class Vault:
    def __init__(self, path):
        self.path = Path(path)
        self.lock()

    def lock(self):
        self.key = self.data = self.spec = self.stamp = None

    def read_format(self):
        with self.path.open("rb") as f:
            return Format.parse(f.read(len(PREFIX) + 1 + OPTIONS.size))

    def needs_file(self):
        return self.path.is_file() and self.read_format().keyfile

    def wrap_for_passkey(self, password, file, device_key, owner):
        # A session token alone must never suffice to provision another unlock method.
        self._check()
        secret = key_bytes(file)
        if not secrets.compare_digest(self.spec.derive(password, secret), self.key):
            raise VaultError("Passwort falsch oder Schlüsseldatei unpassend.")
        return aes_key_wrap(self.spec.wrapping_key(device_key, secret, owner), self.key).hex()

    def open(self, password, initial=None, *, file=None, profile="standard", cipher=1, passkey=None, owner=None):
        if passkey is None:
            password_bytes(password, new=initial is not None)
        elif initial is not None:
            raise VaultError(PASSKEY_ERROR)
        secret = key_bytes(file)
        if initial is not None:
            if self.path.exists():
                raise VaultError("Es gibt bereits einen Tresor.")
            spec = Format.new(profile, cipher, secret is not None)
            key = spec.derive(password, secret)
            self._write(initial, spec, key, create=True, verify=(password, secret))
            return
        with _directory_lock(self.path):
            if not self.path.is_file():
                raise VaultError("Kein Tresor vorhanden.")
            spec, key, clear = _decode(self.path.read_bytes(), password, secret, passkey=passkey, owner=owner)
            try:
                data = json.loads(clear)
            except (UnicodeError, ValueError):
                raise VaultError(UNKNOWN) from None
            self.key, self.data, self.spec, self.stamp = key, data, spec, _stamp(self.path)

    def _check(self):
        if self.key is None:
            raise VaultError("Der Tresor ist gesperrt.")
        if not self.path.is_file() or self.stamp != _stamp(self.path):
            raise VaultError(CHANGED)

    def backup(self):
        with _directory_lock(self.path):
            self._check()
            return self.path.read_bytes()

    def rotate(
        self,
        password,
        *,
        profile,
        cipher,
        file=None,
        file_action="keep",
        new_file=None,
        new_password=None,
    ):
        # Re-read and authenticate the exact snapshot before changing anything.
        old_secret = key_bytes(file)
        spec, old_key, _ = _decode(self.backup(), password, old_secret)
        if spec != self.spec or not secrets.compare_digest(old_key, self.key):
            raise VaultError(CHANGED)
        if new_password is None:
            new_password = password
        else:
            password_bytes(new_password, new=True)
        if file_action == "replace" and new_file is not None:
            secret = key_bytes(new_file)
            if secret == old_secret:
                raise VaultError("Bitte eine neue Schlüsseldatei verwenden.")
        elif file_action == "keep" and new_file is None:
            secret = old_secret
        elif file_action == "remove" and spec.keyfile and new_file is None:
            secret = None
        else:
            raise VaultError("Bitte die Auswahl der Schlüsseldatei prüfen.")
        updated = Format.new(profile, cipher, secret is not None)
        key = updated.derive(new_password, secret)
        self._write(self.data, updated, key, verify=(new_password, secret))

    def save(self, data):
        self._check()
        self._write(data, self.spec, self.key)

    def _write(self, data, spec, key, *, create=False, verify=None):
        clear = json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode()
        blob = _seal(spec, key, clear)
        with _directory_lock(self.path) as directory:
            if not create:
                self._check()
            with tempfile.NamedTemporaryFile(dir=self.path.parent, delete=False) as out:
                tmp = Path(out.name)
                try:
                    out.write(blob)
                    out.flush()
                    os.fsync(out.fileno())
                    out.close()
                    if verify:
                        # Verify the on-disk bytes via the regular reader, including KDF and header.
                        parsed, _, recovered = _decode(tmp.read_bytes(), *verify)
                        if parsed != spec or recovered != clear:
                            raise VaultError("Die Prüfung des neuen Tresors ist fehlgeschlagen.")
                    stamp = _stamp(tmp)
                    if create:
                        try:
                            os.link(tmp, self.path)
                        except FileExistsError:
                            raise VaultError("Es gibt bereits einen Tresor.") from None
                    else:
                        self._check()
                        os.replace(tmp, self.path)
                    self.key, self.data, self.spec, self.stamp = key, data, spec, stamp
                finally:
                    tmp.unlink(missing_ok=True)
            try:
                os.fsync(directory)
            except OSError:
                raise VaultError(
                    "Die Datei wurde geschrieben. Dauerhafte Speicherung konnte nicht bestätigt werden. Bitte neu öffnen."
                ) from None
