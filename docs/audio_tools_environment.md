# Environment for the audio/interview tools

The tools reuse the mimesis repo venv; no second environment.

| piece | version / path | needed by |
|---|---|---|
| Python | 3.10.22, `venv/bin/python` | all tools |
| numpy | 1.24.4 | all acoustic tools |
| scipy | 1.13.1 | `interview_characteristics.py` (k-means/DCT/median filter) |
| matplotlib | 3.8.4 | optional timeline plots |
| ffmpeg | 8.0.1 (system `/usr/bin/ffmpeg`) | audio decoding, clip cutting |
| Perl | system 5.40 with Test::More, JSON::PP, IPC::System::Simple | `t/50`, `t/55` |

The base `requirements.txt` still pins numpy and the downloader stack; the audio
tools add `scipy` and `matplotlib` via `requirements-audio-tools.txt`.

## Setup

    cd /home/perl/repos/mimesis
    ./bin/setup_audio_tools.sh

That installs the pins into `venv/`, checks imports, checks ffmpeg and the Perl
test modules. It is idempotent.

## Verify

    prove -l t/50-voice-range.t t/55-interview-scenes.t    # 10/10 PASS

    bin/voice_range.py --audio <media> --range host=94.2:375.6
    bin/interview_scene_split.py <media> --out <dir>
    bin/srt_similarity.py a.srt b.srt --out <dir>
    bin/interview_characteristics.py <media> --max-seconds 300 --out <dir>

Only `interview_characteristics.py` needs scipy; the range probe, alternating
scene splitter, generic diarizer and SRT similarity are numpy + ffmpeg only.
`matplotlib` is imported lazily for the optional timeline plot.

— Groot
