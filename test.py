import subprocess
import time
import shutil
from datetime import datetime
import json
import sys
import os

# ==================== НАСТРОЙКА DJANGO ====================
DJANGO_PATH = "C:/Users/user/Desktop/site-main/tracksys"
sys.path.append(DJANGO_PATH)
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'tracksys.settings')

try:
    import django
    django.setup()
    from tasks.models import Employee
    DJANGO_READY = True
    print("✅ Django подключен")
except Exception as e:
    DJANGO_READY = False
    print(f"⚠ Django не подключен: {e}")

# ==================== ИМПОРТ БИБЛИОТЕК ====================
import face_recognition, cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

# ==================== КОНСТАНТЫ ====================
COOLDOWN_SEC = 5
last_saved_time = {}  # { face_id: timestamp }

reference_folder = "etalon"
test_photo = "runtime/snapshot2.jpg"
RTSP_URL = "rtsp://192.168.29.2:554/live/1"
OUT_FILE = "runtime/snapshot2.jpg"
FPS = 5.0

# ==================== СИСТЕМА РАСПОЗНАВАНИЯ ====================
class FaceRecognitionSystem:
    def __init__(self, etalon_dir="etalon", use_database=True):
        self.etalon_dir = etalon_dir
        self.encodings = []
        self.face_ids = []  # Храним face_id из БД
        self.names = []
        self.last_update = 0
        self.update_interval = 300  # Обновлять каждые 5 минут
        
        # Создаём папку если её нет
        os.makedirs(self.etalon_dir, exist_ok=True)
        
        if use_database and DJANGO_READY:
            self.load_from_database()
        else:
            self.load_from_files()
    
    def load_from_database(self):
        """Загружает кодировки напрямую из базы данных"""
        print("🔄 Загрузка кодировок из базы данных...")
        
        try:
            # Получаем всех сотрудников с кодировками и face_id
            employees = Employee.objects.exclude(
                face_encoding__isnull=True
            ).exclude(
                face_id__isnull=True
            ).order_by('face_id')
            
            self.encodings = []
            self.face_ids = []
            self.names = []
            
            loaded_count = 0
            for emp in employees:
                try:
                    # Декодируем JSON с кодировкой
                    encoding_data = json.loads(emp.face_encoding)
                    encoding_array = np.array(encoding_data)
                    
                    self.encodings.append(encoding_array)
                    self.face_ids.append(emp.face_id)
                    self.names.append(emp.full_name)
                    
                    loaded_count += 1
                    
                except json.JSONDecodeError:
                    print(f"⚠ Неверный JSON у сотрудника {emp.full_name}")
                except Exception as e:
                    print(f"⚠ Ошибка загрузки {emp.full_name}: {e}")
            
            self.last_update = time.time()
            
            if loaded_count > 0:
                print(f"✅ Загружено {loaded_count} кодировок из БД")
                # Обновляем файловый кэш для совместимости
                self.update_file_cache()
            else:
                print("⚠ В БД нет кодировок, загружаю из файлов")
                self.load_from_files()
                
        except Exception as e:
            print(f"❌ Ошибка загрузки из БД: {e}")
            self.load_from_files()
    
    def load_from_files(self):
        """Загружает кодировки из файлов (резервный метод)"""
        print("🔄 Загрузка кодировок из файлов...")
        
        self.encodings = []
        self.face_ids = []
        self.names = []
        
        # Загружаем имена из names.txt
        names_file = os.path.join(self.etalon_dir, "names.txt")
        if os.path.exists(names_file):
            with open(names_file, 'r', encoding='utf-8') as f:
                self.names = [line.strip() for line in f if line.strip()]
        
        # Пытаемся загрузить из кэша
        cache_file = os.path.join(self.etalon_dir, "encodings_cache.json")
        if os.path.exists(cache_file):
            try:
                with open(cache_file, 'r', encoding='utf-8') as f:
                    cache = json.load(f)
                
                for item in cache:
                    try:
                        self.encodings.append(np.array(item['encoding']))
                        self.face_ids.append(item['face_id'])
                        self.names.append(item['name'])
                    except:
                        continue
                
                if self.encodings:
                    print(f"✅ Загружено {len(self.face_ids)} кодировок из кэша")
                    self.last_update = time.time()
                    return
            except Exception as e:
                print(f"⚠ Ошибка загрузки кэша: {e}")
        
        # Загружаем из отдельных фото файлов
        self.load_from_photos()
    
    def load_from_photos(self):
        """Загружает кодировки из фото файлов"""
        photo_files = []
        for f in os.listdir(self.etalon_dir):
            if f.endswith(('.jpg', '.jpeg', '.png')):
                photo_files.append(f)
        
        photo_files.sort()  # Сортируем для порядка
        
        loaded_count = 0
        for file in photo_files:
            try:
                # Извлекаем face_id из имени файла
                face_id_str = os.path.splitext(file)[0]
                
                if face_id_str.isdigit():
                    face_id = int(face_id_str)
                    
                    img_path = os.path.join(self.etalon_dir, file)
                    img = face_recognition.load_image_file(img_path)
                    faces = face_recognition.face_encodings(img)
                    
                    if faces:
                        self.encodings.append(faces[0])
                        self.face_ids.append(face_id)
                        
                        # Ищем имя
                        if DJANGO_READY:
                            try:
                                emp = Employee.objects.get(face_id=face_id)
                                self.names.append(emp.full_name)
                            except Employee.DoesNotExist:
                                # Ищем по индексу в names.txt
                                idx = len(self.face_ids) - 1
                                if idx < len(self.names):
                                    pass  # Уже загружено
                                else:
                                    self.names.append(f"Сотрудник {face_id}")
                        else:
                            # Из names.txt по порядку
                            idx = len(self.face_ids) - 1
                            if idx < len(self.names):
                                pass  # Уже загружено
                            else:
                                self.names.append(f"Сотрудник {face_id}")
                        
                        loaded_count += 1
                    
            except Exception as e:
                print(f"⚠ Ошибка обработки {file}: {e}")
        
        if loaded_count > 0:
            print(f"✅ Загружено {loaded_count} кодировок из фото")
            self.last_update = time.time()
        else:
            print("⚠ Не загружено ни одной кодировки")
    
    def update_file_cache(self):
        """Обновляет файловый кэш для совместимости"""
        try:
            # Обновляем names.txt
            names_file = os.path.join(self.etalon_dir, "names.txt")
            with open(names_file, 'w', encoding='utf-8') as f:
                for name in self.names:
                    f.write(f"{name}\n")
            
            # Обновляем кэш кодировок
            cache_file = os.path.join(self.etalon_dir, "encodings_cache.json")
            cache_data = []
            
            for i, face_id in enumerate(self.face_ids):
                if i < len(self.encodings) and i < len(self.names):
                    cache_data.append({
                        'face_id': face_id,
                        'name': self.names[i],
                        'encoding': self.encodings[i].tolist()
                    })
            
            with open(cache_file, 'w', encoding='utf-8') as f:
                json.dump(cache_data, f, ensure_ascii=False, indent=2)
            
            print(f"📁 Файловый кэш обновлён: {len(cache_data)} записей")
            
        except Exception as e:
            print(f"❌ Ошибка обновления кэша: {e}")
    
    def check_for_updates(self):
        """Проверяет обновления в БД"""
        if time.time() - self.last_update > self.update_interval:
            if DJANGO_READY:
                print("🔄 Проверка обновлений в БД...")
                self.load_from_database()
                return True
        return False
    
    def recognize_face(self, image_path, tolerance=0.6):
        """Распознаёт лицо и возвращает face_id, имя и уверенность"""
        # Проверяем обновления
        self.check_for_updates()
        
        if not self.encodings:
            print("⚠ Нет загруженных кодировок")
            return None, None, 0.0
        
        try:
            # Загружаем тестовое изображение
            test_image = face_recognition.load_image_file(image_path)
            test_encodings = face_recognition.face_encodings(test_image)
            
            if not test_encodings:
                return None, None, 0.0
            
            # Сравниваем с эталонами
            matches = face_recognition.compare_faces(
                self.encodings, 
                test_encodings[0], 
                tolerance=tolerance
            )
            
            # Находим лучшее совпадение
            face_distances = face_recognition.face_distance(
                self.encodings, 
                test_encodings[0]
            )
            
            if True in matches:
                best_match_index = np.argmin(face_distances)
                confidence = 1 - face_distances[best_match_index]
                
                if best_match_index < len(self.face_ids):
                    face_id = self.face_ids[best_match_index]
                    name = self.names[best_match_index] if best_match_index < len(self.names) else f"ID {face_id}"
                    
                    # Проверяем минимальную уверенность
                    if confidence > 0.5:  # Минимум 50%
                        return face_id, name, confidence
                    else:
                        print(f"⚠ Низкая уверенность: {confidence:.2f}")
                        return None, None, confidence
            
            return None, None, 0.0
            
        except Exception as e:
            print(f"❌ Ошибка распознавания: {e}")
            return None, None, 0.0

