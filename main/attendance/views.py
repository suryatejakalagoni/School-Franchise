from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.db.models import Count

# from authentication.utils import get_scoped_attendance  # removed in Phase 2 — Phase 3 will rewrite this view


@login_required
def attendance_dashboard(request):
    qs = get_scoped_attendance(request.user)
    total = qs.count()
    present = qs.filter(status='PRESENT').count()
    absent = qs.filter(status='ABSENT').count()
    late = qs.filter(status='LATE').count()
    rate = round((present / total * 100), 1) if total else 0
    recent = qs.select_related('student').order_by('-date')[:20]
    return render(request, 'attendance/attendance_dashboard.html', {
        'total': total,
        'present': present,
        'absent': absent,
        'late': late,
        'rate': rate,
        'recent': recent,
    })


@login_required
def attendance_report(request):
    by_day = (
        get_scoped_attendance(request.user)
        .values('date')
        .annotate(count=Count('id'))
        .order_by('-date')[:30]
    )
    return render(request, 'attendance/attendance_report.html', {'by_day': by_day})
