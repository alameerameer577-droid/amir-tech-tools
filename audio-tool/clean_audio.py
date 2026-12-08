#!/usr/bin/env python3
"""clean_audio.py — تنظيف تسجيل صوتي: إزالة الوقفات الطويلة والبدايات الخاطئة، وتوحيد الصوت.

الطريقة (نفس طريقة فيديو Blindsight):
1. تفريغ صوتي بمستوى الكلمة (faster-whisper) لمعرفة أين توجد الوقفات بالظبط.
2. أي وقفة أطول من `--max-gap` تتقصّر إلى `--keep-gap` فقط.
3. أي مقطع بداية خاطئة معروف (false start) يتحذف بـ `--cut start-end`.
4. توحيد الصوت إلى حوالي -16 LUFS بـ ffmpeg loudnorm.

لو faster-whisper مش متاح، استخدم `--no-transcribe` (وضع ffmpeg فقط
بـ silenceremove) — أقل دقة لكنه يشتغل من غير أي مكتبات إضافية.

الاستخدام:
    python3 clean_audio.py voiceover.ogg
    python3 clean_audio.py voiceover.ogg -o voiceover-clean.wav --max-gap 0.8
    python3 clean_audio.py voiceover.ogg --cut 62.7-65.0 --cut 10.2-11.0
    python3 clean_audio.py voiceover.ogg --no-transcribe

المتطلبات: ffmpeg + python3. لوضع التفريغ الصوتي أيضاً: faster-whisper
    pip install faster-whisper
(أول مرة ينزّل موديل tiny تلقائياً من Hugging Face — حوالي 75 ميجا)
"""
import argparse
import glob
import os
import subprocess
import sys
import tempfile

TARGET_LUFS = -16.0


def run(cmd, **kw):
    print("+", " ".join(str(c) for c in cmd[:8]), "...")
    subprocess.run(cmd, check=True, **kw)


def ffprobe_duration(path):
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "csv=p=0", path],
        capture_output=True, text=True, check=True).stdout.strip()
    return float(out)


def find_tiny_model(explicit=None):
    if explicit:
        return explicit
    cands = glob.glob(os.path.expanduser(
        "~/.cache/huggingface/hub/models--Systran--faster-whisper-tiny/snapshots/*"))
    if cands:
        return sorted(cands)[-1]
    return None


def transcribe_words(src, model_dir):
    """تفريغ بمستوى الكلمة — نفس طريقة transcribe_clean.py (numpy، مش مسار ملف)."""
    import numpy as np
    from faster_whisper import WhisperModel

    with tempfile.TemporaryDirectory() as td:
        raw = os.path.join(td, "audio_16k.raw")
        run(["ffmpeg", "-v", "error", "-i", src, "-ar", "16000", "-ac", "1",
             "-f", "s16le", raw, "-y"])
        audio = np.fromfile(raw, dtype=np.int16).astype(np.float32) / 32768.0
    model = WhisperModel(model_dir, device="cpu", compute_type="int8")
    segs, info = model.transcribe(audio, language="ar", word_timestamps=True)
    words = []
    for s in segs:
        for w in (s.words or []):
            words.append({"word": w.word, "start": round(w.start, 3),
                          "end": round(w.end, 3)})
    print(f"الكلمات: {len(words)} — المدة: {info.duration:.2f} ثانية")
    return words, info.duration


def build_keep_segments(words, duration, max_gap, keep_gap, cuts):
    """مقاطع الإبقاء: الكلام كامل + الوقفات القصيرة فقط."""
    if not words:
        return [(0.0, duration)]
    keep = []
    cur_start = 0.0
    for prev, nxt in zip(words, words[1:]):
        gap = nxt["start"] - prev["end"]
        if gap > max_gap:
            # احتفظ بنصف keep_gap بعد نهاية الكلمة السابقة...
            keep.append((cur_start, prev["end"] + keep_gap / 2))
            # ...والنصف التاني قبل بداية الكلمة التالية
            cur_start = nxt["start"] - keep_gap / 2
    keep.append((cur_start, duration))
    # حذف البدايات الخاطئة المعروفة
    for a, b in cuts:
        new_keep = []
        for s, e in keep:
            if b <= s or a >= e:
                new_keep.append((s, e))
            else:
                if a > s:
                    new_keep.append((s, a))
                if b < e:
                    new_keep.append((b, e))
        keep = new_keep
    return [(round(s, 3), round(e, 3)) for s, e in keep if e - s > 0.05]


