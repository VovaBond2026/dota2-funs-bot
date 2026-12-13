"""Speech-to-text (faster-whisper) and TikTok-style .ass captions.

Two caption modes (word-by-word highlight is the idea borrowed from Clips Kitty):
  * karaoke  - original speech, 1-3 words on screen, the spoken word in yellow
  * phrases  - translated text (e.g. English -> Ukrainian), short chunks in time
"""

import os

PLAY_W, PLAY_H = 1080, 1920
BASELINE_Y = 1500            # captions sit in the game area, above the app's buttons
MAX_WORDS, MAX_CHARS, PAUSE = 3, 18, 0.6

_model = None


def _load_audio(path, sr=16000):
    """Decode audio with ffmpeg to 16 kHz mono float32 (avoids PyAV version issues)."""
    import subprocess
    import numpy as np
    from media import find_ffmpeg
    raw = subprocess.run(
        [find_ffmpeg(), "-loglevel", "error", "-i", path, "-vn", "-ac", "1",
         "-ar", str(sr), "-f", "s16le", "-"],
        check=True, capture_output=True,
    ).stdout
    return np.frombuffer(raw, np.int16).astype(np.float32) / 32768.0


def transcribe(path, lang=None, model_size=None):
    """Return a list of segments: {start, end, text, words: [{start, end, word}]}."""
    global _model
    from faster_whisper import WhisperModel
    if _model is None:
        _model = WhisperModel(model_size or os.environ.get("WHISPER_MODEL", "small"),
                              device="cpu", compute_type="int8")
    segments, info = _model.transcribe(_load_audio(path), language=lang, vad_filter=True,
                                       word_timestamps=True)
    out = []
    for s in segments:
        words = [{"start": w.start, "end": w.end, "word": w.word.strip()}
                 for w in (s.words or []) if w.word.strip()]
        out.append({"start": s.start, "end": s.end, "text": s.text.strip(), "words": words})
    return out, info.language


def _ts(t):
    t = max(t, 0)
    h, rem = divmod(t, 3600)
    m, s = divmod(rem, 60)
    return f"{int(h)}:{int(m):02d}:{s:05.2f}"


def _header():
    return (
        "[Script Info]\nScriptType: v4.00+\n"
        f"PlayResX: {PLAY_W}\nPlayResY: {PLAY_H}\nWrapStyle: 2\n\n"
        "[V4+ Styles]\n"
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, "
        "BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, "
        "BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
        "Style: Cap,Arial,78,&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,-1,0,0,0,"
        f"100,100,0,0,1,6,2,2,60,60,{PLAY_H - BASELINE_Y},1\n\n"
        "[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
    )


def _esc(text):
    return text.replace("\\", "").replace("{", "(").replace("}", ")").upper()


def _chunks(words):
    chunk = []
    for w in words:
        too_long = len(" ".join(x["word"] for x in chunk + [w])) > MAX_CHARS
        paused = chunk and w["start"] - chunk[-1]["end"] > PAUSE
        if chunk and (len(chunk) >= MAX_WORDS or too_long or paused):
            yield chunk
            chunk = []
        chunk.append(w)
    if chunk:
        yield chunk


def karaoke_ass(segments, out_path, offset=0.0):
    """Original speech, current word highlighted in yellow. `offset` delays all
    captions (e.g. by the length of a teaser shown before the clip)."""
    lines = [_header()]
    words = [w for s in segments for w in s["words"]]
    for chunk in _chunks(words):
        for i, w in enumerate(chunk):
            end = chunk[i + 1]["start"] if i + 1 < len(chunk) else w["end"] + 0.15
            parts = []
            for j, x in enumerate(chunk):
                t = _esc(x["word"])
                parts.append("{\\c&H00E5FF&}" + t + "{\\c&HFFFFFF&}" if j == i else t)
            lines.append(f"Dialogue: 0,{_ts(w['start'] + offset)},{_ts(end + offset)},"
                         f"Cap,,0,0,0,,{' '.join(parts)}\n")
    _write(out_path, lines)
    return out_path


def phrases_ass(items, out_path, start=0.0, end=None, offset=0.0):
    """items: [{start, end, text}] (e.g. translated segments). Split into short chunks.

    Chunks are timed on the original timeline first and only then cut to the
    [start, end] window, so a sentence that began before the window isn't squeezed.
    """
    lines = [_header()]
    end = end if end is not None else float("inf")
    for it in items:
        words = it["text"].split()
        if not words:
            continue
        groups, cur = [], []
        for w in words:
            if cur and (len(cur) >= MAX_WORDS or len(" ".join(cur + [w])) > MAX_CHARS):
                groups.append(cur)
                cur = []
            cur.append(w)
        groups.append(cur)
        dur = max(it["end"] - it["start"], 0.3) / len(groups)
        for k, g in enumerate(groups):
            a, b = it["start"] + k * dur, it["start"] + (k + 1) * dur
            if b <= start or a >= end:
                continue
            a, b = max(a, start) - start + offset, min(b, end) - start + offset
            lines.append(f"Dialogue: 0,{_ts(a)},{_ts(b)},Cap,,0,0,0,,{_esc(' '.join(g))}\n")
    _write(out_path, lines)
    return out_path


def shift(items, start, end):
    """Keep items inside [start, end] and move them so that start becomes 0."""
    out = []
    for it in items:
        if it["end"] <= start or it["start"] >= end:
            continue
        new = dict(it, start=max(it["start"], start) - start, end=min(it["end"], end) - start)
        if "words" in it:
            new["words"] = [dict(w, start=w["start"] - start, end=w["end"] - start)
                            for w in it["words"] if start <= w["start"] < end]
        out.append(new)
    return out


def _write(path, lines):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.writelines(lines)
