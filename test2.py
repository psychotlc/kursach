#!/usr/bin/env python3
"""
Скрипт для миграции фото эталонов из папки etalon в структуру Django.
Работает без запуска Django сервера.
"""

import os
import sys
import json
import shutil
from datetime import datetime
import sqlite3
from pathlib import Path

# Конфигурация
BASE_DIR = Path(__file__).parent
ETALON_DIR = BASE_DIR / "etalon"
MEDIA_DIR = BASE_DIR / "media"
EMPLOYEE_FACES_DIR = MEDIA_DIR / "employee_faces"
DB_PATH = BASE_DIR / "db.sqlite3"  # Путь к вашей базе данных

# Создаем директории
EMPLOYEE_FACES_DIR.mkdir(parents=True, exist_ok=True)

def connect_db():
    """Подключаемся к базе данных"""
    try:
        conn = sqlite3.connect(str(DB_PATH))
        conn.row_factory = sqlite3.Row  # Для доступа по имени колонки
        return conn
    except sqlite3.Error as e:
        print(f"❌ Ошибка подключения к БД: {e}")
        sys.exit(1)

def get_employees_without_face(conn):
    """Получаем сотрудников без face_id"""
    cursor = conn.cursor()
    
    # Сначала проверяем, есть ли таблица employees
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='tasks_employee'")
    if not cursor.fetchone():
        print("❌ Таблица tasks_employee не найдена!")
        return []
    
    # Получаем сотрудников без face_id
    cursor.execute("""
        SELECT id, full_name, face_id, face_photo
        FROM tasks_employee 
        WHERE face_id IS NULL OR face_id = 0
        ORDER BY id
    """)
    
    employees = cursor.fetchall()
    return employees

def update_employee_face(conn, employee_id, face_id, photo_filename):
    """Обновляем данные сотрудника в БД"""
    cursor = conn.cursor()
    
    # Путь к фото в медиа
    media_path = f"employee_faces/face_{face_id}.jpg"
    
    # Обновляем запись сотрудника
    try:
        cursor.execute("""
            UPDATE tasks_employee 
            SET face_id = ?, face_photo = ?
            WHERE id = ?
        """, (face_id, media_path, employee_id))
        
        # Также обновляем фото в папке etalon (на всякий случай)
        etalon_path = ETALON_DIR / f"{face_id}.jpg"
        if not etalon_path.exists():
            shutil.copy2(photo_filename, str(etalon_path))
        
        return True
    except sqlite3.Error as e:
        print(f"❌ Ошибка обновления сотрудника {employee_id}: {e}")
        return False

def process_etalon_files():
    """Основная функция обработки файлов"""
    if not ETALON_DIR.exists():
        print(f"❌ Директория {ETALON_DIR} не найдена!")
        return
    
    # Подключаемся к БД
    conn = connect_db()
    
    # Получаем список файлов в etalon
    image_files = []
    for ext in ('.jpg', '.jpeg', '.png'):
        image_files.extend(ETALON_DIR.glob(f'*{ext}'))
    
    if not image_files:
        print("⚠ В папке etalon нет изображений")
        return
    
    print(f"📁 Найдено {len(image_files)} изображений в etalon")
    
    # Статистика
    stats = {
        'total_files': len(image_files),
        'processed': 0,
        'skipped': 0,
        'errors': 0,
        'mappings': []
    }
    
    # Обрабатываем файлы
    for img_path in sorted(image_files, key=lambda x: x.name):
        try:
            # Извлекаем face_id из имени файла
            face_id_str = img_path.stem
            
            if not face_id_str.isdigit():
                print(f"⚠ Пропускаем файл {img_path.name} (не числовой ID)")
                stats['skipped'] += 1
                continue
            
            face_id = int(face_id_str)
            
            # Проверяем, есть ли уже сотрудник с таким face_id
            cursor = conn.cursor()
            cursor.execute("SELECT id, full_name FROM tasks_employee WHERE face_id = ?", (face_id,))
            existing = cursor.fetchone()
            
            if existing:
                print(f"⏭️ Face_id={face_id} уже занят сотрудником: {existing['full_name']}")
                stats['skipped'] += 1
                continue
            
            # Находим сотрудника без face_id
            employees_without_face = get_employees_without_face(conn)
            
            if not employees_without_face:
                print(f"❌ Нет свободных сотрудников для face_id={face_id}")
                stats['errors'] += 1
                continue
            
            # Берем первого свободного сотрудника
            employee = employees_without_face[0]
            employee_id = employee['id']
            employee_name = employee['full_name']
            
            # Копируем фото в медиа-папку
            media_filename = f"face_{face_id}.jpg"
            media_path = EMPLOYEE_FACES_DIR / media_filename
            
            shutil.copy2(str(img_path), str(media_path))
            
            # Обновляем БД
            if update_employee_face(conn, employee_id, face_id, img_path):
                print(f"✅ Назначен face_id={face_id} для {employee_name} (ID: {employee_id})")
                
                stats['mappings'].append({
                    'face_id': face_id,
                    'employee_id': employee_id,
                    'employee_name': employee_name,
                    'original_file': img_path.name,
                    'media_file': f"employee_faces/{media_filename}"
                })
                stats['processed'] += 1
            else:
                stats['errors'] += 1
            
            # Удаляем сотрудника из списка доступных
            # (в реальности нужно продолжать поиск следующего)
            
        except Exception as e:
            print(f"❌ Ошибка обработки {img_path.name}: {e}")
            stats['errors'] += 1
    
    # Обновляем names.txt
    update_names_file(conn)
    
    # Сохраняем отчет
    save_report(stats, conn)
    
    # Закрываем соединение
    conn.commit()
    conn.close()
    
    print("\n" + "="*50)
    print("📊 ОТЧЕТ О МИГРАЦИИ:")
    print(f"   Всего файлов: {stats['total_files']}")
    print(f"   Обработано: {stats['processed']}")
    print(f"   Пропущено: {stats['skipped']}")
    print(f"   Ошибок: {stats['errors']}")
    print(f"   Результат сохранён в: migration_result.json")

