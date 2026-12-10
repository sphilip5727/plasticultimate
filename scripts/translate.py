"""Free, keyless machine translation into English for non-English news items.

Tries Google's public web endpoint first (no key, no billing), then falls back to
MyMemory's free anonymous tier. If both fail, returns None and the caller leaves the
article untranslated so the next run can retry. Standard library only.
"""

import json
import re
import ssl
import time
import urllib.parse
import urllib.request

UA = "Mozilla/5.0 (compatible; PlasticUltimateNews/1.0)"
TIMEOUT = 20
SSL_CTX = ssl.create_default_context()
MYMEMORY_MAX = 480  # MyMemory rejects queries over 500 bytes-ish; chunk below that


def _fetch_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=TIMEOUT, context=SSL_CTX) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _google(text, src):
    url = "https://translate.googleapis.com/translate_a/single?" + urllib.parse.urlencode(
        {"client": "gtx", "sl": src, "tl": "en", "dt": "t", "q": text}
    )
    data = _fetch_json(url)
    out = "".join(seg[0] for seg in data[0] if seg and seg[0])
    return out.strip() or None


def _chunks(text, limit):
    """Split on sentence boundaries so each piece fits MyMemory's length limit."""
    parts = re.split(r"(?<=[.!?。！？])\s*", text)
    chunk = ""
    for part in parts:
        while len(part) > limit:  # a single overlong sentence: hard-split
            if chunk:
                yield chunk
                chunk = ""
            yield part[:limit]
            part = part[limit:]
        if len(chunk) + len(part) + 1 > limit and chunk:
            yield chunk
            chunk = ""
        chunk = f"{chunk} {part}".strip()
    if chunk:
        yield chunk


def _mymemory(text, src):
    out = []
    for piece in _chunks(text, MYMEMORY_MAX):
        url = "https://api.mymemory.translated.net/get?" + urllib.parse.urlencode(
            {"q": piece, "langpair": f"{src}|en"}
        )
        data = _fetch_json(url)
        if data.get("quotaFinished") or str(data.get("responseStatus")) != "200":
            return None
        translated = (data.get("responseData") or {}).get("translatedText") or ""
        if not translated or "MYMEMORY WARNING" in translated.upper():
            return None
        out.append(translated)
        time.sleep(0.3)
    import html as html_mod

    return html_mod.unescape(" ".join(out)).strip() or None


def translate(text, src):
    """Translate `text` from language `src` into English. None on failure."""
    if not text or not text.strip() or src == "en":
        return text
    for backend in (_google, _mymemory):
        try:
            result = backend(text, src)
        except Exception:
            result = None
        if result:
            return result
    return None
