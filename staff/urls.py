from django.urls import path
from . import views

urlpatterns = [
    # Admin views
    path('', views.staff_list, name='staff_list'),
    path('create/', views.staff_create, name='staff_create'),
    path('<int:pk>/', views.staff_detail, name='staff_detail'),
    path('<int:pk>/update/', views.staff_update, name='staff_update'),
    path('<int:pk>/delete/', views.staff_delete, name='staff_delete'),

    path('<int:staff_id>/assign-mentee/', views.assign_mentee, name='assign_mentee'),
    path('mentee/<int:student_id>/unassign/', views.unassign_mentee, name='unassign_mentee'),

    # Teacher views
    path('teacher/', views.teacher_dashboard, name='teacher_dashboard'),
    path('teacher/students/', views.teacher_students, name='teacher_students'),
    path('teacher/students/<int:pk>/', views.teacher_student_detail, name='teacher_student_detail'),
    path('teacher/attendance/', views.teacher_mark_attendance, name='teacher_mark_attendance'),
    path('teacher/grades/', views.teacher_enter_grades, name='teacher_enter_grades'),
    path('teacher/broadcasts/', views.teacher_broadcasts, name='teacher_broadcasts'),
]
