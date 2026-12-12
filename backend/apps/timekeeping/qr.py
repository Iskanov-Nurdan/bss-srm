"""Ротируемые QR-токены точек отметки (WORKFORCE §3.3)."""

import base64
import hashlib
import hmac
import time

WINDOW_SECONDS = 30


def _window(ts=None):
    return int((ts if ts is not None else time.time()) // WINDOW_SECONDS)


def token_for(checkpoint, window=None):
    w = _window() if window is None else window
    msg = f"{checkpoint.pk}:{w}".encode()
    digest = hmac.new(checkpoint.qr_secret.encode(), msg, hashlib.sha256).digest()
    return base64.b32encode(digest).decode()[:16]


def verify(checkpoint, token, ts=None):
    if not token or len(token) != 16:
        return False
    w = _window(ts)
    return any(hmac.compare_digest(token_for(checkpoint, w - d), token.upper()) for d in (0, 1))


def expires_in(ts=None):
    now = time.time() if ts is None else ts
    return int(WINDOW_SECONDS - (now % WINDOW_SECONDS)) + WINDOW_SECONDS
