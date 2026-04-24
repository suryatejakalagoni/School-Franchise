from datetime import date

from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages

# from .models import Staff            # moved to authentication.models — Phase 3
# from attendance.models import Attendance  # moved to authentication.models — Phase 3
# from academics.models import Grade    # moved to authentication.models — Phase 3
from authentication.models import Broadcast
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
    staff = get_scoped_staff(request.user).select_related('campus', 'user')
    return render(request, 'staff/staff_list.html', {
        'staff': staff,
        'campuses': get_user_campuses(request.user),
    })


@login_required
@require_roles('OWNER', 'SUPERADMIN')
def staff_detail(request, pk):
    staff = get_object_or_404(get_scoped_staff(request.user), pk=pk)
    return render(request, 'staff/staff_detail.html', {'staff': staff})


@login_required
@require_roles('OWNER', 'SUPERADMIN')
def staff_create(request):
    campuses = get_user_campuses(request.user)
    if request.method == 'POST':
        campus_id = request.POST.get('campus')
        campus = get_object_or_404(campuses, pk=campus_id)
        Staff.objects.create(
            campus=campus,
            first_name=request.POST.get('first_name', '').strip(),
            last_name=request.POST.get('last_name', '').strip(),
            email=request.POST.get('email', '').strip(),
            phone=request.POST.get('phone', '').strip(),
            subjects=request.POST.get('subjects', '').strip(),
            qualification=request.POST.get('qualification', '').strip(),
            joined_date=request.POST.get('joined_date') or None,
        )
        messages.success(request, 'Staff member added.')
        return redirect('staff_list')
    return render(request, 'staff/staff_create.html', {'campuses': campuses})


@login_required
@require_roles('OWNER', 'SUPERADMIN')
def staff_update(request, pk):
    staff = get_object_or_404(get_scoped_staff(request.user), pk=pk)
    campuses = get_user_campuses(request.user)
    if request.method == 'POST':
        staff.first_name = request.POST.get('first_name', staff.first_name)
        staff.last_name = request.POST.get('last_name', staff.last_name)
        staff.email = request.POST.get('email', staff.email)
        staff.phone = request.POST.get('phone', staff.phone)
        staff.subjects = request.POST.get('subjects', staff.subjects)
        staff.qualification = request.POST.get(
            'qualification', staff.qualification
        )
        campus_id = request.POST.get('campus')
        if campus_id:
            new_campus = campuses.filter(pk=campus_id).first()
            if new_campus:
                staff.campus = new_campus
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


# ─── Teacher-side views (STAFF role only) ────────────────────

@login_required
@require_roles('STAFF')
def teacher_dashboard(request):
    teacher = _teacher_from_user(request.user)
    if not teacher:
        messages.error(request, 'Staff profile not found.')
        return redirect('login')

    profile = request.user.userprofile
    assigned = teacher.assigned_students.all()
    today = date.today()

    present_today = Attendance.objects.filter(
        student__in=assigned, date=today, status='PRESENT'
    ).count()

    recent_grades = Grade.objects.filter(
        entered_by=teacher
    ).order_by('-created_at')[:5]

    broadcasts = Broadcast.objects.filter(
        campus=profile.campus
    ).order_by('-sent_at')[:5]

    ctx = {
        'teacher': teacher,
        'profile': profile,
        'total_students': assigned.count(),
        'present_today': present_today,
        'total_grades': Grade.objects.filter(entered_by=teacher).count(),
        'recent_grades': recent_grades,
        'broadcasts': broadcasts,
    }
    return render(request, 'staff/teacher_dashboard.html', ctx)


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

    grades = Grade.objects.filter(student=student).order_by('-exam_date')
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
                    'marked_by': teacher,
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
            entered_by=teacher,
            campus=teacher.campus,
            subject=request.POST.get('subject', '').strip(),
            score=request.POST.get('score') or 0,
            max_score=request.POST.get('max_score') or 100,
            term=request.POST.get('term', '').strip(),
            exam_date=request.POST.get('exam_date') or None,
            remarks=request.POST.get('remarks', '').strip(),
        )
        messages.success(request, 'Grade saved.')
        return redirect('teacher_enter_grades')

    recent = Grade.objects.filter(
        entered_by=teacher
    ).order_by('-created_at')[:10]
    return render(request, 'staff/teacher_grades.html', {
        'students': students,
        'teacher': teacher,
        'recent_grades': recent,
    })


@login_required
@require_roles('STAFF')
def teacher_broadcasts(request):
    profile = request.user.userprofile
    broadcasts = Broadcast.objects.filter(
        campus=profile.campus
    ).order_by('-sent_at')
    return render(request, 'staff/teacher_broadcasts.html', {
        'broadcasts': broadcasts,
        'profile': profile,
    })
