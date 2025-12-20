from django import forms
from tasks.models import Employee, Workday, Attendance, Temp, Department, UserProfile


# tracksys/tasks/forms.py
from django import forms
from tasks.models import Employee, Workday, Attendance, Temp, Department, UserProfile

# tracksys/tasks/forms.py
from django import forms
from tasks.models import Employee, Department, UserProfile

class AddEmployeeForm(forms.ModelForm):
    email = forms.EmailField(label='Email', required=True)
    password = forms.CharField(
        label='Пароль', 
        widget=forms.PasswordInput, 
        required=True,
        min_length=8,
        help_text='Минимум 8 символов'
    )
    
    # ПОЛЕ ДЛЯ ВЫБОРА РОЛИ - используем список напрямую
    role = forms.ChoiceField(
        label='Роль',
        choices=[
            ('employee', 'Сотрудник'),
            ('hr_manager', 'Начальник отдела кадров'),
            ('department_head', 'Начальник отдела'),
            ('director', 'Руководитель'),
        ],
        initial='employee',
        widget=forms.Select(attrs={'class': 'form-control'}),
        help_text='Выберите роль пользователя в системе'
    )
    
    class Meta:
        model = Employee
        fields = ['full_name', 'position', 'department', 'email', 'password', 'role']
        widgets = {
            'department': forms.Select(attrs={'class': 'form-control'}),
            'full_name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Иванов Иван Иванович'}),
            'position': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Должность'}),
            'email': forms.EmailInput(attrs={'class': 'form-control', 'placeholder': 'example@company.com'}),
        }
        labels = {
            'full_name': 'ФИО',
            'position': 'Должность',
            'department': 'Отдел',
        }
    
    def __init__(self, *args, **kwargs):
        # УБИРАЕМ извлечение request из kwargs - это вызывает ошибку
        super().__init__(*args, **kwargs)
        
        # Настроить queryset для выпадающего списка отделов
        self.fields['department'].queryset = Department.objects.all().order_by('name')
        
        # Если отделов нет - показать сообщение
        if not Department.objects.exists():
            self.fields['department'].help_text = 'Нет отделов в базе. Сначала добавьте отделы в админке.'
            self.fields['department'].disabled = True
    
    def save(self, commit=True):
        """Переопределяем save для создания User и UserProfile"""
        employee = super().save(commit=False)
        
        # Получаем данные из формы
        email = self.cleaned_data['email']
        password = self.cleaned_data['password']
        role = self.cleaned_data['role']
        
        # Создаём пользователя Django
        from django.contrib.auth.models import User
        user = User.objects.create_user(
            username=email,  # Используем email как username
            email=email,
            password=password
        )
        
        # Связываем сотрудника с пользователем
        employee.user = user
        
        if commit:
            employee.save()
            
            # Создаём профиль пользователя с помощью update_or_create
            # чтобы избежать дублирования если сигнал уже создал профиль
            profile, created = UserProfile.objects.update_or_create(
                user=user,
                defaults={
                    'role': role,
                    'department': employee.department,
                    'position': employee.position
                }
            )
            
            # Связываем сотрудника с профилем
            employee.user_profile = profile
            employee.save()
        
        return employee
    

class Medical(forms.ModelForm):
    def set_initial_id(self, objects):
        self.fields['emp_id'].queryset = objects

    class Meta:
        model = Temp
        fields = ['emp_id', 'date_start', 'date_end', 'type_of_func']
        widgets = {
            'date_start': forms.DateInput(attrs={'type': 'date'}),
            'date_end': forms.DateInput(attrs={'type': 'date'}),
            'emp_id': forms.HiddenInput(),  # Скрываем поле emp_id
            'type_of_func': forms.HiddenInput(),  # Скрываем поле type_of_func
        }

    def __init__(self, *args, **kwargs):
        super(Medical, self).__init__(*args, **kwargs)
        if 'initial' in kwargs:
            func = kwargs['initial'].get('type_of_func')
            if func:
                self.fields['type_of_func'].initial = 'medical'
                self.fields['type_of_func'].widget.attrs['readonly'] = True