# Инициализация системы распознавания
face_system = FaceRecognitionSystem(use_database=True)

# ==================== ФУНКЦИЯ ОБНОВЛЕНИЯ БАЗЫ ДАННЫХ ====================
def update_database_attendance(face_id, photo_path, confidence):
    """Обновляет запись посещаемости в базе данных Django"""
    if not DJANGO_READY:
        print("⚠ Django не подключен - пропускаем обновление БД")
        return False, "django_not_ready"
    
    try:
        from tasks.models import Attendance, Workday
        from django.core.files import File
        from datetime import datetime, time, timedelta
        
        # Ищем сотрудника по face_id
        try:
            employee = Employee.objects.get(face_id=face_id)
        except Employee.DoesNotExist:
            print(f"❌ Сотрудник с face_id={face_id} не найден в БД")
            return False, "employee_not_found"
        
        now = datetime.now()
        today = now.date()
        
        # Получаем или создаём рабочий день
        workday, created = Workday.objects.get_or_create(
            date=today,
            defaults={'status': 'W', 'description': f'Автосоздан {now}'}
        )
        
        # Получаем или создаём запись посещаемости
        attendance, att_created = Attendance.objects.get_or_create(
            employee=employee,
            workday_d=workday,
            defaults={
                'status_day': 'W',
                'check_in': time(0, 0),
                'check_out': time(0, 0),
                'recognition_confidence': confidence
            }
        )
        
        # Определяем приход или уход
        # Логика: если прихода нет или время < 12:00 - приход, иначе уход
        is_check_in = True
        
        if attendance.check_in and attendance.check_in != time(0, 0):
            # Приход уже был
            if attendance.check_out and attendance.check_out != time(0, 0):
                # Уже есть и приход, и уход - определяем по времени
                is_check_in = now.hour < 12
            else:
                # Был приход, но не было ухода - это уход
                is_check_in = False
        
        # Сохраняем фото
        with open(photo_path, 'rb') as f:
            if is_check_in:
                # Сохраняем фото прихода
                if not attendance.check_in_photo:
                    attendance.check_in_photo.save(
                        f"{face_id}_check_in_{now.strftime('%H%M%S')}.jpg",
                        File(f)
                    )
                    attendance.check_in = now.time()
                    attendance.check_in_recognized_at = now
                    event_type = "check_in"
                    print(f"✅ Приход: {employee.full_name} в {now.time()}")
                else:
                    # Обновляем время прихода
                    attendance.check_in = now.time()
                    attendance.check_in_recognized_at = now
                    event_type = "check_in_updated"
                    print(f"🔄 Приход обновлён: {employee.full_name} в {now.time()}")
            else:
                # Сохраняем фото ухода
                if not attendance.check_out_photo:
                    attendance.check_out_photo.save(
                        f"{face_id}_check_out_{now.strftime('%H%M%S')}.jpg",
                        File(f)
                    )
                    attendance.check_out = now.time()
                    attendance.check_out_recognized_at = now
                    event_type = "check_out"
                    print(f"✅ Уход: {employee.full_name} в {now.time()}")
                else:
                    # Обновляем время ухода
                    attendance.check_out = now.time()
                    attendance.check_out_recognized_at = now
                    event_type = "check_out_updated"
                    print(f"🔄 Уход обновлён: {employee.full_name} в {now.time()}")
        
        # Обновляем уверенность распознавания
        attendance.recognition_confidence = max(
            attendance.recognition_confidence or 0,
            confidence
        )
        
        attendance.save()
        
        # Рассчитываем отработанные часы если есть и приход, и уход
        if (attendance.check_in and attendance.check_out and 
            attendance.check_in != time(0, 0) and attendance.check_out != time(0, 0)):
            
            in_dt = datetime.combine(today, attendance.check_in)
            out_dt = datetime.combine(today, attendance.check_out)
            
            if out_dt < in_dt:  # Ночная смена
                out_dt += timedelta(days=1)
            
            diff = out_dt - in_dt
            attendance.hours = int(diff.total_seconds() // 60)
            attendance.save()
            
            hours_worked = diff.seconds // 3600
            minutes_worked = (diff.seconds % 3600) // 60
            print(f"📊 Отработано: {hours_worked}ч {minutes_worked}м")
        
        return True, event_type
        
    except Exception as e:
        print(f"❌ Ошибка обновления БД: {e}")
        return False, f"db_error: {str(e)}"

# ==================== ФУНКЦИЯ АНАЛИЗА ====================
def analyse():
    # Анализ фото
    img = face_recognition.load_image_file(test_photo)
    locs = face_recognition.face_locations(img)
    encs = face_recognition.face_encodings(img, locs)

    pil_img = Image.fromarray(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))
    draw = ImageDraw.Draw(pil_img)

    recognized = False
    recognized_face_id = None
    person_name = ""
    confidence = 0.0
    flag = 0

    if len(encs) == 0:
        print("0 - Лиц не обнаружено")
        return

    elif len(encs) == 1:
        t, r, b, l = locs[0]
        draw.rectangle([l, t, r, b], outline=(0, 100, 255), width=4)

        # Распознаём лицо через нашу систему
        face_id, name, conf = face_system.recognize_face(test_photo)
        
        if face_id is not None:
            recognized = True
            recognized_face_id = face_id
            person_name = name
            confidence = conf

        if recognized:
            print(f"2 - Распознан: {person_name} (ID: {recognized_face_id}, уверенность: {confidence:.2f})")
            flag = 1

            # Рисуем текст с именем и уверенностью
            text = f"{person_name} ({confidence:.1%})"
            try:
                font = ImageFont.truetype("C:\\Users\\user\\Desktop\\site-main\\tracksys\\DejaVuSans.ttf", 28)
            except:
                try:
                    font = ImageFont.truetype("DejaVuSans.ttf", 28)
                except:
                    font = ImageFont.load_default()

            text_bbox = draw.textbbox((0, 0), text, font=font)
            text_width = text_bbox[2] - text_bbox[0]
            text_height = text_bbox[3] - text_bbox[1]

            draw.rectangle([l, b+10, l+text_width+20, b+text_height+40], fill=(0, 100, 255))
            draw.text((l+10, b+20), text, fill=(255, 255, 255), font=font)

        else:
            print("1 - Лицо не распознано")
            flag = 1
            text = "Не распознано"
            try:
                font = ImageFont.truetype("DejaVuSans.ttf", 32)
            except:
                font = ImageFont.load_default()

            text_bbox = draw.textbbox((0, 0), text, font=font)
            text_width = text_bbox[2] - text_bbox[0]
            text_height = text_bbox[3] - text_bbox[1]

            draw.rectangle([l, b+10, l+text_width+20, b+text_height+40], fill=(0, 100, 255))
            draw.text((l+10, b+20), text, fill=(255, 255, 255), font=font)

    else:
        print(f"1 - Обнаружено {len(encs)} лиц")
        flag = 1
        for i, (t, r, b, l) in enumerate(locs):
            draw.rectangle([l, t, r, b], outline=(0, 100, 255), width=3)
            text = "Не распознано"
            try:
                font = ImageFont.truetype("DejaVuSans.ttf", 24)
            except:
                font = ImageFont.load_default()

            text_bbox = draw.textbbox((0, 0), text, font=font)
            text_width = text_bbox[2] - text_bbox[0]
            text_height = text_bbox[3] - text_bbox[1]
            draw.rectangle([l, b+5, l+text_width+15, b+text_height+25], fill=(0, 100, 255))
            draw.text((l+8, b+10), text, fill=(255, 255, 255), font=font)

    if not flag: 
        return
    
    # Конвертируем обратно в OpenCV формат
    result_img = cv2.cvtColor(np.array(pil_img), cv2.COLOR_RGB2BGR)

    # Сохраняем обработанную фотку
    processed_path = "runtime/snapshot.jpg"
    cv2.imwrite(processed_path, result_img)

    if recognized and recognized_face_id is not None:
        # Проверяем кд (cooldown)
        now_ts = time.time()
        last_ts = last_saved_time.get(recognized_face_id, 0)

        if now_ts - last_ts < COOLDOWN_SEC:
            print(f"[SKIP] {person_name} в кд ({COOLDOWN_SEC} сек)")
            return

        last_saved_time[recognized_face_id] = now_ts

        # Сохраняем событие
        dt = datetime.now()
        date_str = dt.strftime("%Y-%m-%d")
        time_str = dt.strftime("%H-%M-%S")

        event_dir = f"runtime/events/{date_str}/{time_str}"
        os.makedirs(event_dir, exist_ok=True)

        # Сохраняем фото под face_id
        dst_img = os.path.join(event_dir, f"{recognized_face_id}.jpg")
        shutil.copyfile(processed_path, dst_img)

        # Сохраняем метаданные
        meta_path = os.path.join(event_dir, "meta.json")
        meta = {
            "ts": dt.isoformat(timespec="seconds"),
            "face_id": recognized_face_id,
            "person_name": person_name,
            "confidence": float(confidence),
            "file": f"{recognized_face_id}.jpg",
        }
        with open(meta_path, "w", encoding="utf-8") as f:
            json.dump(meta, f, ensure_ascii=False, indent=2)

        print(f"[SAVE EVENT] {person_name} (ID: {recognized_face_id}) → {dst_img}")
        
        # ОБНОВЛЯЕМ БАЗУ ДАННЫХ DJANGO
        success, event_type = update_database_attendance(
            recognized_face_id, 
            processed_path, 
            confidence
        )
        
        if success:
            print(f"✅ Данные сохранены в БД: {event_type}")
        else:
            print(f"⚠ Не удалось сохранить в БД: {event_type}")

