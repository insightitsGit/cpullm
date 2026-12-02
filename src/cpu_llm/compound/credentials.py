"""Secure credential lifecycle for external providers (Design 06 "Secure credential lifecycle").

* The registry and every task, prompt, receipt and log hold an opaque ``credential_ref`` only.
* Secrets are encrypted at rest with AES-256-GCM. The associated data binds each
  ciphertext to its tenant, reference, version and approved provider origin, so a
  ciphertext copied to another tenant or origin does not decrypt.
* The key is separate from the vault: ``CPU_LLM_VAULT_KEY`` (base64, 32 bytes) or a
  key file that is not group/world readable. With no key, storing secrets is
  refused - there is never a plaintext fallback.
* Lifecycle: authorize -> validate config -> store (staged) -> test minimal
  connection -> activate -> rotate (atomic switch after validation) -> revoke -> delete.
  Every operation is audited without secret values.
* Only an authorized provider adapter resolves a secret, for the origin the
  credential is bound to. Revealed values are registered with the redactor.
* API keys and keyless local endpoints are supported. OAuth/OIDC and workload
  identity are declared but fail closed until a provider-specific flow is added.
"""

from __future__ import annotations

import base64
import json
import os
import secrets as _secrets
import stat
import threading
import time
from dataclasses import dataclass, replace
from enum import Enum
from pathlib import Path
from typing import Callable, Protocol

from cpu_llm.compound.audit import GLOBAL_REDACTOR, AuditLog, Redactor
from cpu_llm.compound.policy import valid_identifier

VAULT_SCHEMA = "credential-vault-v1"
ADMIN_ROLES = frozenset({"admin", "credential_admin"})


class CredentialError(PermissionError):
    pass


class VaultUnavailable(CredentialError):
    """No encryption key is configured; secrets cannot be stored safely."""


class UnsupportedCredential(CredentialError):
    pass


class CredentialType(str, Enum):
    API_KEY = "api_key"
    LOCAL_NONE = "local_none"                    # explicitly allowed keyless local endpoint
    OAUTH_ACCESS_TOKEN = "oauth_access_token"    # declared; not implemented (fails closed)
    WORKLOAD_IDENTITY = "workload_identity"      # declared; not implemented (fails closed)


class CredentialState(str, Enum):
    STAGED = "staged"
    ACTIVE = "active"
    REVOKED = "revoked"
    DELETED = "deleted"


class SecretValue:
    """A secret that never prints. ``reveal`` is for provider adapters only."""

    __slots__ = ("_value",)

    def __init__(self, value: str) -> None:
        if not isinstance(value, str) or not value.strip():
            raise ValueError("a secret must be a non-empty string")
        self._value = value.strip()

    def reveal(self) -> str:
        return self._value

    def __repr__(self) -> str:
        return "SecretValue(****)"

    __str__ = __repr__

    def __reduce__(self):  # refuse pickling into caches or traces
        raise TypeError("SecretValue cannot be serialized")

    def masked(self) -> str:
        return "****" + self._value[-4:] if len(self._value) >= 12 else "****"


@dataclass(frozen=True)
class CredentialRecord:
    """Metadata only. Safe to list, log and return to a client."""

    credential_ref: str
    tenant_id: str
    provider_kind: str
    origin: str                  # approved provider origin, for example https://api.openai.com
    credential_type: CredentialType
    version: int
    state: CredentialState
    masked: str
    created_by: str
    created_at: float
    rotated_at: float | None = None

    def public(self) -> dict:
        return dict(credential_ref=self.credential_ref, tenant_id=self.tenant_id, provider_kind=self.provider_kind,
                    origin=self.origin, credential_type=self.credential_type.value, version=self.version,
                    state=self.state.value, masked=self.masked, created_by=self.created_by,
                    created_at=self.created_at, rotated_at=self.rotated_at)


class SecretStore(Protocol):
    """Implement over a managed secret manager for hosted deployments."""

    def put(self, tenant_id: str, ref: str, version: int, origin: str, secret: SecretValue) -> None: ...
    def get(self, tenant_id: str, ref: str, version: int, origin: str) -> SecretValue: ...
    def delete(self, tenant_id: str, ref: str, version: int | None = None) -> None: ...


