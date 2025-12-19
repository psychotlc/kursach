from django import forms
from tasks.models import Employee, Workday, Attendance, Temp


class AddEmployeeForm(forms.ModelForm):
    full_name = forms.CharField(label='FIO')
    department = forms.CharField(label='department')
    position = forms.CharField(label='position')
    email = forms.CharField(label='email')
    password = forms.CharField(label='Пароль', widget=forms.PasswordInput, required=True)

    class Meta:
        model = Employee
        fields = ['full_name', 'position', 'department']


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
