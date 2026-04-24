from django.urls import path
from . import views

urlpatterns = [
    path('', views.student_list, name='student_list'),
    path('dashboard/', views.student_dashboard, name='student_dashboard'),
    path('create/', views.student_create, name='student_create'),
    path('bulk-upload/', views.bulk_upload, name='student_bulk_upload'),
    path('export.csv', views.export_students_csv, name='export_students_csv'),
    path('<int:pk>/', views.student_detail, name='student_detail'),
    path('<int:pk>/update/', views.student_update, name='student_update'),
    path('<int:pk>/delete/', views.student_delete, name='student_delete'),
]
