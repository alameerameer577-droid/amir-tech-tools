#!/bin/bash
# assemble.sh — تجميع الفيديو النهائي من الشرائح + المقاطع الصوتية.
# نفس طريقة فيديو الهاكر: زوم بطيء لكل مشهد، دمج، توحيد صوت -16 LUFS.
#
# المتطلبات: ffmpeg
# المدخلات: slides/slide_XX.png + audio/seg_XX.mp3 (أو .wav/.m4a)
# الخرج: final.mp4 (أو الاسم اللي تمرّره كأول وسيط)
#
# الاستخدام:
#   ./assemble.sh                 # ينتج final.mp4
#   ./assemble.sh hacker-final.mp4
set -e
cd "$(dirname "$0")"

OUT="${1:-final.mp4}"
AUDIO_DIR="audio"
SLIDES_DIR="slides"

# عدد المشاهد = عدد الشرائح الموجودة
N=$(ls "$SLIDES_DIR"/slide_*.png 2>/dev/null | wc -l)
if [ "$N" -eq 0 ]; then
  echo "مفيش شرائح في $SLIDES_DIR — شغّل build_slides.py الأول"
  exit 1
fi
echo "المشاهد: $N"

mkdir -p scenes
# صمت 0.4 ثانية بين المقاطع (لو مش موجود)
if [ ! -f "$AUDIO_DIR/sil.mp3" ]; then
  ffmpeg -y -v error -f lavfi -t 0.4 -i anullsrc=r=44100:cl=stereo -c:a libmp3lame -q:a 4 "$AUDIO_DIR/sil.mp3"
fi

for i in $(seq -w 1 "$N"); do
  # المقطع الصوتي: جرّب mp3 ثم wav ثم m4a
  SEG=""
  for ext in mp3 wav m4a ogg; do
    if [ -f "$AUDIO_DIR/seg_$i.$ext" ]; then SEG="$AUDIO_DIR/seg_$i.$ext"; break; fi
  done
  if [ -z "$SEG" ]; then
    echo "ناقص المقطع الصوتي للمشهد $i (audio/seg_$i.mp3) — وقفت"
    exit 1
  fi
  if [ -f "scenes/scene_$i.mp4" ]; then echo "scene_$i موجود، تخطّي"; continue; fi
  DUR=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$SEG")
  TDUR=$(python3 -c "print(round($DUR + 0.4, 3))")
  echo "المشهد $i: المدة $TDUR"
  # زوم بطيء مثبّت فوق المنتصف شوية (cy=1073 من 2304):
  # عند أقصى زوم 1.10 الحافة العلوية للقص بتكون عند y=26،
  # فشريط التقدّم والشارات وشريط الكابشن يفضلوا ظاهرين طول المشهد.
  ffmpeg -y -v error -loop 1 -framerate 30 -i "$SLIDES_DIR/slide_$i.png" -i "$SEG" \
    -filter_complex "[0:v]scale=1296:2304,zoompan=z='min(1+0.0006*on,1.10)':x='iw/2-(iw/zoom/2)':y='max(0,1073-(ih/zoom/2))':d=1:s=1080x1920:fps=30,format=yuv420p[v]" \
    -map "[v]" -map 1:a -t "$TDUR" -c:v libx264 -preset medium -crf 20 -c:a aac -b:a 160k "scenes/scene_$i.mp4"
done

# قوائم الدمج
: > scenes.txt
for i in $(seq -w 1 "$N"); do echo "file 'scenes/scene_$i.mp4'" >> scenes.txt; done
: > audio.txt
for i in $(seq -w 1 "$N"); do
  for ext in mp3 wav m4a ogg; do
    if [ -f "$AUDIO_DIR/seg_$i.$ext" ]; then echo "file '$AUDIO_DIR/seg_$i.$ext'" >> audio.txt; break; fi
  done
  echo "file '$AUDIO_DIR/sil.mp3'" >> audio.txt
done

ffmpeg -y -v error -f concat -safe 0 -i scenes.txt -c copy video_nosound.mp4
# دمج الصوت لـ WAV الأول: دمج mp3 بنسخ مباشر بيكسر التوقيت،
# و loudnorm مع libmp3lame بيبوّظ. WAV داخل و AAC خارج.
ffmpeg -y -v error -f concat -safe 0 -i audio.txt -c:a pcm_s16le audio_full.wav
ffmpeg -y -v error -i audio_full.wav -af loudnorm=I=-16:TP=-1.5:LRA=11 -c:a aac -b:a 160k audio_norm.m4a
ffmpeg -y -v error -i video_nosound.mp4 -i audio_norm.m4a -map 0:v -map 1:a -c:v copy -c:a copy -shortest "$OUT"

echo "=== الفيديو النهائي ==="
ffprobe -v error -show_entries format=duration,size -show_entries stream=width,height,codec_name -of default=noprint_wrappers=1 "$OUT"
ffmpeg -i "$OUT" -af ebur128=framelog=verbose -f null - 2>&1 | grep -E "Summary|Integrated|Target" | head -5
ls -la "$OUT"
