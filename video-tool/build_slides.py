#!/usr/bin/env python3
"""build_slides.py — بناء شرائح فيديو عمودي 1080×1920 بستايل قناة أمير تك.

الستايل (نفس فيديوهات القناة):
- خلفية كحلي غامق + حبوب صفراء
- شارة «أمير تك» ثابتة فوق الشمال، وشارة عنوان الفيديو فوق اليمين
- حبّة عنوان صفراء لكل مشهد + كلمة كبيرة صفراء (اختياري) + صورة (اختياري)
- شريط كابشن تحت فيه كلمة مظللة بالأصفر
- شريط تقدّم أصفر فوق

المشاهد بتتقرأ من ملف scenes.txt (شوف الملف المرفق كمثال).

ملحوظة مهمة عن الخطوط (من تجربة القناة):
- مكتبة PIL هنا مبنية مع raqm — هي بتعمل تشكيل العربي واتجاه النص بنفسها.
  لا تستخدم arabic_reshaper ولا python-bidi get_display — هيعكسوا النص مرتين.
- النص اللاتيني (Galaxy, Snapdragon...) لازم خط DejaVu Sans Bold
  لأن Noto Sans Arabic مفيهوش حروف لاتينية.

الاستخدام:
    python3 build_slides.py --scenes scenes.txt --title "عنوان الفيديو" --out slides
    python3 build_slides.py --scenes scenes.txt --title "عنوان الفيديو" --visuals visuals
    python3 build_slides.py --scenes scenes.txt --title "عنوان الفيديو" --write-tts
        (يكتب نص التعليق الصوتي لكل مشهد في audio/seg_XX.txt)

المتطلبات: python3 + Pillow + numpy. الخطوط:
    /usr/share/fonts/truetype/noto/NotoSansArabic-*.ttf
    /usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf
(لو الخطوط في مكان تاني، عدّل FONT_DIR تحت أو مرّر --font-dir)
"""
import argparse
import os
import re
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H = 1080, 1920
NAVY_TOP = (11, 18, 32)
NAVY_BOT = (13, 25, 48)
YELLOW = (255, 210, 31)
WHITE = (255, 255, 255)
DARK = (12, 20, 36)
PILL_BG = (19, 30, 51)
PILL_BORDER = (42, 58, 85)

FONT_DIR = "/usr/share/fonts/truetype"
FONT_XB = os.path.join(FONT_DIR, "noto/NotoSansArabic-ExtraBold.ttf")
FONT_B = os.path.join(FONT_DIR, "noto/NotoSansArabic-Bold.ttf")
FONT_R = os.path.join(FONT_DIR, "noto/NotoSansArabic-Regular.ttf")
FONT_LATIN_B = os.path.join(FONT_DIR, "dejavu/DejaVuSans-Bold.ttf")

TAIL = 0.4  # صمت قصير بعد كل مقطع صوتي (ثواني)


# ---------- خطوط ونص عربي/لاتيني مختلط ----------

def _is_ar(ch):
    o = ord(ch)
    return (0x0600 <= o <= 0x06FF) or (0xFB50 <= o <= 0xFDFF) or (0xFE70 <= o <= 0xFEFF)


def split_runs(text):
    """تقسيم النص لمقاطع عربية/لاتينية متتالية."""
    runs, cur, cur_ar = [], "", None
    for ch in text:
        ar = _is_ar(ch) or ch in "؟،؛«»ـ"
        if ch == " ":
            ar = cur_ar if cur_ar is not None else True
        if cur_ar is None:
            cur_ar, cur = ar, ch
        elif ar == cur_ar:
            cur += ch
        else:
            runs.append((cur, cur_ar))
            cur, cur_ar = ch, ar
    if cur:
        runs.append((cur, cur_ar))
    return runs


def mixed_width(text, ar_fnt, lat_fnt):
    return sum((ar_fnt if ar else lat_fnt).getlength(r) for r, ar in split_runs(text))


def draw_mixed(draw, cx, cy, text, ar_fnt, lat_fnt, fg):
    """رسم سطر مختلط عربي/لاتيني في المنتصف — ترتيب الفقرة RTL."""
    total = mixed_width(text, ar_fnt, lat_fnt)
    x = cx + total / 2
    for run, ar in split_runs(text):
        fnt = ar_fnt if ar else lat_fnt
        w = fnt.getlength(run)
        x -= w
        draw.text((x, cy), run, font=fnt, fill=fg, anchor="lm")
    return total


def shape(text):
    # PIL مع raqm بيشكّل العربي بنفسه — لا تعيد التشكيل هنا.
    return text


def font(path, size):
    return ImageFont.truetype(path, size)


def has_latin(text):
    return any("A" <= c <= "Z" or "a" <= c <= "z" for c in text)