# ==================== ОСНОВНОЙ ЦИКЛ ====================
import cv2
import time

def main():
    print("=" * 50)
    print("🚀 СИСТЕМА РАСПОЗНАВАНИЯ ЛИЦ ЗАПУЩЕНА")
    print("=" * 50)
    
    # Проверяем доступность камеры
    cap = cv2.VideoCapture(RTSP_URL, cv2.CAP_FFMPEG)
    cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
    
    if not cap.isOpened():
        print(f"❌ Не удалось открыть RTSP поток: {RTSP_URL}")
        return
    
    interval = 1.0 / FPS
    last_time = 0
    frame_count = 0
    analysis_interval = 5  # Анализировать каждые 5 кадров
    
    try:
        while True:
            # Пропускаем несколько кадров для снижения нагрузки
            for _ in range(5):
                cap.grab()
            
            now = time.time()
            
            if now - last_time >= interval:
                ret, frame = cap.read()
                if not ret:
                    print("⚠ Кадр не получен, повторная попытка...")
                    time.sleep(0.1)
                    continue
                
                frame_count += 1
                cv2.imwrite(OUT_FILE, frame)
                
                # Анализируем не каждый кадр, а через интервал
                if frame_count >= analysis_interval:
                    print(f"📷 Кадр {frame_count} сохранён, анализирую...")
                    analyse()
                    frame_count = 0
                
                last_time = now
            else:
                # Небольшая пауза для снижения нагрузки CPU
                time.sleep(0.005)
                
    except KeyboardInterrupt:
        print("\n🛑 Остановка по запросу пользователя...")
    except Exception as e:
        print(f"❌ Критическая ошибка: {e}")
    finally:
        cap.release()
        print("✅ Камера освобождена")
        print("=" * 50)

