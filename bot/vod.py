"""Find highlight moments in full stream recordings (VODs) by sound.

Viewer-made clips are rare for English / Ukrainian Dota streams, so the bot also
cuts its own moments:
  1. take the newest VOD of each streamer (a live stream's VOD grows while live);
  2. read only its audio track straight from Twitch (HLS, no full download) for the
     part not scanned yet;
  3. find "excitement peaks": seconds much louder than the streamer's own recent
     baseline (shouting, laughing, rage, hype);
  4. cut ~50 s of video around each top peak -> a candidate that goes through the
     normal Gemini judging / rendering path.
State (what was scanned, which peaks were cut) lives in state/vods.json.
"""

import json
import os
import subprocess
import time
import sys
from datetime import datetime, timedelta, timezone

import numpy as np

from media import DOWNLOADS, ROOT, find_ffmpeg

STATE = os.path.join(ROOT, "state", "vods.json")
SR = 8000                  # audio sample rate for loudness analysis
BASELINE_S = 300           # baseline = median loudness of the surrounding 5 min
MIN_JUMP_DB = 5.0          # how much louder than baseline a moment must be
CHUNK_S = 20 * 60          # audio is read in 20-min chunks; progress is saved after each
CHUNK_TIMEOUT_S = 240      # a stuck chunk is skipped, never retried forever
SCAN_BUDGET_S = int(os.environ.get("VOD_TIME_BUDGET_S", "600"))  # all VOD reading per run
GAP_S = 120                # min distance between two moments
BEFORE_S, AFTER_S = 35, 15 # cut window around the peak (the reaction comes after the play)
MAX_SCAN_S = int(os.environ.get("VOD_MAX_SCAN_MIN", "180")) * 60   # new audio per VOD per run
MAX_AGE_DAYS = 3           # ignore older recordings
EDGE_S = 60                # keep away from the live edge (segments still being written)


def _yt_url(page_url, fmt):
    out = subprocess.run([sys.executable, "-m", "yt_dlp", "-q", "--no-warnings", "-g",
                          "-f", fmt, page_url], capture_output=True, text=True, timeout=120)
    if out.returncode != 0 or not out.stdout.strip():
        raise RuntimeError(f"yt-dlp: {out.stderr.strip()[:200]}")
    return out.stdout.strip().splitlines()[0]


def vod_info(page_url):
    """yt-dlp metadata: stream URLs by format id + game chapters [(start, end, game)]."""
    out = subprocess.run([sys.executable, "-m", "yt_dlp", "-q", "--no-warnings", "-J", page_url],
                         capture_output=True, text=True, timeout=180)
    if out.returncode != 0:
        raise RuntimeError(f"yt-dlp: {out.stderr.strip()[:200]}")
    info = json.loads(out.stdout)
    urls = {f["format_id"]: f["url"] for f in info.get("formats", []) if f.get("url")}
    best = max((f for f in info.get("formats", []) if f.get("height") and f["height"] <= 1080),
               key=lambda f: (f["height"], f.get("fps") or 0), default=None)
    chapters = [(c["start_time"], c["end_time"], c.get("title", ""))
                for c in info.get("chapters") or []]
    return {"audio": urls.get("Audio_Only"), "video": best["url"] if best else None,
            "chapters": chapters}


def dota_ranges(chapters, total):
    """Time ranges where the game was Dota 2 (whole VOD if Twitch gave no chapters)."""
    if not chapters:
        return [(0, total)]
    return [(a, b) for a, b, title in chapters if "dota" in title.lower()]


def parse_duration(s):
    import re
    p = dict((u, int(v)) for v, u in re.findall(r"(\d+)([hms])", s))
    return p.get("h", 0) * 3600 + p.get("m", 0) * 60 + p.get("s", 0)


