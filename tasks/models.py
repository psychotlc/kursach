from django.db import models
from django.contrib.auth.models import User

# В tracksys/tasks/models.py, после модели Employee
from django.contrib.auth.models import User, Group
from django.db import models


class Department(models.Model):
    """Модель отдела/департамента"""
    name = models.CharField(max_length=200, verbose_name='Название отдела')
    code = models.CharField(max_length=20, unique=True, verbose_name='Код отдела', blank=True, null=True)
    description = models.TextField(verbose_name='Описание', blank=True, null=True)
    
    class Meta:
        verbose_name = 'Отдел'
        verbose_name_plural = 'Отделы'
        ordering = ['name']
    
    def __str__(self):
        return self.name




class Workday(models.Model):

    date = models.DateField(unique=True, verbose_name='Дата')
    status = models.CharField(max_length=1, verbose_name='Статус дня')
    description = models.TextField(verbose_name='Описание', blank=True, null=True)  # ← Добавить
    
    class Meta:
        verbose_name = 'Рабочий день'
        verbose_name_plural = 'Рабочие дни'
    
    def __str__(self):
        return f"{self.date} ({self.status})"


class UserProfile(models.Model):
    """Расширение стандартной модели User для ролей"""
    ROLE_CHOICES = [
        ('employee', 'Сотрудник'),
        ('hr_manager', 'Начальник отдела кадров'),
        ('department_head', 'Начальник отдела'),
        ('director', 'Руководитель'),
        ('admin', 'Администратор'),
    ]
    
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='employee', verbose_name='Роль')
    department = models.ForeignKey(
        'Department', 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True,
        verbose_name='Отдел',
        help_text='Для начальников отделов'
    )
    phone = models.CharField(max_length=20, blank=True, verbose_name='Телефон')
    position = models.CharField(max_length=200, blank=True, verbose_name='Должность')
    
    class Meta:
        verbose_name = 'Профиль пользователя'
        verbose_name_plural = 'Профили пользователей'
    
    def __str__(self):
        return f"{self.user.username} ({self.get_role_display()})"
    
    @property
    def is_hr_manager(self):
        return self.role == 'hr_manager'
    
    @property
    def is_department_head(self):
        return self.role == 'department_head'
    
    @property
    def is_director(self):
        return self.role == 'director'
    
    def get_permissions(self):
        """Возвращает список разрешений для роли"""
        permissions = {
            'employee': ['view_own_profile', 'view_own_attendance'],
            'hr_manager': ['view_all_profiles', 'edit_employees', 'view_all_attendance', 
                          'manage_vacations', 'generate_reports'],
            'department_head': ['view_department_profiles', 'view_department_attendance',
                               'approve_vacations', 'department_reports'],
            'director': ['view_all_data', 'edit_all', 'approve_all', 'system_settings'],
            'admin': ['full_access'],
        }
        return permissions.get(self.role, [])

# Также нужно обновить модель Employee:
# tracksys/tasks/models.py
class Employee(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, null=True, blank=True)
    id = models.AutoField(primary_key=True)
    full_name = models.CharField(max_length=100)
    position = models.CharField(max_length=50)
    department = models.ForeignKey(
        Department, 
        on_delete=models.SET_NULL, 
        verbose_name='Отдел',
        null=True, 
        blank=True
    )
    face_id = models.PositiveSmallIntegerField(
        null=True, 
        default=0, 
        verbose_name='Face ID'
    )
    
    # ТОЛЬКО путь к фото, НЕТ face_encoding в БД
    face_photo_path = models.CharField(
        max_length=500,
        verbose_name='Путь к фото',
        blank=True,
        null=True,
        help_text='Относительный путь к файлу фото (например: etalon/0.jpg)'
    )
    
    # Флаг активности (для временного отключения)
    face_active = models.BooleanField(
        default=True,
        verbose_name='Активен для распознавания'
    )
    
    user_profile = models.ForeignKey(
        UserProfile,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name='Профиль пользователя'
    )
    
    class Meta:
        verbose_name = 'Сотрудник'
        verbose_name_plural = 'Сотрудники'
    
    def __str__(self):
        return self.full_name
    
    def get_absolute_photo_path(self):
        """Возвращает абсолютный путь к фото"""
        import os
        from django.conf import settings
        
        if not self.face_photo_path:
            return None
        
        # Можно использовать BASE_DIR или MEDIA_ROOT в зависимости от настроек
        return os.path.join(settings.BASE_DIR, self.face_photo_path)
    
    def generate_encoding(self):
        """Генерирует энкодинг на лету (не сохраняет в БД)"""
        import face_recognition
        import json
        import os
        
        photo_path = self.get_absolute_photo_path()
        
        if not photo_path or not os.path.exists(photo_path):
            return None
        
        try:
            image = face_recognition.load_image_file(photo_path)
            face_locations = face_recognition.face_locations(image)
            
            if not face_locations:
                return None
            
            face_encodings = face_recognition.face_encodings(image, [face_locations[0]])
            
            if not face_encodings:
                return None
            
            return face_encodings[0]
            
        except Exception as e:
            print(f"Ошибка генерации энкодинга: {e}")
            return None
        
