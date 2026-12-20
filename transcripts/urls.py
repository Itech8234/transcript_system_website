from django.urls import path

from . import views

app_name = 'transcripts'

urlpatterns = [
    path('', views.transcript_list, name='list'),
    path('new/', views.transcript_create, name='create'),
    path('verify/<str:code>/', views.verify_transcript, name='verify'),
    path('<int:pk>/', views.transcript_detail, name='detail'),
    path('<int:pk>/preview/', views.transcript_preview, name='preview'),
    path('<int:pk>/download/', views.transcript_download, name='download'),
    path('<int:pk>/workflow/', views.transcript_workflow, name='workflow'),
    path('<int:pk>/generate/', views.transcript_generate, name='generate'),
]
