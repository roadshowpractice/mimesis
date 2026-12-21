#!/usr/bin/env python3
"""Grab the legally available Zubkova 2010 sign monograph trial. Anyone can run this.

    python3 fetch_zubkova_2010.py [output_dir]

Downloads ONLY the publisher's free trial PDF (LitRes) for:
  L. G. Zubkova, Printsip znaka v sisteme yazyka
  (The Principle of the Sign in the Language System), Moscow 2010.
The full book is commercial; no open-access full text was found
2026-12-21, so this script does not fetch pirated copies.
Stdlib only, no keys, no login.
"""
import hashlib, json, sys, urllib.request
from pathlib import Path

TRIAL_PDF = "https://www.litres.ru/get_pdf_trial/26072211.pdf"
META = {
    "author": "Zubkova, Lyudmila Georgievna (Л. Г. Зубкова)",
    "title_ru": "Принцип знака в системе языка",
    "title_en": "The Principle of the Sign in the Language System",
    "publisher": "Языки славянской культуры (ЯСК), Moscow",
    "year": 2010,
    "series": "Studia philologica",
    "pages": "752 p.",
    "isbn": "978-5-9551-0403-4",
    "structure": "Part I: the principle of the sign in light of the essential properties of language; trial = 35 PDF pages, title/contents/preface/introduction into Chapter 1, through book p. 36",
    "legal_full_text": "Commercial only: print / LitRes e-book. No OA full PDF found 2026-12-21.",
    "trial_pdf": TRIAL_PDF,
}

def main():
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent
    out.mkdir(parents=True, exist_ok=True)
    data = None
    for attempt in range(3):
        try:
            req = urllib.request.Request(TRIAL_PDF, headers={"User-Agent": "Mozilla/5.0 fetch_zubkova_2010"})
            data = urllib.request.urlopen(req, timeout=60).read()
            break
        except Exception as e:
            if attempt == 2:
                sys.exit(f"Download failed after 3 attempts: {e}")
            print(f"attempt {attempt + 1} failed ({e}); retrying")
    if not data.startswith(b"%PDF"):
        sys.exit(f"Not a PDF ({len(data)} bytes) - trial link may have moved; buy/subscribe instead.")
    pdf = out / "zubkova-2010-trial.pdf"
    pdf.write_bytes(data)
    meta = dict(META, trial_bytes=len(data),
                trial_sha256=hashlib.sha256(data).hexdigest())
    (out / "zubkova-2010.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"OK {pdf} {len(data)} bytes sha256={meta['trial_sha256']}")
    print("Full text: commercial - see zubkova-2010.json legal_full_text")

if __name__ == "__main__":
    main()