class Attendance(models.Model):
    def attendance_photo_path(instance, filename):
        """
        Путь для сохранения фото: attendance/2025/12/19/employee_id_check_in.jpg
        """
        # Определяем тип события по имени файла или по времени
        if 'check_in' in filename.lower():
            event_type = 'in'
        elif 'check_out' in filename.lower():
            event_type = 'out'
        else:
            # По умолчанию определяем по времени суток
            from datetime import datetime
            current_hour = datetime.now().hour
            event_type = 'in' if current_hour < 14 else 'out'
        
        date_str = instance.workday_d.date.strftime("%Y/%m/%d")
        timestamp = datetime.now().strftime("%H%M%S")
        return f'attendance/{date_str}/{instance.employee_id}_{event_type}_{timestamp}.jpg'

    STATUS_CHOICES = [
        ('W', 'Рабочий'),
        ('H', 'Выходной'),
        ('F', 'Праздничный'),
        ('S', 'Прогул'),
        ('M', 'Больничный'),
        ('V', 'Отпуск'),
        ('O', 'Отгул'),
        ('K', 'Командировка'),
        ('Z', 'Забастовка'),
        ('C', 'Не определено'),
    ]
    
    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name="attendances")
    workday_d = models.ForeignKey(Workday, on_delete=models.CASCADE, related_name="attendances")
    check_in = models.TimeField(null=True, blank=True, verbose_name='Время прихода')
    check_out = models.TimeField(null=True, blank=True, verbose_name='Время ухода')
    status_day = models.CharField(max_length=1, choices=STATUS_CHOICES, default='W', verbose_name='Статус дня')
    hours = models.PositiveIntegerField(default=0, verbose_name='Отработанные часы (минуты)')
    
    # НОВЫЕ ПОЛЯ ДЛЯ ФОТО И МЕТАДАННЫХ
    check_in_photo = models.ImageField(
        upload_to=attendance_photo_path,
        verbose_name='Фото прихода',
        blank=True,
        null=True,
        max_length=500
    )
    check_out_photo = models.ImageField(
        upload_to=attendance_photo_path,
        verbose_name='Фото ухода',
        blank=True,
        null=True,
        max_length=500
    )
    check_in_recognized_at = models.DateTimeField(
        verbose_name='Время распознавания прихода',
        blank=True,
        null=True
    )
    check_out_recognized_at = models.DateTimeField(
        verbose_name='Время распознавания ухода',
        blank=True,
        null=True
    )
    recognition_confidence = models.FloatField(
        verbose_name='Уверенность распознавания',
        blank=True,
        null=True,
        help_text='Уверенность алгоритма в распознавании (0.0-1.0)'
    )
    
    class Meta:
        db_table = 'attendance'
        unique_together = ['employee', 'workday_d']
        verbose_name = 'Посещаемость'
        verbose_name_plural = 'Посещаемость'
        ordering = ['workday_d__date', 'employee__full_name']
    
    def __str__(self):
        return f"{self.employee.full_name} - {self.workday_d.date} ({self.get_status_day_display()})"
    
    def save(self, *args, **kwargs):
        """Переопределяем save для автоматического расчёта часов"""
        if self.check_in and self.check_out:
            self._calculate_worked_hours()
        super().save(*args, **kwargs)
    
    def _calculate_worked_hours(self):
        """Рассчитывает отработанные часы в минутах"""
        from datetime import datetime, timedelta
        
        try:
            # Создаём datetime объекты
            in_dt = datetime.combine(self.workday_d.date, self.check_in)
            out_dt = datetime.combine(self.workday_d.date, self.check_out)
            
            if out_dt < in_dt:  # Ночная смена
                out_dt += timedelta(days=1)
            
            diff = out_dt - in_dt
            # Сохраняем в минутах для большей точности
            self.hours = int(diff.total_seconds() // 60)  # Минуты
            
        except Exception as e:
            print(f"Ошибка расчёта часов: {e}")
            self.hours = 0
    
    def worked_hours_display(self):
        """Возвращает отработанное время в формате ЧЧ:ММ"""
        if self.hours == 0:
            return "0:00"
        
        hours = self.hours // 60
        minutes = self.hours % 60
        return f"{hours}:{minutes:02d}"
    
    def worked_hours_decimal(self):
        """Возвращает отработанное время в десятичном формате (часы)"""
        if self.hours == 0:
            return 0.0
        return round(self.hours / 60, 2)
    
    def has_photos(self):
        """Проверяет, есть ли фото"""
        return bool(self.check_in_photo or self.check_out_photo)
    
    def is_complete(self):
        """Проверяет, есть ли и приход, и уход"""
        return bool(self.check_in and self.check_out and self.check_in != self.check_out)
    
    def get_status_color(self):
        """Возвращает цвет для отображения статуса"""
        colors = {
            'W': '#d4edda',  # зелёный
            'H': '#f8f9fa',  # серый
            'F': '#fff3cd',  # жёлтый
            'S': '#f8d7da',  # красный
            'M': '#cce5ff',  # синий
            'V': '#e2e3e5',  # светло-серый
            'O': '#d1ecf1',  # голубой
            'K': '#d6d8db',  # серый
            'Z': '#f5c6cb',  # розовый
        }
        return colors.get(self.status_day, '#ffffff')
    
    def save(self, *args, **kwargs):
        """Переопределяем save для автоматического определения статуса дня"""
        self._auto_determine_status_day()
        super().save(*args, **kwargs)
    
    def _auto_determine_status_day(self):
        """Автоматически определяет статус дня на основе данных"""
        if self.check_in is None and self.check_out is None:
            # Нет отметок - возможно, прогул или выходной
            # По умолчанию оставляем 'W' (Рабочий), может быть изменен вручную
            pass
        elif self.check_in and self.check_out:
            # Есть и приход и уход
            if self.check_in == self.check_out:
                self.status_day = 'S'  # Прогул - одинаковое время
            else:
                self.status_day = 'W'  # Рабочий день
        elif self.check_in and not self.check_out:
            # Только приход - возможно, еще не ушел
            self.status_day = 'W'  # Пока считаем рабочим
        elif not self.check_in and self.check_out:
            # Только уход - странная ситуация
            self.status_day = 'S'  # Прогул - не было прихода
    
    def mark_as_absent(self):
        """Отметить как отсутствие (прогул)"""
        self.status_day = 'S'
        self.save()
    
    def mark_as_holiday(self):
        """Отметить как праздничный/выходной"""
        self.status_day = 'H'
        self.save()
    
    def mark_as_vacation(self):
        """Отметить как отпуск"""
        self.status_day = 'V'
        self.save()
    
    def _calculate_total_hours(self):
        """Рассчитывает общее отработанное время в минутах на основе событий"""
        if hasattr(self, 'events'):
            total_minutes = 0
            in_time = None
            
            for event in self.events.all().order_by('event_time'):
                if event.event_type == 'IN':
                    in_time = event.event_time
                elif event.event_type == 'OUT' and in_time:
                    out_time = event.event_time
                    # Проверяем, что выход был после входа
                    if out_time > in_time:
                        diff = out_time - in_time
                        total_minutes += int(diff.total_seconds() // 60)
                    in_time = None
            
            self.hours = total_minutes
        else:
            # Старая логика для обратной совместимости
            if self.check_in and self.check_out:
                from datetime import datetime, timedelta
                try:
                    in_dt = datetime.combine(self.workday_d.date, self.check_in)
                    out_dt = datetime.combine(self.workday_d.date, self.check_out)
                    
                    if out_dt < in_dt:
                        out_dt += timedelta(days=1)
                    
                    diff = out_dt - in_dt
                    self.hours = int(diff.total_seconds() // 60)
                except Exception as e:
                    print(f"Ошибка расчёта часов: {e}")
                    self.hours = 0
    
    def get_work_periods(self):
        """Возвращает список рабочих периодов"""
        periods = []
        in_time = None
        
        for event in self.events.all().order_by('event_time'):
            if event.event_type == 'IN' and in_time is None:
                in_time = event.event_time
            elif event.event_type == 'OUT' and in_time is not None:
                periods.append({
                    'in': in_time,
                    'out': event.event_time,
                    'duration': (event.event_time - in_time).total_seconds() // 60
                })
                in_time = None
        
        return periods
    
    def get_detailed_hours_display(self):
        """Возвращает детализированную информацию о рабочем времени"""
        periods = self.get_work_periods()
        if not periods:
            return "Нет рабочих периодов"
        
        result = []
        total_minutes = 0
        
        for i, period in enumerate(periods, 1):
            hours = period['duration'] // 60
            minutes = period['duration'] % 60
            total_minutes += period['duration']
            
            result.append(
                f"{i}. {period['in'].strftime('%H:%M')} - {period['out'].strftime('%H:%M')}: "
                f"{hours} ч {minutes} мин"
            )
        
        total_hours = total_minutes // 60
        total_minutes_remainder = total_minutes % 60
        result.append(f"ИТОГО: {total_hours} ч {total_minutes_remainder} мин")
        
        return "\n".join(result)

# Добавьте эту модель в models.py после Attendance

class AttendanceEvent(models.Model):
    """Модель для учета каждого события входа/выхода"""
    EVENT_TYPES = [
        ('IN', 'Вход'),
        ('OUT', 'Выход'),
    ]
    
    attendance = models.ForeignKey(
        Attendance,
        on_delete=models.CASCADE,
        related_name='events',
        verbose_name='Посещаемость'
    )
    event_type = models.CharField(
        max_length=3,
        choices=EVENT_TYPES,
        verbose_name='Тип события'
    )
    event_time = models.DateTimeField(
        verbose_name='Время события'
    )
    recognition_confidence = models.FloatField(
        verbose_name='Уверенность распознавания',
        default=0.9,
        help_text='Уверенность алгоритма в распознавании (0.0-1.0)'
    )
    photo_in = models.ImageField(
        upload_to='attendance/events/in/',
        verbose_name='Фото при входе',
        blank=True,
        null=True,
        max_length=500
    )
    photo_out = models.ImageField(
        upload_to='attendance/events/out/',
        verbose_name='Фото при выходе',
        blank=True,
        null=True,
        max_length=500
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name='Дата создания'
    )
    
    class Meta:
        verbose_name = 'Событие посещаемости'
        verbose_name_plural = 'События посещаемости'
        ordering = ['event_time']
        indexes = [
            models.Index(fields=['attendance', 'event_time']),
        ]
    
    def __str__(self):
        return f"{self.get_event_type_display()} - {self.event_time.strftime('%H:%M:%S')}"
    
    @property
    def photo(self):
        """Возвращает соответствующее фото"""
        return self.photo_in if self.event_type == 'IN' else self.photo_out
    
    def get_event_display(self):
        """Возвращает отображаемое название события"""
        return f"{self.get_event_type_display()} в {self.event_time.strftime('%H:%M:%S')}"
    

class Temp(models.Model):
    emp_id = models.ForeignKey(User, on_delete=models.CASCADE)
    date_start = models.DateField()
    date_end = models.DateField()
    type_of_func = models.CharField()
    stat_apl = models.CharField(default='На рассмотрении')

