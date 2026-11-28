#!/usr/bin/env python3
"""srt_similarity.py — how similar are two or more SRT transcripts?

No audio/video analysis: this compares the text only. Useful for checking
whether "different" episodes are near-duplicate scripts.

Metrics per pair:
  word_jaccard   shared distinct words / all distinct words
  cosine         cosine similarity of word-frequency vectors
  jaccard3/5     set Jaccard of 3-word / 5-word shingles (order-sensitive)
  containment5   shared 5-grams / smaller transcript's 5-grams
                 (near 1.0 means one script is largely inside the other)
  top_shared5    most frequent 5-word phrases common to both

Usage:
  bin/srt_similarity.py a.srt b.srt c.srt [--out DIR]
  bin/srt_similarity.py DIR_WITH_SRTS [--out DIR]

Writes similarity.json and report.md. Plain Python 3, no dependencies.
"""
import argparse
import itertools
import json
import math
import re
import sys
from collections import Counter
from pathlib import Path

TAG_RE = re.compile(r"<[^>]+>")


def read_srt(path):
    parts = []
    with open(path, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            s = line.strip()
            if not s or s.isdigit() or "-->" in s:
                continue
            parts.append(s)
    return " ".join(parts)


def norm(text):
    text = TAG_RE.sub(" ", text).lower()
    text = re.sub(r"[^a-z0-9' ]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def shingles(words, n):
    return Counter(tuple(words[i:i + n]) for i in range(max(0, len(words) - n + 1)))


def cosine(ca, cb):
    dot = sum(ca[w] * cb[w] for w in ca.keys() & cb.keys())
    na = math.sqrt(sum(v * v for v in ca.values()))
    nb = math.sqrt(sum(v * v for v in cb.values()))
    return dot / (na * nb) if na and nb else 0.0


def pair_metrics(ta, tb):
    wa, wb = ta.split(), tb.split()
    sa, sb = set(wa), set(wb)
    word_jac = len(sa & sb) / len(sa | sb) if (sa | sb) else 0.0
    cos = cosine(Counter(wa), Counter(wb))
    out = {"word_jaccard": round(word_jac, 4), "cosine": round(cos, 4)}
    for n in (3, 5):
        ga, gb = shingles(wa, n), shingles(wb, n)
        inter = sum((ga & gb).values())
        union = sum((ga | gb).values())
        denom = min(sum(ga.values()), sum(gb.values()))
        out[f"jaccard{n}"] = round(inter / union, 4) if union else 0.0
        if n == 5:
            out["containment5"] = round(inter / denom, 4) if denom else 0.0
            shared = ga & gb
            out["top_shared5"] = [" ".join(k) for k, _ in shared.most_common(10)]
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description="Compare SRT transcripts for similarity.")
    ap.add_argument("paths", nargs="+", help="SRT files or directories containing *.srt")
    ap.add_argument("--out", default=None, help="output directory (default: first file's dir)")
    a = ap.parse_args(argv)

    files = []
    for p in map(Path, a.paths):
        if p.is_dir():
            files.extend(sorted(p.glob("*.srt")))
        elif p.is_file():
            files.append(p)
        else:
            sys.exit(f"not found: {p}")
    files = sorted(set(files))
    if len(files) < 2:
        sys.exit("need at least two SRT files")

    texts = {f.name: norm(read_srt(f)) for f in files}
    pairs = []
    for (na, ta), (nb, tb) in itertools.combinations(texts.items(), 2):
        pairs.append({"a": na, "b": nb, **pair_metrics(ta, tb)})

    out = Path(a.out) if a.out else files[0].parent
    out.mkdir(parents=True, exist_ok=True)
    doc = {
        "files": [{"name": f.name, "path": str(f), "words": len(texts[f.name].split()),
                   "chars": len(texts[f.name])} for f in files],
        "pairs": pairs,
    }
    (out / "similarity.json").write_text(json.dumps(doc, indent=2, sort_keys=True) + "\n",
                                        encoding="utf-8")

    lines = ["# SRT similarity", "", "Text only; no audio analysis.", "",
             "| file | words | chars |", "|---|---|---|"]
    for f in doc["files"]:
        lines.append(f"| {f['name']} | {f['words']} | {f['chars']} |")
    lines += ["", "## Pairwise", "",
              "| a | b | word J | cosine | 3-gram J | 5-gram J | contained 5 |",
              "|---|---|---|---|---|---|---|"]
    for p in pairs:
        lines.append(f"| {p['a']} | {p['b']} | {p['word_jaccard']} | {p['cosine']} | "
                     f"{p['jaccard3']} | {p['jaccard5']} | {p['containment5']} |")
    for p in pairs:
        if p.get("top_shared5"):
            lines += ["", f"### {p['a']} × {p['b']} — shared 5-word phrases", ""]
            lines += [f"- {x}" for x in p["top_shared5"]]
    lines += ["", "Reading: near 1.0 on 5-gram Jaccard/containment means the scripts",
              "share long ordered phrases — templated or duplicated, not merely topical.", ""]
    (out / "report.md").write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps({"out": str(out), "files": len(files), "pairs": len(pairs)},
                     indent=1))
    for p in pairs:
        print(f"{p['a']} x {p['b']}: wordJ={p['word_jaccard']} cos={p['cosine']} "
              f"5gramJ={p['jaccard5']} contained5={p['containment5']}")


if __name__ == "__main__":
    main()
