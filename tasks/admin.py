from django.contrib import admin
from .models import Employee, Workday, Attendance, Department


@admin.register(Employee)
class EmployeeAdmin(admin.ModelAdmin):
    list_display = ('id', 'full_name', 'position', 'department', 'user')
    search_fields = ('id', 'full_name', 'position', 'department', 'user__username')
    list_editable = ('full_name', 'position', 'department', 'user')
    list_display_links = None


@admin.register(Workday)
class WorkdayAdmin(admin.ModelAdmin):
    list_display = ('date', 'status')
    search_fields = ('date', 'status')
    list_editable = ('date', 'status')
    list_display_links = None


@admin.register(Attendance)
class AttendanceAdmin(admin.ModelAdmin):
    list_display = ('employee', 'workday_d', 'check_in', 'check_out', 'status_day', 'hours')
    search_fields = ('employee', 'workday_d', 'status_day',)
    list_editable = ('check_in', 'check_out', 'status_day', 'hours')
    list_display_links = None

@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ('name', 'code', 'id')
    search_fields = ('name', 'code')
    ordering = ('name',)