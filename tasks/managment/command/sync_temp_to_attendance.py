from django.core.management.base import BaseCommand
from tasks.models import Temp, Attendance, Employee, Workday
from datetime import timedelta

class Command(BaseCommand):
    help = 'Синхронизирует одобренные заявки из Temp в Attendance'
    
    def handle(self, *args, **options):
        # Только одобренные заявки
        approved_temps = Temp.objects.filter(stat_apl='Одобрено')
        
        self.stdout.write(f'Найдено {approved_temps.count()} одобренных заявок')
        
        for temp in approved_temps:
            try:
                employee = Employee.objects.get(user=temp.emp_id)
            except Employee.DoesNotExist:
                self.stdout.write(self.style.ERROR(
                    f'Нет сотрудника для User {temp.emp_id}, заявка {temp.id}'
                ))
                continue
            
            # Для каждого дня в заявке
            current_date = temp.date_start
            days_created = 0
            
            while current_date <= temp.date_end:
                # Маппинг типа
                type_mapping = {
                    'Больничный': 'M',
                    'Отпуск': 'V',
                    'Отгул': 'O',
                    'Командировка': 'K',
                    'Забастовка': 'Z',
                }
                status_day = type_mapping.get(temp.type_of_func, 'S')
                
                # Workday
                workday, _ = Workday.objects.get_or_create(
                    date=current_date,
                    defaults={'status': 'W'}
                )
                
                # Attendance
                attendance, created = Attendance.objects.get_or_create(
                    employee=employee,
                    workday_d=workday,
                    defaults={
                        'status_day': status_day,
                        'check_in': '00:00:00',
                        'check_out': '00:00:00'
                    }
                )
                
                if created:
                    days_created += 1
                
                current_date += timedelta(days=1)
            
            self.stdout.write(f'Заявка {temp.id}: создано {days_created} записей')
        
        self.stdout.write(self.style.SUCCESS('Синхронизация завершена!'))