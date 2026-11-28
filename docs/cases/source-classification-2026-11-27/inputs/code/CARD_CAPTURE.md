# Card capture — design and pipeline fit

John, 2026-11-27: *“if I talk about the card, I want you to grab it.”* The card is
the thumbnail image YouTube uses as the hook for a video. `bin/grab_card.py`
captures it as immutable, hashed evidence.

## The state problem this is built around

A capture step must not corrupt the next state. Invariants:

1. **Image bytes are immutable and named by sha256.** A new image never
   overwrites an old one; a changed card becomes a new version beside it.
2. **`card.json` is a derived manifest, replaced atomically** (temp file +
   `os.replace`), so a crash leaves either the old or the new manifest, never a
   half-written one.
3. **`cards.jsonl` is append-only.** Every capture that becomes current adds a
   line (video id, sha, URL, candidate, timestamps).
4. **Re-running is idempotent.** If the manifest points at an existing file with
   the same sha, the run is a no-op unless `--refresh`.
5. **No secret state.** Public thumbnails only; no cookies, no account, nothing
   in the URL that depends on a session.
6. **No destructive transition.** The tool never deletes, renames or rewrites a
   prior card, metadata record, or classification record. Evidence only grows.

## Layout

    <out>/<video_id>/<sha256>.jpg     immutable image
    <out>/<video_id>/card.json        current manifest (atomic)
    <out>/<video_id>/SHA256SUMS       image(s) + manifest
    <out>/cards.jsonl                 append-only capture ledger

`card.json` records the selected candidate and **all candidates tried** (HTTP
status, content-type, bytes, sha, width/height), the video/page URL, source label,
UTC fetch time and tool version. That is the provenance a later review needs.

## Usage

    bin/grab_card.py --video Z2lmYxG3hZU \
        --source "Jack Cocchiarella" \
        --out /home/chromie/repos/source-classification/data/cards

    bin/grab_card.py --url https://www.youtube.com/watch?v=...   # or --metadata FILE
    bin/grab_card.py --video ... --refresh                       # deliberate re-fetch

Candidates: `maxresdefault` → `sddefault` → `hqdefault` → `mqdefault` →
`default`; the first real image at least 640 px wide is selected, and the lower
ones stay in `attempts` for audit.

## Fit into the dl_wm pipeline (contract, not yet wired)

Proposed optional task **`grab_card`**, alongside `perform_download`,
`apply_watermark`, etc.:

- `default_tasks.grab_card` uses the existing state convention:
  `false` = not requested, `true` = requested/not done, **path string** = done.
- Wrapper `bin/call_grab_card.py` calls this logic and, on success, atomically
  updates **only** `card` and `default_tasks.grab_card` in that item's compact
  metadata (temp + rename, with a timestamped backup). It never touches raw
  metadata, media files, or other task keys.
- Ordering: needs only the video id, so it can run right after download and is
  independent of watermark/SRT. Enabling it does not change any existing task.
- Failure: leave `grab_card: true` and record the error; a later run retries.
  A changed card on retry is a new version, not a replacement.
- Idempotence: if the recorded path exists and hashes to the recorded sha, skip.

This keeps the item’s state machine monotone: false → true → path; nothing
regresses and no step depends on another step being re-run.

## Fit into classification

The card is evidence for `hook_integrity`. `classify.py derive` reads
`data/cards/<video_id>/card.json` and puts a `cards` array (path, sha, URL,
dimensions) into that video’s annotation; `video_annotations.tsv` carries
`card_sha256`, `card_file`, `card_url`. A hook_integrity claim can then cite the
exact card sha instead of a description.

## Deliberately not done

- No page scraping of the rendered card.
- No cookies or personalisation.
- No edits to images, no re-encoding, no deletion.
- No automatic wiring into `default_tasks.json` until John asks for cards on a
  pipeline scale.

— Groot
