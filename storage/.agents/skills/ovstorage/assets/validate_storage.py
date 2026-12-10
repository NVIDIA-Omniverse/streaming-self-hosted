# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0
"""Opt-in Discovery-selected REST write/read smoke check; no automatic cleanup.

Contracts: Auto Discovery 1.1.1 catalog schema 2, and Storage API beta.3
client_example_include.html REST upload/download. This checks the advertised
v1alpha/v1beta fileobject route, not every service, auth policy or transfer mode.
Exit 0 = observed exact-byte roundtrip, 1 = attempted check failed, 2 = blocked.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
from urllib.error import HTTPError, URLError
from urllib.parse import quote, unquote, urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener
import uuid


class Blocked(Exception):
    pass


class Failed(Exception):
    pass


def url_parts(value):
    if not isinstance(value, str) or any(ord(c) < 33 for c in value) or "\\" in value:
        raise Blocked("A URL contains invalid characters")
    try:
        parts = urlsplit(value)
        parts.port
    except ValueError as exc:
        raise Blocked("A URL is malformed") from exc
    if parts.scheme not in {"http", "https"} or not parts.hostname or parts.username or parts.password or parts.query or parts.fragment:
        raise Blocked("Use an HTTP(S) URL without credentials, query or fragment")
    if parts.scheme == "http" and parts.hostname not in {"127.0.0.1", "::1"}:
        raise Blocked("HTTP is supported only on explicit loopback; preserve TLS elsewhere")
    if any(segment in {".", ".."} for segment in unquote(parts.path).split("/")):
        raise Blocked("URL path traversal is unsupported")
    return parts


def read_token(filename):
    if not filename:
        return None
    path = Path(filename).absolute()
    for node in (path, *path.parents):
        info = node.lstat()
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400:
            raise Blocked("Token file and parent directories must not be links")
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_size > 8192:
        raise Blocked("Token reference must name a bounded regular file")
    if os.name == "posix" and (info.st_uid != os.getuid() or info.st_mode & 0o077):
        raise Blocked("Token file must be owned by this user and private")
    descriptor = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0))
    with os.fdopen(descriptor, "rb") as stream:
        opened = os.fstat(stream.fileno())
        if not stat.S_ISREG(opened.st_mode) or (opened.st_dev, opened.st_ino) != (info.st_dev, info.st_ino):
            raise Blocked("Token file changed while opening")
        if os.name == "posix" and (opened.st_uid != os.getuid() or opened.st_mode & 0o077):
            raise Blocked("Opened token file must remain owned by this user and private")
        raw = stream.read(8193)
    try:
        token = raw.decode("ascii").strip()
    except UnicodeDecodeError as exc:
        raise Blocked("Token must be ASCII") from exc
    if len(raw) > 8192 or not token or not re.fullmatch(r"[A-Za-z0-9._~+/-]+=*", token):
        raise Blocked("Token is empty, too large or malformed")
    return token


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def request(method, url, token=None, body=None, limit=1024 * 1024):
    headers = {"Content-Type": "application/octet-stream"} if body is not None else {}
    if token:
        headers["Authorization"] = "Bearer " + token
    # Do not route protected requests through an inherited proxy or follow a redirect.
    opener = build_opener(ProxyHandler({}), NoRedirect())
    try:
        response = opener.open(Request(url, data=body, headers=headers, method=method), timeout=15)
    except HTTPError as response_error:
        response = response_error
    except (OSError, URLError) as exc:
        raise Failed("HTTP connection or TLS validation failed") from exc
    with response:
        if response.code not in {200, 201, 204, 404}:
            return response.code, b""
        data = response.read(limit + 1)
        if len(data) > limit:
            raise Failed("Response exceeded the smoke-test size bound")
        return response.code, data


def select_route(catalog, service_name, approved_base):
    url_parts(approved_base)
    if catalog.get("schema-version") != 2:
        raise Blocked("This helper requires Discovery schema 2; adapt from the selected older contract")
    services = catalog.get("services")
    if not isinstance(services, list):
        raise Failed("Discovery services must be an array")
    selected = [s for s in services if isinstance(s, dict) and s.get("name") == service_name]
    if len(selected) != 1:
        raise Blocked("Select exactly one advertised Storage service name")
    rest = selected[0].get("rest", {})
    if not isinstance(rest, dict) or not isinstance(rest.get("url"), str) or rest["url"].rstrip("/") != approved_base.rstrip("/"):
        raise Blocked("Advertised REST base does not match the caller-approved Storage base")
    endpoints = rest.get("endpoints", [])
    if not isinstance(endpoints, list):
        raise Failed("Advertised REST endpoints must be an array")
    fileobjects = [e for e in endpoints if isinstance(e, dict) and e.get("name") == "fileobject"]
    if len(fileobjects) != 1:
        raise Blocked("The selected service must advertise exactly one REST fileobject capability")
    versions = fileobjects[0].get("versions", {})
    if not isinstance(versions, dict):
        raise Failed("Fileobject versions must be an object")
    for version in ("v1beta", "v1alpha"):
        if version not in versions:
            continue
        definition = versions[version]
        prefix = definition.get("path") if isinstance(definition, dict) else None
        if not isinstance(prefix, str) or not re.fullmatch(r"/(?:[A-Za-z0-9_-]+/)*[A-Za-z0-9_-]+/?", prefix):
            raise Blocked("Advertised fileobject path is missing or unsupported")
        return approved_base.rstrip("/") + prefix.rstrip("/") + "/fileobject/by-address/", version, prefix
    raise Blocked("No supported REST fileobject version is advertised; do not infer REST from gRPC")


def required(env, name):
    value = env.get(name, "")
    if not value:
        raise Blocked("Required input missing: " + name)
    return value


def run(env, transport=request):
    observed = {}
    try:
        if env.get("VALIDATION_ALLOW_WRITE") != "yes":
            raise Blocked("Set VALIDATION_ALLOW_WRITE=yes only for an authorized disposable resource prefix")
        discovery = required(env, "VALIDATION_DISCOVERY_URL")
        approved = required(env, "VALIDATION_STORAGE_BASE_URL")
        service = required(env, "VALIDATION_STORAGE_SERVICE")
        prefix = required(env, "VALIDATION_RESOURCE_PREFIX")
        mode = required(env, "VALIDATION_AUTH_MODE")
        url_parts(discovery)
        url_parts(approved)
        resource = urlsplit(prefix)
        if resource.scheme not in {"https", "http", "file-storage"} or not resource.netloc or resource.username or resource.password or resource.query or resource.fragment or "\\" in prefix or any(ord(c) < 33 for c in prefix):
            raise Blocked("Use an http/https/file-storage backend address without credentials, query or fragment; other schemes need their verified client procedure")
        if any(segment in {".", ".."} for segment in unquote(resource.path).split("/")):
            raise Blocked("Resource prefix must not contain traversal")
        if mode not in {"anonymous", "bearer"}:
            raise Blocked("VALIDATION_AUTH_MODE must explicitly select anonymous or bearer")
        token_path = env.get("VALIDATION_TOKEN_FILE", "")
        if mode == "bearer" and not token_path:
            raise Blocked("Bearer mode requires a protected VALIDATION_TOKEN_FILE")
        if mode == "anonymous" and token_path:
            raise Blocked("Anonymous mode must not silently discard a supplied token reference")
        token = read_token(token_path)
        discovery_token = read_token(env.get("VALIDATION_DISCOVERY_TOKEN_FILE", ""))
        status, data = transport("GET", discovery, discovery_token)
        if status != 200:
            raise Failed("Discovery GET returned HTTP " + str(status))
        try:
            catalog = json.loads(data)
        except (ValueError, UnicodeError) as exc:
            raise Failed("Discovery returned invalid JSON") from exc
        if not isinstance(catalog, dict):
            raise Failed("Discovery catalog must be an object")
        route, version, path = select_route(catalog, service, approved)
        address = prefix.rstrip("/") + "/skills-check-" + uuid.uuid4().hex + ".bin"
        url = route + quote(address, safe="")
        observed.update(schema_version=2, service=service, transport="rest", version=version, path=path, resource_address=address)
        status, _ = transport("HEAD", url, token)
        if status != 404:
            raise Failed("Fresh disposable address must return HTTP 404 before writing; observed " + str(status))
        payload = b"Storage functional smoke check\n" + uuid.uuid4().hex.encode("ascii")
        status, _ = transport("PUT", url + "?data_object_size=" + str(len(payload)), token, payload)
        if status == 300:
            raise Blocked("Upload requires the documented redirect/multipart flow; this bounded body-only check did not complete")
        if status != 201:
            raise Failed("Storage PUT returned HTTP " + str(status))
        observed["object_written"] = True
        status, returned = transport("GET", url, token, limit=len(payload))
        if status == 300:
            raise Blocked("Download requires the documented transfer flow; the object is retained but roundtrip is unverified")
        if status != 200:
            raise Failed("Storage GET returned HTTP " + str(status))
        if returned != payload:
            raise Failed("Storage readback bytes differ from the bytes written")
        observed.update(bytes=len(payload), sha256=hashlib.sha256(payload).hexdigest())
        return {"status": "passed", "scope": "Discovery-selected disposable REST write/read only; object retained", **observed}
    except Blocked as exc:
        return {"status": "blocked", "reason": str(exc), **observed}
    except Failed as exc:
        return {"status": "failed", "reason": str(exc), **observed}
    except (OSError, ValueError, TypeError) as exc:
        # Avoid leaking credential paths, request URLs or response bodies in exception text.
        return {"status": "blocked", "reason": "Invalid local prerequisite: " + type(exc).__name__, **observed}


if __name__ == "__main__":
    result = run(os.environ)
    print(json.dumps(result, sort_keys=True))
    sys.exit({"passed": 0, "failed": 1, "blocked": 2}[result["status"]])
