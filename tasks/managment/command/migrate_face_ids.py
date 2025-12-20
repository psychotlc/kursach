#!/usr/bin/env python3
"""
Миграция фото в БД: сохраняем только пути к файлам
"""

import os
import sys
import json
import sqlite3
from pathlib import Path
from datetime import datetime

# Конфигурация
BASE_DIR = Path(__file__).parent
ETALON_DIR = BASE_DIR / "etalon"
DB_PATH = BASE_DIR / "db.sqlite3"

# Поддерживаемые форматы
IMAGE_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.JPG', '.JPEG', '.PNG'}

def connect_db():
    """Подключение к базе данных"""
    try:
        conn = sqlite3.connect(str(DB_PATH))
        conn.row_factory = sqlite3.Row
        return conn
    except sqlite3.Error as e:
        print(f"❌ Ошибка подключения к БД: {e}")
        sys.exit(1)

def create_employee_table_if_not_exists(conn):
    """Создаем таблицу сотрудников, если её нет"""
    cursor = conn.cursor()
    
    # Проверяем существование таблицы
    cursor.execute("""
        SELECT name FROM sqlite_master 
        WHERE type='table' AND name='tasks_employee'
    """)
    
    if not cursor.fetchone():
        print("📋 Создаем таблицу tasks_employee...")
        
        cursor.execute("""
            CREATE TABLE tasks_employee (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                full_name TEXT NOT NULL,
                position TEXT,
                face_id INTEGER UNIQUE,
                face_photo_path TEXT,
                face_active BOOLEAN DEFAULT 1,
                department_id INTEGER,
                user_id INTEGER,
                user_profile_id INTEGER,
                FOREIGN KEY(department_id) REFERENCES tasks_department(id),
                FOREIGN KEY(user_id) REFERENCES auth_user(id),
                FOREIGN KEY(user_profile_id) REFERENCES tasks_userprofile(id)
            )
        """)
        
        conn.commit()
        print("✅ Таблица создана")

def scan_etalon_files():
    """Сканируем папку etalon и возвращаем список файлов"""
    if not ETALON_DIR.exists():
        print(f"❌ Папка {ETALON_DIR} не найдена!")
        return []
    
    files = []
    for item in ETALON_DIR.iterdir():
        if item.is_file() and item.suffix in IMAGE_EXTENSIONS:
            files.append({
                'path': item,
                'name': item.name,
                'stem': item.stem,
                'relative_path': f"etalon/{item.name}"
            })
    
    return sorted(files, key=lambda x: x['path'].name)

def add_employee_to_db(conn, face_id, full_name, photo_path):
    """Добавляет сотрудника в базу данных"""
    cursor = conn.cursor()
    
    # Проверяем, есть ли уже такой face_id
    cursor.execute("SELECT id FROM tasks_employee WHERE face_id = ?", (face_id,))
    if cursor.fetchone():
        print(f"⏭️ Face_id {face_id} уже существует")
        return False
    
    # Если нет сотрудника с таким именем - создаем
    cursor.execute("SELECT id FROM tasks_employee WHERE full_name = ?", (full_name,))
    existing = cursor.fetchone()
    
    if existing:
        # Обновляем существующего сотрудника
        cursor.execute("""
            UPDATE tasks_employee 
            SET face_id = ?, face_photo_path = ?, face_active = 1
            WHERE id = ?
        """, (face_id, photo_path, existing['id']))
        print(f"🔄 Обновлен сотрудник: {full_name} (ID: {existing['id']})")
    else:
        # Создаем нового сотрудника
        cursor.execute("""
            INSERT INTO tasks_employee 
            (full_name, position, face_id, face_photo_path, face_active)
            VALUES (?, ?, ?, ?, 1)
        """, (full_name, "Сотрудник", face_id, photo_path))
        print(f"✅ Добавлен сотрудник: {full_name}")
    
    return True

def migrate_from_names_txt(conn):
    """Мигрируем данные из names.txt (если существует)"""
    names_file = ETALON_DIR / "names.txt"
    
    if not names_file.exists():
        print("⚠ Файл names.txt не найден")
        return []
    
    mappings = []
    
    try:
        with open(names_file, 'r', encoding='utf-8') as f:
            lines = [line.strip() for line in f if line.strip()]
        
        print(f"📖 Прочитано {len(lines)} имен из names.txt")
        
        for i, name in enumerate(lines):
            # Ищем файл с соответствующим номером
            for ext in IMAGE_EXTENSIONS:
                photo_path = ETALON_DIR / f"{i}{ext}"
                if photo_path.exists():
                    if add_employee_to_db(conn, i, name, f"etalon/{i}{ext}"):
                        mappings.append({
                            'face_id': i,
                            'name': name,
                            'photo': photo_path.name
                        })
                    break
            else:
                print(f"❌ Не найден файл для {name} (face_id={i})")
    
    except Exception as e:
        print(f"❌ Ошибка чтения names.txt: {e}")
    
    return mappings

