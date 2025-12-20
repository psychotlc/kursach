from datetime import datetime, timedelta
from django.contrib.auth.models import User
from django.shortcuts import render, redirect, get_object_or_404
from django.http import HttpResponse, JsonResponse
from django.contrib import messages
from django.urls import reverse
from django.views.decorators.csrf import csrf_exempt
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth import authenticate, login, logout
from tasks.models import Employee, Workday, Attendance, Temp
from tasks import forms
from django.contrib.auth.decorators import user_passes_test, login_required
from django.db.models import F
from django.conf import settings
from django.db.models import F, Q
from datetime import datetime, date, time, timedelta
from django.shortcuts import get_object_or_404
from django.utils import timezone


def user_is_admin(user):
    return user.is_superuser



def login_view(request):
    if request.method == 'POST':
        form = AuthenticationForm(request, data=request.POST)
        if form.is_valid():
            username = form.cleaned_data.get('username')
            password = form.cleaned_data.get('password')
            user = authenticate(username=username, password=password)
            if user is not None:
                login(request, user)
                if user.is_staff:
                    return redirect('show_profile')
                if user.username == 'Michael_Smith':
                    return redirect('show_profile_director')
                else:
                    return redirect('main')

    else:
        form = AuthenticationForm()
    return render(request, 'registration/login.html', {'form': form})


def custom_logout_view(request):
    logout(request)
    return redirect('index')

def buisnestrip(request, id):
    # id = 24
    if request.method == 'POST':
        form = forms.Medical(request.POST)
        if form.is_valid():
            emp = get_object_or_404(Employee, id=id)
            u_emp = get_object_or_404(User, id=emp.user_id)
            emp_id = u_emp
            date_start = form.cleaned_data['date_start']
            date_end = form.cleaned_data['date_end']
            Temp.objects.create(
                emp_id=u_emp,
                date_start=date_start,
                date_end=date_end,
                type_of_func='buisnestrip',
                stat_apl='Отправлен'
            )
            temp_med_records = Temp.objects.filter(type_of_func='buisnestrip',
                                                   stat_apl='Отправлен')
            for temp in temp_med_records:
                employee = Employee.objects.get(user_id=temp.emp_id_id)
                workdays = Workday.objects.filter(date__range=(temp.date_start, temp.date_end))
                for workday in workdays:
                    att = Attendance.objects.filter(
                        employee=employee.id,
                        workday_d=workday,
                    )
                    if att:
                        att.update(status_day='K',
                                   check_in='00:00:00',
                                   check_out='00:00:00'
                                   )
            return redirect('show_profile_director')
    else:
        emp = get_object_or_404(Employee, id=id)
        u_emp = get_object_or_404(User, id=emp.user_id)

        form = forms.Medical(initial={'emp_id': u_emp,
                                      'type_of_func': 'buisnestrip'})
        form.set_initial_id(User.objects.filter(id=emp.user_id))
    return render(request, 'functions/buisnestrip.html', {'form': form})
@csrf_exempt
@login_required
def otgul(request):
    if request.method == 'POST':
        form = forms.Medical(request.POST)
        if form.is_valid():
            emp_id = request.user.id
            date_start = form.cleaned_data['date_start']
            date_end = form.cleaned_data['date_end']
            Temp.objects.create(
                emp_id=User.objects.get(id=emp_id),
                date_start=date_start,
                date_end=date_end,
                type_of_func='otgul',
                stat_apl='На рассмотрении'
            )
            return redirect('main')
    else:
        emp = get_object_or_404(User, id=request.user.id)
        form = forms.Medical(initial={'emp_id': emp,
                                      'type_of_func': 'otgul'})
        form.set_initial_id(User.objects.filter(id=request.user.id))
    return render(request, 'functions/otgul.html', {'form': form})


@user_passes_test(lambda u: u.username=='Michael_Smith' or u.is_superuser, login_url='login_view')
@csrf_exempt
def approvefuncotgul(request):
    if request.method == 'POST':
        temp_med_records = Temp.objects.filter(type_of_func='otgul',
                                               stat_apl='На рассмотрении')
        for temp in temp_med_records:
            employee = Employee.objects.get(user_id=temp.emp_id_id)
            workdays = Workday.objects.filter(date__range=(temp.date_start, temp.date_end))
            all_workdays_processed = True
            updated_count = 0
            for workday in workdays:
                att = Attendance.objects.filter(
                    employee=employee.id,
                    workday_d=workday,
                )
                if att:
                    att.update(status_day='O',
                               check_in='00:00:00',
                               check_out='00:00:00'
                               )
                    updated_count += 1
                else:
                    all_workdays_processed = False
                    break
            if all_workdays_processed:
                temp.stat_apl = 'Одобрено'
                temp.save()

        return redirect('approveform')
    else:
        return redirect('approveform')


@user_passes_test(lambda u: u.username=='Michael_Smith' or u.is_superuser, login_url='login_view')
def rejectfuncotgul(request):
    print('OUT',request)
    if request.method == 'POST':
        print("POST data received:", request.POST)
        temp_id = (request.POST.get('temp_id')).split(',')[0]
        raw_date_start = request.POST.get('temp_date_start')
        raw_date_end = request.POST.get('temp_date_end')
        raw_date_start = raw_date_start.replace('.', '')
        raw_date_end = raw_date_end.replace('.', '')
        temp_date_start = datetime.strptime(raw_date_start, '%b %d, %Y').date()
        temp_date_end = datetime.strptime(raw_date_end, '%b %d, %Y').date()
        temp_record = get_object_or_404(Temp, emp_id_id=int(temp_id),
                                        date_start=temp_date_start,
                                        date_end=temp_date_end,
                                        type_of_func='otgul',
                                        stat_apl='На рассмотрении'
                                        )
        temp_record.stat_apl = 'Отклонено'
        temp_record.save()
        return redirect('approveform')
    return redirect('approveform')


