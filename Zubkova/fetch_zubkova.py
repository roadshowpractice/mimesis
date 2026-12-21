#!/usr/bin/env python3
"""Grab the legally available Zubkova material. Anyone can run this.

    python3 fetch_zubkova.py [output_dir]

Downloads ONLY the publisher's free trial PDF (LitRes) for:
  L. G. Zubkova, Evolyutsiya predstavleniy o Yazyke
  (Evolution of Representations about Language), Moscow 2015.
The full book is commercial (print / LitRes / Biblioclub subscription);
no open-access full text was found 2026-12-20, so this script does
not fetch pirated copies. Stdlib only, no keys, no login.
"""
import hashlib, json, sys, urllib.request
from pathlib import Path

TRIAL_PDF = "https://www.litres.ru/get_pdf_trial/26072627.pdf"
META = {
    "author": "Zubkova, Lyudmila Georgievna (Л. Г. Зубкова)",
    "title_ru": "Эволюция представлений о Языке",
    "title_en": "Evolution of Representations about Language",
    "publisher": "Языки славянской культуры (ЯСК), Moscow",
    "year": 2015,
    "series": "Studia philologica",
    "pages": "755, [5] p., [1] leaf of plates (catalogues also say 760/761)",
    "isbn_print": "978-5-94456-211-0",
    "isbn_electronic": "978-5-94457-211-0",
    "bibliography": "pp. 737-755",
    "structure": "Part I: language re external/internal world of man; Part II: language as a system of signs",
    "legal_full_text": "Commercial only: print, LitRes e-book, Biblioclub id=466775 (subscription). No OA full PDF found 2026-12-20.",
    "trial_pdf": TRIAL_PDF,
    "catalogue": "https://www.tulips.tsukuba.ac.jp/opac/en/volume/3301227",
}

def main():
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent
    out.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(TRIAL_PDF, headers={"User-Agent": "Mozilla/5.0 fetch_zubkova"})
    data = urllib.request.urlopen(req, timeout=60).read()
    if not data.startswith(b"%PDF"):
        sys.exit(f"Not a PDF ({len(data)} bytes) - trial link may have moved; buy/subscribe instead.")
    pdf = out / "zubkova-2015-trial.pdf"
    pdf.write_bytes(data)
    meta = dict(META, trial_bytes=len(data),
                trial_sha256=hashlib.sha256(data).hexdigest())
    (out / "zubkova-2015.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"OK {pdf} {len(data)} bytes sha256={meta['trial_sha256']}")
    print("Full text: commercial - see zubkova-2015.json legal_full_text")

if __name__ == "__main__":
    main()
