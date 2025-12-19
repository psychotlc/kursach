from django import forms
from tasks.models import Employee, Workday, Attendance, Temp, Department


class AddEmployeeForm(forms.ModelForm):
    # Поля, которые нужны для создания пользователя
    email = forms.EmailField(label='Email', required=True)
    password = forms.CharField(
        label='Пароль', 
        widget=forms.PasswordInput, 
        required=True,
        min_length=8,
        help_text='Минимум 8 символов'
    )
    
    class Meta:
        model = Employee
        fields = ['full_name', 'position', 'department', 'email', 'password']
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
        super().__init__(*args, **kwargs)
        # Настроить queryset для выпадающего списка отделов
        self.fields['department'].queryset = Department.objects.all().order_by('name')
        
        # Если отделов нет - показать сообщение
        if not Department.objects.exists():
            self.fields['department'].help_text = 'Нет отделов в базе. Сначала добавьте отделы в админке.'
            self.fields['department'].disabled = True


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
