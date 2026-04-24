import csv
import io
from datetime import date
from django.http import HttpResponse
from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages

# from .models import Student  # moved to authentication.models — Phase 3
from authentication.utils import (
    get_user_campuses,
    get_scoped_students,
    # get_scoped_broadcasts,  # removed in Phase 2 — not in new utils
    require_roles,
)


# ─── Student list / detail / create ──────────────────────────

@login_required
@require_roles('OWNER', 'SUPERADMIN')
def student_list(request):
    students = get_scoped_students(request.user).select_related('campus')
    return render(request, 'students/student_list.html', {
        'students': students,
        'campuses': get_user_campuses(request.user),
    })


@login_required
def student_detail(request, pk):
    student = get_object_or_404(get_scoped_students(request.user), pk=pk)
    return render(request, 'students/student_detail.html', {
        'student': student,
    })


@login_required
@require_roles('OWNER', 'SUPERADMIN')
def student_create(request):
    campuses = get_user_campuses(request.user)

    if request.method == 'POST':
        campus_id = request.POST.get('campus')
        campus = get_object_or_404(campuses, pk=campus_id)
        dob = request.POST.get('date_of_birth') or None
        enrollment = request.POST.get('enrollment_date') or date.today()
        Student.objects.create(
            campus=campus,
            first_name=request.POST.get('first_name', '').strip(),
            last_name=request.POST.get('last_name', '').strip(),
            email=request.POST.get('email', '').strip(),
            phone=request.POST.get('phone', '').strip(),
            date_of_birth=dob,
            enrollment_date=enrollment,
            roll_number=request.POST.get('roll_number', '').strip(),
        )
        messages.success(request, 'Student enrolled successfully.')
        return redirect('student_list')

    return render(request, 'students/student_create.html', {
        'campuses': campuses,
    })


@login_required
@require_roles('OWNER', 'SUPERADMIN')
def student_update(request, pk):
    student = get_object_or_404(get_scoped_students(request.user), pk=pk)
    campuses = get_user_campuses(request.user)
    if request.method == 'POST':
        student.first_name = request.POST.get('first_name', student.first_name)
        student.last_name = request.POST.get('last_name', student.last_name)
        student.email = request.POST.get('email', student.email)
        student.phone = request.POST.get('phone', student.phone)
        student.roll_number = request.POST.get(
            'roll_number', student.roll_number
        )
        campus_id = request.POST.get('campus')
        if campus_id:
            new_campus = campuses.filter(pk=campus_id).first()
            if new_campus:
                student.campus = new_campus
        dob = request.POST.get('date_of_birth')
        if dob:
            student.date_of_birth = dob
        student.save()
        messages.success(request, 'Student updated.')
        return redirect('student_detail', pk=student.pk)

    return render(request, 'students/student_update.html', {
        'student': student,
        'campuses': campuses,
    })


@login_required
@require_roles('OWNER', 'SUPERADMIN')
def student_delete(request, pk):
    student = get_object_or_404(get_scoped_students(request.user), pk=pk)
    if request.method == 'POST':
        student.delete()
        messages.success(request, 'Student record deleted.')
        return redirect('student_list')
    return render(request, 'students/student_delete.html', {
        'student': student,
    })


# ─── Bulk upload ─────────────────────────────────────────────

@login_required
@require_roles('OWNER', 'SUPERADMIN')
def bulk_upload(request):
    campuses = get_user_campuses(request.user)
    if request.method == 'POST' and 'bulk_file' in request.FILES:
        upload = request.FILES['bulk_file']
        created = 0
        errors = []
        try:
            text = upload.read().decode('utf-8-sig')
            reader = csv.DictReader(io.StringIO(text))
            for i, row in enumerate(reader, start=2):
                try:
                    campus_id = row.get('campus_id', '')
                    campus = (
                        campuses.filter(pk=campus_id).first()
                        if campus_id else campuses.first()
                    )
                    if campus is None:
                        errors.append(f'Row {i}: no valid campus')
                        continue
                    Student.objects.create(
                        campus=campus,
                        first_name=row.get('first_name', ''),
                        last_name=row.get('last_name', ''),
                        email=row.get('email', ''),
                        phone=row.get('phone', ''),
                        date_of_birth=row.get('date_of_birth') or None,
                        enrollment_date=row.get('enrollment_date') or date.today(),
                        roll_number=row.get('roll_number', ''),
                    )
                    created += 1
                except Exception as exc:
                    errors.append(f'Row {i}: {exc}')
        except Exception as exc:
            messages.error(request, f'File error: {exc}')
            return redirect('student_bulk_upload')

        if created:
            messages.success(request, f'{created} students imported.')
        for err in errors:
            messages.warning(request, err)
        return redirect('student_list')

    return render(request, 'students/bulk_upload.html', {
        'campuses': campuses,
    })


# ─── Export ──────────────────────────────────────────────────

@login_required
@require_roles('OWNER', 'SUPERADMIN')
def export_students_csv(request):
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="students.csv"'
    writer = csv.writer(response)
    writer.writerow([
        'ID', 'First Name', 'Last Name', 'Email', 'Phone',
        'Roll Number', 'Campus', 'Enrollment Date', 'Active',
    ])
    for s in get_scoped_students(request.user).select_related('campus'):
        writer.writerow([
            s.pk, s.first_name, s.last_name, s.email, s.phone,
            s.roll_number, s.campus.name if s.campus_id else '',
            s.enrollment_date, s.is_active,
        ])
    return response


# ─── Student dashboard ───────────────────────────────────────

@login_required
def student_dashboard(request):
    from academics.models import Grade
    from attendance.models import Attendance
    from fees.models import Payment

    try:
        student = Student.objects.select_related('campus').get(
            user=request.user
        )
    except Student.DoesNotExist:
        messages.error(request, 'Student profile not found.')
        return redirect('login')

    grades = Grade.objects.filter(student=student).order_by('-exam_date')
    all_attendance = Attendance.objects.filter(student=student)
    total_attendance = all_attendance.count()
    present = all_attendance.filter(status='PRESENT').count()
    attendance_pct = round(
        (present / total_attendance * 100) if total_attendance else 0
    )
    attendance = all_attendance.order_by('-date')[:30]

    payments = Payment.objects.filter(student=student)
    pending_payments = payments.filter(status='PENDING').count()

    broadcasts = get_scoped_broadcasts(request.user).filter(
        is_draft=False
    ).order_by('-sent_at')[:5]

    ctx = {
        'student': student,
        'grades': grades,
        'attendance': attendance,
        'attendance_pct': attendance_pct,
        'grades_count': grades.count(),
        'pending_payments': pending_payments,
        'broadcasts': broadcasts,
        'campus_students_count': Student.objects.filter(
            campus=student.campus
        ).count(),
    }
    return render(request, 'students/student_dashboard.html', ctx)
