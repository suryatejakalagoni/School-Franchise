import csv
from django.shortcuts import render, redirect
from django.http import HttpResponse
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Sum, Q

from .models import Payment
from authentication.utils import get_user_campuses


@login_required
def fee_dashboard(request):
    campuses = get_user_campuses(request.user)
    payments = Payment.objects.filter(campus__in=campuses).select_related(
        'student', 'student__user', 'fee_type', 'campus'
    )

    q = request.GET.get('q', '').strip()
    if q:
        payments = payments.filter(
            Q(student__user__first_name__icontains=q) |
            Q(student__user__last_name__icontains=q) |
            Q(student__user__email__icontains=q) |
            Q(student__roll_number__icontains=q) |
            Q(fee_type__name__icontains=q) |
            Q(status__icontains=q) |
            Q(campus__name__icontains=q)
        )

    total_expected = payments.aggregate(Sum('amount_paid'))['amount_paid__sum'] or 0
    collected = payments.filter(status='PAID').aggregate(
        Sum('amount_paid')
    )['amount_paid__sum'] or 0
    pending = payments.filter(status='PENDING').aggregate(
        Sum('amount_paid')
    )['amount_paid__sum'] or 0
    partial = payments.filter(status='PARTIAL').aggregate(
        Sum('amount_paid')
    )['amount_paid__sum'] or 0

    return render(request, 'fees/fee_dashboard.html', {
        'payments': payments.order_by('-paid_on'),
        'total_expected': total_expected,
        'collected': collected,
        'pending': pending,
        'partial': partial,
        'q': q,
    })


@login_required
def record_payment(request):
    from decimal import Decimal, InvalidOperation
    from django.db import transaction
    from authentication.models import Student, Payment as _Payment, FeeType as _FeeType

    profile = request.user.profile
    role = profile.role
    if role not in ('SUPERADMIN', 'OWNER') and not request.user.is_superuser:
        messages.error(request, 'You do not have permission to record payments.')
        return redirect('dashboard')

    campuses = get_user_campuses(request.user)
    students = (
        Student.objects
        .filter(campus__in=campuses)
        .select_related('user', 'campus')
        .order_by('campus__name', 'user__last_name')
    )
    fee_types = (
        _FeeType.objects
        .filter(campus__in=campuses)
        .select_related('campus')
        .order_by('campus__name', 'name')
    )

    if request.method == 'POST':
        from datetime import date as _date
        from django.utils.dateparse import parse_date

        student_id  = request.POST.get('student_id', '').strip()
        fee_type_id = request.POST.get('fee_type_id', '').strip()
        amount_raw  = request.POST.get('amount_paid', '').strip()
        paid_on_raw = request.POST.get('paid_on', '').strip()
        status      = request.POST.get('status', '').strip()

        def _fail(msg):
            messages.error(request, msg)
            return render(request, 'fees/record_payment.html', {
                'students': students,
                'fee_types': fee_types,
                'post': request.POST,
            })

        if paid_on_raw:
            paid_on = parse_date(paid_on_raw)
            if paid_on is None:
                return _fail('Invalid date format for "Paid On". Use YYYY-MM-DD.')
        else:
            paid_on = _date.today()

        student = students.filter(pk=student_id).first()
        if not student:
            return _fail('Invalid student selection.')

        if fee_type_id == '__OTHER__':
            new_name = request.POST.get('new_fee_type_name', '').strip()
            new_amount_raw = request.POST.get('new_fee_type_amount', '').strip()

            if not new_name:
                return _fail('New fee type name is required.')
            try:
                new_amount = Decimal(new_amount_raw)
                if new_amount <= 0:
                    raise ValueError
            except (InvalidOperation, ValueError):
                return _fail('New fee type amount must be a positive number.')

            from datetime import date, timedelta
            fee_type, _ = _FeeType.objects.get_or_create(
                campus=student.campus,
                name=new_name,
                defaults={
                    'amount': new_amount,
                    'due_date': date.today() + timedelta(days=30),
                }
            )
        else:
            fee_type = fee_types.filter(pk=fee_type_id, campus=student.campus).first()
            if not fee_type:
                return _fail('Fee type is invalid or does not belong to the student\'s campus.')

        try:
            amount_paid = Decimal(amount_raw)
            if amount_paid <= 0:
                raise ValueError
        except (InvalidOperation, ValueError):
            return _fail('Amount paid must be a positive number.')

        if status not in ('PAID', 'PENDING', 'PARTIAL'):
            return _fail('Invalid payment status.')

        with transaction.atomic():
            _Payment.objects.create(
                student=student,
                fee_type=fee_type,
                campus=student.campus,
                amount_paid=amount_paid,
                paid_on=paid_on,
                status=status,
            )

        messages.success(
            request,
            f'Payment of ₹{amount_paid} recorded for '
            f'{student.user.get_full_name() or student.user.username}.'
        )
        return redirect('record_payment')

    return render(request, 'fees/record_payment.html', {
        'students': students,
        'fee_types': fee_types,
        'post': {},
    })


@login_required
def export_payments_csv(request):
    campuses = get_user_campuses(request.user)
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="payments.csv"'
    writer = csv.writer(response)
    writer.writerow([
        'Student', 'Fee Type', 'Amount', 'Status', 'Due Date',
        'Paid Date', 'Campus',
    ])
    payments = Payment.objects.filter(campus__in=campuses).select_related(
        'student', 'fee_type', 'campus'
    )
    for p in payments:
        writer.writerow([
            f'{p.student.user.first_name} {p.student.user.last_name}',
            p.fee_type.name, p.amount_paid, p.status,
            p.fee_type.due_date or '', p.paid_on or '', p.campus.name,
        ])
    return response