@user_passes_test(lambda u: u.username=='Michael_Smith' or u.is_superuser, login_url='login_view')
def approveform(request):
    temps = Temp.objects.filter(stat_apl='На рассмотрении')
    temp_with_employees = [
        {
            'temp': temp,
            'employee': get_object_or_404(Employee, user_id=temp.emp_id_id)
        }
        for temp in temps
    ]
    context = {'p': temp_with_employees}
    return render(request, 'profile/approveform.html', context=context)

@user_passes_test(lambda u: u.username=='Michael_Smith' or u.is_superuser, login_url='login_view')
def accountiong_of_working_hours(request):
    return render(request, "profile/accounting_of_working_hours.html")

@user_passes_test(lambda u: u.username == 'Michael_Smith' or u.is_superuser, login_url='login_view')
def snapshot_image(request):
    import os
    SNAPSHOT_PATH = os.path.join(settings.BASE_DIR, "runtime", "snapshot.jpg")
    from django.http import FileResponse, Http404

    if not os.path.exists(SNAPSHOT_PATH):
        raise Http404("snapshot.jpg not found")
    # отдаём как jpg; браузер будет брать заново из-за cache-bust в URL
    return FileResponse(open(SNAPSHOT_PATH, "rb"), content_type="image/jpeg")

@user_passes_test(lambda u: u.username == 'Michael_Smith' or u.is_superuser, login_url='login_view')
def history(request):
    return render(request, "profile/history.html")

@user_passes_test(lambda u: u.username == 'Michael_Smith' or u.is_superuser, login_url='login_view')
def api_history(request, person_id: int):
    # ожидаем person_id = 0 или 1
    import os
    import json
    if person_id not in (0, 1):
        return JsonResponse({"error": "bad person_id"}, status=400)

    base = os.path.join("runtime", "events")  # runtime/events
    out = []

    if os.path.isdir(base):
        # идем по датам/времени
        for date_name in sorted(os.listdir(base), reverse=True):
            date_dir = os.path.join(base, date_name)
            if not os.path.isdir(date_dir):
                continue

            for time_name in sorted(os.listdir(date_dir), reverse=True):
                event_dir = os.path.join(date_dir, time_name)
                if not os.path.isdir(event_dir):
                    continue

                meta_path = os.path.join(event_dir, "meta.json")
                meta = None
                if os.path.exists(meta_path):
                    try:
                        with open(meta_path, "r", encoding="utf-8") as f:
                            meta = json.load(f)
                    except:
                        meta = None

                # фильтр по человеку (по meta, если есть; иначе по наличию файла "0.jpg"/"1.jpg")
                person_file = os.path.join(event_dir, f"{person_id}.jpg")
                meta_ok = (meta and meta.get("person_idx") == person_id)
                file_ok = os.path.exists(person_file)

                if not (meta_ok or file_ok):
                    continue

                # собрать все картинки события (чтобы в div можно было показать всё, что есть внутри события)
                imgs = []
                for fname in sorted(os.listdir(event_dir)):
                    if fname.lower().endswith((".jpg", ".jpeg", ".png")):
                        imgs.append(f"{settings.MEDIA_URL}events/{date_name}/{time_name}/{fname}")

                if not imgs:
                    continue

                out.append({
                    "date": date_name,
                    "time": time_name.replace("-", ":"),
                    "datetime": f"{date_name} {time_name.replace('-', ':')}",
                    "meta": meta,
                    "images": imgs,
                })

    return JsonResponse({"person_id": person_id, "events": out})

@csrf_exempt
@login_required
def medical(request):
    if request.method == 'POST':
        form = forms.Medical(request.POST)
        print(request.POST)
        if form.is_valid():
            emp_id = request.user.id
            date_start = form.cleaned_data['date_start']
            date_end = form.cleaned_data['date_end']
            print('xuy',date_start, 'xuy')
            Temp.objects.create(
                emp_id=User.objects.get(id=emp_id),
                date_start=date_start,
                date_end=date_end,
                type_of_func='medical',
                stat_apl='На рассмотрении'
            )
            return redirect('main')
    else:
        emp = get_object_or_404(User, id=request.user.id)
        form = forms.Medical(initial={'emp_id': emp,
                                      'type_of_func': 'medical'})
        form.set_initial_id(User.objects.filter(id=request.user.id))
    return render(request, 'functions/medical.html', {'form': form})


@user_passes_test(lambda u: u.username=='Michael_Smith' or u.is_superuser, login_url='login_view')
@csrf_exempt
def approvefuncmedic(request):
    if request.method == 'POST':
        temp_med_records = Temp.objects.filter(type_of_func='medical',
                                               stat_apl='На рассмотрении')
        for temp in temp_med_records:
            employee = Employee.objects.get(user_id=temp.emp_id_id)
            workdays = Workday.objects.filter(date__range=(temp.date_start, temp.date_end))
            all_workdays_processed = True
            updated_count = 0
            for workday in workdays:
                att = Attendance.objects.filter(
                    employee=employee.id,
                    workday_d=workday,
                )
                if att:
                    att.update(status_day='M',
                               check_in='00:00:00',
                               check_out='00:00:00'
                               )
                    updated_count += 1
                else:
                    all_workdays_processed = False
                    break
            if all_workdays_processed:
                temp.stat_apl = 'Одобрено'
                temp.save()

        return redirect('approveform')
    else:
        return redirect('approveform')


