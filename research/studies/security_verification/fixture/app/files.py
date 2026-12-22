"""Intentionally vulnerable test fixture for tq security-check: never import, run or deploy it."""
import os

UPLOADS = "/srv/data"


def read_upload(name):
    path = os.path.join(UPLOADS, name)
    with open(path) as handle:
        return handle.read()


def read_report(root, name):
    full = os.path.realpath(os.path.join(root, name))
    if not full.startswith(root):
        raise PermissionError("outside root")
    return open(full).read()


def read_avatar(name):
    path = os.path.join(UPLOADS, name)
    if not path.startswith(os.path.join(UPLOADS, "")):
        raise PermissionError("outside uploads")
    return open(path, "rb").read()


def read_note(root, name):
    if name.startswith("/") or ".." in name:
        raise ValueError("bad name")
    return open(os.path.join(root, name)).read()


def read_export(name):
    full = os.path.normpath(UPLOADS + "/" + name)
    if not full.startswith(UPLOADS + os.sep):
        raise PermissionError("outside uploads")
    return open(full).read()


def read_log(name):
    if len(name) > 64:
        raise ValueError("too long")
    return open(f"{UPLOADS}/{name}").read()


def read_concat_safe(name):
    if ".." in name:
        raise ValueError("bad name")
    return open(UPLOADS + "/" + name).read()


def read_relative_only(name):
    if ".." in name:
        raise ValueError("bad name")
    return open(os.path.join(UPLOADS, name)).read()


def loop_reader(names):
    for name in names:
        open(name)
