from datetime import date

from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Q

from django.contrib.auth.models import User
from django.db import transaction, IntegrityError

from .models import Staff
from authentication.models import Broadcast, Grade, Attendance, Student
from authentication.utils import (
    get_user_campuses,
    get_scoped_staff,
    require_roles,
)


def _teacher_from_user(user):
    try:
        return Staff.objects.select_related('campus').get(user=user)
    except Staff.DoesNotExist:
        return None


# ─── Admin-side staff management ─────────────────────────────

@login_required
@require_roles('OWNER', 'SUPERADMIN')
def staff_list(request):
    campuses = get_user_campuses(request.user)
    staff = Staff.objects.filter(
        campus__in=campuses
    ).select_related('user', 'campus')

    q = request.GET.get('q', '').strip()
    if q:
        staff = staff.filter(
            Q(user__first_name__icontains=q) |
            Q(user__last_name__icontains=q) |
            Q(user__username__icontains=q) |
            Q(user__email__icontains=q) |
            Q(designation__icontains=q) |
            Q(subjects__icontains=q) |
            Q(campus__name__icontains=q)
        )

    return render(request, 'staff/staff_list.html', {
        'staff': staff,
        'campuses': campuses,
        'q': q,
    })


@login_required
@require_roles('OWNER', 'SUPERADMIN')
def staff_detail(request, pk):
    staff = get_object_or_404(get_scoped_staff(request.user), pk=pk)
    available_students = Student.objects.filter(
        campus=staff.campus
    ).filter(
        Q(mentor__isnull=True) | Q(mentor=staff)
    ).select_related('user')
    mentees = staff.mentees.all().select_related('user')
    return render(request, 'staff/staff_detail.html', {
        'staff': staff,
        'available_students': available_students,
        'mentees': mentees,
    })


@login_required
@require_roles('OWNER', 'SUPERADMIN')
def staff_create(request):
    campuses = get_user_campuses(request.user)
    if request.method == 'POST':
        campus_id  = request.POST.get('campus')
        campus     = get_object_or_404(campuses, pk=campus_id)
        first_name = request.POST.get('first_name', '').strip()
        last_name  = request.POST.get('last_name', '').strip()
        email      = request.POST.get('email', '').strip()
        subjects   = request.POST.get('subjects', '').strip()
        designation = request.POST.get('qualification', '').strip()

        if email:
            base_username = email.split('@')[0]
        else:
            base_username = f"{first_name}.{last_name}".strip('.').lower() or 'staff'

        username = base_username
        counter = 1
        while User.objects.filter(username=username).exists():
            username = f"{base_username}{counter}"
            counter += 1

        try:
            with transaction.atomic():
                user = User.objects.create_user(
                    username=username,
                    email=email,
                    first_name=first_name,
                    last_name=last_name,
                    password=User.objects.make_random_password(),
                )
                Staff.objects.create(
                    user=user,
                    campus=campus,
                    designation=designation,
                    subjects=subjects,
                )
            messages.success(request, 'Staff member added. Login username: ' + username)
            return redirect('staff_list')
        except IntegrityError:
            messages.error(request, 'Could not add staff member. A constraint was violated.')

    return render(request, 'staff/staff_create.html', {'campuses': campuses})


@login_required
@require_roles('OWNER', 'SUPERADMIN')
def staff_update(request, pk):
    staff = get_object_or_404(get_scoped_staff(request.user), pk=pk)
    campuses = get_user_campuses(request.user)
    if request.method == 'POST':
        user = staff.user
        user.first_name = request.POST.get('first_name', user.first_name).strip()
        user.last_name = request.POST.get('last_name', user.last_name).strip()
        user.email = request.POST.get('email', user.email).strip()
        staff.subjects = request.POST.get('subjects', staff.subjects).strip()
        staff.designation = request.POST.get('qualification', staff.designation).strip()
        campus_id = request.POST.get('campus')
        if campus_id:
            new_campus = campuses.filter(pk=campus_id).first()
            if new_campus:
                staff.campus = new_campus
        with transaction.atomic():
            user.save()
            staff.save()
        messages.success(request, 'Staff updated.')
        return redirect('staff_detail', pk=staff.pk)
    return render(request, 'staff/staff_update.html', {
        'staff': staff,
        'campuses': campuses,
    })


@login_required
@require_roles('OWNER', 'SUPERADMIN')
def staff_delete(request, pk):
    staff = get_object_or_404(get_scoped_staff(request.user), pk=pk)
    if request.method == 'POST':
        staff.delete()
        messages.success(request, 'Staff deleted.')
        return redirect('staff_list')
    return render(request, 'staff/staff_delete.html', {'staff': staff})


