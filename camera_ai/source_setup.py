"""Provision a new private JSON source file under the Windows gateway account."""

import argparse
from getpass import getpass
import json
from pathlib import Path
import re
import sys

from .secret_file import local_path, validate_uri


def write_new(path, sources):
    import ntsecuritycon
    import pywintypes
    import win32api
    import win32con
    import win32file
    import win32security as sec

    path = local_path(path)
    data = json.dumps(sources).encode("ascii")
    if len(data) > 65536:
        raise ValueError("File exceeds 64 KiB")
    token = sec.OpenProcessToken(win32api.GetCurrentProcess(), win32con.TOKEN_QUERY)
    sid = sec.GetTokenInformation(token, sec.TokenUser)[0]
    acl = sec.ACL()
    acl.AddAccessAllowedAce(sec.ACL_REVISION, ntsecuritycon.FILE_ALL_ACCESS, sid)
    descriptor = sec.SECURITY_DESCRIPTOR()
    descriptor.SetSecurityDescriptorOwner(sid, False)
    descriptor.SetSecurityDescriptorDacl(True, acl, False)
    descriptor.SetSecurityDescriptorControl(sec.SE_DACL_PROTECTED, sec.SE_DACL_PROTECTED)
    attrs = pywintypes.SECURITY_ATTRIBUTES()
    attrs.SECURITY_DESCRIPTOR = descriptor
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        handle = win32file.CreateFile(str(path), win32con.GENERIC_WRITE, 0, attrs,
                                      win32con.CREATE_NEW, win32con.FILE_ATTRIBUTE_NORMAL, None)
    except pywintypes.error as exc:
        raise OSError("Could not create private file") from exc
    try:
        win32file.WriteFile(handle, data)
        win32file.FlushFileBuffers(handle)
    finally:
        handle.Close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path)
    parser.add_argument("aliases", nargs="+")
    args = parser.parse_args()
    if not sys.stdin.isatty() or sys.platform != "win32":
        parser.error("Run interactively as the Windows gateway user")
    if len(set(args.aliases)) != len(args.aliases) or any(
            not re.fullmatch(r"[A-Za-z0-9_-]{1,171}", alias) for alias in args.aliases):
        parser.error("Expected unique aliases using letters, digits, hyphen or underscore")
    sources = {}
    try:
        for alias in args.aliases:
            uri = getpass(f"RTSP URI for {alias}: ")
            validate_uri(uri)
            sources[alias] = uri
        write_new(args.file, sources)
    except (OSError, ValueError):
        parser.exit(1, "Could not create source file. Check URI, file location, ACL and that the file is new.\n")


if __name__ == "__main__":
    main()
