#!/usr/bin/env python3
"""grab_card.py — capture a video's card/thumbnail as immutable, hashed evidence.

"Card" = the thumbnail image YouTube shows as the hook for the video. When John
says "grab the card", this is the tool.

State model (built so one run cannot corrupt the next):
  * image bytes are named by their sha256 and never overwritten;
  * `card.json` is the current manifest, replaced atomically (tmp + os.replace);
  * `cards.jsonl` is append-only: every capture attempt that changed the current
    card gets a line (video_id, sha256, url, candidate, fetched_at);
  * a rerun is a no-op when the current file exists and hashes to the manifest;
  * --refresh re-fetches; identical bytes -> no new file, different bytes -> a
    new version is added, old versions are kept;
  * public thumbnails only: no cookies, no account.

Layout (default --out):
  <out>/<video_id>/<sha256>.jpg      immutable image
  <out>/<video_id>/card.json         current manifest (atomic)
  <out>/<video_id>/SHA256SUMS        image(s) + manifest
  <out>/cards.jsonl                  append-only capture ledger

Pipeline fit (see CARD_CAPTURE.md): in dl_wm this is an optional `grab_card`
task: false = not requested, true = requested, path string = done. The task
writes only its own key + a `card` block, atomically, and never rewrites raw
metadata or other task state.

Usage:
  grab_card.py --video Z2lmYxG3hZU --source "Jack Cocchiarella" \
      --out /home/chromie/repos/source-classification/data/cards
  grab_card.py --url https://www.youtube.com/watch?v=... [--refresh]
  grab_card.py --metadata path/to/youtube__<id>.json
"""
import argparse
import datetime as dt
import hashlib
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
DEFAULT_OUT = REPO / "data" / "cards"
CANDIDATES = ["maxresdefault", "sddefault", "hqdefault", "mqdefault", "default"]
VIDEO_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")
UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36")


def now_utc():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def jpeg_size(data):
    """(width, height) from a JPEG's SOF marker, or (None, None)."""
    if data[:2] != b"\xff\xd8":
        return None, None
    i = 2
    n = len(data)
    while i + 9 < n:
        if data[i] != 0xFF:
            i += 1
            continue
        marker = data[i + 1]
        if marker in (0xD8, 0xD9, 0x01) or 0xD0 <= marker <= 0xD7:
            i += 2
            continue
        if marker == 0xDA:  # start of scan; no size after this
            return None, None
        seg = (data[i + 2] << 8) | data[i + 3]
        if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7,
                      0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
            h = (data[i + 5] << 8) | data[i + 6]
            w = (data[i + 7] << 8) | data[i + 8]
            return w, h
        i += 2 + seg
    return None, None


def fetch(url, timeout):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "image/*"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.headers.get("Content-Type", ""), r.read()
    except urllib.error.HTTPError as exc:
        return exc.code, (exc.headers.get("Content-Type", "") if exc.headers else ""), b""
    except Exception as exc:  # noqa: BLE001 - recorded below
        return None, str(exc)[:200], b""


def atomic_write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "wb") as fh:
        fh.write(data)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, path)


def atomic_write_json(path, obj):
    atomic_write(path, (json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False) + "\n").encode())


def video_id(a):
    if a.video:
        vid = a.video
    elif a.url:
        m = re.search(r"(?:v=|/shorts/|youtu\.be/)([A-Za-z0-9_-]{11})", a.url)
        vid = m.group(1) if m else ""
    elif a.metadata:
        d = json.loads(Path(a.metadata).read_text(encoding="utf-8"))
        vid = d.get("id") or d.get("vendor_id") or ""
    else:
        vid = ""
    if not VIDEO_RE.match(vid):
        sys.exit(f"could not determine an 11-character video id (got {vid!r})")
    return vid