def loudness(hls, start, dur, timeout=CHUNK_TIMEOUT_S):
    """dB loudness per second for [start, start+dur) of an HLS audio stream."""
    raw = subprocess.run(
        [find_ffmpeg(), "-loglevel", "error", "-rw_timeout", "15000000",
         "-ss", str(int(start)), "-i", hls,
         "-t", str(int(dur)), "-vn", "-ac", "1", "-ar", str(SR), "-f", "s16le", "-"],
        capture_output=True, timeout=timeout,
    ).stdout
    a = np.frombuffer(raw, np.int16).astype(np.float32) / 32768.0
    n = len(a) // SR
    if n == 0:
        return np.zeros(0)
    rms = np.sqrt(np.mean(a[: n * SR].reshape(n, SR) ** 2, axis=1) + 1e-10)
    return 20 * np.log10(rms)


def find_peaks(db, offset, context_db=None):
    """Return [(time_s, jump_db)] of moments much louder than their local baseline."""
    if len(db) < 30:
        return []
    full = np.concatenate([context_db, db]) if context_db is not None else db
    shift = len(full) - len(db)
    smooth = np.convolve(full, np.ones(3) / 3, mode="same")
    half = BASELINE_S // 2
    peaks = []
    for i in range(shift, len(full)):
        lo, hi = max(0, i - half), min(len(full), i + half)
        # floor the baseline: next to a muted / silent stretch the median is very low
        # and any normal talking would look like a huge "jump"
        base = max(np.median(full[lo:hi]), -48.0)
        jump = smooth[i] - base
        if jump >= MIN_JUMP_DB and smooth[i] > -35:      # ignore muted / silent parts
            peaks.append((offset + (i - shift), float(jump)))
    # keep the strongest peak in every GAP_S window
    peaks.sort(key=lambda p: p[1], reverse=True)
    chosen = []
    for t, j in peaks:
        if all(abs(t - c[0]) >= GAP_S for c in chosen):
            chosen.append((t, j))
    return chosen


def cut_segment(video_hls, start, dur, out):
    os.makedirs(os.path.dirname(out), exist_ok=True)
    subprocess.run([find_ffmpeg(), "-y", "-loglevel", "error", "-ss", str(int(start)),
                    "-i", video_hls, "-t", str(int(dur)), "-c", "copy",
                    "-bsf:a", "aac_adtstoasc", out], check=True, timeout=600)
    return out


def _load():
    if os.path.exists(STATE):
        with open(STATE, encoding="utf-8") as f:
            return json.load(f)
    return {}


def _save(state):
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    with open(STATE, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=1)


def vod_candidates(tw, streamers, users, live, max_segments=6, per_vod=3):
    """Scan new audio of each streamer's newest VOD and cut the best moments."""
    state = _load()
    now = datetime.now(timezone.utc)
    found = []                                  # (jump, streamer, vod, t)
    video_urls = {}
    deadline = time.monotonic() + SCAN_BUDGET_S
    for s in streamers:
        user = users.get(s["login"].lower())
        if not user:
            continue
        # newest two recordings: a stream that just started is short, the previous
        # one may still hold the best moments
        vids = tw.get("videos", [("user_id", user["id"]), ("type", "archive"),
                                 ("first", "2")])["data"]
        for v in vids:
            if time.monotonic() > deadline:
                print("  VOD scan: time budget used, the rest waits for the next run")
                return _cut(found, state, video_urls, max_segments)
            _scan_vod(v, s, user, live, state, now, found, video_urls, per_vod, deadline)

    return _cut(found, state, video_urls, max_segments)


