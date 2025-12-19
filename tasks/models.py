from django.db import models
from django.contrib.auth.models import User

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
    face_id = models.PositiveSmallIntegerField(null=True,default=0)


class Workday(models.Model):

    date = models.DateField(unique=True, verbose_name='Дата')
    status = models.CharField(max_length=1, verbose_name='Статус дня')
    description = models.TextField(verbose_name='Описание', blank=True, null=True)  # ← Добавить
    
    class Meta:
        verbose_name = 'Рабочий день'
        verbose_name_plural = 'Рабочие дни'
    
    def __str__(self):
        return f"{self.date} ({self.status})"


class Attendance(models.Model):
    STATUS_CHOICES = [
        ('W', 'Рабочий'),
        ('H', 'Выходной'),
        ('F', 'Праздничный'),
        ('S', 'Прогул'),
        ('M', 'Больничный'),
        ('V', 'Отпуск')
    ]
    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name="attendances")
    workday_d = models.ForeignKey(Workday, on_delete=models.CASCADE, related_name="attendances")
    check_in = models.TimeField(null=True, blank=True)
    check_out = models.TimeField(null=True, blank=True)
    status_day = models.CharField(max_length=1, choices=STATUS_CHOICES)
    hours = models.PositiveIntegerField(default=0)


class Temp(models.Model):
    emp_id = models.ForeignKey(User, on_delete=models.CASCADE)
    date_start = models.DateField()
    date_end = models.DateField()
    type_of_func = models.CharField()
    stat_apl = models.CharField(default='На рассмотрении')

