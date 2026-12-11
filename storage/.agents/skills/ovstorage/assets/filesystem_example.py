# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0
"""Path and descriptor handling for the localhost read-only adapter tutorial.

open_file rejects symlinks while walking directory descriptors on supported Unix
systems. The configured root and its ancestors remain trusted. This does not
provide authentication, hard-link isolation or immutable content versioning.
resolve_file is retained only for explicit stable-tree inspection.
"""
from __future__ import annotations

import base64
import binascii
import errno
import os
from datetime import datetime
import json
from pathlib import Path
import re
import stat

MAX_IDENTITY_LENGTH = 4096


class InvalidResource(ValueError):
    """An address or identity is outside this example's accepted format."""


def _address(value: str) -> str:
    # Deliberately use one portable, relative-path grammar. Do not URL-decode here:
    # the HTTP router already decoded its path parameter.
    if (not isinstance(value, str) or not value or len(value) > 4096
            or any(ord(char) < 32 or ord(char) == 127 for char in value)
            or "\\" in value or ":" in value
            or any(part in {"", ".", ".."} for part in value.split("/"))):
        raise InvalidResource("expected a relative file address")
    try:
        if len(value.encode("utf-8")) > 4096:
            raise InvalidResource("file address is too long")
    except UnicodeError as exc:
        raise InvalidResource("invalid file address encoding") from exc
    return value


def resolve_file(root: str | Path, address: str) -> Path:
    """Resolve an existing regular file inside a trusted, stable serving root."""
    address = _address(address)
    serving_root = Path(root).resolve(strict=True)
    if not serving_root.is_dir():
        raise InvalidResource("serving root must be a directory")
    try:
        path = serving_root.joinpath(*address.split("/")).resolve(strict=True)
    except RuntimeError as exc:  # Symlink loops on older Python releases.
        raise InvalidResource("invalid resource path") from exc
    if path == serving_root or not path.is_relative_to(serving_root):
        raise InvalidResource("resource is outside the serving root")
    if not stat.S_ISREG(path.stat().st_mode):
        # FileObject Stat treats an existing directory as a missing file object.
        raise FileNotFoundError("file object unavailable")
    return path


class UnsupportedFilesystem(OSError):
    """This platform lacks the descriptor-relative operations the server needs."""


def supports_descriptor_access() -> bool:
    return (os.open in os.supports_dir_fd and hasattr(os, "O_NOFOLLOW")
            and hasattr(os, "O_DIRECTORY") and hasattr(os, "O_NONBLOCK"))


def open_file(root: str | Path, address: str):
    """Open a regular file below a trusted root without following any symlink.

    Every child lookup is relative to a retained directory descriptor. Concurrent
    directory renaming or replacement by a symlink cannot redirect the next open
    outside that descriptor. Caller owns the returned binary stream and must
    close it. Unsupported platforms fail closed rather than silently using
    resolve-then-open. File contents still need immutable-version semantics if
    the implementation is to satisfy the complete Storage contract.
    """
    parts = _address(address).split("/")
    if not supports_descriptor_access():
        raise UnsupportedFilesystem("descriptor-relative no-follow access unavailable")
    directory = None
    descriptor = None
    try:
        directory = os.open(os.fspath(root), os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        for component in parts[:-1]:
            child = os.open(component, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
                            dir_fd=directory)
            os.close(directory)
            directory = child
        descriptor = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
                             dir_fd=directory)
        if not stat.S_ISREG(os.fstat(descriptor).st_mode):
            raise FileNotFoundError("file object unavailable")
        stream = os.fdopen(descriptor, "rb")
        descriptor = None
        return stream
    except OSError as exc:
        if exc.errno in (errno.ELOOP, errno.ENOTDIR):
            raise InvalidResource("symlink or invalid directory in resource address") from exc
        raise
    finally:
        if descriptor is not None:
            os.close(descriptor)
        if directory is not None:
            os.close(directory)


def create_identity(address: str, modification_time: str) -> str:
    """Encode this example's opaque identity using URL-safe base64."""
    _address(address)
    _timestamp(modification_time)
    payload = json.dumps({"p": address, "t": modification_time},
                         separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    encoded = base64.urlsafe_b64encode(payload).decode("ascii")
    if len(encoded) > MAX_IDENTITY_LENGTH:
        raise InvalidResource("identity is too long")
    return encoded


def _timestamp(value: str) -> None:
    if not isinstance(value, str) or len(value) > 64:
        raise InvalidResource("invalid identity timestamp")
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError as exc:
        raise InvalidResource("invalid identity timestamp") from exc
    if parsed.tzinfo is None:
        raise InvalidResource("identity timestamp requires a time zone")


def _unique_fields(pairs):
    result = {}
    for name, value in pairs:
        if name in result:
            raise InvalidResource("duplicate identity field")
        result[name] = value
    return result


def path_from_identity(identity: str) -> str:
    """Validate an identity; callers must still use open_file for serving."""
    if (not isinstance(identity, str) or not identity or len(identity) > MAX_IDENTITY_LENGTH
            or not re.fullmatch(r"[A-Za-z0-9_-]+={0,2}", identity)):
        raise InvalidResource("invalid resource identity")
    try:
        raw = base64.b64decode(identity, altchars=b"-_", validate=True)
        if base64.urlsafe_b64encode(raw).decode("ascii") != identity:
            raise InvalidResource("noncanonical resource identity")
        payload = json.loads(raw, object_pairs_hook=_unique_fields)
    except (binascii.Error, UnicodeError, ValueError, RecursionError) as exc:
        raise InvalidResource("invalid resource identity") from exc
    if not isinstance(payload, dict) or set(payload) != {"p", "t"}:
        raise InvalidResource("invalid identity fields")
    _timestamp(payload["t"])
    return _address(payload["p"])
