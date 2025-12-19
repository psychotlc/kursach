import subprocess
import time
import shutil
from datetime import datetime
import json

COOLDOWN_SEC = 5
last_saved_time = {}  # { idx: ts }



import face_recognition, cv2, os
import numpy as np
from PIL import Image, ImageDraw, ImageFont

reference_folder = "etalon"
test_photo = "runtime/snapshot2.jpg"

# Загрузка имен
names = []
if os.path.exists(f"{reference_folder}/names.txt"):
    with open(f"{reference_folder}/names.txt", 'r', encoding='utf-8') as f:
        names = [line.strip() for line in f if line.strip()]

# Загрузка эталонов
encodings = []
for file in sorted([f for f in os.listdir(reference_folder) if f.endswith(('.jpg','.jpeg','.png'))]):
    img = face_recognition.load_image_file(f"{reference_folder}/{file}")
    faces = face_recognition.face_encodings(img)
    if faces: encodings.append(faces[0])

def analyse():
    # Анализ фото
    img = face_recognition.load_image_file(test_photo)
    locs = face_recognition.face_locations(img)
    encs = face_recognition.face_encodings(img, locs)

    pil_img = Image.fromarray(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))
    draw = ImageDraw.Draw(pil_img)

    recognized = False
    recognized_idx = None
    person_name = ""

    if len(encs) == 0:
        print("0")

    elif len(encs) == 1:
        t, r, b, l = locs[0]
        draw.rectangle([l, t, r, b], outline=(0, 100, 255), width=4)

        if encodings:
            matches = face_recognition.compare_faces(encodings, encs[0])
            if True in matches:
                idx = matches.index(True)
                if idx < len(names):
                    recognized = True
                    recognized_idx = idx
                    person_name = names[idx]

        if recognized:
            print("2")
            print(f"Имя: {person_name}")

            text = person_name
            try:
                font = ImageFont.truetype("C:\\Users\\user\\Desktop\\site-main\\tracksys\\DejaVuSans.ttf", 32)
            except:
                font = ImageFont.load_default()

            text_bbox = draw.textbbox((0, 0), text, font=font)
            text_width = text_bbox[2] - text_bbox[0]
            text_height = text_bbox[3] - text_bbox[1]

            draw.rectangle([l, b+10, l+text_width+20, b+text_height+40], fill=(0, 100, 255))
            draw.text((l+10, b+20), text, fill=(255, 255, 255), font=font)

        else:
            print("1")
            text = "Не распознано"
            try:
                font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 32)
            except:
                font = ImageFont.load_default()

            text_bbox = draw.textbbox((0, 0), text, font=font)
            text_width = text_bbox[2] - text_bbox[0]
            text_height = text_bbox[3] - text_bbox[1]

            draw.rectangle([l, b+10, l+text_width+20, b+text_height+40], fill=(0, 100, 255))
            draw.text((l+10, b+20), text, fill=(255, 255, 255), font=font)

    else:
        print("1")
        for i, (t, r, b, l) in enumerate(locs):
            draw.rectangle([l, t, r, b], outline=(0, 100, 255), width=3)
            text = "Не распознано"
            try:
                font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 24)
            except:
                font = ImageFont.load_default()

            text_bbox = draw.textbbox((0, 0), text, font=font)
            text_width = text_bbox[2] - text_bbox[0]
            text_height = text_bbox[3] - text_bbox[1]
            draw.rectangle([l, b+5, l+text_width+15, b+text_height+25], fill=(0, 100, 255))
            draw.text((l+8, b+10), text, fill=(255, 255, 255), font=font)

    # Конвертируем обратно в OpenCV формат
    result_img = cv2.cvtColor(np.array(pil_img), cv2.COLOR_RGB2BGR)

    # Сохраняем обработанную фотку
    processed_path = "runtime/snapshot.jpg"
    cv2.imwrite(processed_path, result_img)

    if recognized and recognized_idx in (0, 1):
        now_ts = time.time()
        last_ts = last_saved_time.get(recognized_idx, 0)

        # cooldown для этого человека
        if now_ts - last_ts < COOLDOWN_SEC:
            print(f"[SKIP] {person_name} cooldown")
            return

        last_saved_time[recognized_idx] = now_ts

        # "время засвечения" = имя папки события
        dt = datetime.now()
        date_str = dt.strftime("%Y-%m-%d")
        time_str = dt.strftime("%H-%M-%S")

        event_dir = f"runtime/events/{date_str}/{time_str}"
        os.makedirs(event_dir, exist_ok=True)

        # сохраняем фото под id человека (удобно для клиента)
        dst_img = os.path.join(event_dir, f"{recognized_idx}.jpg")
        shutil.copyfile(processed_path, dst_img)

        # мета рядом (если нужно подписать на клиенте)
        meta_path = os.path.join(event_dir, "meta.json")
        meta = {
            "ts": dt.isoformat(timespec="seconds"),
            "person_idx": recognized_idx,
            "person_name": person_name,
            "file": f"{recognized_idx}.jpg",
        }
        with open(meta_path, "w", encoding="utf-8") as f:
            json.dump(meta, f, ensure_ascii=False, indent=2)

        print(f"[SAVE EVENT] {person_name} → {dst_img}")




import cv2
import time

RTSP_URL = "rtsp://192.168.137.2:554/live/1"
OUT_FILE = "runtime/snapshot2.jpg"
FPS = 1.0   # сколько кадров в секунду сохранять

cap = cv2.VideoCapture(RTSP_URL, cv2.CAP_FFMPEG)

# минимизируем буфер (важно для задержки)
cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)

if not cap.isOpened():
    raise RuntimeError("Не удалось открыть RTSP поток")

interval = 1.0 / FPS
last_time = 0

while True:
    for _ in range(10):
        cap.grab()
    
    

    

    now = time.time()
    if now - last_time >= interval:
        ret, frame = cap.read()
        if not ret:
            print("Кадр не получен")
            time.sleep(0.1)
            continue

        cv2.imwrite(OUT_FILE, frame)
        print("Saved:", OUT_FILE)
        last_time = now
        analyse()
    
    else:
        time.sleep(0.005)