@user_passes_test(lambda u: u.username=='Michael_Smith' or u.is_superuser, login_url='login_view')
def rejectfuncmedic(request):
    print('OUT',request)
    if request.method == 'POST':
        print("POST data received:", request.POST)
        temp_id = (request.POST.get('temp_id')).split(',')[0]
        raw_date_start = request.POST.get('temp_date_start')
        raw_date_end = request.POST.get('temp_date_end')
        raw_date_start = raw_date_start.replace('.', '')
        raw_date_end = raw_date_end.replace('.', '')
        temp_date_start = datetime.strptime(raw_date_start, '%b %d, %Y').date()
        temp_date_end = datetime.strptime(raw_date_end, '%b %d, %Y').date()
        temp_record = get_object_or_404(Temp, emp_id_id=int(temp_id),
                                        date_start=temp_date_start,
                                        date_end=temp_date_end,
                                        type_of_func='medical',
                                        stat_apl='На рассмотрении'
                                        )
        temp_record.stat_apl = 'Отклонено'
        temp_record.save()
        return redirect('approveform')
    return redirect('approveform')


@csrf_exempt
@login_required
def vocation(request):
    if request.method == 'POST':
        form = forms.Medical(request.POST)
        if form.is_valid():
            emp_id = request.user.id
            date_start = form.cleaned_data['date_start']
            date_end = form.cleaned_data['date_end']
            Temp.objects.create(
                emp_id=User.objects.get(id=emp_id),
                date_start=date_start,
                date_end=date_end,
                type_of_func='vocation',
                stat_apl='На рассмотрении'
            )
            return redirect('main')
    else:
        emp = get_object_or_404(User, id=request.user.id)
        form = forms.Medical(initial={'emp_id': emp,
                                      'type_of_func': 'vocation'})
        form.set_initial_id(User.objects.filter(id=request.user.id))
    return render(request, 'functions/vocation.html', {'form': form})


@user_passes_test(lambda u: u.username=='Michael_Smith' or u.is_superuser, login_url='login_view')
@csrf_exempt
def approvefuncvocation(request):
    if request.method == 'POST':
        temp_med_records = Temp.objects.filter(type_of_func='vocation',
                                               stat_apl='На рассмотрении')
        for temp in temp_med_records:
            employee = Employee.objects.get(user_id=temp.emp_id_id)
            workdays = Workday.objects.filter(date__range=(temp.date_start, temp.date_end))
            all_workdays_processed = True
            updated_count = 0
            for workday in workdays:
                att = Attendance.objects.filter(
                    employee=employee.id,
                    workday_d=workday,
                )
                if att:
                    att.update(status_day='V',
                               check_in='00:00:00',
                               check_out='00:00:00'
                               )
                    updated_count += 1
                else:
                    all_workdays_processed = False
                    break
            if all_workdays_processed:
                temp.stat_apl = 'Одобрено'
                temp.save()

        return redirect('approveform')
    else:
        return redirect('approveform')


@user_passes_test(lambda u: u.username=='Michael_Smith' or u.is_superuser, login_url='login_view')
def rejectfuncvocation(request):
    if request.method == 'POST':
        temp_id = (request.POST.get('temp_id')).split(',')[0]
        raw_date_start = request.POST.get('temp_date_start')
        raw_date_end = request.POST.get('temp_date_end')
        raw_date_start = raw_date_start.replace('.', '')
        raw_date_end = raw_date_end.replace('.', '')
        temp_date_start = datetime.strptime(raw_date_start, '%b %d, %Y').date()
        temp_date_end = datetime.strptime(raw_date_end, '%b %d, %Y').date()
        temp_record = get_object_or_404(Temp, emp_id_id=int(temp_id),
                                        date_start=temp_date_start,
                                        date_end=temp_date_end,
                                        type_of_func='vocation',
                                        stat_apl='На рассмотрении')
        temp_record.stat_apl = 'Отклонено'
        temp_record.save()
        return redirect('approveform')
    return redirect('approveform')


@user_passes_test(lambda u: u.is_superuser, login_url='login_view')
def show_profile(request):
    employees_obj = Employee.objects.all()
    context = {'employees': employees_obj}
    return render(request, 'profile/show_profile.html', context=context)


@user_passes_test(lambda u: u.username=='Michael_Smith' or u.is_superuser, login_url='login_view')
def show_profile_director(request):
    employees_obj = Employee.objects.all()
    context = {'employees': employees_obj}
    return render(request, 'profile/show_profile_director.html', context=context)

from .models import Employee, Department, Workday, Attendance
from .forms import AddEmployeeForm  # Импортируем обновленную форму
from .decorators import hr_manager_required
# tracksys/tasks/views.py
@csrf_exempt
def add_user(request):
    departments_exist = Department.objects.exists()
    
    if request.method == 'POST':
        # НЕ передаём request в форму - это вызывает ошибку
        form = AddEmployeeForm(request.POST)
        
        if form.is_valid():
            try:
                # Сохраняем сотрудника (форма создаст User и UserProfile)
                employee = form.save()
                
                # Создаём записи посещаемости
                workdays = Workday.objects.all()
                attendance_context = []
                
                for workday in workdays:
                    if workday.status in ['H', 'F']:
                        attendance_context.append(Attendance(
                            employee=employee,
                            workday_d=workday,
                            check_in='00:00:00',
                            check_out='00:00:00',
                            status_day=workday.status))
                    else:
                        attendance_context.append(Attendance(
                            employee=employee,
                            workday_d=workday,
                            check_in='00:10:00',
                            check_out='00:18:00',
                            status_day='S'))
                
                Attendance.objects.bulk_create(attendance_context)
                
                # Проверяем, какая роль сохранилась
                if hasattr(employee.user, 'profile'):
                    role_display = employee.user.profile.get_role_display()
                    print(f"✅ Создан сотрудник: {employee.full_name} с ролью: {role_display}")
                else:
                    print(f"⚠ Создан сотрудник: {employee.full_name} но профиль не создан!")
                
                messages.success(request, f'Сотрудник {employee.full_name} добавлен')
                return redirect('show_profile')
                
            except Exception as e:
                # Если ошибка - удаляем созданного пользователя
                if 'employee' in locals() and employee.user:
                    employee.user.delete()
                
                form.add_error(None, f'Ошибка при создании: {str(e)}')
                print(f"Ошибка при создании сотрудника: {e}")
    
    else:
        # Просто создаём форму без параметров
        form = AddEmployeeForm()
    
    return render(request, 'profile/add_profile.html', {
        'form': form,
        'departments_exist': departments_exist
    })

