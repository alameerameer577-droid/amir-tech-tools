#!/usr/bin/env python3
"""image_tool.py — مساعد صور بستايل أمير تك (شبه فوتوشوب خفيف).

- يضيف شارة «أمير تك» لأي صورة (نفس شارة الفيديوهات)
- يحوّل أي صورة لمقاس تيك توك عمودي 1080×1920 أو مصغّرة يوتيوب 1280×720
- يضيف حبّة عنوان صفراء بنص عربي/لاتيني

ملحوظة عن الخطوط (نفس قاعدة أداة الفيديو):
- PIL مبنية مع raqm — بتشكّل العربي بنفسها. لا تستخدم arabic_reshaper
  ولا python-bidi get_display — هيعكسوا النص مرتين.
- النص اللاتيني لازم خط DejaVu Sans Bold.

الاستخدام:
    # شارة أمير تك بس
    python3 image_tool.py photo.jpg -o out.jpg --badge

    # عمودي تيك توك + شارة
    python3 image_tool.py photo.jpg -o out.jpg --vertical --badge

    # مصغّرة يوتيوب + عنوان أصفر
    python3 image_tool.py photo.jpg -o thumb.jpg --thumb --title "سيلفي 200 ميجا!"

    # عنوان أصفر في النص التحتي + شارة
    python3 image_tool.py photo.jpg -o out.jpg --vertical --badge --title "أقوى موبايل!" --title-pos bottom

المتطلبات: python3 + Pillow. الخطوط:
    /usr/share/fonts/truetype/noto/NotoSansArabic-*.ttf
    /usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf
"""
import argparse
import os
import sys

from PIL import Image, ImageDraw, ImageFont

YELLOW = (255, 210, 31)
WHITE = (255, 255, 255)
DARK = (12, 20, 36)
PILL_BG = (19, 30, 51)
PILL_BORDER = (42, 58, 85)

FONT_DIR = "/usr/share/fonts/truetype"
FONT_XB = os.path.join(FONT_DIR, "noto/NotoSansArabic-ExtraBold.ttf")
FONT_B = os.path.join(FONT_DIR, "noto/NotoSansArabic-Bold.ttf")
FONT_LATIN_B = os.path.join(FONT_DIR, "dejavu/DejaVuSans-Bold.ttf")


def _is_ar(ch):
    o = ord(ch)
    return (0x0600 <= o <= 0x06FF) or (0xFB50 <= o <= 0xFDFF) or (0xFE70 <= o <= 0xFEFF)


def split_runs(text):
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
    total = mixed_width(text, ar_fnt, lat_fnt)
    x = cx + total / 2
    for run, ar in split_runs(text):
        fnt = ar_fnt if ar else lat_fnt
        w = fnt.getlength(run)
        x -= w
        draw.text((x, cy), run, font=fnt, fill=fg, anchor="lm")


def font(path, size):
    return ImageFont.truetype(path, size)


def has_latin(text):
    return any("A" <= c <= "Z" or "a" <= c <= "z" for c in text)


def fit_font(text, path, start, max_w, min_size=18):
    s = start
    while s > min_size:
        f = font(path, s)
        if f.getlength(text) <= max_w:
            return f
        s -= 2
    return font(path, min_size)


def cover_crop(im, tw, th):
    """قصّ الصورة لتملأ المقاس المطلوب من غير تشويه (من المنتصف)."""
    iw, ih = im.size
    s = max(tw / iw, th / ih)
    im = im.resize((int(iw * s), int(ih * s)), Image.LANCZOS)
    x = (im.width - tw) // 2
    y = (im.height - th) // 2
    return im.crop((x, y, x + tw, y + th))


def add_badge(img):
    """شارة «أمير تك» فوق الشمال — نفس شارة الفيديوهات (مقاسها نسبي لحجم الصورة)."""
    w, h = img.size
    scale = w / 1080.0
    draw = ImageDraw.Draw(img, "RGBA")
    f_badge = font(FONT_B, int(34 * scale))
    txt = "أمير تك"
    tw = f_badge.getlength(txt)
    pad = int(34 * scale)
    bx0, by0 = int(40 * scale), int(58 * scale)
    bx1, by1 = bx0 + pad + tw + int(56 * scale), by0 + int(68 * scale)
    draw.rounded_rectangle([bx0, by0, bx1, by1], radius=int(34 * scale),
                           fill=PILL_BG, outline=PILL_BORDER, width=max(1, int(2 * scale)))
    draw.ellipse([bx0 + int(22 * scale), by0 + int(26 * scale),
                  bx0 + int(38 * scale), by0 + int(42 * scale)], fill=YELLOW)
    draw.text(((bx0 + int(46 * scale) + tw / 2), (by0 + by1) / 2), txt,
              font=f_badge, fill=YELLOW, anchor="mm")
    return img


