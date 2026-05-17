from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse
from django.contrib.auth.models import User
from django.db.models import Sum, Count
from .models import BehaviorPoint, ResourceLibraryItem, LessonPlan, ParentMessage


def teacher_required(view_func):
    """Only staff (teachers) may use teacher tools; block admins and students."""
    from functools import wraps
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect('login')
        if request.user.is_superuser:
            return redirect('dashboard')
        if not request.user.is_staff:
            return redirect('student_portal')
        return view_func(request, *args, **kwargs)
    return wrapper


# ─── Behavioral Points ─────────────────────────────────────────────────────

@login_required
@teacher_required
def behavior_tracker(request):
    students = User.objects.filter(is_staff=False, is_superuser=False)

    # Leaderboard: aggregate points per student
    from django.db.models import Sum
    leaderboard = []
    for student in students:
        total = BehaviorPoint.objects.filter(student=student).aggregate(
            total=Sum('points')
        )['total'] or 0
        leaderboard.append({
            'student': student,
            'total_points': total,
            'recent': BehaviorPoint.objects.filter(student=student).order_by('-timestamp')[:3]
        })
    leaderboard.sort(key=lambda x: x['total_points'], reverse=True)

    recent_logs = BehaviorPoint.objects.filter(teacher=request.user).order_by('-timestamp')[:20]

    context = {
        'leaderboard': leaderboard,
        'recent_logs': recent_logs,
        'students': students,
        'categories': BehaviorPoint._meta.get_field('category').choices,
    }
    return render(request, 'teacher_tools/behavior_tracker.html', context)


@login_required
@teacher_required
def award_points(request, student_id):
    student = get_object_or_404(User, id=student_id)
    if request.method == 'POST':
        action = request.POST.get('action', 'award')
        pts = int(request.POST.get('points', 5))
        if action == 'deduct':
            pts = -abs(pts)
        BehaviorPoint.objects.create(
            teacher=request.user,
            student=student,
            points=pts,
            action=action,
            reason=request.POST.get('reason', ''),
            category=request.POST.get('category', 'other'),
        )
        messages.success(request, f"{'Awarded' if pts > 0 else 'Deducted'} {abs(pts)} pts for {student.get_full_name() or student.username}.")
    return redirect('behavior_tracker')


# ─── Resource Library ──────────────────────────────────────────────────────

@login_required
@teacher_required
def resource_library(request):
    resources = ResourceLibraryItem.objects.filter(teacher=request.user)
    subject_filter = request.GET.get('subject', '')
    if subject_filter:
        resources = resources.filter(subject__icontains=subject_filter)

    # Group by subject for display
    subjects = ResourceLibraryItem.objects.filter(teacher=request.user).values_list(
        'subject', flat=True
    ).distinct()

    context = {
        'resources': resources,
        'subjects': subjects,
        'current_subject': subject_filter,
        'resource_types': ResourceLibraryItem.RESOURCE_TYPE_CHOICES,
    }
    return render(request, 'teacher_tools/resource_library.html', context)


@login_required
@teacher_required
def resource_add(request):
    if request.method == 'POST':
        from authentication.models import Campus
        resource = ResourceLibraryItem(
            teacher=request.user,
            title=request.POST.get('title'),
            description=request.POST.get('description', ''),
            resource_type=request.POST.get('resource_type'),
            subject=request.POST.get('subject'),
            target_class=request.POST.get('target_class', ''),
            external_url=request.POST.get('external_url', '') or None,
            is_published='is_published' in request.POST,
        )
        if request.FILES.get('file'):
            resource.file = request.FILES['file']
        branch_id = request.POST.get('branch')
        if branch_id:
            resource.campus_id = branch_id
        resource.save()
        messages.success(request, f"Resource '{resource.title}' added to your library.")
        return redirect('resource_library')
    from authentication.models import Campus
    return render(request, 'teacher_tools/resource_add.html', {
        'resource_types': ResourceLibraryItem.RESOURCE_TYPE_CHOICES,
        'branches': Campus.objects.all(),
    })


@login_required
@teacher_required
def resource_delete(request, pk):
    resource = get_object_or_404(ResourceLibraryItem, pk=pk, teacher=request.user)
    if request.method == 'POST':
        resource.delete()
        messages.success(request, "Resource deleted.")
    return redirect('resource_library')


# ─── Lesson Planner ────────────────────────────────────────────────────────

@login_required
@teacher_required
def lesson_planner(request):
    plans = LessonPlan.objects.filter(teacher=request.user)
    import datetime
    today = datetime.date.today()
    total = plans.count()
    completed = plans.filter(status='completed').count()
    completion_pct = round((completed / total) * 100) if total > 0 else 0
    upcoming = plans.filter(date__gte=today).order_by('date')[:5]

    context = {
        'plans': plans,
        'completion_pct': completion_pct,
        'completed': completed,
        'total': total,
        'upcoming': upcoming,
        'today': today.isoformat(),
        'status_choices': LessonPlan.STATUS_CHOICES,
    }
    return render(request, 'teacher_tools/lesson_planner.html', context)


