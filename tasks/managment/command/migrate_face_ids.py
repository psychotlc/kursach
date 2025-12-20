# tracksys/tasks/management/commands/migrate_face_ids.py
from django.core.management.base import BaseCommand
import os
import shutil
from django.apps import apps

Employee = apps.get_model('tasks', 'Employee')

class Command(BaseCommand):
    help = 'Мигрирует существующие фото эталонов в БД'
    
    def handle(self, *args, **options):
        etalon_dir = "etalon"
        
        if not os.path.exists(etalon_dir):
            self.stdout.write(f"Директория {etalon_dir} не найдена")
            return
        
        # 1. Обрабатываем файлы 0.jpg, 1.jpg и т.д.
        for filename in os.listdir(etalon_dir):
            if filename.endswith(('.jpg', '.jpeg', '.png')):
                try:
                    # Извлекаем ID из имени файла
                    face_id_str = os.path.splitext(filename)[0]
                    
                    if face_id_str.isdigit():
                        face_id = int(face_id_str)
                        
                        # Ищем сотрудника с таким face_id
                        try:
                            employee = Employee.objects.get(face_id=face_id)
                            self.stdout.write(f"✅ Сотрудник {employee.full_name} уже имеет face_id={face_id}")
                        except Employee.DoesNotExist:
                            # Ищем сотрудника без face_id
                            employees_without_face = Employee.objects.filter(
                                face_id__isnull=True
                            ).order_by('id')
                            
                            if employees_without_face.exists():
                                employee = employees_without_face.first()
                                employee.face_id = face_id
                                employee.save()
                                
                                # Копируем фото в поле face_photo
                                source_path = os.path.join(etalon_dir, filename)
                                with open(source_path, 'rb') as f:
                                    employee.face_photo.save(
                                        f"face_{face_id}.jpg",
                                        f,
                                        save=True
                                    )
                                
                                # Генерируем кодировку
                                if employee.generate_face_encoding():
                                    self.stdout.write(
                                        f"✅ Назначен face_id={face_id} для {employee.full_name}"
                                    )
                                else:
                                    self.stdout.write(
                                        f"⚠ Назначен face_id={face_id} для {employee.full_name} (ошибка кодировки)"
                                    )
                            else:
                                self.stdout.write(f"❌ Нет свободных сотрудников для face_id={face_id}")
                                
                except Exception as e:
                    self.stdout.write(f"❌ Ошибка обработки {filename}: {e}")
        
        # 2. Обновляем names.txt из БД
        employees = Employee.objects.exclude(
            face_id__isnull=True
        ).order_by('face_id')
        
        names_file = os.path.join(etalon_dir, "names.txt")
        with open(names_file, 'w', encoding='utf-8') as f:
            for emp in employees:
                f.write(f"{emp.full_name}\n")
        
        self.stdout.write(f"📁 Обновлён {names_file}: {employees.count()} сотрудников")
        
        self.stdout.write(self.style.SUCCESS("Миграция завершена"))