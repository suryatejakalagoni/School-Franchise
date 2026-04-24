from functools import wraps
from django.shortcuts import redirect
from django.contrib import messages

from .models import (
    UserProfile, Campus, Student, Staff,
    ROLE_SUPERADMIN, ROLE_OWNER, ROLE_STAFF, ROLE_STUDENT,
)


def get_user_campuses(user):
    """Return the Campus queryset visible to this user based on role."""
    try:
        profile = user.profile
    except UserProfile.DoesNotExist:
        return Campus.objects.none()
    if profile.role == ROLE_SUPERADMIN or user.is_superuser:
        return Campus.objects.all()
    if profile.role == ROLE_OWNER:
        return profile.owned_campuses.all()
    if profile.role == ROLE_STAFF:
        try:
            return Campus.objects.filter(pk=user.staff_record.campus_id)
        except Staff.DoesNotExist:
            return Campus.objects.none()
    if profile.role == ROLE_STUDENT:
        try:
            return Campus.objects.filter(pk=user.student_record.campus_id)
        except Student.DoesNotExist:
            return Campus.objects.none()
    return Campus.objects.none()


def get_scoped_students(user):
    """Return the Student queryset visible to this user based on role."""
    try:
        profile = user.profile
    except UserProfile.DoesNotExist:
        return Student.objects.none()
    if profile.role == ROLE_SUPERADMIN or user.is_superuser:
        return Student.objects.all()
    if profile.role == ROLE_OWNER:
        return Student.objects.filter(campus__in=profile.owned_campuses.all())
    if profile.role == ROLE_STAFF:
        try:
            return Student.objects.filter(campus=user.staff_record.campus)
        except Staff.DoesNotExist:
            return Student.objects.none()
    if profile.role == ROLE_STUDENT:
        try:
            return Student.objects.filter(pk=user.student_record.pk)
        except Student.DoesNotExist:
            return Student.objects.none()
    return Student.objects.none()


def get_scoped_staff(user):
    """Return the Staff queryset visible to this user based on role."""
    try:
        profile = user.profile
    except UserProfile.DoesNotExist:
        return Staff.objects.none()
    if profile.role == ROLE_SUPERADMIN or user.is_superuser:
        return Staff.objects.all()
    if profile.role == ROLE_OWNER:
        return Staff.objects.filter(campus__in=profile.owned_campuses.all())
    if profile.role == ROLE_STAFF:
        try:
            return Staff.objects.filter(campus=user.staff_record.campus)
        except Staff.DoesNotExist:
            return Staff.objects.none()
    return Staff.objects.none()


def require_roles(*roles):
    """Decorator factory: allow only users whose profile.role is in roles."""
    def decorator(view_func):
        @wraps(view_func)
        def wrapper(request, *args, **kwargs):
            try:
                role = request.user.profile.role
            except UserProfile.DoesNotExist:
                messages.error(request, 'Profile not found.')
                return redirect('dashboard')
            if role not in roles and not request.user.is_superuser:
                messages.error(request, 'You do not have permission to access this page.')
                return redirect('dashboard')
            return view_func(request, *args, **kwargs)
        return wrapper
    return decorator
