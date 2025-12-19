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


def user_is_admin(user):
    return user.is_superuser


@login_required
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


@csrf_exempt
@user_passes_test(lambda u: u.username=='Michael_Smith' or u.is_superuser, login_url='login_view')
def add_user(request):
    if request.method == 'POST':
        form = forms.AddEmployeeForm(request.POST)
        if form.is_valid():
            full_name = form.cleaned_data['full_name']
            password = form.cleaned_data['password']
            email = form.cleaned_data['email']
            # try:
            new_user = User.objects.create_user(
                username=full_name,
                password=password
            )
            new_user.username = full_name
            new_user.email = email
            new_user.save()
            emp = form.save(commit=False)
            emp.user = new_user
            emp.save()
            workdays = Workday.objects.all()
            attendance_context = list()
            for workday in workdays:
                if workday.status == 'H' or workday.status == 'F':
                    attendance_context.append(Attendance(
                        employee_id=emp.id,
                        workday_d_id=workday.id,
                        workday_d=workday,
                        check_in='00:00:00',
                        check_out='00:00:00',
                        status_day=workday.status))
                else:
                    attendance_context.append(Attendance(
                        employee_id=emp.id,
                        workday_d_id=workday.id,
                        workday_d=workday,
                        check_in='00:10:00',
                        check_out='00:18:00',
                        status_day='S'))
            Attendance.objects.bulk_create(attendance_context)
            return redirect('show_profile')

    else:
        form = forms.AddEmployeeForm()
    return render(request, 'profile/add_profile.html', {'form': form})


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
    emp.delete()
    return redirect('show_profile')


@user_passes_test(lambda u: u.username=='Michael_Smith' or u.is_superuser, login_url='login_view')
def single_form12(request, id):
    data = Attendance.objects.select_related('employee', 'workday_d') \
        .filter(employee__id=id) \
        .values(
        full_name=F('employee__full_name'),
        department=F('employee__department'),
        position=F('employee__position'),
        workday_date=F('workday_d__date'),
        workday_day=F('status_day'),
        t_in=F('check_in'),
        t_out=F('check_out')
    ) \
        .order_by('workday_date', 'employee_id')
    data_list = list(data)

    def counter_info_days(data_list, sym):
        counter_days = 0
        for ind in data_list:
            if ind['workday_day'] == sym:
                counter_days += 1
        return counter_days

    counter_worked_days_first = counter_info_days(data_list[:15], 'W')
    counter_worked_days_second = counter_info_days(data_list[15:31], 'W')
    counter_medical_days = counter_info_days(data_list, 'M')
    counter_vocation_days = counter_info_days(data_list, 'V')
    counter_skiped_days = counter_info_days(data_list, 'S')
    counter_weekend_days = counter_info_days(data_list, 'H')
    counter_festival_days = counter_info_days(data_list, 'F')
    counter_buistrip_days = counter_info_days(data_list, 'K')
    counter_zabastovka_days = counter_info_days(data_list, 'Z')
    counter_otguly_days = counter_info_days(data_list, 'O')

    counter_missnes = counter_medical_days + counter_vocation_days + counter_skiped_days

    total_worked_days = counter_worked_days_second + counter_worked_days_first

    total_w_and_f_days = counter_weekend_days + counter_festival_days
    print(data_list)
    full_info = [data_list[0]['full_name'], data_list[0]['department'], data_list[0]['position']]

    def time_diff_in_hours_and_minutes(t_in, t_out):
        t_in_dt = datetime.combine(datetime.today(), t_in)
        t_out_dt = datetime.combine(datetime.today(), t_out)
        time_diff = t_out_dt - t_in_dt
        hours = time_diff.seconds // 3600
        minutes = (time_diff.seconds % 3600) // 60
        return hours, minutes

    working_hours = []
    chils = ['V', 'H', 'C', 'M', 'S', 'F']
    for prof in data_list:
        if prof['workday_day'] in chils:
            hours, minutes = 0, 0
        else:
            hours, minutes = time_diff_in_hours_and_minutes(prof['t_in'], prof['t_out'])
        working_hours.append((hours, minutes))

    def total_time(working_hours):
        total_seconds = sum([(h * 3600 + m * 60) for h, m in working_hours])
        total_hours = total_seconds // 3600
        total_minutes = (total_seconds % 3600) // 60
        return total_hours, total_minutes

    total_first_part = total_time(working_hours[:15])
    total_second_part = total_time(working_hours[15:31])
    total_worked_time = total_time(working_hours)
    total_first_part_str = f"{total_first_part[0]}:{total_first_part[1]:02d}"
    total_second_part_str = f"{total_second_part[0]}:{total_second_part[1]:02d}"

    working_hours.insert(15, total_first_part_str)
    working_hours.insert(32, total_second_part_str)
    data_list.insert(15, counter_worked_days_first)
    data_list.insert(32, counter_worked_days_second)

    context = {'profiles': data_list,
               'full_name': full_info[0],
               'dep': full_info[1],
               'pos': full_info[2],
               'w_hours': working_hours,
               'w_day_first': counter_worked_days_first,
               'w_day_second': counter_worked_days_second,
               'm_day': counter_medical_days,
               'v_day': counter_vocation_days,
               's_day': counter_skiped_days,
               'o_day': counter_otguly_days,
               'z_day': counter_zabastovka_days,
               'k_day': counter_buistrip_days,
               'h_day': counter_weekend_days,
               'f_day': counter_festival_days,
               'total_w_day': total_worked_days,
               'total_w_time': total_worked_time,
               'total_mis': counter_missnes,
               'w_and_f_days': total_w_and_f_days
               }

    return render(request, 'profile/get_profile.html', context=context)


