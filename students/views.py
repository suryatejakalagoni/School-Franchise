import csv
import io
from django.contrib.auth.models import User
from django.db import transaction, IntegrityError
from django.db.models import Q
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
    campuses = get_user_campuses(request.user)
    students = Student.objects.filter(
        campus__in=campuses
    ).select_related('user', 'campus')

    q = request.GET.get('q', '').strip()
    if q:
        students = students.filter(
            Q(user__first_name__icontains=q) |
            Q(user__last_name__icontains=q) |
            Q(user__username__icontains=q) |
            Q(user__email__icontains=q) |
            Q(roll_number__icontains=q) |
            Q(guardian_name__icontains=q) |
            Q(campus__name__icontains=q)
        )

    return render(request, 'students/student_list.html', {
        'students': students,
        'campuses': campuses,
        'q': q,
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
        user = student.user

        user.first_name = request.POST.get(
            'first_name', user.first_name
        ).strip()
        user.last_name = request.POST.get(
            'last_name', user.last_name
        ).strip()
        new_email = request.POST.get('email', user.email).strip()
        user.email = new_email

        student.roll_number = request.POST.get(
            'roll_number', student.roll_number
        ).strip()

        phone = request.POST.get('phone', '').strip()
        if phone:
            student.guardian_phone = phone

        campus_id = request.POST.get('campus')
        if campus_id:
            new_campus = campuses.filter(pk=campus_id).first()
            if new_campus:
                student.campus = new_campus

        dob = request.POST.get('date_of_birth')
        if dob:
            student.date_of_birth = dob

        try:
            with transaction.atomic():
                user.save()
                student.save()
            messages.success(request, 'Student updated.')
            return redirect('student_detail', pk=student.pk)
        except IntegrityError:
            messages.error(
                request,
                'Could not save changes. Roll number may already exist '
                'in this campus, or email is invalid.'
            )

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

    if request.method == 'POST' and 'csv_file' in request.FILES:
        campus_id = request.POST.get('campus')
        campus = campuses.filter(pk=campus_id).first()
        if not campus:
            messages.error(request, 'Please select a valid target campus.')
            return redirect('student_bulk_upload')

        upload = request.FILES['csv_file']
        created = 0
        errors = []

        try:
            text = upload.read().decode('utf-8-sig')
        except UnicodeDecodeError:
            messages.error(
                request,
                'CSV file is not UTF-8 encoded. Re-save and try again.'
            )
            return redirect('student_bulk_upload')

        try:
            reader = csv.DictReader(io.StringIO(text))
            for i, row in enumerate(reader, start=2):
                first_name = (row.get('first_name') or '').strip()
                last_name = (row.get('last_name') or '').strip()
                email = (row.get('email') or '').strip()
                roll_number = (row.get('roll_number') or '').strip()
                dob_raw = (row.get('date_of_birth') or '').strip()
                dob = dob_raw if dob_raw else None

                if not first_name or not last_name:
                    errors.append(
                        f'Row {i}: first_name and last_name are required.'
                    )
                    continue

                if email:
                    base_username = email.split('@')[0]
                else:
                    base_username = (
                        f"{first_name}.{last_name}".strip('.').lower()
                        or f"student{roll_number or i}"
                    )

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
                        Student.objects.create(
                            user=user,
                            campus=campus,
                            grade_level=1,
                            roll_number=roll_number,
                            date_of_birth=dob,
                        )
                    created += 1
                except IntegrityError:
                    errors.append(
                        f'Row {i} ({first_name} {last_name}): '
                        f'duplicate roll number or constraint error.'
                    )
                except Exception as exc:
                    errors.append(f'Row {i}: {exc}')

        except Exception as exc:
            messages.error(request, f'CSV parse error: {exc}')
            return redirect('student_bulk_upload')

        if created:
            messages.success(
                request,
                f'{created} student(s) imported successfully into {campus.name}.'
            )
        if errors:
            messages.warning(request, f'{len(errors)} row(s) skipped:')
            for err in errors[:10]:
                messages.warning(request, err)
            if len(errors) > 10:
                messages.warning(
                    request,
                    f'... and {len(errors) - 10} more errors.'
                )

        if created:
            return redirect('student_list')
        else:
            return redirect('student_bulk_upload')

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
    for s in get_scoped_students(request.user).select_related('user', 'campus'):
        writer.writerow([
            s.pk, s.user.first_name, s.user.last_name, s.user.email, s.guardian_phone,
            s.roll_number, s.campus.name if s.campus_id else '',
            s.enrolled_at, s.user.is_active,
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
