# Mimesis – Audio Transcription + Source Comparison Toolkit

## Quickstart

1. Set up environment (repo deps; tests and download/watermark work immediately):
    ./setup_venv.sh

   Optional: add Whisper (needed only for transcription/`run.sh`; pulls torch):
    WITH_WHISPER=1 ./setup_venv.sh

   Pick an interpreter / Whisper build / recreate:
    PYTHON_BIN=python3.10 WHISPER_VERSION=20230918 FORCE=1 WITH_WHISPER=1 ./setup_venv.sh

   On Python 3.13+ set `PYTHON_BIN` to a 3.10–3.12 interpreter: the pinned
   numpy/opencv have no wheels there.

2. Run full transcription:
    ./run.sh data/original.mp4

Outputs:
- Full transcript (.txt)
- Per-minute JSON
- Captions (.srt, .vtt)
- Source article scrape

## Project Structure

bin/        # Scripts (transcribe, captions, etc.)
conf/       # Configs
data/       # Media input
lib/        # Local Python packages
run.sh      # Run the pipeline
setup_venv.sh   # One-line environment setup
requirements.txt

## Configuration

Application defaults live in `conf/app_config.json`.  At runtime
`load_app_config()` also looks for optional per-OS overrides in
`conf/config.json` keyed by the value of `platform.system()`.  When
present, those settings are merged into the base configuration.
The base config now includes a `target_usb` path which download
scripts use as the default mount point for removable storage.

## Requirements

- Python 3.9+
- ffmpeg
- OpenAI Whisper (pinned older version for compatibility):
    pip install openai-whisper==20230314

  If you need to override locally, set `WHISPER_VERSION` when running `setup_venv.sh`.
  The setup script also installs setuptools/wheel and uses `--no-build-isolation`
  to avoid `ModuleNotFoundError: pkg_resources` when building older Whisper releases
  in newer Python environments.
- Others:
    pip install -r requirements.txt

## Credits

Developed by The Tim Ballard Defamation League – March 2025

mimesis/
├── bin/               # CLI scripts
├── conf/              # Configs
├── data/              # Media input
├── lib/
│   └── mimesis/       # Consolidated helper package
├── README.md          # ✔️ Exists
├── requirements.txt   # ✔️ Exists



## Perl harness (combined frobnitz + mimesis)

The Perl harness that originally drove the shared frobnitz/mimesis pipeline is
back: `lib/Acme/Frobnitz.pm`, `Makefile.PL` and a `prove` suite that runs the
Python entrypoints live.

```bash
prove -l t/          # live: downloads a YouTube video, then watermarks it
FROBNITZ_PYTHON=/path/to/python prove -l t/   # pick the interpreter
```

`Acme::Frobnitz` finds the repo from its own location and picks the first
working interpreter among `FROBNITZ_PYTHON`, `.venv/bin/python`,
`venv/bin/python`, `~/.venvs/frobnitz/bin/python`, then `python3`. Downloads
land in `data/harness/<date>/` (gitignored). Tests stay live all the time.

## Live URL tests

`t/20-live-pipeline.t` downloads + watermarks whatever URL is in
`FROBNITZ_TEST_URL`. For the Bart Ehrman videos (Misquoting Jesus set plus
related uploads), `t/data/bart_ehrman_urls.txt` pins the URLs and
`t/40-live-ehrman.t` processes **one** of them per run (roughly shortest first).
Some uploads hit YouTube's bot-check; those need cookies to run live:

```bash
prove -l t/40-live-ehrman.t                 # index 0 (C-SPAN interview)
BART_INDEX=2 prove -l t/40-live-ehrman.t    # third entry
BART_URL=https://youtu.be/... prove -l t/40-live-ehrman.t
./t/run-ehrman.sh                           # all, one at a time, logged per video
```

`t/run-ehrman.sh` runs each URL in its own `prove` process (sequential, never
parallel) and writes `data/harness/ehrman_logs/<date>/NN_<videoid>.log` per
video, so a failure names the video. These tests are live and download real
media into `data/harness/<date>/` (gitignored).

## Where outputs go

- Raw downloads and pipeline logs: `data/harness/<date>/` (gitignored).
- Derived results, reports and the shareable page: `docs/cases/<case>/` — built
  from the downloads, committed and published only when John says to share.

## Further Reading
For ideas on simplifying the internal modules, see
[`docs/library_consolidation.md`](docs/library_consolidation.md).
