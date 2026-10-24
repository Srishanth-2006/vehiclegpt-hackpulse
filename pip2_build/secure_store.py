"""Encryption at rest for the vehicle database (AES-256-GCM).

  python secure_store.py keygen                          # prints a new base64 key
  python secure_store.py encrypt data/vehicle.db data/vehicle.db.enc
  python secure_store.py check   data/vehicle.db.enc

Runtime: set VEHICLE_DB=...vehicle.db.enc and VEHICLE_DB_KEY=<base64 key>. The pipeline decrypts into RAM only
(sqlite3 `deserialize`), so no plaintext database is written back to disk.

Scope (honest): this protects the file at rest. While the assistant runs the data is in memory in plaintext, and on a
real vehicle the key belongs in a hardware-backed store (secure element / TPM / keystore), not an environment variable.
"""
import base64
import os
import sqlite3
import sys
from pathlib import Path

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

MAGIC = b"VDBENC1\n"
AAD = b"vehicle-db-v1"


class StoreError(Exception):
    pass


def new_key():
    return base64.b64encode(AESGCM.generate_key(bit_length=256)).decode()


def _key(key=None):
    k = key or os.environ.get("VEHICLE_DB_KEY")
    if not k:
        raise StoreError("no key: set VEHICLE_DB_KEY (base64, 32 bytes)")
    raw = base64.b64decode(k)
    if len(raw) != 32:
        raise StoreError("key must be 32 bytes (AES-256)")
    return raw


def encrypt_file(src, dst, key=None):
    data = Path(src).read_bytes()
    nonce = os.urandom(12)
    ct = AESGCM(_key(key)).encrypt(nonce, data, AAD)
    Path(dst).write_bytes(MAGIC + nonce + ct)
    return len(data)


def decrypt_bytes(path, key=None):
    blob = Path(path).read_bytes()
    if not blob.startswith(MAGIC):
        raise StoreError("not an encrypted vehicle database (bad header)")
    nonce, ct = blob[len(MAGIC):len(MAGIC) + 12], blob[len(MAGIC) + 12:]
    try:
        return AESGCM(_key(key)).decrypt(nonce, ct, AAD)
    except InvalidTag as e:
        raise StoreError("wrong key or the file was modified") from e


def open_encrypted(path, key=None):
    """Return an in-memory, read-only sqlite3 connection. Raises StoreError on a wrong key or a tampered file."""
    con = sqlite3.connect(":memory:", check_same_thread=False)
    con.deserialize(decrypt_bytes(path, key))
    con.execute("PRAGMA query_only = ON")
    return con


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "keygen":
        print(new_key())
    elif cmd == "encrypt":
        n = encrypt_file(sys.argv[2], sys.argv[3])
        print(f"encrypted {n} bytes -> {sys.argv[3]}")
    elif cmd == "check":
        con = open_encrypted(sys.argv[2])
        print("ok; tables:", [r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")])
    else:
        print(__doc__)