def _scan_vod(v, s, user, live, state, now, found, video_urls, per_vod, deadline):
    """Scan the not-yet-scanned audio of one recording; add its peaks to `found`."""
    created = datetime.strptime(v["created_at"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    max_age = s.get("vod_max_age_days", MAX_AGE_DAYS)
    if now - created > timedelta(days=max_age) or v.get("viewable") != "public":
        return
    stream = live.get(user["id"])
    is_live_vod = stream and stream.get("started_at", "")[:13] <= v["created_at"][:13]
    if is_live_vod and stream.get("game_name") and "dota" not in stream["game_name"].lower():
        print(f"  VOD {s['name']}: live in {stream['game_name']!r}, skipped")
        return
    total = parse_duration(v["duration"])
    st = state.setdefault(v["id"], {"streamer": s["name"], "scanned": 0, "cut": []})
    end = total - EDGE_S
    start = max(st["scanned"], end - MAX_SCAN_S)
    if end - start < 120:
        return
    try:
        info = vod_info(v["url"])
        if not info["audio"] or not info["video"]:
            raise RuntimeError("no audio/video stream")
    except Exception as e:  # noqa: BLE001 - one VOD must not stop the run
        print(f"  VOD {s['name']}: skipped ({type(e).__name__}: {str(e)[:120]})")
        if "subscriber-only" in str(e):
            st["scanned"] = end
        _save(state)
        return
    ranges = dota_ranges(info["chapters"], total)
    in_dota = lambda t: any(a <= t <= b for a, b in ranges)  # noqa: E731
    video_urls[v["id"]] = info["video"]     # signed URL, kept in memory only
    st["title"] = v["title"]

    # Newest audio first (freshest moments), in chunks; progress is saved after each
    # chunk and a chunk that fails or hangs is skipped instead of retried forever.
    first = start
    peaks, pos, skipped = [], end, 0
    while pos > first and time.monotonic() < deadline:
        c0 = max(first, pos - CHUNK_S)
        if not any(a < pos and b > c0 for a, b in ranges):
            pos = c0
            continue
        ctx0 = max(0, c0 - BASELINE_S // 2)
        try:
            db = loudness(info["audio"], ctx0, pos - ctx0)
        except Exception as e:  # noqa: BLE001
            print(f"  VOD {s['name']}: chunk {c0 // 60}-{pos // 60} min skipped ({type(e).__name__})")
            skipped += 1
            pos = c0
            continue
        ctx_len = c0 - ctx0
        if len(db) > ctx_len + 30:
            peaks += find_peaks(db[ctx_len:], c0, db[:ctx_len] if ctx_len else None)
        pos = c0
    # The newest part (pos..end) has been looked at. If the time budget ran out,
    # the older rest is dropped on purpose: fresh moments matter more than old ones.
    st["scanned"] = end
    peaks = [p for p in sorted(peaks, key=lambda p: p[1], reverse=True)
             if in_dota(p[0]) and all(abs(p[0] - c) >= GAP_S for c in st["cut"])]
    chosen = []
    for p in peaks:
        if all(abs(p[0] - q[0]) >= GAP_S for q in chosen):
            chosen.append(p)
        if len(chosen) == per_vod:
            break
    print(f"  VOD {s['name']}: looked at {pos // 60}-{end // 60} min "
          f"({skipped} chunk(s) skipped), {len(chosen)} moment(s)")
    for t, jump in chosen:
        found.append((jump, s, v, t))
    _save(state)


def _cut(found, state, video_urls, max_segments, per_streamer=2):
    """Cut the strongest moments, at most `per_streamer` each (one loud streamer or
    ad break must not take every slot)."""
    found.sort(key=lambda x: x[0], reverse=True)
    picked, per = [], {}
    for item in found:
        name = item[1]["name"]
        if per.get(name, 0) >= per_streamer:
            continue
        per[name] = per.get(name, 0) + 1
        picked.append(item)
        if len(picked) == max_segments:
            break
    candidates = []
    for jump, s, v, t in picked:
        seg_start = max(0, t - BEFORE_S)
        cid = f"vod{v['id']}-{int(seg_start)}"
        path = os.path.join(DOWNLOADS, f"{cid}.mp4")
        try:
            cut_segment(video_urls[v["id"]], seg_start, BEFORE_S + AFTER_S, path)
        except Exception as e:  # noqa: BLE001
            print(f"  cut failed for {s['name']} @{int(t)}s: {e}")
            continue
        state[v["id"]]["cut"].append(int(t))
        h, rem = divmod(int(seg_start), 3600)
        m, sec = divmod(rem, 60)
        candidates.append({
            "id": cid, "streamer": s["name"], "streamer_lang": s["lang"],
            "source": "stream recording", "title": v["title"], "views": 0,
            "duration": float(BEFORE_S + AFTER_S), "created_at": v["created_at"],
            "url": f"{v['url']}?t={h}h{m}m{sec}s", "login": s["login"],
            "language": s["lang"], "score": round(jump, 1), "local_path": path,
        })
    _save(state)
    return candidates
