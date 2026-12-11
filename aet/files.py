"""Read originals from a trusted, quiescent local filesystem on POSIX.

Supply a physical path. For example, on macOS the system's /tmp alias is
a symlink. An owner creating a private temporary directory can obtain its
physical path before accepting any evidence into it.
"""

import hashlib
import os
import stat
from contextlib import contextmanager
from pathlib import Path

from .contracts import (
    MAX_ARTIFACT_BYTES as MAX_ARTIFACT,
    MAX_ENTRIES as MAX_FILES,
    MAX_MANIFEST_BYTES as MAX_MANIFEST,
    MAX_TOTAL_BYTES as MAX_TOTAL,
    Invalid,
    validate_artifact_name,
)


CHUNK = 64 * 1024


@contextmanager
def _bounded_io():
    if (os.name != "posix" or not hasattr(os, "O_NOFOLLOW")
            or not hasattr(os, "O_DIRECTORY") or os.scandir not in os.supports_fd
            or os.open not in os.supports_dir_fd or os.stat not in os.supports_dir_fd
            or os.stat not in os.supports_follow_symlinks):
        raise Invalid("filesystem verification requires POSIX descriptor-relative reads")
    try:
        yield
    except FileNotFoundError:
        raise Invalid("a required file or directory is missing") from None
    except PermissionError:
        raise Invalid("permission denied while reading evidence") from None
    except OSError:
        raise Invalid("cannot read evidence. Check access and use a physical path without links") from None


def _path(value):
    try:
        path = Path(value)
    except TypeError:
        raise Invalid("expected a filesystem path") from None
    try:
        os.fsencode(path)
    except UnicodeError:
        raise Invalid("filesystem path contains an unsupported character") from None
    if ".." in path.parts or "\0" in str(path) or path.anchor == "//":
        raise Invalid("use a local path without parent traversal")
    return path


@contextmanager
def _directory(path):
    # Anchor each lookup at an open directory. O_NOFOLLOW applies separately
    # to every component, rather than just to the last component of the path.
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    current = os.open(path.anchor or ".", flags)
    try:
        parts = path.parts[1:] if path.anchor else path.parts
        for part in parts:
            child = os.open(part, flags, dir_fd=current)
            os.close(current)
            current = child
        yield current
    finally:
        os.close(current)


def _identity(info):
    return (info.st_dev, info.st_ino, info.st_mode, info.st_nlink,
            info.st_size, info.st_mtime_ns, info.st_ctime_ns)


@contextmanager
def _regular(parent, name, limit):
    before = os.stat(name, dir_fd=parent, follow_symlinks=False)
    if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
        raise Invalid("evidence must be a regular file with a single link")
    if before.st_size > limit:
        raise Invalid("evidence exceeds the file or aggregate byte limit")
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    with os.fdopen(os.open(name, flags, dir_fd=parent), "rb", buffering=0) as stream:
        initial = _identity(before)
        if _identity(os.fstat(stream.fileno())) != initial:
            raise Invalid("evidence changed before reading")
        yield stream, before.st_size
        if (_identity(os.fstat(stream.fileno())) != initial
                or _identity(os.stat(name, dir_fd=parent, follow_symlinks=False)) != initial):
            raise Invalid("evidence changed while reading")


def read_manifest(path):
    """Read an original manifest as at most 128 KiB of uninterpreted bytes."""
    with _bounded_io():
        path = _path(path)
        if not path.name:
            raise Invalid("expected a manifest filename")
        with _directory(path.parent) as parent, _regular(parent, path.name, MAX_MANIFEST) as item:
            stream, size = item
            data = stream.read(size + 1)
            if len(data) != size:
                raise Invalid("manifest size changed while reading")
            return data


def _measure(parent, name, limit):
    hasher = hashlib.sha256()
    count = 0
    with _regular(parent, name, limit) as (stream, size):
        while True:
            chunk = stream.read(min(CHUNK, size - count + 1))
            if not chunk:
                break
            count += len(chunk)
            if count > size:
                raise Invalid("artifact grew while reading")
            hasher.update(chunk)
        if count != size:
            raise Invalid("artifact size changed while reading")
    return {"bytes": count, "sha256": hasher.hexdigest()}


def measure_artifacts(directory, names):
    """Return observed sizes and digests for an exact, flat directory inventory."""
    expected = set()
    if isinstance(names, (str, bytes)):
        raise Invalid("expected a collection of artifact names")
    try:
        requested = iter(names)
    except TypeError:
        raise Invalid("expected a collection of artifact names") from None
    for name in requested:
        validate_artifact_name(name)
        if name in expected or len(expected) >= MAX_FILES:
            raise Invalid("artifact names must be unique and within the file-count limit")
        expected.add(name)

    with _bounded_io(), _directory(_path(directory)) as parent:
        initial = _identity(os.fstat(parent))
        found = set()
        with os.scandir(parent) as entries:
            for entry in entries:
                if entry.name not in expected:
                    raise Invalid("originals directory contains an unexpected entry")
                found.add(entry.name)
        if found != expected:
            raise Invalid("required original artifact is missing")
        result = {}
        remaining = MAX_TOTAL
        for name in sorted(found):
            result[name] = _measure(parent, name, min(remaining, MAX_ARTIFACT))
            remaining -= result[name]["bytes"]
        if _identity(os.fstat(parent)) != initial:
            raise Invalid("originals directory changed while reading")
        return result