def update_names_file(conn):
    """Обновляет файл names.txt"""
    cursor = conn.cursor()
    
    # Получаем всех сотрудников с face_id
    cursor.execute("""
        SELECT face_id, full_name 
        FROM tasks_employee 
        WHERE face_id IS NOT NULL AND face_id != 0
        ORDER BY face_id
    """)
    
    employees = cursor.fetchall()
    
    # Записываем в файл
    names_file = ETALON_DIR / "names.txt"
    with open(names_file, 'w', encoding='utf-8') as f:
        for emp in employees:
            f.write(f"{emp['full_name']}\n")
    
    print(f"\n📝 Обновлён {names_file}: {len(employees)} сотрудников")

def save_report(stats, conn):
    """Сохраняет отчет о миграции"""
    cursor = conn.cursor()
    
    # Получаем итоговое состояние
    cursor.execute("SELECT COUNT(*) as total FROM tasks_employee")
    total_employees = cursor.fetchone()['total']
    
    cursor.execute("SELECT COUNT(*) as with_face FROM tasks_employee WHERE face_id IS NOT NULL AND face_id != 0")
    with_face = cursor.fetchone()['with_face']
    
    report = {
        'migration_date': datetime.now().isoformat(),
        'database': str(DB_PATH),
        'etalon_dir': str(ETALON_DIR),
        'media_dir': str(MEDIA_DIR),
        'statistics': {
            'total_employees': total_employees,
            'employees_with_face_id': with_face,
            'employees_without_face_id': total_employees - with_face,
            'files_processed': stats
        },
        'mappings': stats['mappings'],
        'next_available_face_id': get_next_face_id(conn)
    }
    
    # Сохраняем в JSON
    report_file = BASE_DIR / "migration_result.json"
    with open(report_file, 'w', encoding='utf-8') as f:
        json.dump(report, f, ensure_ascii=False, indent=2, default=str)
    
    return report_file

def get_next_face_id(conn):
    """Определяет следующий доступный face_id"""
    cursor = conn.cursor()
    
    # Получаем максимальный face_id
    cursor.execute("SELECT MAX(face_id) as max_id FROM tasks_employee")
    result = cursor.fetchone()
    
    max_id = result['max_id'] or 0
    
    # Проверяем пропуски
    cursor.execute("SELECT face_id FROM tasks_employee WHERE face_id IS NOT NULL ORDER BY face_id")
    existing_ids = [row['face_id'] for row in cursor.fetchall()]
    
    # Ищем первое свободное число
    for i in range(0, max_id + 2):
        if i not in existing_ids:
            return i
    
    return max_id + 1

def cleanup_empty_etalon():
    """Удаляет пустые файлы-заглушки из etalon"""
    if not ETALON_DIR.exists():
        return
    
    deleted_count = 0
    for img_path in ETALON_DIR.glob('*.jpg'):
        if img_path.stat().st_size == 0:
            img_path.unlink()
            deleted_count += 1
    
    if deleted_count > 0:
        print(f"🗑️ Удалено {deleted_count} пустых файлов из etalon")

def backup_database():
    """Создает резервную копию базы данных"""
    if DB_PATH.exists():
        backup_path = DB_PATH.with_suffix(f'.backup.{datetime.now().strftime("%Y%m%d_%H%M%S")}.sqlite3')
        shutil.copy2(DB_PATH, backup_path)
        print(f"💾 Создана резервная копия БД: {backup_path.name}")
        return backup_path
    return None

if __name__ == "__main__":
    print("🚀 Запуск миграции face_ids")
    print("="*50)
    
    # Создаем резервную копию
    backup_database()
    
    # Очищаем пустые файлы
    cleanup_empty_etalon()
    
    # Запускаем миграцию
    process_etalon_files()