"""
URL configuration for tracksys project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.1/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path, include
from django.contrib.auth import views as auth_views
from tasks import views
from django.conf import settings
from django.conf.urls.static import static

app_name = 'accounts'

urlpatterns = [
    path('accounts/', include('django.contrib.auth.urls')),
    path('', views.index, name='index'),
    path('login/', views.login_view, name='login_view'),
    # path('login/', auth_views.LoginView.as_view(), name='login_view'),
    path('logout/', views.custom_logout_view, name='custom_logout'),
    # path('logout/', auth_views.LogoutView.as_view(next_page='index'), name='custom_logout'),
    path('admin/', admin.site.urls),
    path('profile/', views.show_profile, name='show_profile'),
    path('profiledirecot/', views.show_profile_director, name='show_profile_director'),
    path('add/', views.add_user, name='add_profile'),
    path('delete/<int:id>', views.delete_profile, name='delete_profile'),
    path('edit/<int:id>', views.edit_profile, name='edit_profile'),
    path('edit2/<int:id>', views.user_edit_profile, name='user_edit_profile'),
    path('form12/<int:id>', views.single_form12, name='get_profile'),
    path('form13/<int:id>', views.single_form13, name='get_profile13'),
    path('functions/', views.functions, name='functions'),
    path('updateattendance/', views.update_attendance, name='update_attendance'),
    path('main/', views.functions, name='main'),
    path('medical/', views.medical, name='medical'),
    path('vocation/', views.vocation, name='vocation'),
    path('medical/', views.medical, name='medical'),
    path('approveform/', views.approveform, name='approveform'),
    path('approvefuncmedic/', views.approvefuncmedic, name='approvefuncmedic'),
    path('rejectfuncmedic/', views.rejectfuncmedic, name='rejectfuncmedic'),
    path('approvefuncvocation/', views.approvefuncvocation, name='approvefuncvocation'),
    path('rejectfuncvocation/', views.rejectfuncvocation, name='rejectfuncvocation'),
    path('approvefuncotgul/', views.approvefuncotgul, name='approvefuncotgul'),
    path('rejectfuncotgul/', views.rejectfuncotgul, name='rejectfuncotgul'),
    path('otgul/', views.otgul, name='otgul'),
    path('buisnestrip/<int:id>', views.buisnestrip, name='buisnestrip'),
    path('accounting/', views.accountiong_of_working_hours, name='accounting'),
    path("accounting/snapshot.jpg", views.snapshot_image, name="snapshot_image"),
    path('history/', views.history, name="history"),
    path("api/history/<int:person_id>/", views.api_history, name="api_history")
]
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)