@login_required
def functions(request):
    prof = Temp.objects.filter(emp_id_id=request.user.id)
    emp = get_object_or_404(Employee, user_id=request.user.id)
    context = {'us_name': request.user.username,
               'prof': prof,
               'emp': emp}
    return render(request, 'functions/main.html', context=context)


@user_passes_test(lambda u: u.is_superuser, login_url='login_view')
def edit_profile(request, id):
    emp = get_object_or_404(Employee, pk=id)
    if request.method == 'POST':
        form = forms.AddEmployeeForm(request.POST, instance=emp)
        if form.is_valid():
            form.save()
            return redirect('show_profile')
    else:
        form = forms.AddEmployeeForm(instance=emp)
    return render(request, 'profile/edit_profile.html', {'form': form, 'employee': emp})


def user_edit_profile(request, id):
    emp = get_object_or_404(Employee, pk=id)
    if request.method == 'POST':
        form = forms.AddEmployeeForm(request.POST, instance=emp)
        if form.is_valid():
            form.save()
            return redirect('main')
    else:
        form = forms.AddEmployeeForm(instance=emp)
    return render(request, 'profile/user_edit_profile.html', {'form': form, 'employee': emp})


@csrf_exempt
def update_attendance(request):
    if request.method == "POST":
        username = request.POST.get("full_name")
        date = request.POST.get("date")
        check_in = request.POST.get("check_in")
        if not (username and date and check_in):
            return JsonResponse({"error": "Invalid input"}, status=400)

        try:
            attendance = Attendance.objects.select_related('employee').filter(
                employee__user__username=username,
                workday_d__date=date
            ).first()

            if attendance:
                check_in_time = datetime.strptime(check_in, "%H:%M:%S").time()
                check_out_time = (
                        datetime.combine(datetime.today(), check_in_time) + timedelta(hours=2, minutes=10)).time()

                attendance.check_in = check_in_time
                attendance.check_out = check_out_time
                if check_in_time == check_out_time:
                    attendance.status_day = 'S'
                elif attendance.status_day != 'H' or attendance.status_day != 'F':
                    attendance.status_day = 'W'
                attendance.save()

                return JsonResponse({"message": "Attendance updated successfully"})
            else:
                return JsonResponse({"error": "Attendance record not found"}, status=404)

        except Exception as e:
            return JsonResponse({"error": str(e)}, status=500)

    return JsonResponse({"error": "Invalid request method"}, status=405)


@user_passes_test(lambda u: u.is_superuser, login_url='login_view')
def delete_profile(request, id):
    
    emp = get_object_or_404(Employee, pk=id)

    user_to_delete = emp.user

    emp.delete()

    if user_to_delete:
        user_to_delete.delete()

    return redirect('show_profile')




# def single_form12(request, id):
#     # 1. Получаем базовые данные
#     days_range = list(range(1, 32))  # [1, 2, 3, ..., 31]

#     try:
#         employee = Employee.objects.get(pk=id)
#     except Employee.DoesNotExist:
#         return render(request, 'profile/error_template.html', {
#             'message': f'Сотрудник с ID {id} не найден'
#         })
    
#     # 2. Получаем данные за текущий месяц
#     today = timezone.now().date()
#     first_day = date(today.year, today.month, 1)
    
#     # 3. Получаем 31 день (или меньше, если месяц неполный)
#     data = Attendance.objects.select_related('employee', 'workday_d') \
#         .filter(employee__id=id, 
#                 workday_d__date__gte=first_day,
#                 workday_d__date__lte=today) \
#         .values(
#             'workday_d__date',
#             'status_day',
#             'check_in',
#             'check_out'
#         ) \
#         .order_by('workday_d__date')
    
#     data_list = list(data)
    
#     # 4. Создаем список ровно из 31 элемента (даже если данных меньше)
#     days_in_month = 31
#     profiles = []
    
#     for day_num in range(1, days_in_month + 1):
#         # Ищем запись для этого дня
#         record_found = None
#         for record in data_list:
#             if record['workday_d__date'].day == day_num:
#                 record_found = record
#                 break
        
#         if record_found:
#             profiles.append({
#                 'workday_day': record_found['status_day'],
#                 'date': record_found['workday_d__date'],
#                 'check_in': record_found['check_in'],
#                 'check_out': record_found['check_out']
#             })
#         else:
#             # Если нет данных для этого дня
#             profiles.append({
#                 'workday_day': '',  # Пустая ячейка
#                 'date': date(today.year, today.month, day_num) if day_num <= today.day else None,
#                 'check_in': None,
#                 'check_out': None
#             })
    
#     # 5. Подсчет статистики (первая и вторая половины месяца)
#     mid_point = 15  # 1-15 и 16-31 дни
    
#     counter_worked_days_first = sum(1 for p in profiles[:mid_point] if p['workday_day'] == 'W')
#     counter_worked_days_second = sum(1 for p in profiles[mid_point:] if p['workday_day'] == 'W')
    
#     # 6. Подсчет остальных статусов
#     status_counts = {}
#     for record in data_list:
#         status = record['status_day']
#         status_counts[status] = status_counts.get(status, 0) + 1
    
