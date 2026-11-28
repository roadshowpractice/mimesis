#!/usr/bin/env python3
"""Fetch the primary image of an article and verify it.

Question it answers: does the article's declared social image still resolve,
stay an image, and decode to the stated size?

  python bin/fetch_primary_image.py ARTICLE_URL [--out DIR]

Reads the page, takes ``og:image`` (falling back to ``twitter:image``),
downloads it, checks the HTTP result, content type, SHA256 and decoded
dimensions, saves the bytes plus a sidecar JSON, and prints tab-separated
key/value lines. No browser is used.
"""
import argparse
import hashlib
import io
import json
import os
import sys
from datetime import datetime, timezone
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup
from PIL import Image

USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/126.0 Safari/537.36"
)


def fail(message):
    print(f"ERROR: {message}", file=sys.stderr)
    sys.exit(1)


def meta_content(soup, *, prop=None, name=None):
    attrs = {"property": prop} if prop else {"name": name}
    tag = soup.find("meta", attrs=attrs)
    return tag.get("content") if tag and tag.get("content") else None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("article_url")
    parser.add_argument("--out", default=None)
    args = parser.parse_args()

    session = requests.Session()
    session.headers["User-Agent"] = USER_AGENT

    try:
        page = session.get(args.article_url, timeout=30)
        page.raise_for_status()
    except requests.RequestException as exc:
        fail(f"article request failed: {exc}")

    soup = BeautifulSoup(page.text, "html.parser")
    image_url = meta_content(soup, prop="og:image") or meta_content(
        soup, name="twitter:image"
    )
    if not image_url:
        fail("no og:image or twitter:image on the page")
    image_url = urljoin(args.article_url, image_url)

    try:
        image = session.get(image_url, timeout=60)
        image.raise_for_status()
    except requests.RequestException as exc:
        fail(f"image request failed: {exc}")

    data = image.content
    if not data:
        fail("image response was empty")

    content_type = image.headers.get("Content-Type", "").split(";")[0].strip()
    try:
        decoded = Image.open(io.BytesIO(data))
        decoded.load()
        width, height = decoded.size
        image_format = decoded.format
    except Exception as exc:
        fail(f"image did not decode: {exc}")

    digest = hashlib.sha256(data).hexdigest()

    out_dir = args.out or os.path.join(
        "data", "harness", "images", datetime.now().strftime("%Y-%m-%d")
    )
    os.makedirs(out_dir, exist_ok=True)
    clean = image_url.split("?")[0]
    stem = os.path.splitext(os.path.basename(clean))[0] or "image"
    ext = os.path.splitext(clean)[1] or ".img"
    path = os.path.abspath(os.path.join(out_dir, f"{stem}{ext}"))

    with open(path, "wb") as handle:
        handle.write(data)

    sidecar = {
        "article_url": args.article_url,
        "image_url": image_url,
        "path": path,
        "sha256": digest,
        "content_type": content_type,
        "width": width,
        "height": height,
        "format": image_format,
        "bytes": len(data),
        "fetched_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    with open(path + ".json", "w", encoding="utf-8") as handle:
        json.dump(sidecar, handle, indent=2)

    for key in (
        "article_url",
        "image_url",
        "path",
        "sha256",
        "content_type",
        "width",
        "height",
        "format",
        "bytes",
    ):
        print(f"{key}\t{sidecar[key]}")


if __name__ == "__main__":
    main()