@login_required
def assign_mentee(request, staff_id):
    role = request.user.profile.role
    if not request.user.is_superuser and role != 'SUPERADMIN':
        return redirect('dashboard')
    staff = get_object_or_404(Staff, pk=staff_id)
    if request.method == 'POST':
        student_id = request.POST.get('student_id')
        student = get_object_or_404(
            Student,
            pk=student_id,
            campus=staff.campus,
        )
        student.mentor = staff
        student.save()
        messages.success(
            request,
            f'{student.user.get_full_name() or student.user.username} '
            f'assigned as mentee.'
        )
    return redirect('staff_detail', pk=staff_id)


@login_required
def unassign_mentee(request, student_id):
    role = request.user.profile.role
    if not request.user.is_superuser and role != 'SUPERADMIN':
        return redirect('dashboard')
    student = get_object_or_404(Student, pk=student_id)
    if request.method == 'POST':
        staff_id = student.mentor.pk if student.mentor else None
        student.mentor = None
        student.save()
        messages.success(request, 'Mentee unassigned.')
        if staff_id:
            return redirect('staff_detail', pk=staff_id)
    return redirect('staff_list')


# ─── Teacher-side views (STAFF role only) ────────────────────

@login_required
@require_roles('STAFF')
def teacher_dashboard(request):
    try:
        staff = Staff.objects.select_related('campus').get(
            user=request.user
        )
    except Staff.DoesNotExist:
        staff = None
    return render(request, 'staff/dashboard.html', {
        'staff': staff,
        'assigned_count': staff.assigned_students.count() if staff else 0,
    })


@login_required
@require_roles('STAFF')
def teacher_students(request):
    teacher = _teacher_from_user(request.user)
    if not teacher:
        messages.error(request, 'Staff profile not found.')
        return redirect('login')
    students = teacher.assigned_students.select_related('campus').all()
    return render(request, 'staff/teacher_students.html', {
        'students': students,
        'teacher': teacher,
    })


@login_required
@require_roles('STAFF')
def teacher_student_detail(request, pk):
    teacher = _teacher_from_user(request.user)
    if not teacher:
        messages.error(request, 'Staff profile not found.')
        return redirect('login')
    student = get_object_or_404(teacher.assigned_students, pk=pk)

    grades = Grade.objects.filter(student=student).order_by('-recorded_at')
    all_attendance = Attendance.objects.filter(student=student)
    total = all_attendance.count()
    present = all_attendance.filter(status='PRESENT').count()
    attendance_pct = round((present / total * 100) if total else 0)
    attendance = all_attendance.order_by('-date')[:30]
    return render(request, 'staff/teacher_student_detail.html', {
        'student': student,
        'teacher': teacher,
        'grades': grades,
        'attendance': attendance,
        'attendance_pct': attendance_pct,
    })


@login_required
@require_roles('STAFF')
def teacher_mark_attendance(request):
    teacher = _teacher_from_user(request.user)
    if not teacher:
        messages.error(request, 'Staff profile not found.')
        return redirect('login')
    students = teacher.assigned_students.all()
    today = date.today()

    existing = {
        a.student_id: a.status
        for a in Attendance.objects.filter(student__in=students, date=today)
    }
    already_saved = len(existing) > 0

    if request.method == 'POST':
        for student in students:
            status = request.POST.get(f'status_{student.pk}', 'ABSENT')
            note = request.POST.get(f'note_{student.pk}', '')
            Attendance.objects.update_or_create(
                student=student, date=today,
                defaults={
                    'status': status,
                    'staff': teacher,
                    'campus': teacher.campus,
                    'note': note,
                },
            )
        messages.success(request, 'Attendance saved successfully.')
        return redirect('teacher_mark_attendance')

    for student in students:
        student.today_status = existing.get(student.pk, 'ABSENT')

    return render(request, 'staff/teacher_attendance.html', {
        'students': students,
        'today': today,
        'teacher': teacher,
        'existing': existing,
        'already_saved': already_saved,
    })


@login_required
@require_roles('STAFF')
def teacher_enter_grades(request):
    teacher = _teacher_from_user(request.user)
    if not teacher:
        messages.error(request, 'Staff profile not found.')
        return redirect('login')
    students = teacher.assigned_students.all()

    if request.method == 'POST':
        student_id = request.POST.get('student')
        student = get_object_or_404(teacher.assigned_students, pk=student_id)
        Grade.objects.create(
            student=student,
            staff=teacher,
            campus=teacher.campus,
            subject=request.POST.get('subject', '').strip(),
            score=request.POST.get('score') or 0,
        )
        messages.success(request, 'Grade saved.')
        return redirect('teacher_enter_grades')

    recent = Grade.objects.filter(
        staff=teacher
    ).order_by('-recorded_at')[:10]
    return render(request, 'staff/teacher_grades.html', {
        'students': students,
        'teacher': teacher,
        'recent_grades': recent,
    })


@login_required
@require_roles('STAFF')
def teacher_broadcasts(request):
    broadcasts = Broadcast.objects.filter(
        campus__in=get_user_campuses(request.user)
    ).order_by('-created_at')
    return render(request, 'staff/teacher_broadcasts.html', {
        'broadcasts': broadcasts,
    })
