# tracksys/tasks/decorators.py
from django.core.exceptions import PermissionDenied
from functools import wraps
from django.shortcuts import redirect

def hr_manager_required(view_func):
    """Только начальник отдела кадров или выше"""
    @wraps(view_func)
    def _wrapped_view(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect('login_view')
        
        if request.user.is_superuser:
            return view_func(request, *args, **kwargs)
        
        if hasattr(request.user, 'profile'):
            profile = request.user.profile
            if profile.role in ['hr_manager', 'director', 'admin']:
                return view_func(request, *args, **kwargs)
        
        raise PermissionDenied("Доступ только для начальника отдела кадров или выше")
    return _wrapped_view

def department_head_required(view_func):
    """Только начальник отдела или выше"""
    @wraps(view_func)
    def _wrapped_view(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect('login_view')
        
        if request.user.is_superuser:
            return view_func(request, *args, **kwargs)
        
        if hasattr(request.user, 'profile'):
            profile = request.user.profile
            if profile.role in ['department_head', 'hr_manager', 'director', 'admin']:
                return view_func(request, *args, **kwargs)
        
        raise PermissionDenied("Доступ только для начальника отдела или выше")
    return _wrapped_view

def director_required(view_func):
    """Только руководитель или администратор"""
    @wraps(view_func)
    def _wrapped_view(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect('login_view')
        
        if request.user.is_superuser:
            return view_func(request, *args, **kwargs)
        
        if hasattr(request.user, 'profile'):
            profile = request.user.profile
            if profile.role in ['director', 'admin']:
                return view_func(request, *args, **kwargs)
        
        raise PermissionDenied("Доступ только для руководства")
    return _wrapped_view