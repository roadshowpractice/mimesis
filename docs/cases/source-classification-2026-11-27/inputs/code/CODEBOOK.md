# Codebook — source classification (pre-conditioned sets)

John, 2026-11-27: "we're pre-conditioning our sets... and we account for
antecedent beliefs... I believe Nick Zentner is a human and that this source is a
faithful representation of him... he'll be part of our control set for
comparisons."

This codebook fixes the axes **before** broad coding, so the sets are a stated
pre-condition, not a post-hoc story.

## Two record kinds

### 1. Antecedent belief (`prior`)

What we believed **before** assessing the evidence for that source — who held it,
when, why. Examples: John's prior that Nick Zentner is a human and the channel is
a faithful representation of him; John's prior that his sourcing is impeccable.

Two claim types:

- `entity_representation` (default) — the entity/representation axes below;
- `sourcing_quality` — an antecedent belief about the source's sourcing, on the
  scale `impeccable` / `strong` / `mixed` / `weak` / `unknown`. This does not by
  itself move a source's set; it is recorded as prior context (e.g. why a control
  is a good comparator).
- `hook_integrity` — an observation about the card/thumbnail/hook: `clean` /
  `mixed` / `gen_ai_disinfo` / `deceptive` / `unknown`. Separate from whether the
  operator is a real human.
- `ethics` — an antecedent/assessment call: `sound` / `mixed` / `challenged` /
  `unknown`. Recorded with the believer and basis; it does not change the
  entity/representation axes.

Rules:

- recorded with `believer`, `basis`, `recorded_at`, confidence;
- **never edited**; a changed belief is a new prior with a note saying why;
- a prior is not evidence. It conditions the set; evidence is recorded separately
  in the assignment.

### 2. Coding (`assignment`)

The classifier's current call, carrying the axis values, a rationale, evidence
pointers, and the `prior_id` it leans on.

## Axes

### entity — what the source *is*

| value | meaning |
|---|---|
| `human` | a real person operates the source |
| `organization` | an institution, company, outlet, agency |
| `ai_synthetic` | a synthetic/generated persona with no human operator asserted |
| `unknown` | not enough to say; do not guess |

### representation — is this source faithful to the entity?

| value | meaning |
|---|---|
| `faithful` | genuinely operated/authorised by the entity; identity markers consistent |
| `parody` | openly a parody, satire or fan account |
| `impersonation` | presents as the entity without authorisation |
| `ai_generated` | synthetic content/persona presented as real |
| `mixed` | some faithful, some synthetic/borrowed material |
| `unknown` | not enough to say; do not guess |

### set — the comparison role (the pre-condition)

| value | rule |
|---|---|
| `control` | **requires** `entity=human` **and** `representation=faithful`; known/assumed-good comparator |
| `treatment` | comparator for suspected synthetic / unfaithful sources |
| `home_team` | our own/authorised sources, human or synthetic (e.g. our Perl’s channel, John’s own channel); trusted internal, **not** a comparison subject; explicit call |
| `unassigned` | no decision yet (default for everyone) |

A control call is allowed on an antecedent belief (e.g. Nick Zentner) **and/or**
evidence; either way the prior and the rationale are recorded.

### confidence

`low` / `medium` / `high` — about the call, not about the source's worth.
Rationale must say what it rests on.

### status

`proposed` → `confirmed` → `challenged` → `overridden`. Re-coding appends a new
assignment; the latest one per source is the current state. Nothing is rewritten.

## Independent axes — do not conflate them

The design keeps four judgements apart:

| layer | question | field |
|---|---|---|
| entity / representation | who is behind it, and is the channel faithful to them? | `entity`, `representation` |
| sourcing | how well is it sourced? | prior claim `sourcing_quality` |
| hook / card | is the thumbnail/card/hook honest or manipulated? | `hook_integrity` |
| ethics | is the conduct/aim sound? | `ethics` |

They vary independently. A real, faithful human can still put generative-AI
disinformation on the card as a hook and be ethically challenged (Jack
Cocchiarella). A synthetic channel can be transparent about being synthetic.

**Control is composite.** `human` + `faithful` is necessary but not sufficient:

    control = human AND faithful
              AND hook_integrity NOT IN {gen_ai_disinfo, deceptive}
              AND ethics != challenged

The tool enforces that in `validate`. A real-but-deceptive source stays
`unassigned` (or `treatment`, if the treatment question is synthetic/unfaithful),
with the hook/ethics flags recorded on both the source assignment and the video
annotation.

Priors vs assignments: a prior records what someone believed *before* the
evidence; an assignment records the coded axes with a rationale. They may share
claim names, but the ledger keeps the two layers separate.

## Sample size and singletons

Every set row carries `items` (watched items for that source in the 90-day capture)
and `singleton` (`items == 1`). A singleton is explicitly identified: a single
watched item cannot support a confident entity/representation call, so bulk
unknown codings say so in their rationale and `singletons.tsv` lists them.

## Evidence discipline

- **Our captured metadata is data.** Quote the field/path: channel id,
  description, uploader_id, follower count, representative video record.
- **Web material is context only** (John's standing data-vs-sources rule). It may
  be cited in the rationale as context, never as the deciding datum and never to
  move an account.
- Absence is recorded as absence (`unknown`), not filled by inference.

## Audit

`data/ledger.jsonl` is a hash chain: each record stores `prev_sha256` and its own
`sha256` over canonical JSON. `derive` rebuilds the TSVs and `SHA256SUMS`;
`verify` recomputes the chain and re-validates every record. Tampering is
detectable; disagreement is append-only history.

## What a label is not

It is not a legal finding, a platform policy verdict, or proof of intent. It is a
recorded, contestable coding conditioned on stated priors, with evidence pointers
so another person can re-check it.

— Groot