def _load_key(environ=None, key_file: str | Path | None = None) -> bytes:
    environ = os.environ if environ is None else environ
    raw = environ.get("CPU_LLM_VAULT_KEY")
    path = key_file or environ.get("CPU_LLM_VAULT_KEY_FILE")
    if raw is None and path:
        path = Path(path)
        mode = path.stat().st_mode
        if os.name != "nt" and mode & (stat.S_IRWXG | stat.S_IRWXO):
            raise VaultUnavailable("the vault key file must not be readable by group or others (chmod 600)")
        raw = path.read_text(encoding="utf-8").strip()
    if not raw:
        raise VaultUnavailable("no vault key: set CPU_LLM_VAULT_KEY or CPU_LLM_VAULT_KEY_FILE")
    try:
        key = base64.b64decode(raw, validate=True)
    except Exception as exc:
        raise VaultUnavailable("the vault key must be base64") from exc
    if len(key) != 32:
        raise VaultUnavailable("the vault key must be 32 bytes (AES-256)")
    return key


def generate_vault_key() -> str:
    return base64.b64encode(_secrets.token_bytes(32)).decode()


class EncryptedFileVault:
    """AES-256-GCM vault in one JSON file (0600). Suitable for a local appliance."""

    def __init__(self, path: str | Path, *, key: bytes | None = None, environ=None,
                 key_file: str | Path | None = None) -> None:
        try:
            from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        except ImportError as exc:  # pragma: no cover - cryptography is a declared dependency
            raise VaultUnavailable("the cryptography package is required for the vault") from exc
        self._aead = AESGCM(key if key is not None else _load_key(environ, key_file))
        self.path = Path(path)
        self._lock = threading.Lock()

    @staticmethod
    def _aad(tenant_id: str, ref: str, version: int, origin: str) -> bytes:
        return json.dumps([VAULT_SCHEMA, tenant_id, ref, version, origin]).encode()

    def _read(self) -> dict:
        if not self.path.exists():
            return {}
        return json.loads(self.path.read_text(encoding="utf-8"))

    def _write(self, data: dict) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(data, handle, sort_keys=True)
        os.replace(tmp, self.path)
        os.chmod(self.path, 0o600)

    def put(self, tenant_id, ref, version, origin, secret: SecretValue) -> None:
        nonce = _secrets.token_bytes(12)
        cipher = self._aead.encrypt(nonce, secret.reveal().encode(), self._aad(tenant_id, ref, version, origin))
        with self._lock:
            data = self._read()
            data.setdefault(tenant_id, {}).setdefault(ref, {})[str(version)] = dict(
                nonce=base64.b64encode(nonce).decode(), ciphertext=base64.b64encode(cipher).decode())
            self._write(data)

    def get(self, tenant_id, ref, version, origin) -> SecretValue:
        with self._lock:
            entry = self._read().get(tenant_id, {}).get(ref, {}).get(str(version))
        if entry is None:
            raise CredentialError("credential not found")
        try:
            plain = self._aead.decrypt(base64.b64decode(entry["nonce"]), base64.b64decode(entry["ciphertext"]),
                                       self._aad(tenant_id, ref, version, origin))
        except Exception as exc:
            raise CredentialError("credential could not be decrypted for this tenant and origin") from exc
        return SecretValue(plain.decode())

    def delete(self, tenant_id, ref, version=None) -> None:
        with self._lock:
            data = self._read()
            refs = data.get(tenant_id, {})
            if ref in refs:
                if version is None:
                    refs.pop(ref)
                else:
                    refs[ref].pop(str(version), None)
                self._write(data)