if __name__ == "__main__":
    # Проверяем необходимые папки
    for folder in ["runtime", "runtime/events", "etalon"]:
        os.makedirs(folder, exist_ok=True)
    
    # Запускаем основную функцию
    main()




# import subprocess
# import time
# import shutil
# from datetime import datetime
# import json

# COOLDOWN_SEC = 5
# last_saved_time = {}  # { idx: ts }



# import face_recognition, cv2, os
# import numpy as np
# from PIL import Image, ImageDraw, ImageFont


# import sys
# import os

# # Путь к вашему Django проекту
# DJANGO_PROJECT_PATH = "C:/Users/user/Desktop/site-main/tracksys"  # Измените на ваш путь
# sys.path.append(DJANGO_PROJECT_PATH)
# os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'tracksys.settings')

# try:
#     import django
#     django.setup()
    
#     # Импортируем нашу функцию
#     from tasks.face_attendance import update_attendance_from_recognition
#     DJANGO_READY = True
#     print("✅ Django подключен")
# except Exception as e:
#     DJANGO_READY = False
#     print(f"⚠ Django не подключен: {e}")


# reference_folder = "etalon"
# test_photo = "runtime/snapshot2.jpg"

# # Загрузка имен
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

# def analyse():
#     # Анализ фото
#     img = face_recognition.load_image_file(test_photo)
#     locs = face_recognition.face_locations(img)
#     encs = face_recognition.face_encodings(img, locs)

