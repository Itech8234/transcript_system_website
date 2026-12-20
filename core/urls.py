from django.urls import path

from . import views

app_name = 'core'

urlpatterns = [
    path('', views.home, name='home'),
    path('dashboard/', views.dashboard, name='dashboard'),
    path('search/', views.search, name='search'),
    path('settings/', views.settings_view, name='settings'),
    path('settings/system/<int:pk>/', views.update_setting, name='update_setting'),
]