@user_passes_test(lambda u: u.username=='Michael_Smith' or u.is_superuser, login_url='login_view')
def single_form13(request, id):
    data = Attendance.objects.select_related('employee', 'workday_d') \
        .filter(employee__id=id) \
        .values(
        full_name=F('employee__full_name'),
        department=F('employee__department'),
        position=F('employee__position'),
        workday_date=F('workday_d__date'),
        workday_day=F('status_day'),
        t_in=F('check_in'),
        t_out=F('check_out')
    ) \
        .order_by('workday_date', 'employee_id')
    data_list = list(data)

    def counter_info_days(data_list, sym):
        counter_days = 0
        for ind in data_list:
            if ind['workday_day'] == sym:
                counter_days += 1
        return counter_days

    counter_worked_days_first = counter_info_days(data_list[:15], 'W')
    counter_worked_days_second = counter_info_days(data_list[15:31], 'W')
    counter_medical_days = counter_info_days(data_list, 'M')
    counter_vocation_days = counter_info_days(data_list, 'V')
    counter_skiped_days = counter_info_days(data_list, 'S')
    counter_weekend_days = counter_info_days(data_list, 'H')
    counter_festival_days = counter_info_days(data_list, 'F')
    counter_buistrip_days = counter_info_days(data_list, 'K')
    counter_zabastovka_days = counter_info_days(data_list, 'Z')
    counter_otguly_days = counter_info_days(data_list, 'O')

    counter_missnes = counter_medical_days + counter_vocation_days + counter_skiped_days

    total_worked_days = counter_worked_days_second + counter_worked_days_first

    total_w_and_f_days = counter_weekend_days + counter_festival_days

    full_info = [data_list[0]['full_name'], data_list[0]['department'], data_list[0]['position']]

    def time_diff_in_hours_and_minutes(t_in, t_out):
        t_in_dt = datetime.combine(datetime.today(), t_in)
        t_out_dt = datetime.combine(datetime.today(), t_out)
        time_diff = t_out_dt - t_in_dt
        hours = time_diff.seconds // 3600
        minutes = (time_diff.seconds % 3600) // 60
        return hours, minutes

    working_hours = []
    chils = ['V', 'H', 'C', 'M', 'S', 'F']
    for prof in data_list:
        if prof['workday_day'] in chils:
            hours, minutes = 0, 0
        else:
            hours, minutes = time_diff_in_hours_and_minutes(prof['t_in'], prof['t_out'])
        working_hours.append((hours, minutes))

    def total_time(working_hours):
        total_seconds = sum([(h * 3600 + m * 60) for h, m in working_hours])
        total_hours = total_seconds // 3600
        total_minutes = (total_seconds % 3600) // 60
        return total_hours, total_minutes

    total_first_part = total_time(working_hours[:15])
    total_second_part = total_time(working_hours[15:31])
    total_worked_time = total_time(working_hours)
    total_first_part_str = f"{total_first_part[0]}:{total_first_part[1]:02d}"
    total_second_part_str = f"{total_second_part[0]}:{total_second_part[1]:02d}"

    working_hours.insert(15, total_first_part_str)
    working_hours.insert(32, total_second_part_str)
    data_list.insert(15, counter_worked_days_first)
    data_list.insert(32, counter_worked_days_second)

    context = {'profiles': data_list,
               'profiles16': data_list[:15],
               'profiles32': data_list[16:32],
               'full_name': full_info[0],
               'dep': full_info[1],
               'pos': full_info[2],
               'w_hours_15': working_hours[:15],
               'w_hours_31': working_hours[16:32],
               'w_hours': working_hours,
               'w_day_first': counter_worked_days_first,
               'w_day_second': counter_worked_days_second,
               'w_time_first': total_first_part_str,
               'w_time_second': total_second_part_str,
               'm_day': counter_medical_days,
               'v_day': counter_vocation_days,
               's_day': counter_skiped_days,
               'o_day': counter_otguly_days,
               'z_day': counter_zabastovka_days,
               'k_day': counter_buistrip_days,
               'h_day': counter_weekend_days,
               'f_day': counter_festival_days,
               'total_w_day': total_worked_days,
               'total_w_time': total_worked_time,
               'total_mis': counter_missnes,
               'w_and_f_days': total_w_and_f_days
               }

    return render(request, 'profile/get_profile13.html', context=context)


def index(request):
    login_view_url = reverse('login_view')
    return render(request, 'index.html', {'login_view_url': login_view_url})