#     pil_img = Image.fromarray(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))
#     draw = ImageDraw.Draw(pil_img)

#     recognized = False
#     recognized_idx = None
#     person_name = ""
#     flag = 0

#     if len(encs) == 0:
#         print("0")

#     elif len(encs) == 1:
#         t, r, b, l = locs[0]
#         draw.rectangle([l, t, r, b], outline=(0, 100, 255), width=4)

#         if encodings:
#             matches = face_recognition.compare_faces(encodings, encs[0])
#             if True in matches:
#                 idx = matches.index(True)
#                 if idx < len(names):
#                     recognized = True
#                     recognized_idx = idx
#                     person_name = names[idx]

#         if recognized:
#             print("2")
#             flag = 1
#             print(f"Имя: {person_name}")

#             text = person_name

#             if DJANGO_READY:
#                 try:
#                     # Путь к обработанному фото (с рамками)
#                     processed_path = "runtime/snapshot.jpg"
                    
#                     # Вычисляем уверенность (можно улучшить)
#                     confidence = 0.9  # Базовая уверность, можно вычислять точнее
                    
#                     success, event_type = update_attendance_from_recognition(
#                         employee_id=recognized_idx,
#                         photo_path=processed_path,
#                         confidence=confidence
#                     )
                    
#                     if success:
#                         if event_type == "check_in":
#                             status_text = "ПРИХОД ✓"
#                             color = (0, 255, 0)  # Зелёный
#                         elif event_type == "check_out":
#                             status_text = "УХОД ✓"
#                             color = (255, 0, 0)  # Красный
#                         else:
#                             status_text = person_name
#                             color = (0, 100, 255)  # Синий
                        