#     counter_medical_days = status_counts.get('M', 0)
#     counter_vocation_days = status_counts.get('V', 0)
#     counter_skiped_days = status_counts.get('S', 0)
#     counter_weekend_days = status_counts.get('H', 0)
#     counter_festival_days = status_counts.get('F', 0)
#     counter_buistrip_days = status_counts.get('K', 0)
#     counter_zabastovka_days = status_counts.get('Z', 0)
#     counter_otguly_days = status_counts.get('O', 0)
    
#     counter_missnes = counter_medical_days + counter_vocation_days + counter_skiped_days
#     total_worked_days = counter_worked_days_first + counter_worked_days_second
#     total_w_and_f_days = counter_weekend_days + counter_festival_days
    
#     # 7. Расчет рабочего времени
#     def time_diff_in_hours_and_minutes(t_in, t_out):
#         if not t_in or not t_out:
#             return 0, 0
        
#         try:
#             # Преобразуем время в секунды
#             t_in_seconds = t_in.hour * 3600 + t_in.minute * 60 + t_in.second
#             t_out_seconds = t_out.hour * 3600 + t_out.minute * 60 + t_out.second
            
#             # Если уход раньше прихода (ночная смена)
#             if t_out_seconds < t_in_seconds:
#                 t_out_seconds += 24 * 3600
            
#             total_seconds = t_out_seconds - t_in_seconds
#             hours = total_seconds // 3600
#             minutes = (total_seconds % 3600) // 60
#             return hours, minutes
#         except:
#             return 0, 0
    
#     # 8. Расчет часов для каждого дня (31 день)
#     working_hours = []
#     non_working_statuses = ['V', 'H', 'C', 'M', 'S', 'F', '']
    
#     for day_data in profiles:
#         status = day_data['workday_day']
        
#         if status in non_working_statuses or not day_data['check_in'] or not day_data['check_out']:
#             hours, minutes = 0, 0
#         else:
#             hours, minutes = time_diff_in_hours_and_minutes(
#                 day_data['check_in'], 
#                 day_data['check_out']
#             )
        
#         working_hours.append((hours, minutes))
    
#     # 9. Итоговые суммы времени
#     def total_time(hours_list):
#         total_seconds = sum([(h * 3600 + m * 60) for h, m in hours_list])
#         total_hours = total_seconds // 3600
#         total_minutes = (total_seconds % 3600) // 60
#         return total_hours, total_minutes
    
#     total_first_part = total_time(working_hours[:mid_point])
#     total_second_part = total_time(working_hours[mid_point:])
#     total_worked_time = total_time(working_hours)
    
#     # 10. Форматирование данных для шаблона
#     # Для шаблона: работаем с 31 элементом всегда
#     # Вставляем итоги на позиции 15 и 31 (как в исходном шаблоне)
    
#     # Копируем profiles для шаблона (не изменяем оригинал)
#     profiles_for_template = []
#     for day_data in profiles:
#         profiles_for_template.append({
#             'workday_day': day_data['workday_day'],
#             'date': day_data['date']
#         })
    
#     # Вставляем итоги на нужные позиции (15 и 32 в 0-based индексах)
#     # Шаблон ожидает на позиции 15 и 32 - числа (counter_worked_days_first/second)
#     working_hours_for_template = []
#     for hours, minutes in working_hours:
#         if hours == 0 and minutes == 0:
#             working_hours_for_template.append("0:00")
#         else:
#             working_hours_for_template.append(f"{hours}:{minutes:02d}")
    
#     # 11. Контекст для шаблона
#     context = {
#         # Основная информация
#         'full_name': employee.full_name,
#         'pos': employee.position,
#         'dep': str(employee.department) if employee.department else '',
        
#         # Данные для таблицы (31 элемент)
#         'profiles': profiles_for_template,
#         'w_hours': working_hours_for_template,
        
#         # Статистика (числа для вставки на позиции 15 и 32)
#         'counter_worked_days_first': counter_worked_days_first,
#         'counter_worked_days_second': counter_worked_days_second,
        
#         # Итоговые суммы времени
#         'total_first_part_str': f"{total_first_part[0]}:{total_first_part[1]:02d}",
#         'total_second_part_str': f"{total_second_part[0]}:{total_second_part[1]:02d}",
        
#         # Общая статистика
#         'total_w_day': total_worked_days,
#         'total_w_time': f"{total_worked_time[0]}:{total_worked_time[1]:02d}",
#         'total_mis': counter_missnes,
#         'w_and_f_days': total_w_and_f_days,
        
#         # Статусы дней
#         'm_day': counter_medical_days,
#         'v_day': counter_vocation_days,
#         's_day': counter_skiped_days,
#         'o_day': counter_otguly_days,
#         'z_day': counter_zabastovka_days,
#         'k_day': counter_buistrip_days,
#         'f_day': counter_festival_days,
#         'days_range': days_range,
#     }
    
#     return render(request, 'profile/get_profile.html', context=context)

from django.utils import timezone
from datetime import date, datetime, time, timedelta
from tasks.models import Employee, Attendance, Workday

