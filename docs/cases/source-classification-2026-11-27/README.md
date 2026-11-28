# Source classification — 90-day YouTube watch sources (INPUT)

**Status: INPUT ONLY.** No analysis, predictions or verdicts are in this case. It is
the source-set input for mimesis work.

Migrated 2026-11-27 from the `source-classification`, `yt-sources-metadata` and
`youtube-history` working repos. `nibleys_challenge` was re-married into mimesis
(commit `4a07b45`), so mimesis is the live tree and this case lives here.

## What this is

330 YouTube sources from John Daystrom's 90-day watch-history capture, coded on
**independent axes**:

- `entity` / `representation` — who is behind it, and whether the channel is faithful;
- `sourcing_quality` — antecedent belief about sourcing;
- `hook_integrity` — the card/thumbnail/hook;
- `ethics` — an ethical assessment;
- sets: **control** (human + faithful + no deceptive/gen-AI hook + ethics not
  challenged), **treatment** (synthetic/unfaithful comparator), **home_team**
  (our own/authorised source, not a comparator), **unassigned**.

Antecedent beliefs (`priors`) are kept separate from codings (`assignments`), and
the ledger is append-only with a sha256 hash chain. See `inputs/code/CODEBOOK.md`.

## Counts at migration

- sources: 330; assignments: 330
- sets: {'control': 4, 'treatment': 5, 'unassigned': 318, 'home_team': 3}
- entity: {'human': 33, 'ai_synthetic': 6, 'organization': 13, 'unknown': 278}
- representation: {'faithful': 40, 'unknown': 286, 'impersonation': 2, 'parody': 2}
- hook_integrity: {'unknown': 329, 'gen_ai_disinfo': 1}
- ethics: {'unknown': 329, 'challenged': 1}
- singletons (1 watched item): 254; priors: 11
- attachments/video annotations: 7/7

`unknown` is a recorded absence, not evidence of absence. A `singleton` cannot
support a confident call; it is flagged in `sets.tsv`/`singletons.tsv`.

## Layout

    inputs/classification/   ledger.jsonl (source of truth) + derived tables, annotations, cards
    inputs/capture/          frozen watch-history capture (sha256 inside)
    inputs/metadata4/        dl_wm-shaped video+channel metadata for the sources
    inputs/code/             classifier, codebook, card tool, verification docs
    provenance.tsv           what came from which repo/commit
    inputs.SHA256SUMS        every input file

## Verify

    cd docs/cases/source-classification-2026-11-27
    sha256sum -c inputs.SHA256SUMS
    (cd inputs/classification && sha256sum -c SHA256SUMS)
    (cd inputs/capture && sha256sum -c SHA256SUMS)
    (cd inputs/metadata4 && sha256sum -c SHA256SUMS)
    (cd inputs/code && sha256sum -c SHA256SUMS)

The classification ledger is a hash chain; the source repo's `./run.sh verify`
re-checks the chain and record validation. No cookies were used; the card image is
a public thumbnail.

## Sensitivity

This is personal watch-source data. Keep the case private; do not publish it or
copy it into a public page without John's word.
