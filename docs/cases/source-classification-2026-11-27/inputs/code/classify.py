#!/usr/bin/env python3
"""classify.py — append-only, hash-chained classification ledger for watched sources.

Two record kinds:

  prior       an ANTECEDENT BELIEF, recorded before/independently of the evidence
              (who believed it, when, why).  Priors are never edited; a change is
              a new prior with a note.
  assignment  a coded classification: entity, representation, set, confidence,
              rationale, evidence pointers, and the prior it leans on.

The ledger is a hash chain: each record carries prev_sha256 and its own sha256.
Derived tables are rebuilt from it; raw ledger stays untouched.

Sets (codebook):
  control      entity=human AND representation=faithful   (known/assumed comparator)
  treatment    comparator for suspected synthetic / unfaithful sources
  unassigned   no decision yet

Usage:
  classify.py init
  classify.py prior --source NAME --entity human --representation faithful \
      --confidence high --believer John --basis "..." [--note "..."]
  classify.py assign --source NAME --entity human --representation faithful \
      --set control --confidence high --status confirmed --coder "John" \
      --prior auto --rationale "..." [--evidence PATH ...]
  classify.py derive
  classify.py verify
  classify.py summary
"""
import argparse
import csv
import datetime as dt
import hashlib
import json
import re
import shutil
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
DATA = REPO / "data"
LEDGER = DATA / "ledger.jsonl"

DEFAULT_INDEX = Path("/home/chromie/repos/yt-sources-metadata/data/runs/2026-11-27_r1/index.jsonl")
DEFAULT_HISTORY = Path("/home/chromie/repos/yt-sources-metadata/data/input/history_raw.jsonl")
DEFAULT_ITEMS = Path("/home/chromie/Desktop/agents/2026-11-27/chromie/youtube-sources/sources.tsv")
GENESIS = "GENESIS"
VIDEO_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")
MOVIE_RE = re.compile(r"\s•\s\d{4}$")

ALLOWED_ENTITY = {"human", "organization", "ai_synthetic", "unknown"}
ALLOWED_REP = {"faithful", "parody", "impersonation", "ai_generated", "mixed", "unknown"}
ALLOWED_CLAIM = {"entity_representation", "sourcing_quality", "hook_integrity", "ethics"}
ALLOWED_CLAIM_VALUES = {
    "sourcing_quality": {"impeccable", "strong", "mixed", "weak", "unknown"},
    "hook_integrity": {"clean", "mixed", "gen_ai_disinfo", "deceptive", "unknown"},
    "ethics": {"sound", "mixed", "challenged", "unknown"},
}
ALLOWED_SOURCING = ALLOWED_CLAIM_VALUES["sourcing_quality"]
ALLOWED_HOOK = ALLOWED_CLAIM_VALUES["hook_integrity"]
ALLOWED_ETHICS = ALLOWED_CLAIM_VALUES["ethics"]
ALLOWED_SET = {"control", "treatment", "home_team", "unassigned"}
ALLOWED_CONF = {"low", "medium", "high"}
ALLOWED_STATUS = {"proposed", "confirmed", "challenged", "overridden"}


