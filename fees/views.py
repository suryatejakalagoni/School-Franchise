import csv
from django.shortcuts import render
from django.http import HttpResponse
from django.contrib.auth.decorators import login_required
from django.db.models import Sum

from .models import FeeType, Payment
from authentication.utils import get_user_campuses


@login_required
def fee_dashboard(request):
    campuses = get_user_campuses(request.user)
    payments = Payment.objects.filter(campus__in=campuses).select_related(
        'student', 'fee_type', 'campus'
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
            f'{p.student.first_name} {p.student.last_name}',
            p.fee_type.name, p.amount, p.status,
            p.due_date, p.paid_date or '', p.campus.name,
        ])
    return response
