from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static

from authentication import views as auth_views
from fees import views as fee_views

urlpatterns = [
    path('admin/', admin.site.urls),

    # Public landing — auto-redirects authenticated users to dashboard.
    path('', auth_views.landing, name='landing'),

    # Auth routes (login, logout, dashboard, register, user management)
    path('auth/', include('authentication.urls')),

    # App routes
    path('students/', include('students.urls')),
    path('staff/', include('staff.urls')),
    # TODO: re-enable when attendance views rewritten post-mini-project
    # path('attendance/', include('attendance.urls')),
    path('fees/', include('fees.urls')),
    path('fee-collection/', fee_views.fee_dashboard, name='fee_dashboard'),
    path('documents/', include('documents.urls')),
    path('analytics/', include('analytics.urls')),
    path('marketplace/', include('marketplace.urls')),
    path('teacher-tools/', include('teacher_tools.urls')),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