def migrate_from_filenames(conn):
    """Мигрируем на основе имен файлов"""
    files = scan_etalon_files()
    mappings = []
    
    for file_info in files:
        try:
            # Извлекаем face_id из имени файла
            if file_info['stem'].isdigit():
                face_id = int(file_info['stem'])
                
                # Генерируем имя сотрудника
                full_name = f"Сотрудник {face_id}"
                
                # Добавляем в БД
                if add_employee_to_db(conn, face_id, full_name, file_info['relative_path']):
                    mappings.append({
                        'face_id': face_id,
                        'name': full_name,
                        'photo': file_info['name']
                    })
            else:
                print(f"⚠ Пропускаем файл: {file_info['name']} (не числовое имя)")
                
        except Exception as e:
            print(f"❌ Ошибка обработки {file_info['name']}: {e}")
    
    return mappings

def create_encodings_cache():
    """
    Создает кэш энкодингов в JSON файле.
    Это НЕ хранится в БД, а только для ускорения распознавания.
    """
    try:
        import face_recognition
        import numpy as np
    except ImportError:
        print("⚠ Библиотека face_recognition не установлена. Пропускаем кэш энкодингов.")
        return None
    
    conn = connect_db()
    cursor = conn.cursor()
    
    # Получаем всех активных сотрудников с фото
    cursor.execute("""
        SELECT face_id, full_name, face_photo_path 
        FROM tasks_employee 
        WHERE face_active = 1 AND face_photo_path IS NOT NULL
        ORDER BY face_id
    """)
    
    employees = cursor.fetchall()
    
    encodings_cache = []
    
    for emp in employees:
        try:
            photo_path = BASE_DIR / emp['face_photo_path']
            
            if not photo_path.exists():
                print(f"⚠ Файл не найден: {photo_path}")
                continue
            
            # Генерируем энкодинг
            image = face_recognition.load_image_file(str(photo_path))
            face_locations = face_recognition.face_locations(image)
            
            if not face_locations:
                print(f"⚠ Не найдено лиц на фото: {emp['full_name']}")
                continue
            
            face_encodings = face_recognition.face_encodings(image, [face_locations[0]])
            
            if not face_encodings:
                print(f"⚠ Не удалось создать энкодинг для: {emp['full_name']}")
                continue
            
            # Добавляем в кэш
            encodings_cache.append({
                'face_id': emp['face_id'],
                'name': emp['full_name'],
                'encoding': face_encodings[0].tolist()  # Конвертируем в список для JSON
            })
            
            print(f"✅ Энкодинг: {emp['full_name']}")
            
        except Exception as e:
            print(f"❌ Ошибка для {emp['full_name']}: {e}")
    
    conn.close()
    
    # Сохраняем кэш
    if encodings_cache:
        cache_file = ETALON_DIR / "encodings_cache.json"
        with open(cache_file, 'w', encoding='utf-8') as f:
            json.dump(encodings_cache, f, ensure_ascii=False, indent=2)
        
        print(f"💾 Кэш энкодингов сохранен: {cache_file} ({len(encodings_cache)} записей)")
        return cache_file
    
    return None