def single_form12(request, id):
    # 1. Получаем базовые данные
    days_range = list(range(1, 32))  # [1, 2, 3, ..., 31]

    try:
        employee = Employee.objects.get(pk=id)
    except Employee.DoesNotExist:
        return render(request, 'profile/error_template.html', {
            'message': f'Сотрудник с ID {id} не найден'
        })
    
    # 2. Получаем данные за текущий месяц
    today = timezone.now().date()
    first_day = date(today.year, today.month, 1)
    
    # 3. Получаем 31 день (или меньше, если месяц неполный)
    data = Attendance.objects.select_related('employee', 'workday_d') \
        .filter(employee__id=id, 
                workday_d__date__gte=first_day,
                workday_d__date__lte=today) \
        .values(
            'workday_d__date',
            'status_day',
            'check_in',
            'check_out',
            'hours'  # Добавляем поле hours
        ) \
        .order_by('workday_d__date')
    
    data_list = list(data)
    
    # 4. Создаем список ровно из 31 элемента (даже если данных меньше)
    days_in_month = 31
    profiles = []
    
    for day_num in range(1, days_in_month + 1):
        # Проверяем, существует ли такой день в текущем месяце
        try:
            day_date = date(today.year, today.month, day_num)
            day_exists = True
        except ValueError:
            # День не существует в этом месяце (например, 31 февраля)
            day_date = None
            day_exists = False
        
        # Ищем запись для этого дня
        record_found = None
        if day_exists:
            for record in data_list:
                if record['workday_d__date'] == day_date:
                    record_found = record
                    break
        
        if record_found:
            # Форматируем время для отображения
            check_in_display = None
            check_out_display = None
            hours_display = "0:00"
            
            if record_found['check_in']:
                check_in_display = record_found['check_in'].strftime('%H:%M')
            if record_found['check_out']:
                check_out_display = record_found['check_out'].strftime('%H:%M')
            
            # Форматируем отработанные часы
            if record_found['hours']:
                total_minutes = record_found['hours']
                hours = total_minutes // 60
                minutes = total_minutes % 60
                hours_display = f"{hours}:{minutes:02d}"
            
            profiles.append({
                'workday_day': record_found['status_day'],
                'date': record_found['workday_d__date'],
                'check_in': check_in_display,
                'check_out': check_out_display,
                'hours': hours_display,
                'hours_minutes': record_found.get('hours', 0)  # Сохраняем в минутах для расчетов
            })
        else:
            # Если нет данных для этого дня
            profiles.append({
                'workday_day': '',  # Пустая ячейка
                'date': day_date if day_exists else None,
                'check_in': None,
                'check_out': None,
                'hours': "0:00",
                'hours_minutes': 0
            })
    
    # 5. Подсчет статистики (первая и вторая половины месяца)
    mid_point = 15  # 1-15 и 16-31 дни
    
    counter_worked_days_first = sum(1 for p in profiles[:mid_point] if p['workday_day'] == 'W')
    counter_worked_days_second = sum(1 for p in profiles[mid_point:] if p['workday_day'] == 'W')
    
    # 6. Подсчет остальных статусов
    status_counts = {}
    for record in data_list:
        status = record['status_day']
        status_counts[status] = status_counts.get(status, 0) + 1
    
    counter_medical_days = status_counts.get('M', 0)
    counter_vocation_days = status_counts.get('V', 0)
    counter_skiped_days = status_counts.get('S', 0)
    counter_weekend_days = status_counts.get('H', 0)
    counter_festival_days = status_counts.get('F', 0)
    counter_buistrip_days = status_counts.get('K', 0)
    counter_zabastovka_days = status_counts.get('Z', 0)
    counter_otguly_days = status_counts.get('O', 0)
    
    counter_missnes = counter_medical_days + counter_vocation_days + counter_skiped_days
    total_worked_days = counter_worked_days_first + counter_worked_days_second
    total_w_and_f_days = counter_weekend_days + counter_festival_days
    
    # 7. Расчет рабочего времени для каждого дня (уже есть в hours_display)
    # Нет необходимости повторно считать, используем сохраненное значение
    
    # 8. Итоговые суммы времени из уже рассчитанных часов
    def sum_minutes_from_profiles(profile_list):
        total_minutes = sum(p['hours_minutes'] for p in profile_list)
        hours = total_minutes // 60
        minutes = total_minutes % 60
        return hours, minutes
    
    total_first_part = sum_minutes_from_profiles(profiles[:mid_point])
    total_second_part = sum_minutes_from_profiles(profiles[mid_point:])
    total_worked_time = sum_minutes_from_profiles(profiles)
    
    # 9. Форматирование данных для шаблона
    profiles_for_template = []
    for day_data in profiles:
        # Получаем статус дня
        status = day_data['workday_day']
        status_display = ""
        
        # Преобразуем статус в читаемый формат
        status_map = {
            'W': 'Раб',
            'H': 'Вых',
            'F': 'Праз',
            'S': 'Прог',
            'M': 'Бол',
            'V': 'Отп',
            'O': 'Отг',
            'K': 'Ком',
            'Z': 'Заб',
            'C': 'Н/О',
            '': ''
        }
        
        profiles_for_template.append({
            'workday_day': status_map.get(status, ''),
            'date': day_data['date'].day if day_data['date'] else '',
            'check_in': day_data['check_in'] or '',
            'check_out': day_data['check_out'] or '',
            'hours': day_data['hours']  # Это уже отформатированная строка
        })
    
    # 10. Рассчитываем общее время по всем рабочим дням
    # ВАЖНО: используем только дни со статусом 'W'
    total_work_minutes = 0
    for day_data in profiles:
        if day_data['workday_day'] == 'W':
            total_work_minutes += day_data['hours_minutes']
    
    total_work_hours = total_work_minutes // 60
    total_work_minutes_remainder = total_work_minutes % 60
    
    # Рассчитываем среднее время работы в день
    if total_worked_days > 0:
        avg_minutes_per_day = total_work_minutes // total_worked_days
        avg_hours_per_day = avg_minutes_per_day // 60
        avg_minutes_per_day_remainder = avg_minutes_per_day % 60
        avg_time_per_day = f"{avg_hours_per_day}:{avg_minutes_per_day_remainder:02d}"
    else:
        avg_time_per_day = "0:00"
    
    # 11. Контекст для шаблона
    context = {
        # Основная информация
        'full_name': employee.full_name,
        'pos': employee.position,
        'dep': str(employee.department) if employee.department else '',
        'employee_id': employee.id,
        
        # Данные для таблицы (31 элемент)
        'profiles': profiles_for_template,
        'days_range': days_range,
        
        # Часы работы для каждого дня (уже в profiles_for_template['hours'])
        
        # Статистика (числа для вставки на позиции 15 и 32)
        'counter_worked_days_first': counter_worked_days_first,
        'counter_worked_days_second': counter_worked_days_second,
        
        # Итоговые суммы времени (часы работы)
        'total_first_part_str': f"{total_first_part[0]}:{total_first_part[1]:02d}",
        'total_second_part_str': f"{total_second_part[0]}:{total_second_part[1]:02d}",
        
        # Общая статистика
        'total_w_day': total_worked_days,
        'total_w_time': f"{total_work_hours}:{total_work_minutes_remainder:02d}",  # Исправлено!
        'avg_time_per_day': avg_time_per_day,
        'total_mis': counter_missnes,
        'w_and_f_days': total_w_and_f_days,
        
        # Статусы дней
        'm_day': counter_medical_days,
        'v_day': counter_vocation_days,
        's_day': counter_skiped_days,
        'o_day': counter_otguly_days,
        'z_day': counter_zabastovka_days,
        'k_day': counter_buistrip_days,
        'f_day': counter_festival_days,
        
        # Текущий месяц и год для отображения
        'current_month': today.strftime('%B'),
        'current_year': today.year,
        
        # Итоговые часы по всем дням (для отдельного блока)
        'total_hours_worked': {
            'hours': total_work_hours,
            'minutes': total_work_minutes_remainder,
            'formatted': f"{total_work_hours}:{total_work_minutes_remainder:02d}"
        }
    }
    
    return render(request, 'profile/get_profile.html', context=context)