@login_required
@teacher_required
def lesson_add(request):
    if request.method == 'POST':
        from authentication.models import Campus
        plan = LessonPlan(
            teacher=request.user,
            title=request.POST.get('title'),
            subject=request.POST.get('subject'),
            description=request.POST.get('description', ''),
            date=request.POST.get('date'),
            duration_minutes=int(request.POST.get('duration_minutes', 45)),
            target_class=request.POST.get('target_class', ''),
            syllabus_topic=request.POST.get('syllabus_topic', ''),
            status='planned',
        )
        branch_id = request.POST.get('branch')
        if branch_id:
            plan.campus_id = branch_id
        plan.save()
        messages.success(request, f"Lesson '{plan.title}' planned for {plan.date}.")
        return redirect('lesson_planner')
    from authentication.models import Campus
    return render(request, 'teacher_tools/lesson_form.html', {'branches': Campus.objects.all()})


@login_required
@teacher_required
def lesson_update(request, pk):
    plan = get_object_or_404(LessonPlan, pk=pk, teacher=request.user)
    if request.method == 'POST':
        plan.status = request.POST.get('status', plan.status)
        plan.completion_note = request.POST.get('completion_note', '')
        plan.title = request.POST.get('title', plan.title)
        plan.save()
        messages.success(request, "Lesson plan updated.")
    return redirect('lesson_planner')


@login_required
@teacher_required
def lesson_delete(request, pk):
    plan = get_object_or_404(LessonPlan, pk=pk, teacher=request.user)
    if request.method == 'POST':
        plan.delete()
        messages.success(request, "Lesson plan removed.")
    return redirect('lesson_planner')


@login_required
@teacher_required
def lesson_events_api(request):
    """JSON feed for FullCalendar."""
    plans = LessonPlan.objects.filter(teacher=request.user)
    status_colors = {
        'planned': '#3b82f6',
        'in_progress': '#f59e0b',
        'completed': '#10b981',
        'skipped': '#ef4444',
    }
    events = []
    for p in plans:
        events.append({
            'id': p.pk,
            'title': f"{p.subject}: {p.title}",
            'start': p.date.isoformat(),
            'color': status_colors.get(p.status, '#3b82f6'),
            'extendedProps': {
                'status': p.status,
                'class': p.target_class,
                'duration': p.duration_minutes,
            }
        })
    return JsonResponse(events, safe=False)


# ─── Parent-Teacher Messages ───────────────────────────────────────────────

@login_required
@teacher_required
def parent_messages(request):
    msgs = ParentMessage.objects.filter(teacher=request.user)
    unread_count = msgs.filter(is_read=False).count()
    students = User.objects.filter(is_staff=False, is_superuser=False)
    context = {
        'messages_list': msgs,
        'unread_count': unread_count,
        'students': students,
    }
    return render(request, 'teacher_tools/parent_messages.html', context)


@login_required
@teacher_required
def send_message(request):
    if request.method == 'POST':
        student_id = request.POST.get('student_ref')
        msg = ParentMessage(
            teacher=request.user,
            parent_name=request.POST.get('parent_name'),
            parent_email=request.POST.get('parent_email'),
            subject=request.POST.get('subject'),
            body=request.POST.get('body'),
        )
        if student_id:
            msg.student_ref_id = student_id
        msg.save()
        messages.success(request, f"Message sent to {msg.parent_name}.")
        return redirect('parent_messages')
    students = User.objects.filter(is_staff=False, is_superuser=False)
    return render(request, 'teacher_tools/send_message.html', {'students': students})


@login_required
@teacher_required
def message_detail(request, pk):
    msg = get_object_or_404(ParentMessage, pk=pk, teacher=request.user)
    msg.is_read = True
    msg.save()
    return render(request, 'teacher_tools/message_detail.html', {'msg': msg})


@login_required
@teacher_required
def reply_message(request, pk):
    original = get_object_or_404(ParentMessage, pk=pk, teacher=request.user)
    if request.method == 'POST':
        reply = ParentMessage.objects.create(
            teacher=request.user,
            parent_name=original.parent_name,
            parent_email=original.parent_email,
            student_ref=original.student_ref,
            subject=f"Re: {original.subject}",
            body=request.POST.get('body'),
            reply_to=original,
        )
        messages.success(request, "Reply sent successfully.")
        return redirect('parent_messages')
    return render(request, 'teacher_tools/reply_message.html', {'original': original})
