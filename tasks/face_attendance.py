# tracksys/tasks/face_attendance.py
from django.utils import timezone
from datetime import datetime, time, timedelta
from tasks.models import Employee, Attendance, Workday, AttendanceEvent
import os

def update_attendance_from_recognition(employee_id, photo_path, confidence=0.9):
    """
    Обновляет посещаемость и автоматически определяет статус дня
    """
    try:
        employee = Employee.objects.get(id=employee_id)
        current_datetime = timezone.now()
        today = current_datetime.date()
        
        # Проверяем, не выходной ли сегодня
        if _is_weekend_or_holiday(today):
            print(f"⚠ Сегодня выходной/праздничный ({today.strftime('%d.%m.%Y')})")
            return False, "weekend"
        
        workday, created = Workday.objects.get_or_create(
            date=today,
            defaults={'status': 'W'}
        )
        
        attendance, created = Attendance.objects.get_or_create(
            employee=employee,
            workday_d=workday,
            defaults={'status_day': 'W'}
        )
        
        # Определяем тип события
        last_event = AttendanceEvent.objects.filter(
            attendance=attendance
        ).order_by('-event_time').first()
        
        if not last_event or last_event.event_type == 'OUT':
            event_type = 'IN'
            attendance.status_day = 'W'
            attendance.check_in = current_datetime.time()
            attendance.check_in_recognized_at = current_datetime
        else:
            event_type = 'OUT'
        
        # Проверяем интервал (минимум 30 секунд между событиями)
        if last_event:
            time_diff = (current_datetime - last_event.event_time).total_seconds()
            if time_diff < 30:
                print(f"⚠ Слишком рано для новой отметки ({employee.full_name})")
                return False, "too_soon"
        
        # Проверяем, не слишком ли рано/поздно для работы
        if not _is_working_hours(current_datetime):
            print(f"⚠ Вне рабочих часов ({current_datetime.strftime('%H:%M')})")
            # Но все равно создаем событие
            # return False, "non_working_hours"
        
        # Создаем событие
        attendance_event = AttendanceEvent.objects.create(
            attendance=attendance,
            event_type=event_type,
            event_time=current_datetime,
            recognition_confidence=confidence
        )
        
        # Обновляем основную запись и статус
        _update_attendance_with_status(attendance, current_datetime)
        
        # Логируем результат
        if event_type == 'IN':
            print(f"✅ {employee.full_name} начал работу в {current_datetime.strftime('%H:%M:%S')}")
        else:
            print(f"✅ {employee.full_name} закончил работу в {current_datetime.strftime('%H:%M:%S')}")
            print(f"📊 Статус дня: {attendance.get_status_day_display()}")
        
        return True, event_type.lower()
        
    except Exception as e:
        print(f"❌ Ошибка: {e}")
        return False, "error"

def _update_attendance_with_status(attendance, current_datetime):
    """Обновляет посещаемость и определяет статус"""
    events = AttendanceEvent.objects.filter(
        attendance=attendance
    ).order_by('event_time')
    
    if not events.exists():
        return
    
    # Обновляем время
    first_event = events.first()
    last_event = events.last()
    
    attendance.check_in = first_event.event_time.time()
    attendance.check_in_recognized_at = first_event.event_time
    
    if last_event.event_type == 'OUT':
        attendance.check_out = last_event.event_time.time()
        attendance.check_out_recognized_at = last_event.event_time
    
    # Рассчитываем время
    total_minutes = _calculate_total_work_minutes(events)
    attendance.hours = total_minutes
    
    # Определяем статус на основе времени и других факторов
    attendance.status_day = _determine_day_status(
        attendance, 
        total_minutes, 
        current_datetime.date()
    )
    
    attendance.save()

def _calculate_total_work_minutes(events):
    """Рассчитывает общее рабочее время в минутах"""
    total_minutes = 0
    in_time = None
    
    for event in events:
        if event.event_type == 'IN':
            in_time = event.event_time
        elif event.event_type == 'OUT' and in_time:
            diff = (event.event_time - in_time).total_seconds()
            total_minutes += int(diff // 60)
            in_time = None
    
    return total_minutes

def _determine_day_status(attendance, total_minutes, date):
    """Определяет статус дня на основе различных факторов"""
    
    # Минимальное рабочее время для полного дня (например, 6 часов)
    MIN_WORK_HOURS = 6 * 60  # в минутах
    
    # Если есть и приход и уход
    if attendance.check_in and attendance.check_out:
        # Проверяем рабочее время
        if total_minutes >= MIN_WORK_HOURS:
            return 'W'  # Полный рабочий день
        elif total_minutes > 0:
            return 'O'  # Отгул или неполный день
        else:
            return 'S'  # Прогул (не работал вообще)
    
    # Только приход (еще не ушел)
    elif attendance.check_in and not attendance.check_out:
        # Проверяем время прихода
        check_in_time = attendance.check_in
        
        # Если опоздал (после 10:00)
        if check_in_time.hour >= 10 and check_in_time.minute > 0:
            return 'L'  # Можно добавить новый статус 'L' для опозданий
        else:
            return 'W'  # Пока считаем рабочим
    
    # Только уход (странная ситуация)
    elif not attendance.check_in and attendance.check_out:
        return 'S'  # Прогул - не было прихода
    
    # Нет отметок
    else:
        # Проверяем по расписанию сотрудника
        # Можно добавить логику проверки графика
        return 'W'  # По умолчанию рабочий день

def _is_weekend_or_holiday(date):
    """Проверяет, является ли день выходным или праздничным"""
    # Выходные (суббота=5, воскресенье=6)
    if date.weekday() >= 5:
        return True
    
    # Здесь можно добавить проверку праздников
    # Например, из таблицы праздников в БД
    
    return False

def _is_working_hours(datetime_obj):
    """Проверяет, рабочие ли сейчас часы"""
    hour = datetime_obj.hour
    
    # Стандартные рабочие часы: 8:00 - 20:00
    if 8 <= hour < 20:
        return True
    
    return False