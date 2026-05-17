from django.urls import path
from . import views

urlpatterns = [
    # Auth
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),

    # Registration
    path('register/', views.register_landing, name='register_landing'),
    path('register/owner/', views.register_owner, name='register_owner'),

    # Dashboard dispatcher + role-specific dashboards
    path('dashboard/', views.dashboard, name='dashboard'),
    path('dashboard/admin/', views.admin_dashboard, name='admin_dashboard'),
    path('dashboard/owner/', views.owner_dashboard, name='owner_dashboard'),

    # Broadcasts
    path('broadcast/', views.broadcast_alerts, name='broadcast'),

    # Profile
    path('profile/', views.profile, name='profile'),

    # User management
    path('manage/', views.manage_users, name='manage_users'),
    path('manage/<int:user_id>/edit/', views.edit_user, name='edit_user'),
    path('manage/<int:user_id>/delete/', views.delete_user, name='delete_user'),

    # Admin create user
    path('admin/create-user/', views.admin_create_user, name='admin_create_user'),

    # Campuses
    path('campuses/new/', views.campus_create, name='campus_create'),
    path('campuses/', views.campus_list, name='campus_list'),
    path('campuses/<int:pk>/', views.campus_detail, name='campus_detail'),
    path('campuses/<int:pk>/edit/', views.campus_edit, name='campus_edit'),
    path('campuses/<int:pk>/delete/', views.campus_delete, name='campus_delete'),
]