def add_title_pill(img, title, pos="center"):
    """حبّة عنوان صفراء — pos: center أو bottom."""
    w, h = img.size
    scale = w / 1080.0
    draw = ImageDraw.Draw(img, "RGBA")
    max_w = int(w * 0.82)
    if pos == "bottom":
        cy = int(h * 0.82)
    else:
        cy = int(h * 0.5)
    if has_latin(title):
        size = int(66 * scale)
        while size > int(30 * scale):
            ar_f, lat_f = font(FONT_XB, size), font(FONT_LATIN_B, size)
            if mixed_width(title, ar_f, lat_f) <= max_w:
                break
            size -= 2
        ar_f, lat_f = font(FONT_XB, size), font(FONT_LATIN_B, size)
        tw = mixed_width(title, ar_f, lat_f)
        th = ar_f.getbbox("أ")[3]
        y0, y1 = cy - th / 2 - int(26 * scale), cy + th / 2 + int(26 * scale)
        draw.rounded_rectangle([w / 2 - tw / 2 - int(52 * scale), y0,
                                w / 2 + tw / 2 + int(52 * scale), y1],
                               radius=(y1 - y0) / 2, fill=YELLOW)
        draw_mixed(draw, w / 2, cy, title, ar_f, lat_f, DARK)
    else:
        f_title = fit_font(title, FONT_XB, int(66 * scale), max_w)
        tw = f_title.getlength(title)
        th = f_title.getbbox(title)[3]
        y0, y1 = cy - th / 2 - int(26 * scale), cy + th / 2 + int(26 * scale)
        draw.rounded_rectangle([w / 2 - tw / 2 - int(52 * scale), y0,
                                w / 2 + tw / 2 + int(52 * scale), y1],
                               radius=(y1 - y0) / 2, fill=YELLOW)
        draw.text((w / 2, cy), title, font=f_title, fill=DARK, anchor="mm")
    return img


def main():
    ap = argparse.ArgumentParser(description="مساعد صور أمير تك: شارة + مقاسات + عنوان")
    ap.add_argument("input", help="الصورة الأصلية")
    ap.add_argument("-o", "--output", required=True, help="الصورة الناتجة")
    ap.add_argument("--vertical", action="store_true",
                    help="حوّل لمقاس تيك توك عمودي 1080×1920")
    ap.add_argument("--thumb", action="store_true",
                    help="حوّل لمقاس مصغّرة يوتيوب 1280×720")
    ap.add_argument("--badge", action="store_true",
                    help="ضيف شارة «أمير تك» فوق الشمال")
    ap.add_argument("--title", help="نص حبّة العنوان الصفراء")
    ap.add_argument("--title-pos", choices=["center", "bottom"], default="center",
                    help="مكان حبّة العنوان (الافتراضي: center)")
    ap.add_argument("--font-dir", help="مجلد الخطوط (لو مش في المسار الافتراضي)")
    args = ap.parse_args()

    global FONT_XB, FONT_B, FONT_LATIN_B
    if args.font_dir:
        FONT_XB = os.path.join(args.font_dir, "noto/NotoSansArabic-ExtraBold.ttf")
        FONT_B = os.path.join(args.font_dir, "noto/NotoSansArabic-Bold.ttf")
        FONT_LATIN_B = os.path.join(args.font_dir, "dejavu/DejaVuSans-Bold.ttf")

    if not os.path.isfile(args.input):
        sys.exit(f"الصورة مش موجودة: {args.input}")
    if args.vertical and args.thumb:
        sys.exit("اختار مقاس واحد بس: --vertical أو --thumb")

    img = Image.open(args.input).convert("RGB")
    print(f"الأصلية: {img.size[0]}×{img.size[1]}")
    if args.vertical:
        img = cover_crop(img, 1080, 1920)
    elif args.thumb:
        img = cover_crop(img, 1280, 720)
    if args.badge:
        img = add_badge(img)
    if args.title:
        img = add_title_pill(img, args.title, args.title_pos)
    img.save(args.output)
    print(f"تم ✅  {args.output} — {img.size[0]}×{img.size[1]}")


if __name__ == "__main__":
    main()
