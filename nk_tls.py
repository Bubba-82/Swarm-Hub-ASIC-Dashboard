"""HTTPS for Swarm Hub's own web requests (pools, explorers, update checks).

v1.18.1.2: on some Windows PCs every request to HeliosPool and solo.ckpool.org failed with
"CERTIFICATE_VERIFY_FAILED: unable to get local issuer certificate". Those servers use Let's Encrypt's
newer certificate chain, which ends at "ISRG Root X2". Python (and so the Windows exe) checks certificates
against the Windows certificate store, and Windows only adds roots such as ISRG Root X2 when Windows itself
or Edge needs them (Chrome and Firefox bring their own lists). Until then the root is missing and Python's
check fails, while the same site opens fine in a browser.

`client_context()` trusts the operating system's store **plus** Mozilla's root list (`nk_cacerts`, the same
list Firefox uses; certifi as well when it is installed), so a missing Windows root no longer breaks HTTPS.
Verification stays on: nothing here accepts an untrusted certificate.

`describe_error()` turns network exceptions into short, plain messages ("SSL certificate error: …",
"timed out after 10 s", "DNS lookup failed", …) without URLs (which can hold a payout address)."""

from __future__ import annotations

import logging
import socket
import ssl
import threading
import urllib.error
from typing import Any, Optional

LOG = logging.getLogger("autotune.minerhearth.tls")

_LOCK = threading.Lock()
_CTX: Optional[ssl.SSLContext] = None
_INFO: dict[str, Any] = {}


def _build() -> tuple[ssl.SSLContext, dict[str, Any]]:
    ctx = ssl.create_default_context()  # the OS store (Windows: ROOT + CA stores); verification on
    info: dict[str, Any] = {"os_roots": len(ctx.get_ca_certs()), "bundled_roots": 0, "certifi": False, "openssl": ssl.OPENSSL_VERSION}
    try:  # pragma: no cover - only when certifi is installed
        import certifi  # type: ignore
        ctx.load_verify_locations(cafile=certifi.where())
        info["certifi"] = True
    except Exception:  # noqa: BLE001
        pass
    try:
        import nk_cacerts
        ctx.load_verify_locations(cadata=nk_cacerts.PEM)
        info["bundled_roots"] = int(nk_cacerts.COUNT)
        info["bundle_version"] = nk_cacerts.CERTIFI_VERSION
    except Exception as exc:  # noqa: BLE001
        LOG.warning("Built-in root certificates could not be loaded (%s); using the system store only", exc)
    info["total_roots"] = len(ctx.get_ca_certs())
    return ctx, info


def client_context() -> ssl.SSLContext:
    """A verifying TLS client context: system roots + Mozilla roots. Built once, shared (thread-safe)."""
    global _CTX, _INFO
    with _LOCK:
        if _CTX is None:
            _CTX, _INFO = _build()
            LOG.info("TLS: %s system roots, %s built-in roots, %s", _INFO.get("os_roots"), _INFO.get("bundled_roots"), _INFO.get("openssl"))
        return _CTX


def info() -> dict[str, Any]:
    client_context()
    return dict(_INFO)


def describe_error(exc: BaseException, timeout: Optional[float] = None) -> tuple[str, str]:
    """(kind, message) for a failed request. kind: ssl | timeout | dns | refused | network."""
    e: Any = exc
    if isinstance(e, urllib.error.URLError) and not isinstance(e, urllib.error.HTTPError):
        e = e.reason if isinstance(e.reason, BaseException) else e
    if isinstance(e, ssl.SSLCertVerificationError):
        why = getattr(e, "verify_message", "") or str(e)
        return "ssl", f"SSL certificate error: {str(why)[:120]}"
    if isinstance(e, ssl.SSLError):
        return "ssl", f"TLS connection error ({(getattr(e, 'reason', None) or str(e))!s:.100})"
    if isinstance(e, (socket.timeout, TimeoutError)):
        return "timeout", f"timed out after {timeout:g} s" if timeout else "timed out"
    if isinstance(e, socket.gaierror):
        return "dns", "DNS lookup failed (the pool's name could not be found; check the internet connection)"
    if isinstance(e, ConnectionRefusedError):
        return "refused", "connection refused"
    if isinstance(e, ConnectionResetError):
        return "network", "connection reset by the server"
    text = str(getattr(e, "reason", None) or e or e.__class__.__name__)
    if "CERTIFICATE_VERIFY_FAILED" in text:
        return "ssl", f"SSL certificate error: {text[:120]}"
    if "timed out" in text.lower():
        return "timeout", f"timed out after {timeout:g} s" if timeout else "timed out"
    return "network", f"network error ({text[:120]})"
