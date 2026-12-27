"""One local, authenticated snapshot. Only ciphertext ever touches the disk."""

import json
import os
import secrets
import tempfile
from pathlib import Path

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.argon2 import Argon2id

# Version fixes both the file format and KDF parameters.
MAGIC = b"Talerhoernchen\x01"
SALT = 16
NONCE = 12


class VaultError(Exception):
    pass


def derive(password, salt):
    return Argon2id(salt=salt, length=32, iterations=3, lanes=4, memory_cost=65536).derive(
        password.encode("utf-8")
    )


class Vault:
    def __init__(self, path):
        self.path = Path(path)
        self.lock()

    def lock(self):
        self.key = None
        self.data = None
        self.header = None

    def open(self, password, initial=None):
        if not isinstance(password, str) or not password or len(password) > 1024:
            raise VaultError("Bitte ein gültiges Tresorpasswort eingeben.")
        if initial is not None:
            if len(password) < 12:
                raise VaultError("Das Tresorpasswort braucht mindestens 12 Zeichen.")
            if self.path.exists():
                raise VaultError("Es gibt bereits einen Tresor.")
            salt = secrets.token_bytes(SALT)
            self.header = MAGIC + salt
            self.key = derive(password, salt)
            try:
                self.save(initial, create=True)
            except Exception:
                self.lock()
                raise
            return
        if not self.path.is_file():
            raise VaultError("Kein Tresor vorhanden.")
        blob = self.path.read_bytes()
        offset = len(MAGIC) + SALT
        if not blob.startswith(MAGIC) or len(blob) < offset + NONCE + 16:
            raise VaultError("Unbekanntes oder beschädigtes Tresorformat.")
        header = blob[:offset]
        key = derive(password, header[-SALT:])
        try:
            clear = AESGCM(key).decrypt(blob[offset : offset + NONCE], blob[offset + NONCE :], header)
        except InvalidTag:
            raise VaultError("Passwort falsch oder Tresor beschädigt.") from None
        self.data = json.loads(clear)
        self.key, self.header = key, header

    def save(self, data, create=False):
        if self.key is None:
            raise VaultError("Der Tresor ist gesperrt.")
        nonce = secrets.token_bytes(NONCE)
        clear = json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode()
        encrypted = AESGCM(self.key).encrypt(nonce, clear, self.header)
        with tempfile.NamedTemporaryFile(dir=self.path.parent, delete=False) as out:
            tmp = Path(out.name)
            try:
                out.write(self.header + nonce + encrypted)
                out.flush()
                os.fsync(out.fileno())
                out.close()
                if create:
                    os.link(tmp, self.path)  # Atomic, refuses an existing file.
                else:
                    os.replace(tmp, self.path)
                self.data = data
            finally:
                tmp.unlink(missing_ok=True)
        fd = os.open(self.path.parent, os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
