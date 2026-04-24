from django.urls import path
from . import views

urlpatterns = [
    # Behavioral Points
    path('behavior/', views.behavior_tracker, name='behavior_tracker'),
    path('behavior/award/<int:student_id>/', views.award_points, name='award_points'),

    # Resource Library
    path('resources/', views.resource_library, name='resource_library'),
    path('resources/add/', views.resource_add, name='resource_add'),
    path('resources/<int:pk>/delete/', views.resource_delete, name='resource_delete'),

    # Lesson Planner
    path('planner/', views.lesson_planner, name='lesson_planner'),
    path('planner/add/', views.lesson_add, name='lesson_add'),
    path('planner/<int:pk>/update/', views.lesson_update, name='lesson_update'),
    path('planner/<int:pk>/delete/', views.lesson_delete, name='lesson_delete'),
    path('planner/api/events/', views.lesson_events_api, name='lesson_events_api'),

    # Parent Messages
    path('messages/', views.parent_messages, name='parent_messages'),
    path('messages/send/', views.send_message, name='send_message'),
    path('messages/<int:pk>/', views.message_detail, name='message_detail'),
    path('messages/<int:pk>/reply/', views.reply_message, name='reply_message'),
]
