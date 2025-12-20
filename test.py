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


import sys
import os

# Путь к вашему Django проекту
DJANGO_PROJECT_PATH = "C:/Users/user/Desktop/site-main/tracksys"  # Измените на ваш путь
sys.path.append(DJANGO_PROJECT_PATH)
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'tracksys.settings')

try:
    import django
    django.setup()
    
    from tasks.models import Employee
    from tasks.face_attendance import update_attendance_from_recognition
    DJANGO_READY = True
    print("✅ Django подключен")
except Exception as e:
    DJANGO_READY = False
    print(f"⚠ Django не подключен: {e}")


reference_folder = "etalon"
test_photo = "runtime/snapshot2.jpg"

# Загрузка имен
# names = []
# if os.path.exists(f"{reference_folder}/names.txt"):
#     with open(f"{reference_folder}/names.txt", 'r', encoding='utf-8') as f:
#         names = [line.strip() for line in f if line.strip()]

# # Загрузка эталонов
# encodings = []
# for file in sorted([f for f in os.listdir(reference_folder) if f.endswith(('.jpg','.jpeg','.png'))]):
#     img = face_recognition.load_image_file(f"{reference_folder}/{file}")
#     faces = face_recognition.face_encodings(img)
#     if faces: encodings.append(faces[0])
import sys
import os

# Настройка Django
DJANGO_PROJECT_PATH = "C:/Users/user/Desktop/site-main/tracksys"
sys.path.append(DJANGO_PROJECT_PATH)
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'tracksys.settings')



# Загрузка имен и энкодингов из БД
names = []
encodings = []
employee_ids = []

if DJANGO_READY:
    try:
        # Получаем активных сотрудников с face_id
        employees = Employee.objects.filter(
            face_active=True,
            face_id__isnull=False
        ).exclude(face_id=0).order_by('face_id')
        
        for employee in employees:
            # Получаем полное имя
            names.append(employee.full_name)
            employee_ids.append(employee.id)
            
            # Генерируем энкодинг из фото
            try:
                if employee.face_photo_path:
                    # Получаем абсолютный путь к фото
                    photo_path = employee.get_absolute_photo_path()
                    if photo_path and os.path.exists(photo_path):
                        # Загружаем изображение
                        img = face_recognition.load_image_file(photo_path)
                        faces = face_recognition.face_encodings(img)
                        if faces:
                            encodings.append(faces[0])
                            print(f"✅ Загружено фото: {employee.full_name}")
                        else:
                            print(f"⚠ Не найдены лица на фото: {employee.full_name}")
                            # Добавляем пустой энкодинг для сохранения индексов
                            encodings.append([])
                    else:
                        print(f"⚠ Фото не найдено: {employee.face_photo_path}")
                        encodings.append([])
                else:
                    print(f"⚠ Нет пути к фото: {employee.full_name}")
                    encodings.append([])
            except Exception as e:
                print(f"❌ Ошибка загрузки фото {employee.full_name}: {e}")
                encodings.append([])
        
        print(f"✅ Загружено {len(names)} сотрудников из БД")
        
        # Фильтруем только те записи, где есть энкодинг
        valid_indices = [i for i, enc in enumerate(encodings) if len(enc) > 0]
        if valid_indices:
            names = [names[i] for i in valid_indices]
            encodings = [encodings[i] for i in valid_indices]
            print(f"✅ {len(names)} сотрудников с валидными энкодингами")
        else:
            print("⚠ Нет валидных энкодингов")
        
    except Exception as e:
        print(f"❌ Ошибка загрузки данных из БД: {e}")
        names = []
        encodings = []
else:
    print("⚠ Используются локальные файлы (БД не доступна)")
    # Запасной вариант: загрузка из файлов (старый код)
    reference_folder = "etalon"
    if os.path.exists(f"{reference_folder}/names.txt"):
        with open(f"{reference_folder}/names.txt", 'r', encoding='utf-8') as f:
            names = [line.strip() for line in f if line.strip()]
    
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
    flag = 0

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
            flag = 1
            print(f"Имя: {person_name}")

            text = person_name
            recognized_employee_id = employee_ids[idx]

            if DJANGO_READY:
                try:
                    # Путь к обработанному фото (с рамками)
                    processed_path = "runtime/snapshot.jpg"
                    
                    # Вычисляем уверенность (можно улучшить)
                    confidence = 0.6  # Базовая уверность, можно вычислять точнее
                    
                    success, event_type = update_attendance_from_recognition(
                        employee_id=recognized_employee_id,
                        photo_path=processed_path,
                        confidence=confidence
                    )
                    
                    if success:
                        if event_type == "check_in":
                            status_text = "ПРИХОД ✓"
                            color = (0, 255, 0)  # Зелёный
                        elif event_type == "check_out":
                            status_text = "УХОД ✓"
                            color = (255, 0, 0)  # Красный
                        else:
                            status_text = person_name
                            color = (0, 100, 255)  # Синий
                        
                        print(f"✅ Данные сохранены в БД: {event_type}")
                    else:
                        status_text = "ОШИБКА БД"
                        color = (255, 255, 0)  # Жёлтый
                        
                except Exception as e:
                    print(f"❌ Ошибка обновления БД: {e}")
                    status_text = person_name
                    color = (0, 100, 255)
            else:
                status_text = person_name
                color = (0, 100, 255)
                print("⚠ Данные НЕ сохранены в БД (Django не подключен)")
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
            flag = 1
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
        flag = 1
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

    if not flag: return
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

RTSP_URL = "rtsp://192.168.29.2:554/live/1"
OUT_FILE = "runtime/snapshot2.jpg"
FPS = 5.0   # сколько кадров в секунду сохранять

cap = cv2.VideoCapture(RTSP_URL, cv2.CAP_FFMPEG)

# минимизируем буфер (важно для задержки)
cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)

if not cap.isOpened():
    raise RuntimeError("Не удалось открыть RTSP поток")

interval = 1.0 / FPS
last_time = 0
count = 0
while True:
    for _ in range(10):
        cap.grab()
    
    now = time.time()
    
    if now - last_time >= interval:
        ret, frame = cap.read()
        if not ret:
            print("Кадр не получен")
            
            continue
        count += 1
        cv2.imwrite(OUT_FILE, frame)
        print("Saved:", OUT_FILE)
        last_time = now
        if count >= 5:
            analyse()
            count = 0
    
    else:
        pass