def fit_font(text, path, start, max_w, min_size=18):
    s = start
    while s > min_size:
        f = font(path, s)
        if f.getlength(shape(text)) <= max_w:
            return f
        s -= 2
    return font(path, min_size)


def wrap_lines(text, fnt, max_w):
    words = text.split()
    lines, cur = [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if fnt.getlength(shape(t)) <= max_w:
            cur = t
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def pill_text(draw, cx, cy, text, fnt, fg, bgc=None, outline=None, pad_x=44, pad_y=22):
    tw = fnt.getlength(shape(text))
    th = fnt.getbbox(shape(text))[3]
    x0, x1 = cx - tw / 2 - pad_x, cx + tw / 2 + pad_x
    y0, y1 = cy - th / 2 - pad_y, cy + th / 2 + pad_y
    if bgc is not None:
        draw.rounded_rectangle([x0, y0, x1, y1], radius=(y1 - y0) / 2,
                               fill=bgc, outline=outline, width=2 if outline else 1)
    draw.text((cx, cy), shape(text), font=fnt, fill=fg, anchor="mm")
    return (x0, y0, x1, y1)


# ---------- الخلفية ----------

def bg():
    strip = Image.new("RGB", (1, 2))
    strip.putpixel((0, 0), NAVY_TOP)
    strip.putpixel((0, 1), NAVY_BOT)
    img = strip.resize((W, H))
    # توهج خفيف في النص التحتي
    glow = Image.new("RGB", (W, H), (0, 0, 0))
    ImageDraw.Draw(glow).ellipse([140, 1150, 940, 1750], fill=(24, 52, 96))
    glow = glow.filter(ImageFilter.GaussianBlur(120))
    img = Image.fromarray(np.clip(
        np.array(img, dtype=int) + np.array(glow, dtype=int) // 3, 0, 255).astype("uint8"))
    # شبكة نقط خفيفة
    d = ImageDraw.Draw(img, "RGBA")
    for x in range(40, W, 46):
        for y in range(60, H - 60, 46):
            d.ellipse([x, y, x + 3, y + 3], fill=(255, 255, 255, 14))
    return img


def contain(im, tw, th):
    iw, ih = im.size
    s = min(tw / iw, th / ih)
    return im.resize((max(1, int(iw * s)), max(1, int(ih * s))), Image.LANCZOS)


# ---------- قراءة scenes.txt ----------

# مفاتيح الحقول (عربي أو إنجليزي)
KEYS = {
    "العنوان": "title", "title": "title",
    "الكلمة الكبيرة": "big", "big": "big",
    "الكلمة الكبيرة الفرعية": "big_sub", "big_sub": "big_sub",
    "الكابشن": "caption", "caption": "caption",
    "الكلمة المظللة": "hl", "hl": "hl",
    "التعليق الصوتي": "tts", "tts": "tts",
    "الصورة": "img", "img": "img",
    "عنوان الفيديو": "video_title", "video_title": "video_title",
}


def parse_scenes(path):
    """ملف نصي: سطر 'عنوان الفيديو:' اختياري، وبعدها بلوك لكل مشهد يبدأ بـ [مشهد N]."""
    with open(path, encoding="utf-8") as f:
        raw = f.read()
    video_title = None
    scenes = []
    cur = None
    for line in raw.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        m = re.match(r"^\[مشهد\s*\d+\]$", line) or re.match(r"^\[scene\s*\d+\]$", line, re.I)
        if m:
            if cur:
                scenes.append(cur)
            cur = {}
            continue
        if ":" not in line:
            continue
        key, _, val = line.partition(":")
        key, val = key.strip(), val.strip()
        if key in KEYS:
            field = KEYS[key]
            if field == "video_title":
                video_title = val
            elif cur is not None:
                cur[field] = val
    if cur:
        scenes.append(cur)
    for i, sc in enumerate(scenes, 1):
        if "title" not in sc or "caption" not in sc:
            sys.exit(f"المشهد {i} ناقص: لازم 'العنوان' و'الكابشن' على الأقل")
        sc.setdefault("hl", sc["caption"].split("،")[0])
        sc.setdefault("tts", sc["caption"])
    return video_title, scenes


def audio_durations(scenes, audio_dir):
    """مدد المقاطع الصوتية (لو موجودة) لحساب شريط التقدّم — وإلا تقسيم متساوٍ."""
    try:
        import subprocess
        durs = []
        for i in range(1, len(scenes) + 1):
            found = None
            for ext in ("mp3", "wav", "m4a", "ogg"):
                p = os.path.join(audio_dir, f"seg_{i:02d}.{ext}")
                if os.path.isfile(p):
                    found = p
                    break
            if not found:
                return None
            out = subprocess.run(
                ["ffprobe", "-v", "error", "-show_entries", "format=duration",
                 "-of", "csv=p=0", found],
                capture_output=True, text=True).stdout.strip()
            durs.append(float(out))
        return durs
    except Exception:
        return None


# ---------- بناء شريحة ----------

def build_slide(i, sc, title_top, start_frac, visuals_dir, out_path):
    img = bg()
    draw = ImageDraw.Draw(img, "RGBA")
    # شريط التقدّم
    draw.rounded_rectangle([40, 26, W - 40, 34], radius=4, fill=(38, 52, 78))
    fw = 40 + (W - 80) * start_frac
    if fw > 44:
        draw.rounded_rectangle([40, 26, fw, 34], radius=4, fill=YELLOW)
    # شارة أمير تك (فوق الشمال)
    f_badge = font(FONT_B, 34)
    txt = "أمير تك"
    tw = f_badge.getlength(shape(txt))
    bx0, by0, bx1, by1 = 40, 58, 40 + 34 + tw + 56, 58 + 68
    draw.rounded_rectangle([bx0, by0, bx1, by1], radius=34, fill=PILL_BG,
                           outline=PILL_BORDER, width=2)
    draw.ellipse([bx0 + 22, by0 + 26, bx0 + 38, by0 + 42], fill=YELLOW)
    draw.text(((bx0 + 46 + tw / 2), (by0 + by1) / 2), shape(txt),
              font=f_badge, fill=YELLOW, anchor="mm")
    # شارة عنوان الفيديو (فوق اليمين)
    f_tt = fit_font(title_top, FONT_B, 27, 600)
    tw2 = f_tt.getlength(shape(title_top))
    rx1 = W - 40
    rx0 = rx1 - tw2 - 56
    draw.rounded_rectangle([rx0, 58, rx1, 126], radius=34, fill=PILL_BG,
                           outline=PILL_BORDER, width=2)
    draw.text(((rx0 + rx1) / 2, 92), shape(title_top), font=f_tt, fill=WHITE, anchor="mm")
    # حبّة العنوان الصفراء
    title = sc["title"]
    if has_latin(title):
        size = 66
        while size > 30:
            ar_f, lat_f = font(FONT_XB, size), font(FONT_LATIN_B, size)
            if mixed_width(title, ar_f, lat_f) <= 880:
                break
            size -= 2
        ar_f, lat_f = font(FONT_XB, size), font(FONT_LATIN_B, size)
        tw = mixed_width(title, ar_f, lat_f)
        th = ar_f.getbbox("أ")[3]
        y0, y1 = 300 - th / 2 - 26, 300 + th / 2 + 26
        draw.rounded_rectangle([W / 2 - tw / 2 - 52, y0, W / 2 + tw / 2 + 52, y1],
                               radius=(y1 - y0) / 2, fill=YELLOW)
        draw_mixed(draw, W / 2, 300, title, ar_f, lat_f, DARK)
    else:
        f_title = fit_font(title, FONT_XB, 66, 880)
        pill_text(draw, W / 2, 300, title, f_title, DARK, bgc=YELLOW, pad_x=52, pad_y=26)
    # الكلمة الكبيرة (اختياري)
    y_cursor = 560
    if sc.get("big"):
        big = sc["big"]
        if has_latin(big):
            f_big = fit_font(big, FONT_XB, 150, 900)
            draw.text((W / 2, 640), shape(big), font=f_big, fill=YELLOW, anchor="mm")
        else:
            f_big = fit_font(big, FONT_XB, 190, 920)
            draw.text((W / 2, 640), shape(big), font=f_big, fill=YELLOW, anchor="mm")
        if sc.get("big_sub"):
            sub_font = FONT_LATIN_B if has_latin(sc["big_sub"]) else FONT_B
            f_sub = fit_font(sc["big_sub"], sub_font, 64, 800)
            draw.text((W / 2, 800), shape(sc["big_sub"]), font=f_sub, fill=WHITE, anchor="mm")
        y_cursor = 880
    # الصورة (اختياري)
    if sc.get("img") and visuals_dir:
        path = sc["img"] if os.path.isabs(sc["img"]) else os.path.join(visuals_dir, sc["img"])
        if os.path.isfile(path):
            vis = Image.open(path).convert("RGB")
            vis = contain(vis, 940, 560)
            vx = 70 + (940 - vis.width) // 2
            vy = y_cursor + (560 - vis.height) // 2
            mask = Image.new("L", vis.size, 0)
            ImageDraw.Draw(mask).rounded_rectangle(
                [0, 0, vis.width, vis.height], radius=48, fill=255)
            img.paste(vis, (vx, vy), mask)
            draw = ImageDraw.Draw(img, "RGBA")
        else:
            print(f"تحذير: الصورة مش موجودة: {path} — المشهد {i+1} من غير صورة")
    elif not sc.get("big"):
        # مشهد ختامي من غير صورة ولا كلمة كبيرة: اسم القناة كبير
        f_big = fit_font("أمير تك", FONT_XB, 150, 900)
        draw.text((W / 2, 760), shape("أمير تك"), font=f_big, fill=YELLOW, anchor="mm")
        f_sub = fit_font("اشترك وفعّل الجرس", FONT_B, 56, 760)
        pill_text(draw, W / 2, 1000, "اشترك وفعّل الجرس", f_sub, WHITE,
                  bgc=None, outline=YELLOW, pad_x=48, pad_y=24)
    # شريط الكابشن تحت (الكلمة المظللة بالأصفر)
    cap, hl = sc["caption"], sc["hl"]
    f_cap = fit_font(cap, FONT_B, 42, 900)
    lines = wrap_lines(cap, f_cap, 900)
    while len(lines) > 2 and f_cap.size > 26:
        f_cap = font(FONT_B, f_cap.size - 2)
        lines = wrap_lines(cap, f_cap, 900)
    lh = f_cap.getbbox("أ")[3] + 14
    bar_h = len(lines) * lh + 56
    bar_y0 = 1560
    draw.rounded_rectangle([60, bar_y0, W - 60, bar_y0 + bar_h], radius=30,
                           fill=(0, 0, 0, 190), outline=(70, 82, 110), width=2)
    y = bar_y0 + bar_h / 2
    for li, line in enumerate(lines):
        ly = y + (li - (len(lines) - 1) / 2) * lh
        if hl in line and hl not in "".join(lines[:li]):
            before, _, after = line.partition(hl)
            total_w = f_cap.getlength(shape(line))
            x = W / 2 + total_w / 2
            for part, color in [(before, WHITE), (hl, YELLOW), (after, WHITE)]:
                if not part:
                    continue
                pw = f_cap.getlength(shape(part))
                x -= pw
                draw.text((x, ly), shape(part), font=f_cap, fill=color, anchor="lm")
        else:
            draw.text((W / 2, ly), shape(line), font=f_cap, fill=WHITE, anchor="mm")
    img.convert("RGB").save(out_path)
    print("slide", i + 1, "ok")


def main():
    ap = argparse.ArgumentParser(description="بناء شرائح فيديو أمير تك من scenes.txt")
    ap.add_argument("--scenes", default="scenes.txt", help="ملف المشاهد")
    ap.add_argument("--title", help="عنوان الفيديو (شارة فوق اليمين) — يغلّب عنوان الملف")
    ap.add_argument("--out", default="slides", help="مجلد الخرج للشرائح")
    ap.add_argument("--visuals", help="مجلد الصور (لو المشاهد بتشاور على صور)")
    ap.add_argument("--audio-dir", default="audio",
                    help="مجلد المقاطع الصوتية لحساب شريط التقدّم (اختياري)")
    ap.add_argument("--font-dir", help="مجلد الخطوط (لو مش في المسار الافتراضي)")
    ap.add_argument("--write-tts", action="store_true",
                    help="اكتب نص التعليق الصوتي لكل مشهد في audio/seg_XX.txt")
    args = ap.parse_args()

    global FONT_XB, FONT_B, FONT_R, FONT_LATIN_B
    if args.font_dir:
        FONT_XB = os.path.join(args.font_dir, "noto/NotoSansArabic-ExtraBold.ttf")
        FONT_B = os.path.join(args.font_dir, "noto/NotoSansArabic-Bold.ttf")
        FONT_R = os.path.join(args.font_dir, "noto/NotoSansArabic-Regular.ttf")
        FONT_LATIN_B = os.path.join(args.font_dir, "dejavu/DejaVuSans-Bold.ttf")

    video_title, scenes = parse_scenes(args.scenes)
    title_top = args.title or video_title or "أمير تك"
    os.makedirs(args.out, exist_ok=True)

    durs = audio_durations(scenes, args.audio_dir)
    if durs:
        total = sum(d + TAIL for d in durs)
        fracs = []
        cum = 0.0
        for d in durs:
            fracs.append(cum / total)
            cum += d + TAIL
    else:
        fracs = [i / len(scenes) for i in range(len(scenes))]

    if args.write_tts:
        os.makedirs(args.audio_dir, exist_ok=True)
        for i, sc in enumerate(scenes, 1):
            with open(os.path.join(args.audio_dir, f"seg_{i:02d}.txt"),
                      "w", encoding="utf-8") as f:
                f.write(sc["tts"])
        print("كتبت نصوص التعليق الصوتي في", args.audio_dir)

    for i, sc in enumerate(scenes):
        build_slide(i, sc, title_top, fracs[i], args.visuals,
                    os.path.join(args.out, f"slide_{i+1:02d}.png"))
    print(f"تم ✅  {len(scenes)} شريحة في {args.out}/")


if __name__ == "__main__":
    main()
