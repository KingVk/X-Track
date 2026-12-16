"""Make gallery-dl's requests look like Chrome TLS (fixes X/Cloudflare JA3 blocks).

Clash `global-client-fingerprint` only affects the proxy outbound handshake; it does
NOT change the ClientHello of local Python OpenSSL. gallery-dl uses `requests`, so
downloads to x.com can fail with SSL UNEXPECTED_EOF even when a browser works.

We optionally route `requests.Session` through curl_cffi with impersonate=chrome.
"""

from __future__ import annotations

import io
import logging
from typing import Any, Optional

log = logging.getLogger("xtrack.chrome_tls")

_PATCHED = False


class _RawBody:
    """Minimal urllib3-like raw body for gallery-dl's HTTP downloader."""

    def __init__(self, data: bytes):
        self._buf = io.BytesIO(data)
        self.chunked = False
        self.decode_content = True
        self.version = 11

    def read(self, amt: Optional[int] = None) -> bytes:
        if amt is None:
            return self._buf.read()
        return self._buf.read(amt)

    def stream(self, amt: int = 65536, decode_content: Any = None):
        while True:
            chunk = self._buf.read(amt)
            if not chunk:
                break
            yield chunk

    def close(self) -> None:
        self._buf.close()

    def release_conn(self) -> None:
        pass


def _to_requests_response(curl_resp: Any, requests_mod: Any) -> Any:
    """Convert curl_cffi response into a buffered requests.Response."""
    data = curl_resp.content if curl_resp.content is not None else b""
    resp = requests_mod.Response()
    resp.status_code = int(getattr(curl_resp, "status_code", 0) or 0)
    resp.url = str(getattr(curl_resp, "url", "") or "")
    resp.encoding = getattr(curl_resp, "encoding", None)
    reason = getattr(curl_resp, "reason", None)
    resp.reason = reason if reason is not None else ""
    try:
        resp.headers = requests_mod.structures.CaseInsensitiveDict(
            dict(getattr(curl_resp, "headers", {}) or {})
        )
    except Exception:
        resp.headers = requests_mod.structures.CaseInsensitiveDict()
    resp._content = data
    resp.raw = _RawBody(data)
    resp._content_consumed = True
    return resp


def apply_chrome_tls_patch() -> bool:
    """Patch requests.Session to use curl_cffi Chrome impersonation. Idempotent."""
    global _PATCHED
    if _PATCHED:
        return True
    try:
        from curl_cffi import requests as creq
        import requests
    except Exception as exc:  # noqa: BLE001
        log.warning("chrome TLS patch unavailable: %s", exc)
        return False

    class ChromeSession(requests.Session):
        def __init__(self, *args: Any, **kwargs: Any):
            super().__init__(*args, **kwargs)
            self._curl = creq.Session()

        def request(self, method: str, url: str, **kwargs: Any):
            headers = kwargs.pop("headers", None)
            if headers is None:
                headers = {}
            else:
                try:
                    headers = dict(headers)
                except Exception:
                    headers = dict(headers.items())

            jar = self.cookies.get_dict()
            if jar:
                extra = "; ".join(f"{k}={v}" for k, v in jar.items())
                if "Cookie" in headers:
                    headers["Cookie"] = f"{headers['Cookie']}; {extra}"
                elif "cookie" in headers:
                    headers["cookie"] = f"{headers['cookie']}; {extra}"
                else:
                    headers["Cookie"] = extra

            timeout = kwargs.pop("timeout", 60)
            if isinstance(timeout, tuple):
                timeout = timeout[-1] if timeout else 60

            proxies = kwargs.pop("proxies", None)
            allow_redirects = kwargs.pop("allow_redirects", True)
            data = kwargs.pop("data", None)
            json_body = kwargs.pop("json", None)
            params = kwargs.pop("params", None)
            kwargs.pop("cookies", None)
            # Always buffer into a real requests.Response (gallery-dl expects .raw / iter_content)
            kwargs.pop("stream", None)
            for key in ("hooks", "cert", "verify", "auth", "files"):
                kwargs.pop(key, None)

            curl_resp = self._curl.request(
                method,
                url,
                headers=headers,
                timeout=timeout,
                proxies=proxies,
                allow_redirects=allow_redirects,
                data=data,
                json=json_body,
                params=params,
                impersonate="chrome",
            )
            return _to_requests_response(curl_resp, requests)

    requests.Session = ChromeSession  # type: ignore[misc, assignment]
    _PATCHED = True
    log.info("enabled Chrome TLS impersonation via curl_cffi")
    return True
