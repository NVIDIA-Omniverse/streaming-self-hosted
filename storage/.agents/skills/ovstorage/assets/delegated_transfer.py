# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0
"""Bounded signed-URL transfers for the Storage API client tutorial.

The caller supplies approved HTTPS origins independently of service responses.
This helper deliberately does not implement bearer/cookie-authenticated transfers.
"""
from urllib.parse import urlsplit


class UnsafeTransfer(ValueError):
    """A delegated transfer crossed the caller's configured trust boundary."""


def https_origin(url):
    if not isinstance(url, str) or not url or any(ord(c) <= 32 or ord(c) == 127 for c in url) or "\\" in url:
        raise UnsafeTransfer("Invalid transfer URL")
    try:
        parsed = urlsplit(url)
        port = 443 if parsed.port is None else parsed.port
        if port == 0:
            raise ValueError("Port zero is not an origin")
    except ValueError as exc:
        raise UnsafeTransfer("Invalid transfer origin") from exc
    if (parsed.scheme != "https" or not parsed.hostname or parsed.username is not None
            or parsed.password is not None or parsed.fragment or "%" in parsed.netloc
            or parsed.netloc.endswith(":") or not parsed.hostname.isascii()):
        raise UnsafeTransfer("Transfer requires an unambiguous HTTPS origin")
    return ("https", parsed.hostname.lower(), port)


def transfer_headers(headers):
    result = {}
    seen = set()
    pairs = headers.items() if isinstance(headers, dict) else ((item["name"], item["value"]) for item in (headers or []))
    for name, value in pairs:
        if not isinstance(name, str) or not isinstance(value, str) or not name:
            raise UnsafeTransfer("Invalid transfer header")
        if any(c in name for c in "\r\n:") or any(c in value for c in "\r\n"):
            raise UnsafeTransfer("Invalid transfer header")
        lowered = name.lower()
        if lowered in {"authorization", "proxy-authorization", "cookie", "host"} or lowered in seen:
            raise UnsafeTransfer("Credential, Host or duplicate header requires a separately verified flow")
        result[name] = value
        seen.add(lowered)
    return result


def delegated_request(method, url, *, allowed_origins, headers=None, data=None,
                      stream=False, timeout=(10, 60), ca_bundle=True):
    """Send once; never forward caller credentials or follow an HTTP redirect.

    timeout is a caller-adjustable tutorial budget, not a Storage service default.
    For streaming reads, the caller must consume or close the returned response.
    """
    origin = https_origin(url)
    if origin not in set(allowed_origins):
        raise UnsafeTransfer("Transfer origin is not approved")
    method = method.upper()
    if method not in {"GET", "POST", "PUT"}:
        raise UnsafeTransfer("Unsupported tutorial transfer method")
    clean_headers = transfer_headers(headers)
    if ca_bundle is not True and not (isinstance(ca_bundle, str) and ca_bundle):
        raise UnsafeTransfer("TLS verification must remain enabled")
    import requests
    with requests.Session() as session:
        # No ambient netrc, proxy credentials, cookies or authenticated API session.
        session.trust_env = False
        try:
            response = session.request(method, url, headers=clean_headers, data=data,
                                       stream=stream, timeout=timeout, verify=ca_bundle,
                                       allow_redirects=False)
        except requests.RequestException:
            raise UnsafeTransfer("Transfer transport failed; inspect private diagnostics without logging signed URLs") from None
        if 300 <= response.status_code < 400:
            response.close()
            raise UnsafeTransfer("Transfer redirect refused; verify a new destination independently")
        if response.status_code >= 400:
            status = response.status_code
            response.close()
            raise UnsafeTransfer(f"Transfer returned HTTP {status}")
        if not stream:
            response.close()
        return _SafeResponse(response)


class _SafeResponse:
    """Keep Requests' signed-URL diagnostics out of normal exception output."""
    def __init__(self, response):
        self._response = response

    def __getattr__(self, name):
        return getattr(self._response, name)

    def raise_for_status(self):
        if self._response.status_code >= 400:
            raise UnsafeTransfer(f"Transfer returned HTTP {self._response.status_code}")

    def iter_content(self, **kwargs):
        import requests
        try:
            yield from self._response.iter_content(**kwargs)
        except requests.RequestException:
            raise UnsafeTransfer("Transfer stream failed; signed-URL diagnostics omitted") from None

    def close(self):
        self._response.close()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()



def upload_part(url, method, content, *, upload_headers, return_headers, allowed_origins):
    with delegated_request(method, url, allowed_origins=allowed_origins,
                           headers=upload_headers, data=content) as response:
        requested = {name.lower() for name in return_headers}
        return [(name, value) for name, value in response.headers.items() if name.lower() in requested]
