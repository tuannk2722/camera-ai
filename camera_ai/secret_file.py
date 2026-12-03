"""Resolve locally provisioned references only after checking the open file's ACL."""

import json
import os
from pathlib import Path
import stat
from urllib.parse import urlsplit

from .replay import SourceError


PROJECT = Path(__file__).resolve().parents[1]


def local_path(path: Path) -> Path:
    if not path.is_absolute() or str(path).startswith("\\\\"):
        raise ValueError("Expected an absolute local path outside the project")
    resolved = path.resolve()
    if resolved.is_relative_to(PROJECT) or str(resolved).startswith("\\\\"):
        raise ValueError("Expected an absolute local path outside the project")
    if os.name == "nt":
        import win32file
        if win32file.GetDriveType(resolved.anchor) == win32file.DRIVE_REMOTE:
            raise ValueError("Expected a local drive")
    return resolved


def validate_uri(uri: str):
    if not isinstance(uri, str) or not uri or any(c.isspace() or ord(c) < 32 for c in uri):
        raise ValueError
    parsed = urlsplit(uri)
    if parsed.scheme not in {"rtsp", "rtsps"} or not parsed.hostname or parsed.port == 0:
        raise ValueError


def _private_handle(file):
    info = os.fstat(file.fileno())
    if not stat.S_ISREG(info.st_mode) or info.st_size > 65536:
        return False
    if os.name != "nt":
        return info.st_uid == os.geteuid() and not (info.st_mode & 0o077)

    import msvcrt
    import win32api
    import win32security as sec

    token = sec.OpenProcessToken(win32api.GetCurrentProcess(), 8)  # TOKEN_QUERY
    sid = sec.GetTokenInformation(token, sec.TokenUser)[0]
    descriptor = sec.GetSecurityInfo(msvcrt.get_osfhandle(file.fileno()), sec.SE_FILE_OBJECT,
                                     sec.OWNER_SECURITY_INFORMATION | sec.DACL_SECURITY_INFORMATION)
    acl = descriptor.GetSecurityDescriptorDacl()
    if descriptor.GetSecurityDescriptorOwner() != sid or acl is None:
        return False
    for i in range(acl.GetAceCount()):
        header, mask, trustee = acl.GetAce(i)
        if header[0] != sec.ACCESS_ALLOWED_ACE_TYPE or trustee != sid:
            return False
    return acl.GetAceCount() > 0


def resolve_source(path: Path, ref: str) -> str:
    try:
        path = local_path(path)
        if not path.is_file():
            raise ValueError
        with path.open("rb") as file:
            if not _private_handle(file):
                raise ValueError
            sources = json.loads(file.read(65537).decode("utf-8-sig"))
        uri = sources[ref.removeprefix("secret://")]
        validate_uri(uri)
        return uri
    except Exception:
        # OS and parser exceptions can include a path or a literal from the secret file.
        raise SourceError("SOURCE_UNAVAILABLE") from None