def cut_and_concat(src, segments, tmpdir):
    """قص المقاطع ودمجها في ملف wav واحد."""
    parts = []
    for i, (s, e) in enumerate(segments):
        part = os.path.join(tmpdir, f"part_{i:03d}.wav")
        run(["ffmpeg", "-v", "error", "-ss", str(s), "-to", str(e),
             "-i", src, "-c:a", "pcm_s16le", part, "-y"])
        parts.append(part)
    lst = os.path.join(tmpdir, "concat.txt")
    with open(lst, "w") as f:
        for p in parts:
            f.write(f"file '{p}'\n")
    out = os.path.join(tmpdir, "cut.wav")
    run(["ffmpeg", "-v", "error", "-f", "concat", "-safe", "0",
         "-i", lst, "-c:a", "pcm_s16le", out, "-y"])
    return out


def silenceremove(src, tmpdir, max_gap):
    """وضع ffmpeg فقط: إزالة الصمت الأطول من max_gap (أقل دقة)."""
    out = os.path.join(tmpdir, "cut.wav")
    run(["ffmpeg", "-v", "error", "-i", src, "-af",
         f"silenceremove=start_periods=1:start_threshold=-45dB:"
         f"stop_periods=-1:stop_threshold=-45dB:stop_duration={max_gap}:"
         f"stop_silence=0.2",
         "-c:a", "pcm_s16le", out, "-y"])
    return out


def loudnorm(src, dst, target):
    run(["ffmpeg", "-v", "error", "-i", src, "-af",
         f"loudnorm=I={target}:TP=-1.5:LRA=11",
         "-c:a", "pcm_s16le", dst, "-y"])


def parse_cut(text):
    a, b = text.split("-", 1)
    return float(a), float(b)


def main():
    ap = argparse.ArgumentParser(description="تنظيف تسجيل صوتي: وقفات + بدايات خاطئة + توحيد الصوت")
    ap.add_argument("input", help="ملف الصوت (ogg/wav/mp3/...)")
    ap.add_argument("-o", "--output", help="ملف الخرج (الافتراضي: <الاسم>-clean.wav)")
    ap.add_argument("--max-gap", type=float, default=0.8,
                    help="أي وقفة أطول من كده تتقصّر (ثواني، الافتراضي 0.8)")
    ap.add_argument("--keep-gap", type=float, default=0.25,
                    help="الوقفة المتبقية بعد التقصير (ثواني، الافتراضي 0.25)")
    ap.add_argument("--cut", action="append", default=[],
                    help="حذف مقطع بداية خاطئة: start-end بالثواني (ممكن تتكرر)")
    ap.add_argument("--target-lufs", type=float, default=TARGET_LUFS,
                    help="مستوى الصوت المستهدف (الافتراضي -16)")
    ap.add_argument("--no-transcribe", action="store_true",
                    help="وضع ffmpeg فقط بدون faster-whisper")
    ap.add_argument("--model", help="مسار موديل faster-whisper (لو مش في المسار الافتراضي)")
    args = ap.parse_args()

    src = args.input
    if not os.path.isfile(src):
        sys.exit(f"الملف مش موجود: {src}")
    out = args.output or (os.path.splitext(src)[0] + "-clean.wav")
    cuts = [parse_cut(c) for c in args.cut]
    orig_dur = ffprobe_duration(src)
    print(f"المدة الأصلية: {orig_dur:.2f} ثانية")

    with tempfile.TemporaryDirectory() as td:
        if args.no_transcribe:
            cut = silenceremove(src, td, args.max_gap)
        else:
            model_dir = find_tiny_model(args.model)
            if not model_dir:
                sys.exit("موديل faster-whisper-tiny مش موجود. نزّله بـ:\n"
                         "  python3 -c \"from faster_whisper import WhisperModel; "
                         "WhisperModel('tiny', device='cpu', compute_type='int8')\"\n"
                         "أو استخدم --no-transcribe لوضع ffmpeg فقط.")
            words, _ = transcribe_words(src, model_dir)
            segments = build_keep_segments(words, orig_dur, args.max_gap,
                                           args.keep_gap, cuts)
            print(f"المقاطع بعد التنظيف: {len(segments)}")
            cut = cut_and_concat(src, segments, td)
        loudnorm(cut, out, args.target_lufs)

    new_dur = ffprobe_duration(out)
    print(f"تم ✅  {out}")
    print(f"المدة: {orig_dur:.2f} ← {new_dur:.2f} ثانية "
          f"(اتحذف {orig_dur - new_dur:.2f} ثانية)، الصوت ~{args.target_lufs} LUFS")


if __name__ == "__main__":
    main()