from django.shortcuts import get_object_or_404, render
from django.contrib.auth.decorators import user_passes_test
from django.db.models import F
from datetime import datetime, date, timedelta
from django.utils import timezone
from .models import Attendance, Employee

@user_passes_test(lambda u: u.username=='Michael_Smith' or u.is_superuser, login_url='login_view')
def single_form13(request, id):
    # 1. Безопасное получение сотрудника
    try:
        employee = Employee.objects.get(pk=id)
    except Employee.DoesNotExist:
        return render(request, 'profile/error_template.html', {
            'message': f'Сотрудник с ID {id} не найден'
        })
    
    # 2. Получаем данные за текущий месяц
    today = timezone.now().date()
    first_day = date(today.year, today.month, 1)
    
    # 3. Получаем данные посещаемости
    data = Attendance.objects.select_related('employee', 'workday_d') \
        .filter(employee__id=id,
                workday_d__date__gte=first_day,
                workday_d__date__lte=today) \
        .values(
            'workday_d__date',
            'status_day',
            'check_in',
            'check_out',
            full_name=F('employee__full_name'),
            department=F('employee__department'),
            position=F('employee__position')
        ) \
        .order_by('workday_d__date')
    
    data_list = list(data)
    
    # 4. Проверка на пустые данные
    if not data_list:
        return render(request, 'profile/error_template.html', {
            'message': f'Нет данных о посещаемости для {employee.full_name}'
        })
    
    # 5. Создаем список из 31 дня (даже если данных меньше)
    days_in_month = 31
    profiles = []
    
    for day_num in range(1, days_in_month + 1):
        record_found = None
        for record in data_list:
            if record['workday_d__date'].day == day_num:
                record_found = record
                break
        
        if record_found:
            profiles.append({
                'workday_day': record_found['status_day'],
                'date': record_found['workday_d__date']
            })
        else:
            profiles.append({
                'workday_day': '',
                'date': date(today.year, today.month, day_num) if day_num <= today.day else None
            })
    
    # 6. Подсчет статистики (первая и вторая половины месяца)
    mid_point = 15  # 1-15 дни
    
    # Разделяем данные на две половины
    profiles16 = profiles[:mid_point]      # Дни 1-15
    profiles32 = profiles[mid_point:]      # Дни 16-31
    
    # Считаем рабочие дни
    counter_worked_days_first = sum(1 for p in profiles16 if p['workday_day'] == 'W')
    counter_worked_days_second = sum(1 for p in profiles32 if p['workday_day'] == 'W')
    total_worked_days = counter_worked_days_first + counter_worked_days_second
    
    # 7. Подсчет остальных статусов
    status_counts = {}
    for record in data_list:
        status = record['status_day']
        status_counts[status] = status_counts.get(status, 0) + 1
    
    counter_medical_days = status_counts.get('M', 0)
    counter_vocation_days = status_counts.get('V', 0)
    counter_skiped_days = status_counts.get('S', 0)
    counter_weekend_days = status_counts.get('H', 0)
    counter_festival_days = status_counts.get('F', 0)
    counter_buistrip_days = status_counts.get('K', 0)
    counter_zabastovka_days = status_counts.get('Z', 0)
    counter_otguly_days = status_counts.get('O', 0)
    
    counter_missnes = counter_medical_days + counter_vocation_days + counter_skiped_days
    total_w_and_f_days = counter_weekend_days + counter_festival_days
    
    # 8. Расчет рабочего времени
    def time_diff_in_hours_and_minutes(t_in, t_out):
        if not t_in or not t_out:
            return 0, 0
        
        try:
            t_in_seconds = t_in.hour * 3600 + t_in.minute * 60 + t_in.second
            t_out_seconds = t_out.hour * 3600 + t_out.minute * 60 + t_out.second
            
            if t_out_seconds < t_in_seconds:
                t_out_seconds += 24 * 3600
            
            total_seconds = t_out_seconds - t_in_seconds
            hours = total_seconds // 3600
            minutes = (total_seconds % 3600) // 60
            return hours, minutes
        except:
            return 0, 0
    
    # 9. Расчет часов для каждого дня
    working_hours_all = []
    non_working_statuses = ['V', 'H', 'C', 'M', 'S', 'F', '']
    
    # Находим время для каждого дня (сопоставляем по датам)
    for day_data in profiles:
        # Ищем соответствующую запись в исходных данных
        hours, minutes = 0, 0
        
        for record in data_list:
            if record['workday_d__date'].day == profiles.index(day_data) + 1:
                status = record['status_day']
                
                if status not in non_working_statuses:
                    hours, minutes = time_diff_in_hours_and_minutes(
                        record['check_in'], 
                        record['check_out']
                    )
                break
        
        working_hours_all.append((hours, minutes))
    
    # 10. Разделяем часы на две половины
    w_hours_15 = working_hours_all[:mid_point]      # Часы для дней 1-15
    w_hours_31 = working_hours_all[mid_point:]      # Часы для дней 16-31
    
    # 11. Итоговое время
    def total_time(hours_list):
        total_seconds = sum([(h * 3600 + m * 60) for h, m in hours_list])
        total_hours = total_seconds // 3600
        total_minutes = (total_seconds % 3600) // 60
        return total_hours, total_minutes
    
    total_first_part = total_time(w_hours_15)
    total_second_part = total_time(w_hours_31)
    total_worked_time = total_time(working_hours_all)
    
    total_first_part_str = f"{total_first_part[0]}:{total_first_part[1]:02d}"
    total_second_part_str = f"{total_second_part[0]}:{total_second_part[1]:02d}"
    total_worked_time_str = f"{total_worked_time[0]}:{total_worked_time[1]:02d}"
    
    # 12. Форматируем часы для отображения в таблице
    w_hours_15_display = [f"{h}:{m:02d}" if h > 0 or m > 0 else "0:00" for h, m in w_hours_15]
    w_hours_31_display = [f"{h}:{m:02d}" if h > 0 or m > 0 else "0:00" for h, m in w_hours_31]
    
    # 13. Подготовка контекста
    context = {
        # Основная информация
        'full_name': employee.full_name,
        'pos': employee.position,
        'dep': str(employee.department) if employee.department else '',
        
        # Данные для таблицы
        'profiles16': profiles16,           # Статусы дней 1-15
        'profiles32': profiles32,           # Статусы дней 16-31
        
        # Часы работы
        'w_hours_15': w_hours_15_display,   # Часы для дней 1-15
        'w_hours_31': w_hours_31_display,   # Часы для дней 16-31
        
        # Статистика
        'w_day_first': counter_worked_days_first,
        'w_day_second': counter_worked_days_second,
        'w_time_first': total_first_part_str,
        'w_time_second': total_second_part_str,
        
        # Причины неявок
        'm_day': counter_medical_days,
        'v_day': counter_vocation_days,
        's_day': counter_skiped_days,
        'o_day': counter_otguly_days,
        'z_day': counter_zabastovka_days,
        'k_day': counter_buistrip_days,
        'h_day': counter_weekend_days,
        'f_day': counter_festival_days,
        
        # Итоги
        'total_w_day': total_worked_days,
        'total_w_time': total_worked_time_str,
        'total_mis': counter_missnes,
        'w_and_f_days': total_w_and_f_days,
    }
    
    return render(request, 'profile/get_profile13.html', context=context)


