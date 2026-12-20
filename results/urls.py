from django.urls import path

from . import views

app_name = 'results'

urlpatterns = [
    path('', views.result_list, name='list'),
    path('my/', views.my_results, name='my_results'),
    path('new/', views.result_create, name='create'),
    path('<int:pk>/', views.result_detail, name='detail'),
    path('<int:pk>/edit/', views.result_edit, name='edit'),
    path('<int:pk>/workflow/', views.result_workflow, name='workflow'),
    path('<int:pk>/delete/', views.result_delete, name='delete'),
]
