# أداة الصور 🖼️ — شارة + مقاسات + عنوان

مساعد صور خفيف بستايل أمير تك — يعمل 3 حاجات:

1. **شارة «أمير تك»** — نفس شارة الفيديوهات، فوق الشمال
2. **تغيير المقاس** — قصّ من المنتصف من غير تشويه:
   - تيك توك عمودي **1080×1920**
   - مصغّرة يوتيوب **1280×720**
3. **حبّة عنوان صفراء** — نص عربي (أو مختلط عربي/لاتيني) في النص أو تحت

## المتطلبات

- `python3` + `Pillow`
  ```bash
  pip install Pillow
  ```
- الخطوط (على نفس الجهاز موجودة، على جهاز تاني ممكن تحتاج تثبيتها):
  - `NotoSansArabic-Bold/ExtraBold` — للعربي
  - `DejaVuSans-Bold` — للحروف اللاتينية

## الاستخدام

```bash
# شارة بس
python3 image_tool.py photo.jpg -o out.jpg --badge

# عمودي تيك توك + شارة
python3 image_tool.py photo.jpg -o out.jpg --vertical --badge

# مصغّرة يوتيوب + عنوان أصفر
python3 image_tool.py photo.jpg -o thumb.jpg --thumb --title "سيلفي 200 ميجا!"

# عنوان تحت + شارة
python3 image_tool.py photo.jpg -o out.jpg --vertical --badge \
    --title "أقوى موبايل!" --title-pos bottom
```

## ملحوظات

- القصّ بيكون من المنتصف — لو الصورة فيها عنصر مهم على الطرف
  ممكن يتقصّ. الأفضل تجهّز الصورة قريبة من المقاس المطلوب الأول.
- **لا تعيد تشكيل العربي**: مكتبة PIL مبنية مع raqm — هي بتشكّل
  العربي بنفسها. استخدام `arabic_reshaper` أو `get_display`
  من `python-bidi` هيعكس النص مرتين.
- النص اللاتيني لازم خط DejaVu Sans Bold.
