# أدوات أمير تك 🛠️

مجموعة أدوات قناة **أمير تك** — صوت وفيديو وصور — بنفس الستايل اللي
بتتعمل بيه فيديوهات القناة. كل أداة مستقلة: شغّلها من مجلدها.

## الأدوات

### 🎙️ أداة الصوت — `audio-tool/`
تنظيف تسجيل صوتي قبل تركيبه على فيديو: تقصير الوقفات الطويلة،
حذف البدايات الخاطئة، وتوحيد الصوت إلى حوالي -16 LUFS.
```bash
cd audio-tool
python3 clean_audio.py voiceover.ogg
# ينتج voiceover-clean.wav
```

### 🎬 أداة الفيديو — `video-tool/`
بناء فيديو عمودي 1080×1920 من ملف مشاهد نصي + تعليق صوتي:
خلفية كحلي + حبوب صفراء، شارة «أمير تك»، كلمة كبيرة صفراء لكل مشهد،
شريط كابشن، شريط تقدّم، وزوم بطيء.
```bash
cd video-tool
python3 build_slides.py --scenes scenes.txt --out slides
./assemble.sh final.mp4
```

### 🖼️ أداة الصور — `image-tool/`
شارة «أمير تك» على أي صورة، تحويل لمقاس تيك توك عمودي 1080×1920
أو مصغّرة يوتيوب 1280×720، وحبّة عنوان صفراء.
```bash
cd image-tool
python3 image_tool.py photo.jpg -o out.jpg --vertical --badge --title "أقوى موبايل!"
```

## المتطلبات العامة

- `python3`
- `ffmpeg` (لأداة الصوت والفيديو)
- `Pillow` + `numpy` (لأداة الفيديو والصور)
  ```bash
  pip install Pillow numpy
  ```
- `faster-whisper` (اختياري — لوضع التفريغ الصوتي الدقيق في أداة الصوت)
  ```bash
  pip install faster-whisper
  ```
- الخطوط (على نفس الجهاز موجودة، على جهاز تاني ثبّتها):
  - `NotoSansArabic-Bold/ExtraBold` — للعربي
  - `DejaVuSans-Bold` — للحروف اللاتينية (Galaxy, Snapdragon...)

## خط العمل الكامل (مثال)

```bash
# 1. نظّف التسجيل الصوتي
cd audio-tool && python3 clean_audio.py ../voiceover.ogg -o ../video-tool/audio/seg_01.wav

# 2. اكتب المشاهد في video-tool/scenes.txt

# 3. ابنِ الشرائح
cd ../video-tool
python3 build_slides.py --scenes scenes.txt --out slides

# 4. جمّع الفيديو
./assemble.sh final.mp4

# 5. جهّز صورة مصغّرة
cd ../image-tool
python3 image_tool.py thumb-source.jpg -o thumb.jpg --thumb --badge --title "عنوان الفيديو"
```

## ملحوظة مهمة عن العربي

مكتبة PIL هنا مبنية مع raqm — هي بتشكّل الحروف العربية واتجاه النص
بنفسها. **لا تستخدم** `arabic_reshaper` ولا `get_display` من `python-bidi`
في أي أداة هنا — هيعكسوا النص مرتين ويبوّظوا الكلام.