class CredentialBroker:
    """Tenant-scoped credential management, separate from inference authorization."""

    def __init__(self, store: SecretStore, *, audit: AuditLog | None = None, redactor: Redactor | None = None,
                 clock: Callable[[], float] = time.time) -> None:
        self.store = store
        self.audit = audit or AuditLog()
        self.redactor = redactor or GLOBAL_REDACTOR
        self.clock = clock
        self._lock = threading.RLock()
        self._records: dict[tuple[str, str], CredentialRecord] = {}
        self._staged: dict[tuple[str, str], int] = {}

    # -- authorization ----------------------------------------------------------------------------
    @staticmethod
    def _authorize(tenant_id: str, actor_tenant: str, actor_roles) -> None:
        if actor_tenant != tenant_id:
            raise CredentialError("credential not found")
        if not set(actor_roles) & ADMIN_ROLES:
            raise CredentialError("managing credentials requires the admin or credential_admin role")

    def _record(self, tenant_id: str, ref: str) -> CredentialRecord:
        record = self._records.get((tenant_id, ref))
        if record is None or record.state is CredentialState.DELETED:
            raise CredentialError("credential not found")
        return record

    # -- lifecycle --------------------------------------------------------------------------------
    def create(self, *, tenant_id: str, actor: str, actor_tenant: str, actor_roles, credential_ref: str,
               provider_kind: str, origin: str, secret: SecretValue | None,
               credential_type: CredentialType = CredentialType.API_KEY,
               test_connection: Callable[[SecretValue | None], bool] | None = None) -> CredentialRecord:
        self._authorize(tenant_id, actor_tenant, actor_roles)
        if not valid_identifier(credential_ref):
            raise ValueError("credential_ref must be a lowercase identifier")
        if credential_type in (CredentialType.OAUTH_ACCESS_TOKEN, CredentialType.WORKLOAD_IDENTITY):
            self.audit.append("credential.create", tenant_id=tenant_id, actor=actor, outcome="unsupported",
                              credential_ref=credential_ref, credential_type=credential_type.value)
            raise UnsupportedCredential(f"{credential_type.value} is not supported yet; use an API key")
        if credential_type is CredentialType.API_KEY and secret is None:
            raise ValueError("an API key credential needs a secret")
        if credential_type is CredentialType.LOCAL_NONE and secret is not None:
            raise ValueError("a keyless local credential cannot carry a secret")
        if not origin.startswith(("https://", "http://localhost", "http://127.0.0.1", "http://[::1]")):
            raise ValueError("credentials bind to an https origin (or an explicit local origin)")
        with self._lock:
            if (tenant_id, credential_ref) in self._records and \
                    self._records[(tenant_id, credential_ref)].state is not CredentialState.DELETED:
                raise CredentialError("credential_ref already exists; rotate it instead")
            if secret is not None:
                self.store.put(tenant_id, credential_ref, 1, origin, secret)
            record = CredentialRecord(credential_ref=credential_ref, tenant_id=tenant_id, provider_kind=provider_kind,
                                      origin=origin, credential_type=credential_type, version=1,
                                      state=CredentialState.STAGED, masked=secret.masked() if secret else "none",
                                      created_by=actor, created_at=self.clock())
            self._records[(tenant_id, credential_ref)] = record
        ok = self._test(record, secret, test_connection)
        self.audit.append("credential.create", tenant_id=tenant_id, actor=actor, outcome="ok" if ok else "test_failed",
                          credential_ref=credential_ref, provider_kind=provider_kind, origin=origin,
                          masked=record.masked)
        if not ok:
            raise CredentialError("the provider rejected the minimal connection test; credential left staged")
        return self.activate(tenant_id=tenant_id, actor=actor, actor_tenant=actor_tenant, actor_roles=actor_roles,
                             credential_ref=credential_ref)

    def _test(self, record, secret, test_connection) -> bool:
        if test_connection is None:
            return True
        try:
            return bool(test_connection(secret))
        except Exception:
            return False

    def activate(self, *, tenant_id, actor, actor_tenant, actor_roles, credential_ref) -> CredentialRecord:
        self._authorize(tenant_id, actor_tenant, actor_roles)
        with self._lock:
            record = replace(self._record(tenant_id, credential_ref), state=CredentialState.ACTIVE)
            self._records[(tenant_id, credential_ref)] = record
        self.audit.append("credential.activate", tenant_id=tenant_id, actor=actor, credential_ref=credential_ref,
                          version=record.version)
        return record

    def rotate(self, *, tenant_id, actor, actor_tenant, actor_roles, credential_ref, secret: SecretValue,
               test_connection: Callable[[SecretValue | None], bool] | None = None,
               revoke_old: Callable[[SecretValue], None] | None = None) -> CredentialRecord:
        """Stage the new version, test it, then switch atomically. A failed test leaves the old version active."""
        self._authorize(tenant_id, actor_tenant, actor_roles)
        with self._lock:
            current = self._record(tenant_id, credential_ref)
            if current.state is not CredentialState.ACTIVE:
                raise CredentialError("only an active credential can be rotated")
            version = current.version + 1
            self.store.put(tenant_id, credential_ref, version, current.origin, secret)
        if not self._test(current, secret, test_connection):
            self.store.delete(tenant_id, credential_ref, version)
            self.audit.append("credential.rotate", tenant_id=tenant_id, actor=actor, outcome="test_failed",
                              credential_ref=credential_ref)
            raise CredentialError("the new credential failed its connection test; the old one stays active")
        with self._lock:
            old_secret = None
            if revoke_old is not None:
                try:
                    old_secret = self.store.get(tenant_id, credential_ref, current.version, current.origin)
                except CredentialError:
                    old_secret = None
            record = replace(current, version=version, masked=secret.masked(), rotated_at=self.clock())
            self._records[(tenant_id, credential_ref)] = record
            self.store.delete(tenant_id, credential_ref, current.version)
        if old_secret is not None:
            try:
                revoke_old(old_secret)
            except Exception:
                pass
            self.redactor.forget(old_secret.reveal())
        self.audit.append("credential.rotate", tenant_id=tenant_id, actor=actor, credential_ref=credential_ref,
                          version=version, masked=record.masked)
        return record

    def revoke(self, *, tenant_id, actor, actor_tenant, actor_roles, credential_ref, reason: str = "") -> CredentialRecord:
        self._authorize(tenant_id, actor_tenant, actor_roles)
        with self._lock:
            record = replace(self._record(tenant_id, credential_ref), state=CredentialState.REVOKED)
            self._records[(tenant_id, credential_ref)] = record
        self.audit.append("credential.revoke", tenant_id=tenant_id, actor=actor, credential_ref=credential_ref,
                          reason=reason[:200])
        return record

    def delete(self, *, tenant_id, actor, actor_tenant, actor_roles, credential_ref) -> None:
        self._authorize(tenant_id, actor_tenant, actor_roles)
        with self._lock:
            record = self._record(tenant_id, credential_ref)
            self.store.delete(tenant_id, credential_ref)
            self._records[(tenant_id, credential_ref)] = replace(record, state=CredentialState.DELETED, masked="none")
        self.audit.append("credential.delete", tenant_id=tenant_id, actor=actor, credential_ref=credential_ref)

    def list(self, tenant_id: str) -> list[dict]:
        with self._lock:
            return [r.public() for (t, _), r in sorted(self._records.items())
                    if t == tenant_id and r.state is not CredentialState.DELETED]

    # -- resolution (provider adapters only) ------------------------------------------------------
    def resolve(self, *, tenant_id: str, credential_ref: str, origin: str) -> SecretValue | None:
        """Return the active secret for an adapter bound to ``origin``. Never for another tenant or origin."""
        with self._lock:
            record = self._records.get((tenant_id, credential_ref))
        if record is None or record.state is not CredentialState.ACTIVE:
            raise CredentialError("credential is not active")
        if record.origin.rstrip("/") != origin.rstrip("/"):
            self.audit.append("credential.resolve", tenant_id=tenant_id, actor=None, outcome="denied",
                              credential_ref=credential_ref, reason="origin mismatch")
            raise CredentialError("credential is bound to a different provider origin")
        if record.credential_type is CredentialType.LOCAL_NONE:
            return None
        secret = self.store.get(tenant_id, credential_ref, record.version, record.origin)
        self.redactor.register(secret.reveal())
        return secret