def index(request):
    login_view_url = reverse('login_view')
    return render(request, 'index.html', {'login_view_url': login_view_url})

# tracksys/tasks/views.py
from .decorators import department_head_required
from django.db.models import Q
from django.core.exceptions import PermissionDenied

@department_head_required
def department_dashboard(request):
    """Дашборд для начальника отдела"""
    if not hasattr(request.user, 'profile') or not request.user.profile.department:
        raise PermissionDenied("Вы не назначены начальником отдела")
    
    department = request.user.profile.department
    
    # Получаем сотрудников отдела
    employees = Employee.objects.filter(department=department)
    
    # Получаем посещаемость за текущий месяц
    today = timezone.now().date()
    first_day = date(today.year, today.month, 1)
    
    attendance_data = Attendance.objects.filter(
        employee__department=department,
        workday_d__date__gte=first_day,
        workday_d__date__lte=today
    ).select_related('employee', 'workday_d')
    
    # Статистика
    total_employees = employees.count()
    present_today = attendance_data.filter(
        workday_d__date=today,
        status_day='W'
    ).count()
    
    on_vacation = attendance_data.filter(
        status_day='V'
    ).values('employee').distinct().count()
    
    on_sick_leave = attendance_data.filter(
        status_day='M'
    ).values('employee').distinct().count()
    
    context = {
        'department': department,
        'total_employees': total_employees,
        'present_today': present_today,
        'on_vacation': on_vacation,
        'on_sick_leave': on_sick_leave,
        'employees': employees[:10],  # Последние 10 сотрудников
        'today': today,
    }
    
    return render(request, 'profile/department_dashboard.html', context)

@department_head_required
def department_attendance(request, employee_id=None):
    """Просмотр посещаемости отдела"""
    if not hasattr(request.user, 'profile') or not request.user.profile.department:
        raise PermissionDenied("Вы не назначены начальником отдела")
    
    department = request.user.profile.department
    
    if employee_id:
        # Просмотр конкретного сотрудника
        employee = get_object_or_404(Employee, id=employee_id, department=department)
        # Используем существующую функцию single_form12
        return single_form12(request, employee_id)
    
    # Список всех сотрудников отдела
    employees = Employee.objects.filter(department=department)
    
    # Заявки на рассмотрении
    pending_requests = Temp.objects.filter(
        emp_id__employee__department=department,
        stat_apl='На рассмотрении'
    ).select_related('emp_id__employee')
    
    context = {
        'department': department,
        'employees': employees,
        'pending_requests': pending_requests,
    }
    
    return render(request, 'profile/department_attendance.html', context)