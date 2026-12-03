"""Estado JSON privado e confirmação de operações desta instância."""
from __future__ import annotations
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import secrets


def read_json(path: Path, default=None):
    if not path.exists() and default is not None:
        return default
    return json.loads(path.read_text(encoding="utf-8-sig"))


def save_json(path: Path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + "." + secrets.token_hex(6) + ".tmp")
    try:
        with temporary.open("x", encoding="utf-8", newline="\n") as stream:
            json.dump(value, stream, ensure_ascii=False, indent=2, allow_nan=False)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def private_path(root: Path, value: str, areas=("data", "temp", "outputs", "security", "config")):
    path = (root / value).resolve()
    if not any(path.is_relative_to((root / area).resolve()) for area in areas):
        raise ValueError("Arquivo fora das áreas privadas desta instância.")
    return path


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def now():
    return datetime.now(timezone.utc).isoformat()


@contextmanager
def lock(path: Path):
    """Lock do SO; encerrou o processo, a exclusão mútua é liberada."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a+b") as stream:
        stream.seek(0, 2)
        if stream.tell() == 0:
            stream.write(b"0"); stream.flush()
        stream.seek(0)
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        try:
            yield
        finally:
            stream.seek(0)
            if os.name == "nt":
                msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(stream, fcntl.LOCK_UN)


def require_confirmation(packet, confirmation, enabled):
    if not enabled:
        raise PermissionError("Transmissão desabilitada na configuração administrativa.")
    if packet.get("status") != "prepared":
        raise ValueError("Pedido não está preparado ou já foi consumido; concilie antes de repetir.")
    if not isinstance(confirmation, str) or not secrets.compare_digest(packet["confirmation"], confirmation):
        raise PermissionError("Confirmação não corresponde à prévia preservada.")
    if digest(packet["request"]) != packet["requestHash"]:
        raise ValueError("O pedido mudou depois da preparação.")
