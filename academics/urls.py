from django.urls import path

from . import views

app_name = 'academics'

urlpatterns = [
    path('', views.overview, name='overview'),
    path('table/<str:key>/', views.entity_table_view, name='entity_table'),
    path('<str:key>/new/', views.entity_create, name='entity_create'),
    path('<str:key>/<int:pk>/edit/', views.entity_edit, name='entity_edit'),
    path('<str:key>/<int:pk>/delete/', views.entity_remove, name='entity_remove'),
    path('options/departments/', views.department_options, name='department_options'),
    path('options/programmes/', views.programme_options, name='programme_options'),
]
