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
    face_id = models.PositiveSmallIntegerField(null=True, default=0, unique=True, verbose_name='Face ID')
    
    # НОВОЕ ПОЛЕ: путь к фото для распознавания
    face_photo = models.ImageField(
        upload_to='employee_faces/',
        verbose_name='Фото лица',
        blank=True,
        null=True,
        help_text='Фото для распознавания лица (рекомендуется 300x300)'
    )
    
    # НОВОЕ ПОЛЕ: кодировка лица в JSON
    face_encoding = models.TextField(
        verbose_name='Face Encoding',
        blank=True,
        null=True,
        help_text='Векторное представление лица (JSON)'
    )
    
    # НОВОЕ ПОЛЕ: дата обновления кодировки
    face_encoding_updated = models.DateTimeField(
        verbose_name='Дата обновления кодировки',
        blank=True,
        null=True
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
    
    def generate_face_encoding(self):
        """Генерирует и сохраняет кодировку лица"""
        if not self.face_photo:
            return False
        
        import face_recognition
        import json
        import numpy as np
        from django.utils import timezone
        
        try:
            # Загружаем фото
            image = face_recognition.load_image_file(self.face_photo.path)
            
            # Находим лица
            face_locations = face_recognition.face_locations(image)
            
            if not face_locations:
                print(f"Не найдено лиц на фото сотрудника {self.id}")
                return False
            
            # Берем первое найденное лицо
            face_encodings = face_recognition.face_encodings(
                image, 
                [face_locations[0]]
            )
            
            if not face_encodings:
                print(f"Не удалось создать кодировку для сотрудника {self.id}")
                return False
            
            # Конвертируем numpy array в JSON
            encoding_array = face_encodings[0].tolist()
            self.face_encoding = json.dumps(encoding_array)
            self.face_encoding_updated = timezone.now()
            self.save()
            
            # Обновляем файлы в папке etalon
            self.update_etalon_files()
            
            return True
            
        except Exception as e:
            print(f"Ошибка генерации кодировки: {e}")
            return False
    
    def update_etalon_files(self):
        """Обновляет файлы в папке etalon"""
        import os
        import shutil
        
        etalon_dir = "etalon"
        os.makedirs(etalon_dir, exist_ok=True)
        
        # 1. Копируем фото как face_id.jpg
        if self.face_photo and self.face_id is not None:
            etalon_photo = os.path.join(etalon_dir, f"{self.face_id}.jpg")
            
            try:
                shutil.copy2(self.face_photo.path, etalon_photo)
                print(f"Фото скопировано: {etalon_photo}")
            except Exception as e:
                print(f"Ошибка копирования фото: {e}")
        
        # 2. Обновляем names.txt
        self.update_names_file()
        
        # 3. Обновляем кэш кодировок
        self.update_encodings_cache()
    
    def update_names_file(self):
        """Обновляет файл names.txt с именами"""
        import os
        
        etalon_dir = "etalon"
        names_file = os.path.join(etalon_dir, "names.txt")
        
        # Получаем всех сотрудников с face_id, отсортированных по face_id
        employees = Employee.objects.exclude(
            face_id__isnull=True
        ).order_by('face_id')
        
        with open(names_file, 'w', encoding='utf-8') as f:
            for emp in employees:
                f.write(f"{emp.full_name}\n")
        
        print(f"Обновлён {names_file}: {employees.count()} сотрудников")
    
    def update_encodings_cache(self):
        """Создаёт кэш всех кодировок в JSON файле"""
        import json
        import os
        
        etalon_dir = "etalon"
        cache_file = os.path.join(etalon_dir, "encodings_cache.json")
        
        employees = Employee.objects.exclude(
            face_encoding__isnull=True
        ).exclude(
            face_id__isnull=True
        ).order_by('face_id')
        
        encodings_cache = []
        
        for emp in employees:
            try:
                if emp.face_encoding:
                    encoding = json.loads(emp.face_encoding)
                    encodings_cache.append({
                        'face_id': emp.face_id,
                        'employee_id': emp.id,
                        'name': emp.full_name,
                        'encoding': encoding
                    })
            except:
                continue
        
        with open(cache_file, 'w', encoding='utf-8') as f:
            json.dump(encodings_cache, f, ensure_ascii=False, indent=2)
        
        print(f"Кэш кодировок обновлён: {len(encodings_cache)} записей")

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

class Temp(models.Model):
    emp_id = models.ForeignKey(User, on_delete=models.CASCADE)
    date_start = models.DateField()
    date_end = models.DateField()
    type_of_func = models.CharField()
    stat_apl = models.CharField(default='На рассмотрении')

