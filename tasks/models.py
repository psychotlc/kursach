from django.db import models
from django.contrib.auth.models import User


class Employee(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, null=True, blank=True)
    id = models.AutoField(primary_key=True)
    full_name = models.CharField(max_length=100)
    position = models.CharField(max_length=50)
    department = models.CharField(max_length=50)
    face_id = models.PositiveSmallIntegerField(unique=True)


class Workday(models.Model):
    STATUS_CHOICES = [
        ('W', 'Рабочий'),
        ('H', 'Выходной')
    ]
    date = models.DateField(unique=True)
    status = models.CharField(max_length=1, choices=STATUS_CHOICES)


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