def main():
    ap = argparse.ArgumentParser(description="capture a video's card/thumbnail as hashed evidence")
    ap.add_argument("--video", help="11-character YouTube video id")
    ap.add_argument("--url", help="video URL")
    ap.add_argument("--metadata", help="compact metadata JSON containing id/url")
    ap.add_argument("--source", default="", help="source label for the ledger")
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    ap.add_argument("--refresh", action="store_true", help="re-fetch even if current")
    ap.add_argument("--timeout", type=float, default=30)
    a = ap.parse_args()

    vid = video_id(a)
    out = Path(a.out).expanduser()
    vdir = out / vid
    vdir.mkdir(parents=True, exist_ok=True)
    manifest_path = vdir / "card.json"
    ledger = out / "cards.jsonl"

    current = None
    if manifest_path.exists():
        current = json.loads(manifest_path.read_text(encoding="utf-8"))
        sel = current.get("selected") or {}
        cur_file = vdir / str(sel.get("file", ""))
        if (not a.refresh and cur_file.exists()
                and sha256_file(cur_file) == sel.get("sha256")):
            print(json.dumps({"video_id": vid, "status": "up-to-date",
                              "file": str(cur_file), "sha256": sel.get("sha256")}))
            return 0

    page = f"https://www.youtube.com/watch?v={vid}"
    attempts, chosen = [], None
    for name in CANDIDATES:
        url = f"https://i.ytimg.com/vi/{vid}/{name}.jpg"
        status, ctype, data = fetch(url, a.timeout)
        rec = {"candidate": name, "url": url, "http_status": status,
               "content_type": ctype, "bytes": len(data)}
        if status == 200 and ctype.startswith("image/") and len(data) > 1000:
            w, h = jpeg_size(data)
            rec["width"], rec["height"] = w, h
            rec["sha256"] = sha256_bytes(data)
            attempts.append(rec)
            if chosen is None and (w is None or w >= 640):
                chosen = dict(rec, data=data)
        else:
            attempts.append(rec)
        if chosen and chosen.get("candidate") == "maxresdefault":
            break

    if not chosen:
        sys.exit(json.dumps({"video_id": vid, "status": "no-card", "attempts": attempts}, indent=1))

    data = chosen.pop("data")
    chosen["fetched_at_utc"] = now_utc()
    chosen["file"] = f"{chosen['sha256']}.jpg"
    img_path = vdir / chosen["file"]
    if not img_path.exists():
        atomic_write(img_path, data)

    prev_files = list((current or {}).get("files") or [])
    if chosen["sha256"] not in {f.get("sha256") for f in prev_files}:
        prev_files.append({k: chosen.get(k) for k in
                           ("sha256", "file", "width", "height", "bytes", "url", "candidate")})
    doc = {
        "video_id": vid,
        "video_url": page,
        "source": a.source or (current or {}).get("source", ""),
        "selected": chosen,
        "attempts": attempts,
        "files": prev_files,
        "recorded_at_utc": now_utc(),
        "tool": "grab_card.py v1",
        "note": "public thumbnail/card; no cookies; image bytes stored by sha256",
    }
    atomic_write_json(manifest_path, doc)
    with open(vdir / "SHA256SUMS", "w", encoding="utf-8") as fh:
        for p in sorted(x for x in vdir.iterdir() if x.is_file() and x.name != "SHA256SUMS"):
            fh.write(f"{sha256_file(p)}  {p.name}\n")
    with open(ledger, "a", encoding="utf-8") as fh:
        fh.write(json.dumps({"video_id": vid, "source": doc["source"],
                             "sha256": chosen["sha256"], "file": chosen["file"],
                             "url": chosen["url"], "candidate": chosen["candidate"],
                             "fetched_at_utc": chosen["fetched_at_utc"],
                             "recorded_at_utc": doc["recorded_at_utc"]},
                            sort_keys=True) + "\n")
        fh.flush()
        os.fsync(fh.fileno())

    print(json.dumps({"video_id": vid, "status": "captured",
                      "file": str(img_path), "sha256": chosen["sha256"],
                      "candidate": chosen["candidate"], "bytes": chosen["bytes"],
                      "width": chosen.get("width"), "height": chosen.get("height"),
                      "url": chosen["url"]}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
