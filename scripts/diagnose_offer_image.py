from __future__ import annotations

import hashlib
import urllib.request

URL = "https://appack.de/rest-api/public/workbook/worksheet-image/63a1a106e4b044b560631975/6b2106d8a2a8ae310bdcc8c9"

req = urllib.request.Request(
    URL,
    headers={
        "User-Agent": "Mozilla/5.0",
        "Accept": "image/avif,image/webp,image/apng,image/svg+xml,image/*,*/*;q=0.8",
    },
)

try:
    with urllib.request.urlopen(req, timeout=30) as r:
        body = r.read()
        print("status:", r.status)
        print("content-type:", r.headers.get("Content-Type"))
        print("content-length:", r.headers.get("Content-Length"))
        print("content-disposition:", r.headers.get("Content-Disposition"))
        print("cache-control:", r.headers.get("Cache-Control"))
        print("body-bytes:", len(body))
        print("sha256:", hashlib.sha256(body).hexdigest())
        print("first-32-bytes-hex:", body[:32].hex())

        magic = body[:16]
        kind = "unknown"
        if body.startswith(b"\xff\xd8\xff"):
            kind = "jpeg"
        elif body.startswith(b"\x89PNG\r\n\x1a\n"):
            kind = "png"
        elif body.startswith(b"GIF87a") or body.startswith(b"GIF89a"):
            kind = "gif"
        elif body.startswith(b"RIFF") and body[8:12] == b"WEBP":
            kind = "webp"
        elif body.lstrip().startswith(b"<"):
            kind = "html/xml"
        elif body.lstrip().startswith((b"{", b"[")):
            kind = "json/text"
        print("detected-kind:", kind)

        if kind in {"jpeg", "png", "gif", "webp"}:
            ext = "jpg" if kind == "jpeg" else kind
            path = f"/tmp/offer.{ext}"
            with open(path, "wb") as f:
                f.write(body)
            print("saved:", path)
except Exception as exc:
    print("error:", type(exc).__name__, str(exc))
    raise
