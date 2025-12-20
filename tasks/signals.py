from django.db.models.signals import post_save, pre_save
from django.dispatch import receiver
from django.utils import timezone
from datetime import timedelta
from .models import Temp, Attendance, Employee, Workday

# Маппинг типов заявок на статусы Attendance
TEMP_TYPE_MAPPING = {
    'Больничный': 'M',
    'Отпуск': 'V',
    'Отгул': 'O',
    'Командировка': 'K',
    'Забастовка': 'Z',
    'Учебный отпуск': 'U',
    'Декретный отпуск': 'D',
    # Добавьте другие типы по необходимости
}

@receiver(post_save, sender=Temp)
def create_attendance_from_temp(sender, instance, created, **kwargs):
    """
    Автоматически создает/обновляет записи в Attendance при изменении Temp.
    Срабатывает при ЛЮБОМ сохранении Temp.
    """
    
    # Только для одобренных заявок
    if instance.stat_apl != 'Одобрено':
        # Если заявка не одобрена, можно удалить ранее созданные записи
        # или оставить как есть - в зависимости от логики
        return
    
    try:
        # Находим сотрудника по emp_id (Temp ссылается на User)
        employee = Employee.objects.get(user=instance.emp_id)
    except Employee.DoesNotExist:
        print(f"Ошибка: не найден Employee для User {instance.emp_id}")
        return
    
    # Для каждого дня в диапазоне заявки
    current_date = instance.date_start
    days_processed = 0
    
    while current_date <= instance.date_end:
        # 1. Находим или создаем Workday для этой даты
        workday, workday_created = Workday.objects.get_or_create(
            date=current_date,
            defaults={
                'status': 'W',  # По умолчанию рабочий день
            }
        )
        
        # 2. Определяем статус дня на основе типа заявки
        status_day = TEMP_TYPE_MAPPING.get(instance.type_of_func, 'S')
        
        # 3. Для выходных и праздников в Workday - меняем статус
        if workday.status in ['H', 'F']:
            status_day = workday.status
        
        # 4. Находим или создаем Attendance
        attendance, attendance_created = Attendance.objects.get_or_create(
            employee=employee,
            workday_d=workday,
            defaults={
                'status_day': status_day,
                'check_in': '00:00:00' if status_day in ['H', 'F', 'M', 'V', 'O'] else '09:00:00',
                'check_out': '00:00:00' if status_day in ['H', 'F', 'M', 'V', 'O'] else '18:00:00',
            }
        )
        
        # 5. Если запись уже существует - обновляем статус
        if not attendance_created:
            # Обновляем только если статус из Temp приоритетнее
            # (например, больничный важнее рабочего дня)
            if attendance.status_day == 'W' and status_day != 'W':
                attendance.status_day = status_day
                attendance.save(update_fields=['status_day'])
        
        days_processed += 1
        current_date += timedelta(days=1)
    
    print(f"Обработано {days_processed} дней для заявки {instance.id}")

@receiver(pre_save, sender=Temp)
def validate_temp_dates(sender, instance, **kwargs):
    """
    Валидация дат перед сохранением.
    Убедитесь, что date_start <= date_end
    """
    if instance.date_start > instance.date_end:
        raise ValueError("Дата начала не может быть позже даты окончания")
    

# tracksys/tasks/signals.py
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.contrib.auth.models import User
from .models import UserProfile, Employee

@receiver(post_save, sender=User)
def create_user_profile(sender, instance, created, **kwargs):
    """Автоматически создаёт профиль при создании пользователя"""
    if created:
        UserProfile.objects.create(user=instance)

@receiver(post_save, sender=User)
def save_user_profile(sender, instance, **kwargs):
    """Сохраняет профиль при сохранении пользователя"""
    if hasattr(instance, 'profile'):
        instance.profile.save()

@receiver(post_save, sender=Employee)
def link_employee_to_user_profile(sender, instance, created, **kwargs):
    """Связывает сотрудника с профилем пользователя"""
    if created and instance.user and not instance.user_profile:
        try:
            profile = UserProfile.objects.get(user=instance.user)
            instance.user_profile = profile
            instance.save(update_fields=['user_profile'])
        except UserProfile.DoesNotExist:
            pass