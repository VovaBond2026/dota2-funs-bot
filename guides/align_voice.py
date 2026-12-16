"""Trim/speed the narration and get word timings (local Whisper).

  python guides/align_voice.py bex "path/to/elevenlabs.mp3" [speed]
Writes out/guides/<hero>/voice.wav and guides/heroes/<hero>/words.json
"""
import json
import sys
from pathlib import Path

from prep_assets import ROOT, ff


def load16k(wav):
    import numpy as np
    from scipy.io import wavfile
    from scipy.signal import resample_poly
    sr, x = wavfile.read(wav)
    return resample_poly(x.astype(np.float32) / 32768, 16000, sr).astype(np.float32)


def main(short, src, speed="1.0"):
    wav = ROOT / "out/guides" / short / "voice.wav"
    ff("-i", src, "-af",
       "silenceremove=start_periods=1:start_threshold=-45dB,"
       "silenceremove=stop_periods=-1:stop_duration=0.45:stop_threshold=-42dB:stop_silence=0.35,"
       f"atempo={speed},highpass=f=70,loudnorm=I=-15:TP=-1.5:LRA=7",
       "-ar", 48000, "-ac", 1, wav)
    from faster_whisper import WhisperModel
    prompt = (ROOT / "guides/heroes" / short / "voice.txt").read_text(encoding="utf-8")
    model = WhisperModel("small", device="cpu", compute_type="int8", cpu_threads=6)
    segs, info = model.transcribe(load16k(wav), language="uk", word_timestamps=True,
                                  initial_prompt=prompt[:400], condition_on_previous_text=False)
    words = [{"t": round(w.start, 2), "e": round(w.end, 2), "w": w.word.strip()}
             for s in segs for w in s.words]
    out = ROOT / "guides/heroes" / short / "words.json"
    out.write_text(json.dumps({"duration": round(info.duration, 2), "words": words},
                              ensure_ascii=False), encoding="utf-8")
    print("duration", info.duration)
    line = ""
    for w in words:
        line += f"[{w['t']}]{w['w']} "
    print(line)


if __name__ == "__main__":
    main(*sys.argv[1:])
