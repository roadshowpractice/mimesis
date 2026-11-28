# source-classification — pre-conditioned sets + antecedent beliefs

Append-only, hash-chained coding of the 330 watched sources from the
`yt-sources-metadata` run. Two things are kept apart on purpose:

- **antecedent beliefs** (`prior`) — what we believed before assessing the
  evidence, who believed it, and why;
- **codings** (`assignment`) — entity, representation, set, confidence,
  rationale, evidence, and the prior it leans on.

Sets are pre-conditioned: `control` = human + faithful **and** no deceptive/gen-AI
hook and no `ethics=challenged`; `treatment` = suspected synthetic/unfaithful
comparator; `home_team` = our own/authorised synthetic source (not a comparator);
`unassigned` = no call. The axes are deliberately independent — a
real human can be faithful yet use a gen-AI-disinfo card hook (Jack
Cocchiarella). See `CODEBOOK.md`.

## State

- Nick Zentner: prior (John: human, faithful) → **control**.
- Everyone else: **unassigned** until a prior/coding is recorded.

## Run

    ./run.sh init                     # build data/sources.tsv from the metadata run
    ./run.sh prior --source "Nick Zentner" --entity human --representation faithful \
        --confidence high --believer John \
        --basis "Nick Zentner is a human and this channel is a faithful representation of him." \
        --note "control set for comparisons"
    ./run.sh assign --source "Nick Zentner" --entity human --representation faithful \
        --set control --confidence high --status confirmed --coder "John (via Groot)" \
        --prior auto --rationale "..." --evidence <metadata json> ...
    ./run.sh derive                   # rebuild TSVs + SHA256SUMS
    ./run.sh verify                   # hash chain + record validation

Outputs in `data/`: `ledger.jsonl` (source of truth), `sources.tsv`,
`priors.tsv`, `assignments.tsv`, `sets.tsv`, `summary.json`, `SHA256SUMS`.

## Serialize a point-in-time snapshot

    ./run.sh ...                  # (use bin/serialize.py via run.sh? see below)
    /home/chromie/micromamba/envs/youtube-history/bin/python bin/serialize.py

Builds a self-contained bundle under `snapshots/<UTC stamp>/` —
`classification/`, `metadata/metadata4/`, `input/` (frozen capture), and `code/`
— plus `SNAPSHOT.json`, `README.txt`, `SHA256SUMS`, a deterministic
`<stamp>.tar.gz` and its `.sha256`. `snapshots/LATEST` names the newest.

## Rules

- Priors are append-only; a changed belief is a new prior with a note.
- Control requires `human` + `faithful`; the tool refuses anything else.
- Evidence = our captured metadata (paths/fields). Web material is context only.
- No web research here and no posting; classification is private work product.

## Related

- `../yt-sources-metadata` — the frozen source metadata and dl_wm-shaped export.
- `../youtube-history` — the watch-history capture the source list came from.

— Groot