def generate_face_recognition_script():
    """Генерирует скрипт для распознавания с новой архитектурой"""
    script_content = '''#!/usr/bin/env python3
"""
Скрипт распознавания лиц с загрузкой путей из БД
"""

import os
import sys
import json
import sqlite3
import face_recognition
from pathlib import Path
from datetime import datetime

class FaceRecognizer:
    def __init__(self, db_path="db.sqlite3"):
        self.base_dir = Path(__file__).parent
        self.db_path = self.base_dir / db_path
        self.encodings_cache = []
        self.names = []
        
    def load_from_db(self):
        """Загружает данные из базы данных"""
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        
        cursor = conn.cursor()
        cursor.execute("""
            SELECT face_id, full_name, face_photo_path 
            FROM tasks_employee 
            WHERE face_active = 1 AND face_photo_path IS NOT NULL
            ORDER BY face_id
        """)
        
        employees = cursor.fetchall()
        conn.close()
        
        return employees
    
    def generate_encodings(self):
        """Генерирует энкодинги на лету из фото в БД"""
        employees = self.load_from_db()
        
        known_encodings = []
        known_names = []
        
        for emp in employees:
            try:
                photo_path = self.base_dir / emp['face_photo_path']
                
                if not photo_path.exists():
                    continue
                
                image = face_recognition.load_image_file(str(photo_path))
                face_locations = face_recognition.face_locations(image)
                
                if not face_locations:
                    continue
                
                face_encodings = face_recognition.face_encodings(
                    image, 
                    known_face_locations=[face_locations[0]]
                )
                
                if face_encodings:
                    known_encodings.append(face_encodings[0])
                    known_names.append(emp['full_name'])
                    
            except Exception as e:
                print(f"Ошибка обработки {emp['full_name']}: {e}")
        
        return known_encodings, known_names
    
    def load_from_cache(self):
        """Загружает энкодинги из кэш-файла (быстрее)"""
        cache_file = self.base_dir / "etalon" / "encodings_cache.json"
        
        if not cache_file.exists():
            return self.generate_encodings()
        
        try:
            with open(cache_file, 'r', encoding='utf-8') as f:
                cache_data = json.load(f)
            
            known_encodings = []
            known_names = []
            
            for item in cache_data:
                # Конвертируем список обратно в numpy array
                encoding_array = face_recognition.face_encodings([
                    [item['encoding']]  # Обертываем для совместимости
                ])[0]
                known_encodings.append(encoding_array)
                known_names.append(item['name'])
            
            return known_encodings, known_names
            
        except Exception as e:
            print(f"Ошибка загрузки кэша: {e}")
            return self.generate_encodings()
    
    def recognize_face(self, image_path, tolerance=0.6):
        """Распознает лицо на изображении"""
        # Загружаем известные лица
        known_encodings, known_names = self.load_from_cache()
        
        if not known_encodings:
            return None
        
        # Загружаем тестовое изображение
        test_image = face_recognition.load_image_file(image_path)
        test_locations = face_recognition.face_locations(test_image)
        
        if not test_locations:
            return None
        
        # Кодируем лицо на тестовом изображении
        test_encodings = face_recognition.face_encodings(
            test_image, 
            known_face_locations=test_locations
        )
        
        if not test_encodings:
            return None
        
        # Сравниваем
        results = []
        for test_encoding in test_encodings:
            matches = face_recognition.compare_faces(
                known_encodings, 
                test_encoding, 
                tolerance=tolerance
            )
            
            # Находим лучшее совпадение
            face_distances = face_recognition.face_distance(
                known_encodings, 
                test_encoding
            )
            
            if matches:
                best_match_index = face_distances.argmin()
                name = known_names[best_match_index]
                distance = face_distances[best_match_index]
                confidence = max(0, 1 - distance) * 100
                
                results.append({
                    'name': name,
                    'confidence': round(confidence, 2),
                    'location': test_locations[0] if test_locations else None
                })
        
        return results if results else None

# Пример использования
if __name__ == "__main__":
    recognizer = FaceRecognizer()
    
    # Тестовое изображение
    test_image = "test_face.jpg"
    
    if os.path.exists(test_image):
        result = recognizer.recognize_face(test_image)
        
        if result:
            for match in result:
                print(f"✅ Распознан: {match['name']} ({match['confidence']}%)")
        else:
            print("❌ Лицо не распознано")
    else:
        print(f"⚠ Тестовое изображение не найдено: {test_image}")
'''
    
    script_file = BASE_DIR / "face_recognition_db.py"
    with open(script_file, 'w', encoding='utf-8') as f:
        f.write(script_content)
    
    print(f"📜 Сгенерирован скрипт распознавания: {script_file}")
    
    # Делаем исполняемым (Unix)
    if os.name != 'nt':
        os.chmod(script_file, 0o755)

def create_summary_report(mappings_names, mappings_files):
    """Создает отчет о миграции"""
    report = {
        'migration_date': datetime.now().isoformat(),
        'database': str(DB_PATH),
        'etalon_dir': str(ETALON_DIR),
        'summary': {
            'from_names_txt': len(mappings_names),
            'from_filenames': len(mappings_files),
            'total_migrated': len(mappings_names) + len(mappings_files)
        },
        'mappings_names': mappings_names,
        'mappings_files': mappings_files
    }
    
    report_file = BASE_DIR / "migration_report.json"
    with open(report_file, 'w', encoding='utf-8') as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    
    print(f"\n📊 Отчет сохранен: {report_file}")
    
    # Краткий вывод в консоль
    conn = connect_db()
    cursor = conn.cursor()
    
    cursor.execute("SELECT COUNT(*) as count FROM tasks_employee")
    total = cursor.fetchone()['count']
    
    cursor.execute("SELECT COUNT(*) as count FROM tasks_employee WHERE face_photo_path IS NOT NULL")
    with_photos = cursor.fetchone()['count']
    
    conn.close()
    
    print("=" * 50)
    print("📈 ИТОГИ МИГРАЦИИ:")
    print(f"   Всего сотрудников в БД: {total}")
    print(f"   Сотрудников с фото: {with_photos}")
    print(f"   Из names.txt: {len(mappings_names)}")
    print(f"   Из имен файлов: {len(mappings_files)}")

def main():
    print("🚀 Миграция фото в БД (только пути)")
    print("=" * 50)
    
    # Подключаемся к БД
    conn = connect_db()
    
    # Создаем таблицу если нужно
    create_employee_table_if_not_exists(conn)
    
    # Мигрируем разными способами
    print("\n1. Миграция из names.txt:")
    mappings_names = migrate_from_names_txt(conn)
    
    print("\n2. Миграция из имен файлов:")
    mappings_files = migrate_from_filenames(conn)
    
    # Фиксируем изменения
    conn.commit()
    conn.close()
    
    print("\n3. Создание кэша энкодингов (опционально):")
    create_encodings_cache()
    
    print("\n4. Генерация скрипта распознавания:")
    generate_face_recognition_script()
    
    # Создаем отчет
    create_summary_report(mappings_names, mappings_files)
    
    print("\n✅ Миграция завершена!")

if __name__ == "__main__":
    main()