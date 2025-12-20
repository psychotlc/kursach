# tracksys/tasks/face_attendance.py
import sys
import os

# Добавляем Django в путь
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'tracksys.settings')

import django
django.setup()

from tasks.models import Attendance, Employee, Workday
from django.core.files import File
from datetime import datetime, time, timedelta
import json

def update_attendance_from_recognition(employee_face_id=None, employee_id=None, photo_path=None, confidence=0.8):
    """
    Обновляет Attendance при распознавании лица.
    Определяет приход/уход на основе времени и предыдущих записей.
    """
    try:
        employee = Employee.objects.get(id=employee_id)
    except Employee.DoesNotExist:
        print(f"❌ Сотрудник с ID {employee_id} не найден")
        return False, "employee_not_found"
    
    now = datetime.now()
    today = now.date()


    try:
        if employee_face_id is not None:
            # Ищем по face_id
            employee = Employee.objects.get(face_id=employee_face_id)
        elif employee_id is not None:
            # Ищем по id
            employee = Employee.objects.get(id=employee_id)
        else:
            print("❌ Не указан ID для поиска сотрудника")
            return False, "no_id_provided"
            
    except Employee.DoesNotExist:
        print(f"❌ Сотрудник не найден (face_id: {employee_face_id}, id: {employee_id})")
        return False, "employee_not_found"
    
    # ... остальной код функции без изменений ...
    
    # Получаем или создаём Workday для сегодня
    workday, created = Workday.objects.get_or_create(
        date=today,
        defaults={'status': 'W', 'description': f'Автосоздан {now}'}
    )
    
    # Получаем или создаём запись Attendance на сегодня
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
    
    # ОПРЕДЕЛЯЕМ: это приход или уход?
    is_check_in = True  # По умолчанию считаем приходом
    
    # Логика определения:
    # 1. Если прихода ещё не было - это приход
    # 2. Если приход был, но ухода нет - это уход
    # 3. Если уже есть и приход, и уход - определяем по времени суток
    
    if attendance.check_in and attendance.check_in != time(0, 0):
        # Приход уже был
        if attendance.check_out and attendance.check_out != time(0, 0):
            # Уже есть и приход, и уход
            # Определяем по времени: до 14:00 = приход, после = уход
            is_check_in = now.hour < 14
        else:
            # Был приход, но не было ухода - это уход
            is_check_in = False
    else:
        # Прихода не было - это приход
        is_check_in = True
    
    # Сохраняем фото и время
    try:
        with open(photo_path, 'rb') as f:
            if is_check_in:
                # Сохраняем фото прихода
                if not attendance.check_in_photo:
                    attendance.check_in_photo.save(
                        f"{employee_id}_check_in_{now.strftime('%H%M%S')}.jpg",
                        File(f)
                    )
                    attendance.check_in = now.time()
                    attendance.check_in_recognized_at = now
                    event_type = "check_in"
                    print(f"✅ Приход: {employee.full_name} в {now.time()}")
                else:
                    # Приход уже был, но обновляем время если нужно
                    attendance.check_in = now.time()
                    attendance.check_in_recognized_at = now
                    event_type = "check_in_updated"
                    print(f"🔄 Приход обновлён: {employee.full_name} в {now.time()}")
            else:
                # Сохраняем фото ухода
                if not attendance.check_out_photo:
                    attendance.check_out_photo.save(
                        f"{employee_id}_check_out_{now.strftime('%H%M%S')}.jpg",
                        File(f)
                    )
                    attendance.check_out = now.time()
                    attendance.check_out_recognized_at = now
                    event_type = "check_out"
                    print(f"✅ Уход: {employee.full_name} в {now.time()}")
                else:
                    # Уход уже был, обновляем время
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
        
        # Рассчитываем отработанные часы
        if attendance.check_in and attendance.check_out and attendance.check_in != time(0, 0) and attendance.check_out != time(0, 0):
            # Автоматический расчёт часов
            in_dt = datetime.combine(today, attendance.check_in)
            out_dt = datetime.combine(today, attendance.check_out)
            
            if out_dt < in_dt:  # Ночная смена
                out_dt += timedelta(days=1)
            
            diff = out_dt - in_dt
            attendance.hours = int(diff.total_seconds() // 60)  # Сохраняем в минутах
            attendance.save()
            
            hours_worked = diff.seconds // 3600
            minutes_worked = (diff.seconds % 3600) // 60
            print(f"📊 Отработано: {hours_worked} часов {minutes_worked} минут")
        
        return True, event_type
        
    except Exception as e:
        print(f"❌ Ошибка сохранения: {e}")
        return False, f"save_error: {str(e)}"