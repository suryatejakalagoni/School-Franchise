import csv
import io
from datetime import date
from django.contrib.auth.models import User
from django.db import transaction, IntegrityError
from django.http import HttpResponse
from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.utils import timezone

from .models import Student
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
        campus_id  = request.POST.get('campus')
        campus     = get_object_or_404(campuses, pk=campus_id)
        first_name = request.POST.get('first_name', '').strip()
        last_name  = request.POST.get('last_name', '').strip()
        email      = request.POST.get('email', '').strip()
        phone      = request.POST.get('phone', '').strip()
        roll_number = request.POST.get('roll_number', '').strip()
        dob        = request.POST.get('date_of_birth') or None
        enrollment = request.POST.get('enrollment_date') or None

        if email:
            base_username = email.split('@')[0]
        elif first_name or last_name:
            base_username = (
                f"{first_name}.{last_name}".strip('.').lower() or 'student'
            )
        else:
            base_username = f"student{roll_number or 'new'}"

        username = base_username
        counter  = 1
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
                student_kwargs = {
                    'user': user,
                    'campus': campus,
                    'grade_level': 1,   # form has no grade field; default until form is updated
                    'roll_number': roll_number,
                    'date_of_birth': dob,
                    'guardian_phone': phone,
                }
                if enrollment:
                    student_kwargs['enrolled_at'] = enrollment
                Student.objects.create(**student_kwargs)

            messages.success(
                request,
                f'Student "{first_name} {last_name}" enrolled. '
                f'Login username: {username}'
            )
            return redirect('student_list')

        except IntegrityError:
            messages.error(
                request,
                'Could not enroll student. Roll number may already exist '
                'in this campus, or another constraint was violated.'
            )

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
    try:
        student = Student.objects.select_related('campus').get(
            user=request.user
        )
    except Student.DoesNotExist:
        student = None
    return render(request, 'students/dashboard.html', {
        'student': student,
    })
