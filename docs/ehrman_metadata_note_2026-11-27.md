# Ehrman live tests — metadata note (2026-11-27)

**Status: blocked at download; not a privacy/age block.**

`t/run-ehrman.sh` and `t/40-live-ehrman.t` fail on all five URLs under the
`antmerrill66` cookie jar. The cookie gets past YouTube's bot-check; the failure is
then **“Requested format is not available”**.

## Metadata for `5etsLwBM_Tc` (C-SPAN interview)

- title: `Misquoting Jesus Interview C-SPAN`
- uploader/channel: `Bart D. Ehrman` (`UCm9O8xILJQAs9LxaM4HiMOQ`)
- duration: 632 s; upload date: 2015-11-28
- `availability: public`, `age_limit: 0`, `live_status: not_live`,
  `playable_in_embed: True`, view_count: 20,979
- formats: **4, all storyboards** (`sb0`–`sb3`, 48×27 … 320×180, `vcodec=none`)

All five Ehrman URLs in `t/data/bart_ehrman_urls.txt` show the same shape under
this session: public metadata, but only storyboard images and no video/audio
formats.

## Evidence

- yt-dlp 2026.11.23, command: `yt_dlp -J --ignore-no-formats-error --cookies <conf/youtube.cookies.txt> <url>`
- Metadata dump: `data/harness/ehrman_logs/2026-11-27/5etsLwBM_Tc.metadata.json.gz`
  sha256 `073ceee560fd3be9b9c0ab10ed901ccde1286f262b7696ddb7e595f4f63dd2f2`
- Per-video test logs: `data/harness/ehrman_logs/2026-11-27/00…04_*.log`

## Implication / next

The video is public and embeddable; YouTube is simply not serving media streams to
this session. Before changing harness code, try alternate yt-dlp player clients,
or a session YouTube will serve media to (John's live signed-in Chrome session).
`t/20` and `t/30` still pass; only the Ehrman/Ehrman-like URLs are affected.

— Groot


## dl_wm attempt (same day)

Ran the same link through dl_wm `bin/call_download.py` with the fresh
`antmerrill66` cookie at `~/.config/dl_wm/cookies/youtube.cookies.txt`.

Result: still no media.

- `strategy=web_cookie_file` got past the cookie load, then:
  - `n challenge solving failed: ... Ensure you have a supported JavaScript runtime and challenge solver script distribution`
  - `Some web_embedded client https formats have been skipped as they are missing a URL. YouTube may have enabled the SABR-only streaming experiment for your account.`
  - `Only images are available for download.`
  - `Requested format is not available.`
- Fallback `web_browser_firefox` then failed with the usual bot-check (no Firefox profile).
- Log: `data/harness/ehrman_logs/2026-11-27/dlwm_5etsLwBM_Tc.log`
  sha256 `b148afe50a072759478460ff2e61623ee6f21c162e034f205c46eed6bfb8410f`

So the block is upstream of both harnesses: this account is in YouTube's SABR-only
experiment and the n-challenge is not solved, leaving only storyboards. A different
session (not in the experiment) is the likely unblock.


## Whole-profile attempt (2026-11-27)

Used a copy of the full Chrome profile (not just cookies), with the keyring
available (`secretstorage` installed so 109 cookies decrypt).

- The browser itself gets a real player response for this video:
  `formats=1` (itag 18, mp4), `adaptiveFormats=83`, `serverAbrStreamingUrl` present.
- But the direct format URL is rejected with **HTTP 403** from both `curl` (IPv4 and
  IPv6, matching `ip=` param, with cookies/headers) and an in-page `fetch()` with
  `Range` and credentials.
- So playback works only through the browser's SABR client; the per-format URL is
  not a usable download URL. This is consistent with the SABR-only experiment:
  the browser plays it, yt-dlp/curl cannot.

Conclusion: the full profile proves the video is available and gives formats, but
does not make it downloadable with the current tools. A SABR-capable downloader or
a browser-stream capture would be needed.