#                         print(f"✅ Данные сохранены в БД: {event_type}")
#                     else:
#                         status_text = "ОШИБКА БД"
#                         color = (255, 255, 0)  # Жёлтый
                        
#                 except Exception as e:
#                     print(f"❌ Ошибка обновления БД: {e}")
#                     status_text = person_name
#                     color = (0, 100, 255)
#             else:
#                 status_text = person_name
#                 color = (0, 100, 255)
#                 print("⚠ Данные НЕ сохранены в БД (Django не подключен)")
#             try:
#                 font = ImageFont.truetype("C:\\Users\\user\\Desktop\\site-main\\tracksys\\DejaVuSans.ttf", 32)
#             except:
#                 font = ImageFont.load_default()

#             text_bbox = draw.textbbox((0, 0), text, font=font)
#             text_width = text_bbox[2] - text_bbox[0]
#             text_height = text_bbox[3] - text_bbox[1]

#             draw.rectangle([l, b+10, l+text_width+20, b+text_height+40], fill=(0, 100, 255))
#             draw.text((l+10, b+20), text, fill=(255, 255, 255), font=font)

#         else:
#             print("1")
#             flag = 1
#             text = "Не распознано"
#             try:
#                 font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 32)
#             except:
#                 font = ImageFont.load_default()