def now_utc():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def canon(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def sha_text(s):
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def channel_key(name):
    n = (name or "").strip() or "(unknown)"
    return "(movies)" if MOVIE_RE.search(n) else n


def read_jsonl(path=None):
    out = []
    p = Path(path or LEDGER)
    if not p.exists():
        return out
    with open(p, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                out.append(json.loads(line))
    return out


def last_hash(ledger=None):
    rows = read_jsonl(ledger or LEDGER)
    return rows[-1]["sha256"] if rows else GENESIS


def append_record(body, ledger=None):
    ledger = Path(ledger or LEDGER)
    ledger.parent.mkdir(parents=True, exist_ok=True)
    rec = {k: v for k, v in body.items() if k != "sha256"}
    rec["prev_sha256"] = last_hash(ledger)
    rec["sha256"] = sha_text(canon(rec))
    with open(ledger, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, ensure_ascii=False, sort_keys=True) + "\n")
        fh.flush()
    return rec


def verify_chain(ledger=None):
    problems = []
    prev = GENESIS
    for i, rec in enumerate(read_jsonl(ledger or LEDGER), 1):
        body = {k: v for k, v in rec.items() if k != "sha256"}
        if rec.get("prev_sha256") != prev:
            problems.append(f"line {i}: prev_sha256 mismatch")
        if sha_text(canon(body)) != rec.get("sha256"):
            problems.append(f"line {i}: sha256 mismatch")
        prev = rec.get("sha256")
    return problems


def load_sources(index=DEFAULT_INDEX):
    """source -> {source, channel_id, channel_url, rank, rep_video_id}"""
    rows = read_jsonl(index)
    out = {}
    for r in rows:
        s = r.get("source")
        if s and s not in out:
            out[s] = {"source": s, "channel_id": r.get("channel_id"),
                      "channel_url": r.get("channel_url"), "rank": r.get("rank"),
                      "rep_video_id": r.get("rep_video_id")}
    return out


def load_items(path=DEFAULT_ITEMS):
    """source -> number of watched items in the 90-day capture."""
    out = {}
    p = Path(path)
    if not p.exists():
        return out
    with open(p, encoding="utf-8") as fh:
        for r in csv.DictReader(fh, delimiter="\t"):
            try:
                out[r["source"]] = int(r.get("items") or 0)
            except (TypeError, ValueError):
                out[r["source"]] = 0
    return out


def validate(rec, sources):
    k = rec.get("kind")
    if k == "prior":
        if rec["source"] not in sources:
            raise ValueError(f"unknown source: {rec['source']}")
        claim = rec.get("claim", "entity_representation")
        if claim not in ALLOWED_CLAIM:
            raise ValueError(f"bad claim: {claim}")
        if claim == "entity_representation":
            if rec.get("entity") not in ALLOWED_ENTITY:
                raise ValueError(f"bad entity: {rec.get('entity')}")
            if rec.get("representation") not in ALLOWED_REP:
                raise ValueError(f"bad representation: {rec.get('representation')}")
        else:  # sourcing_quality / hook_integrity / ethics
            allowed = ALLOWED_CLAIM_VALUES.get(claim)
            if not allowed or rec.get("claim_value") not in allowed:
                raise ValueError(f"bad {claim} value: {rec.get('claim_value')}")
        if rec["confidence"] not in ALLOWED_CONF:
            raise ValueError(f"bad confidence: {rec['confidence']}")
        for f in ("believer", "basis", "recorded_at"):
            if not rec.get(f):
                raise ValueError(f"prior missing {f}")
        return
    if k == "assignment":
        if rec["source"] not in sources:
            raise ValueError(f"unknown source: {rec['source']}")
        if rec["entity"] not in ALLOWED_ENTITY:
            raise ValueError(f"bad entity: {rec['entity']}")
        if rec["representation"] not in ALLOWED_REP:
            raise ValueError(f"bad representation: {rec['representation']}")
        if rec["set"] not in ALLOWED_SET:
            raise ValueError(f"bad set: {rec['set']}")
        if rec["confidence"] not in ALLOWED_CONF:
            raise ValueError(f"bad confidence: {rec['confidence']}")
        if rec["status"] not in ALLOWED_STATUS:
            raise ValueError(f"bad status: {rec['status']}")
        hook = rec.get("hook_integrity", "unknown") or "unknown"
        ethics = rec.get("ethics", "unknown") or "unknown"
        if hook not in ALLOWED_HOOK:
            raise ValueError(f"bad hook_integrity: {hook}")
        if ethics not in ALLOWED_ETHICS:
            raise ValueError(f"bad ethics: {ethics}")
        for f in ("rationale", "coder", "recorded_at"):
            if not rec.get(f):
                raise ValueError(f"assignment missing {f}")
        if rec["set"] == "control":
            if not (rec["entity"] == "human" and rec["representation"] == "faithful"):
                raise ValueError("control set requires entity=human AND representation=faithful")
            # independence: a real, faithful human can still be disqualified as a
            # control by a deceptive/AI-disinfo hook or a challenged ethics call
            if hook in {"gen_ai_disinfo", "deceptive"}:
                raise ValueError(f"control disallowed: hook_integrity={hook}")
            if ethics == "challenged":
                raise ValueError("control disallowed: ethics=challenged")
        return
    if k == "attach":
        if rec["source"] not in sources:
            raise ValueError(f"unknown source: {rec['source']}")
        if not VIDEO_RE.match(rec.get("video_id") or ""):
            raise ValueError(f"bad video_id: {rec.get('video_id')}")
        ch = (sources.get(rec["source"]) or {}).get("channel_id")
        if rec.get("channel_id") and ch and rec["channel_id"] != ch:
            raise ValueError(f"channel mismatch: {rec['channel_id']} != {ch}")
        for f in ("video_url", "coder", "recorded_at"):
            if not rec.get(f):
                raise ValueError(f"attach missing {f}")
        return
    raise ValueError(f"unknown record kind: {k}")


def latest_prior(source, ledger=None):
    """latest entity/representation prior (sourcing priors do not set the set)."""
    r = None
    for rec in read_jsonl(ledger or LEDGER):
        if (rec.get("kind") == "prior" and rec.get("source") == source
                and rec.get("claim", "entity_representation") == "entity_representation"):
            r = rec
    return r


def write_tsv(path, cols, rows):
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, delimiter="\t", extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow(r)


def cmd_init(a):
    DATA.mkdir(parents=True, exist_ok=True)
    sources = load_sources(Path(a.index))
    if not sources:
        sys.exit(f"no sources in {a.index}")
    write_tsv(DATA / "sources.tsv",
              ["source", "channel_id", "channel_url", "rank", "rep_video_id"],
              sorted(sources.values(), key=lambda r: int(r["rank"] or 0)))
    print(f"sources.tsv: {len(sources)} sources from {a.index}")
    return 0


def cmd_prior(a):
    sources = load_sources(Path(a.index))
    rec = {"kind": "prior", "source": a.source, "claim": a.claim,
           "entity": a.entity, "representation": a.representation,
           "claim_value": a.claim_value or "", "confidence": a.confidence,
           "believer": a.believer, "basis": a.basis, "note": a.note or "",
           "recorded_at": now_utc()}
    validate(rec, sources)
    rec = append_record(rec)
    what = (f"{a.entity}/{a.representation}" if a.claim == "entity_representation"
            else f"{a.claim}={a.claim_value}")
    print(f"prior {rec['sha256']}  {a.source}: {what} ({a.confidence})")
    return 0


def cmd_assign(a):
    sources = load_sources(Path(a.index))
    prior = None
    if a.prior == "auto":
        prior = latest_prior(a.source)
    elif a.prior not in (None, "", "none"):
        prior = next((r for r in read_jsonl() if r.get("sha256") == a.prior), None)
        if not prior:
            sys.exit(f"prior id not found: {a.prior}")
    rec = {"kind": "assignment", "source": a.source,
           "channel_id": sources[a.source]["channel_id"] if a.source in sources else None,
           "entity": a.entity, "representation": a.representation, "set": a.set,
           "hook_integrity": a.hook_integrity, "ethics": a.ethics,
           "confidence": a.confidence, "rationale": a.rationale,
           "evidence": a.evidence or [], "prior_id": (prior or {}).get("sha256"),
           "status": a.status, "coder": a.coder, "recorded_at": now_utc()}
    validate(rec, sources)
    rec = append_record(rec)
    print(f"assignment {rec['sha256']}  {a.source}: {a.entity}/{a.representation} -> {a.set} ({a.confidence}, {a.status})")
    return 0


def cmd_note(a):
    rec = append_record({"kind": "note", "source": a.source or "",
                         "text": a.text, "coder": a.coder, "recorded_at": now_utc()})
    print(f"note {rec['sha256']}")
    return 0


def cmd_bulk_unknown(a):
    """Write entity/representation unknown for every source with no assignment."""
    sources = load_sources(Path(a.index))
    items = load_items(Path(a.items_tsv))
    assigned = {r["source"] for r in read_jsonl() if r.get("kind") == "assignment"}
    todo = [s for s in sources if s not in assigned]
    todo.sort(key=lambda s: int(sources[s].get("rank") or 0))
    for s in todo:
        n = items.get(s, 0)
        rationale = a.rationale + (f" Singleton: only {n} watched item." if n == 1 else "")
        rec = {"kind": "assignment", "source": s,
               "channel_id": sources[s].get("channel_id"),
               "entity": "unknown", "representation": "unknown",
               "set": "unassigned", "hook_integrity": "unknown", "ethics": "unknown",
               "items": n, "singleton": (n == 1),
               "confidence": a.confidence, "rationale": rationale,
               "evidence": [], "prior_id": None, "status": a.status,
               "coder": a.coder, "recorded_at": now_utc()}
        validate(rec, sources)
        append_record(rec)
    if todo:
        append_record({"kind": "note", "source": "",
                       "text": f"Bulk unknown applied to {len(todo)} remaining sources (John 2026-11-27).",
                       "coder": a.coder, "recorded_at": now_utc()})
    print(f"bulk-unknown: {len(todo)} sources written unknown "
          f"(first {todo[0] if todo else '-'} .. last {todo[-1] if todo else '-'})")
    return 0


def cmd_attach(a):
    """Attach a source's recorded observations (priors) to one specific video."""
    sources = load_sources(Path(a.index))
    source = a.source
    if source not in sources:
        sys.exit(f"unknown source: {source}")
    meta_path = Path(a.metadata).expanduser() if a.metadata else None
    meta_sha = ""
    if meta_path:
        if not meta_path.exists():
            sys.exit(f"metadata not found: {meta_path}")
        d = json.loads(meta_path.read_text(encoding="utf-8"))
        if d.get("id") != a.video_id:
            sys.exit(f"metadata id {d.get('id')} != video_id {a.video_id}")
        ch = sources[source].get("channel_id")
        if d.get("channel_id") != ch:
            sys.exit(f"metadata channel_id {d.get('channel_id')} != source channel {ch}")
        meta_sha = sha256_file(meta_path)
    priors = [r for r in read_jsonl() if r.get("kind") == "prior" and r.get("source") == source]
    if a.prior and "auto" not in a.prior:
        bysha = {r["sha256"]: r for r in priors}
        missing = [p for p in a.prior if p not in bysha]
        if missing:
            sys.exit(f"prior id(s) not found for {source}: {missing}")
        priors = [bysha[p] for p in a.prior]
    rec = {"kind": "attach", "source": source, "video_id": a.video_id,
           "video_url": a.video_url or f"https://www.youtube.com/watch?v={a.video_id}",
           "channel_id": sources[source].get("channel_id"),
           "prior_ids": [r["sha256"] for r in priors],
           "video_metadata_path": str(meta_path) if meta_path else "",
           "video_metadata_sha256": meta_sha,
           "note": a.note or "", "coder": a.coder, "recorded_at": now_utc()}
    validate(rec, sources)
    rec = append_record(rec)
    print(f"attach {rec['sha256']}  {source} -> video {a.video_id} "
          f"({len(priors)} prior(s))")
    return 0


def cmd_videos(a):
    """List the watched videos captured for a source (from the frozen history)."""
    rows = read_jsonl(Path(a.history))
    vids = [r for r in rows if channel_key(r.get("channel")) == a.source]
    cols = ["position", "video_id", "kind", "date_header", "title", "url"]
    out = [{"position": r.get("position"), "video_id": r.get("id"), "kind": r.get("kind"),
            "date_header": r.get("date_header"), "title": r.get("title"), "url": r.get("url")}
           for r in vids]
    if a.out:
        write_tsv(Path(a.out), cols, out)
        print(f"{len(out)} watched videos for {a.source} -> {a.out}")
    else:
        print("\t".join(cols))
        for r in out:
            print("\t".join(str(r.get(c, "")) for c in cols))
        print(f"# {len(out)} watched videos for {a.source}", file=sys.stderr)
    return 0


def cmd_derive(a):
    DATA.mkdir(parents=True, exist_ok=True)
    sources = load_sources(Path(a.index))
    items = load_items(Path(a.items_tsv))
    ledger = read_jsonl()
    priors = [r for r in ledger if r.get("kind") == "prior"]
    latest = {}
    for r in ledger:
        if r.get("kind") == "assignment":
            latest[r["source"]] = r
    assignments = sorted(latest.values(), key=lambda r: int((sources.get(r["source"]) or {}).get("rank") or 0))
    write_tsv(DATA / "sources.tsv",
              ["source", "channel_id", "channel_url", "rank", "rep_video_id"],
              sorted(sources.values(), key=lambda r: int(r["rank"] or 0)))
    for r in priors:
        r.setdefault("claim", "entity_representation")
        r.setdefault("claim_value", "")
    write_tsv(DATA / "priors.tsv",
              ["recorded_at", "source", "claim", "entity", "representation", "claim_value",
               "confidence", "believer", "basis", "note", "sha256"],
              priors)
    for r in assignments:
        r.setdefault("hook_integrity", "unknown")
        r.setdefault("ethics", "unknown")
        r["items"] = items.get(r["source"], 0)
        r["singleton"] = (r["items"] == 1)
    write_tsv(DATA / "assignments.tsv",
              ["recorded_at", "source", "channel_id", "entity", "representation", "set",
               "hook_integrity", "ethics", "items", "singleton", "confidence", "status",
               "coder", "prior_id", "rationale", "sha256"],
              assignments)

    # per-video annotations: attach the source's observations to the video artifact
    attaches = [r for r in ledger if r.get("kind") == "attach"]
    prior_by = {r["sha256"]: r for r in priors}
    latest_attach = {}
    for r in attaches:
        latest_attach[r["video_id"]] = r
    ann_dir = DATA / "video_annotations"
    if ann_dir.exists():
        shutil.rmtree(ann_dir)
    ann_dir.mkdir(parents=True, exist_ok=True)
    ann_rows = []
    for vid, row in sorted(latest_attach.items()):
        precs, claims = [], []
        for pid in row.get("prior_ids", []):
            pr = prior_by.get(pid)
            if not pr:
                continue
            pr = dict(pr)
            pr.setdefault("claim", "entity_representation")
            pr.setdefault("claim_value", "")
            precs.append({k: pr.get(k) for k in ("sha256", "claim", "entity", "representation",
                                                 "claim_value", "confidence", "believer", "basis",
                                                 "note", "recorded_at")})
            if pr["claim"] == "entity_representation":
                claims.append(f"entity={pr.get('entity')};representation={pr.get('representation')}")
            else:
                claims.append(f"{pr['claim']}={pr.get('claim_value')}")
        cards = []
        cj = DATA / "cards" / vid / "card.json"
        if cj.exists():
            cm = json.loads(cj.read_text(encoding="utf-8"))
            sel = cm.get("selected") or {}
            cfile = ""
            if sel.get("file"):
                cfile = str((DATA / "cards" / vid / sel["file"]).relative_to(DATA))
            cards.append({"card_manifest": str(cj.relative_to(DATA)),
                          "sha256": sel.get("sha256"), "file": cfile,
                          "url": sel.get("url"), "candidate": sel.get("candidate"),
                          "width": sel.get("width"), "height": sel.get("height"),
                          "fetched_at_utc": sel.get("fetched_at_utc")})
        side = {"video_id": vid, "video_url": row.get("video_url"),
                "source": row["source"], "channel_id": row.get("channel_id"),
                "attached_at_utc": row.get("recorded_at"), "attached_by": row.get("coder"),
                "note": row.get("note", ""), "source_priors": precs, "cards": cards,
                "video_metadata": {"path": row.get("video_metadata_path", ""),
                                   "sha256": row.get("video_metadata_sha256", "")}}
        p = ann_dir / f"{vid}.json"
        p.write_text(json.dumps(side, indent=2, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
        ann_rows.append({"video_id": vid, "source": row["source"],
                         "channel_id": row.get("channel_id"), "claims": "; ".join(claims),
                         "prior_ids": ",".join(row.get("prior_ids", [])),
                         "video_metadata_sha256": row.get("video_metadata_sha256", ""),
                         "card_sha256": (cards[0]["sha256"] if cards else ""),
                         "card_file": (cards[0]["file"] if cards else ""),
                         "card_url": (cards[0]["url"] if cards else ""),
                         "attached_at_utc": row.get("recorded_at"), "attached_by": row.get("coder"),
                         "note": row.get("note", ""), "annotation_sha256": sha256_file(p)})
    write_tsv(DATA / "video_annotations.tsv",
              ["video_id", "source", "channel_id", "claims", "prior_ids",
               "video_metadata_sha256", "card_sha256", "card_file", "card_url",
               "attached_at_utc", "attached_by", "note", "annotation_sha256"],
              ann_rows)

    sets = []
    assigned = {r["source"] for r in assignments}
    for s in sorted(sources.values(), key=lambda r: int(r["rank"] or 0)):
        r = latest.get(s["source"])
        n = items.get(s["source"], 0)
        sets.append({"source": s["source"], "rank": s["rank"],
                     "items": n, "singleton": (n == 1),
                     "set": (r or {}).get("set", "unassigned"),
                     "entity": (r or {}).get("entity", ""),
                     "representation": (r or {}).get("representation", ""),
                     "hook_integrity": (r or {}).get("hook_integrity", ""),
                     "ethics": (r or {}).get("ethics", ""),
                     "confidence": (r or {}).get("confidence", ""),
                     "status": (r or {}).get("status", ""),
                     "channel_id": s["channel_id"]})
    write_tsv(DATA / "sets.tsv",
              ["source", "rank", "items", "singleton", "channel_id", "set", "entity",
               "representation", "hook_integrity", "ethics", "confidence", "status"], sets)
    write_tsv(DATA / "singletons.tsv",
              ["source", "rank", "channel_id", "set", "entity", "representation", "status"],
              [r for r in sets if r["singleton"]])
    summary = {
        "derived_at_utc": now_utc(),
        "sources": len(sources), "priors": len(priors), "assignments": len(assignments),
        "attachments": len(attaches), "video_annotations": len(ann_rows),
        "unassigned": len(sources) - len(assigned),
        "by_set": {}, "by_entity": {}, "by_representation": {},
        "by_hook_integrity": {}, "by_ethics": {},
        "singletons": sum(1 for r in sets if r["singleton"]),
    }
    for r in sets:
        summary["by_set"][r["set"]] = summary["by_set"].get(r["set"], 0) + 1
        if r["entity"]:
            summary["by_entity"][r["entity"]] = summary["by_entity"].get(r["entity"], 0) + 1
        if r["representation"]:
            summary["by_representation"][r["representation"]] = summary["by_representation"].get(r["representation"], 0) + 1
        if r["hook_integrity"]:
            summary["by_hook_integrity"][r["hook_integrity"]] = summary["by_hook_integrity"].get(r["hook_integrity"], 0) + 1
        if r["ethics"]:
            summary["by_ethics"][r["ethics"]] = summary["by_ethics"].get(r["ethics"], 0) + 1
    summary["unassigned"] = sum(1 for r in sets if r["set"] == "unassigned")
    (DATA / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    files = [DATA / n for n in ("ledger.jsonl", "sources.tsv", "priors.tsv",
                                "assignments.tsv", "sets.tsv", "singletons.tsv",
                                "video_annotations.tsv", "summary.json")]
    files += sorted(ann_dir.glob("*.json"))
    if (DATA / "cards").exists():
        files += sorted(p for p in (DATA / "cards").rglob("*") if p.is_file())
    with open(DATA / "SHA256SUMS", "w", encoding="utf-8") as fh:
        for p in files:
            if p.exists():
                fh.write(f"{sha256_file(p)}  {p.relative_to(DATA)}\n")
    print(json.dumps(summary, indent=1))
    return 0


def cmd_verify(a):
    sources = load_sources(Path(a.index))
    problems = verify_chain()
    for i, rec in enumerate(read_jsonl(), 1):
        try:
            validate(rec, sources) if rec.get("kind") in ("prior", "assignment", "attach") else None
        except Exception as exc:  # noqa: BLE001
            problems.append(f"line {i}: {exc}")
        ids = {r.get("sha256") for r in read_jsonl() if r.get("kind") == "prior"}
        if rec.get("kind") == "assignment" and rec.get("prior_id") and rec["prior_id"] not in ids:
            problems.append(f"line {i}: prior_id missing {rec['prior_id']}")
        if rec.get("kind") == "attach":
            for pid in rec.get("prior_ids", []):
                if pid not in ids:
                    problems.append(f"line {i}: attach prior_id missing {pid}")
    if problems:
        print("VERIFY FAILED")
        for p in problems:
            print(" -", p)
        return 1
    print(f"VERIFY OK — chain + {len(read_jsonl())} records valid")
    return 0


def cmd_summary(a):
    p = DATA / "summary.json"
    print(p.read_text(encoding="utf-8") if p.exists() else "run derive first")
    return 0


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    idx = dict(dest="index", default=str(DEFAULT_INDEX), help="metadata run index.jsonl")

    p = sub.add_parser("init"); p.add_argument("--index", default=str(DEFAULT_INDEX)); p.set_defaults(func=cmd_init)
    p = sub.add_parser("prior")
    p.add_argument("--source", required=True)
    p.add_argument("--claim", default="entity_representation", choices=sorted(ALLOWED_CLAIM))
    p.add_argument("--entity", choices=sorted(ALLOWED_ENTITY))
    p.add_argument("--representation", choices=sorted(ALLOWED_REP))
    p.add_argument("--claim-value", dest="claim_value")
    p.add_argument("--confidence", required=True, choices=sorted(ALLOWED_CONF))
    p.add_argument("--believer", default="John")
    p.add_argument("--basis", required=True)
    p.add_argument("--note", default="")
    p.add_argument("--index", default=str(DEFAULT_INDEX))
    p.set_defaults(func=cmd_prior)
    p = sub.add_parser("assign")
    p.add_argument("--source", required=True)
    p.add_argument("--entity", required=True, choices=sorted(ALLOWED_ENTITY))
    p.add_argument("--representation", required=True, choices=sorted(ALLOWED_REP))
    p.add_argument("--set", required=True, choices=sorted(ALLOWED_SET))
    p.add_argument("--hook-integrity", dest="hook_integrity", default="unknown",
                   choices=sorted(ALLOWED_HOOK))
    p.add_argument("--ethics", default="unknown", choices=sorted(ALLOWED_ETHICS))
    p.add_argument("--confidence", required=True, choices=sorted(ALLOWED_CONF))
    p.add_argument("--status", default="proposed", choices=sorted(ALLOWED_STATUS))
    p.add_argument("--coder", default="root")
    p.add_argument("--rationale", required=True)
    p.add_argument("--evidence", action="append")
    p.add_argument("--prior", default="auto")
    p.add_argument("--index", default=str(DEFAULT_INDEX))
    p.set_defaults(func=cmd_assign)
    p = sub.add_parser("note")
    p.add_argument("--source", default=""); p.add_argument("--text", required=True)
    p.add_argument("--coder", default="root"); p.set_defaults(func=cmd_note)
    p = sub.add_parser("bulk-unknown")
    p.add_argument("--status", default="confirmed", choices=sorted(ALLOWED_STATUS))
    p.add_argument("--confidence", default="low", choices=sorted(ALLOWED_CONF))
    p.add_argument("--coder", default="John (via Groot)")
    p.add_argument("--rationale",
                   default="Bulk unknown: John 2026-11-27 instructed 'write unknown for the rest'.")
    p.add_argument("--index", default=str(DEFAULT_INDEX))
    p.add_argument("--items-tsv", default=str(DEFAULT_ITEMS))
    p.set_defaults(func=cmd_bulk_unknown)
    p = sub.add_parser("attach")
    p.add_argument("--source", required=True)
    p.add_argument("--video-id", dest="video_id", required=True)
    p.add_argument("--video-url")
    p.add_argument("--metadata", help="the video's compact metadata JSON (channel/id checked)")
    p.add_argument("--prior", action="append", help="prior sha(s); default = all priors for the source")
    p.add_argument("--note", default="")
    p.add_argument("--coder", default="root")
    p.add_argument("--index", default=str(DEFAULT_INDEX))
    p.set_defaults(func=cmd_attach)
    p = sub.add_parser("videos")
    p.add_argument("--source", required=True)
    p.add_argument("--history", default=str(DEFAULT_HISTORY))
    p.add_argument("--out")
    p.set_defaults(func=cmd_videos)
    p = sub.add_parser("derive")
    p.add_argument("--index", default=str(DEFAULT_INDEX))
    p.add_argument("--items-tsv", default=str(DEFAULT_ITEMS))
    p.set_defaults(func=cmd_derive)
    p = sub.add_parser("verify"); p.add_argument("--index", default=str(DEFAULT_INDEX)); p.set_defaults(func=cmd_verify)
    p = sub.add_parser("summary"); p.set_defaults(func=cmd_summary)
    a = ap.parse_args()
    sys.exit(a.func(a) or 0)


if __name__ == "__main__":
    main()