#             text_bbox = draw.textbbox((0, 0), text, font=font)
#             text_width = text_bbox[2] - text_bbox[0]
#             text_height = text_bbox[3] - text_bbox[1]

#             draw.rectangle([l, b+10, l+text_width+20, b+text_height+40], fill=(0, 100, 255))
#             draw.text((l+10, b+20), text, fill=(255, 255, 255), font=font)

#     else:
#         print("1")
#         flag = 1
#         for i, (t, r, b, l) in enumerate(locs):
#             draw.rectangle([l, t, r, b], outline=(0, 100, 255), width=3)
#             text = "Не распознано"
#             try:
#                 font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 24)
#             except:
#                 font = ImageFont.load_default()

#             text_bbox = draw.textbbox((0, 0), text, font=font)
#             text_width = text_bbox[2] - text_bbox[0]
#             text_height = text_bbox[3] - text_bbox[1]
#             draw.rectangle([l, b+5, l+text_width+15, b+text_height+25], fill=(0, 100, 255))
#             draw.text((l+8, b+10), text, fill=(255, 255, 255), font=font)

#     if not flag: return
#     # Конвертируем обратно в OpenCV формат
#     result_img = cv2.cvtColor(np.array(pil_img), cv2.COLOR_RGB2BGR)

#     # Сохраняем обработанную фотку
#     processed_path = "runtime/snapshot.jpg"
#     cv2.imwrite(processed_path, result_img)

#     if recognized and recognized_idx in (0, 1):
#         now_ts = time.time()
#         last_ts = last_saved_time.get(recognized_idx, 0)

#         # cooldown для этого человека
#         if now_ts - last_ts < COOLDOWN_SEC:
#             print(f"[SKIP] {person_name} cooldown")
#             return

#         last_saved_time[recognized_idx] = now_ts

#         # "время засвечения" = имя папки события
#         dt = datetime.now()
#         date_str = dt.strftime("%Y-%m-%d")
#         time_str = dt.strftime("%H-%M-%S")

#         event_dir = f"runtime/events/{date_str}/{time_str}"
#         os.makedirs(event_dir, exist_ok=True)

#         # сохраняем фото под id человека (удобно для клиента)
#         dst_img = os.path.join(event_dir, f"{recognized_idx}.jpg")
#         shutil.copyfile(processed_path, dst_img)

#         # мета рядом (если нужно подписать на клиенте)
#         meta_path = os.path.join(event_dir, "meta.json")
#         meta = {
#             "ts": dt.isoformat(timespec="seconds"),
#             "person_idx": recognized_idx,
#             "person_name": person_name,
#             "file": f"{recognized_idx}.jpg",
#         }
#         with open(meta_path, "w", encoding="utf-8") as f:
#             json.dump(meta, f, ensure_ascii=False, indent=2)

#         print(f"[SAVE EVENT] {person_name} → {dst_img}")




# import cv2
# import time

# RTSP_URL = "rtsp://192.168.29.2:554/live/1"
# OUT_FILE = "runtime/snapshot2.jpg"
# FPS = 5.0   # сколько кадров в секунду сохранять

# cap = cv2.VideoCapture(RTSP_URL, cv2.CAP_FFMPEG)

# # минимизируем буфер (важно для задержки)
# cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)

# if not cap.isOpened():
#     raise RuntimeError("Не удалось открыть RTSP поток")

# interval = 1.0 / FPS
# last_time = 0
# count = 0
# while True:
#     for _ in range(10):
#         cap.grab()
    
#     now = time.time()
    
#     if now - last_time >= interval:
#         ret, frame = cap.read()
#         if not ret:
#             print("Кадр не получен")
            
#             continue
#         count += 1
#         cv2.imwrite(OUT_FILE, frame)
#         print("Saved:", OUT_FILE)
#         last_time = now
#         if count >= 5:
#             analyse()
#             count = 0
    
#     else:
#         pass

