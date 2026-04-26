from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, authenticate, logout
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.contrib.auth.models import User
from django.db import transaction
from django.db.models import Q

from .models import Broadcast, Campus, UserProfile
from .forms import CampusCreateForm, CampusEditForm
from .utils import (
    get_user_campuses,
    get_scoped_broadcasts,
    require_roles,
)


# ─── Public landing ──────────────────────────────────────────

def landing(request):
    if request.user.is_authenticated:
        return redirect('dashboard')
    from .models import Student, Staff
    ctx = {
        'total_campuses': Campus.objects.count(),
        'total_students': Student.objects.count(),
        'total_staff': Staff.objects.count(),
    }
    return render(request, 'landing.html', ctx)


# ─── Registration ────────────────────────────────────────────

def register_landing(request):
    if request.user.is_authenticated:
        return redirect('dashboard')
    return render(request, 'authentication/register_landing.html')


@transaction.atomic
def register_owner(request):
    if request.user.is_authenticated:
        return redirect('dashboard')
    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        email = request.POST.get('email', '').strip()
        password = request.POST.get('password', '')
        first_name = request.POST.get('first_name', '').strip()
        last_name = request.POST.get('last_name', '').strip()
        campus_name = request.POST.get('campus_name', '').strip()
        campus_city = request.POST.get('campus_city', '').strip()

        errors = []
        if not username:
            errors.append('Username is required.')
        elif User.objects.filter(username=username).exists():
            errors.append('Username already taken.')
        if not password or len(password) < 6:
            errors.append('Password must be at least 6 characters.')
        if not campus_name:
            errors.append('Campus name is required.')

        if errors:
            for e in errors:
                messages.error(request, e)
            return render(request, 'authentication/register_owner.html')

        user = User.objects.create_user(
            username=username,
            email=email,
            password=password,
            first_name=first_name,
            last_name=last_name,
        )
        profile, _ = UserProfile.objects.get_or_create(user=user)
        profile.role = 'OWNER'
        profile.save(update_fields=['role'])
        campus = Campus.objects.create(
            name=campus_name,
            city=campus_city,
            owner=profile,
        )

        login(request, user)
        messages.success(
            request,
            f"Welcome {first_name or username}! Your campus {campus.code} is live."
        )
        return redirect('dashboard')

    return render(request, 'authentication/register_owner.html')


# ─── Login / logout ──────────────────────────────────────────

def login_view(request):
    if request.method == 'POST':
        uname = request.POST.get('username', '')
        pword = request.POST.get('password', '')
        user = authenticate(request, username=uname, password=pword)
        if user is not None:
            login(request, user)
            return redirect('dashboard')
        messages.error(request, 'Invalid username or password.')
    return render(request, 'authentication/login.html')


def logout_view(request):
    logout(request)
    messages.info(request, 'You have been signed out.')
    return redirect('login')


# ─── Dashboard dispatcher ────────────────────────────────────

@login_required
def dashboard(request):
    try:
        profile = request.user.profile
    except UserProfile.DoesNotExist:
        return redirect('login')

    role = profile.role
    if role == 'SUPERADMIN' or request.user.is_superuser:
        return redirect('admin_dashboard')
    if role == 'OWNER':
        return redirect('owner_dashboard')
    if role == 'STAFF':
        return redirect('teacher_dashboard')
    if role == 'STUDENT':
        return redirect('student_dashboard')
    return redirect('login')


@login_required
@require_roles('SUPERADMIN')
def admin_dashboard(request):
    from .models import Student, Staff
    from marketplace.models import FranchiseListing
    ctx = {
        'total_campuses': Campus.objects.count(),
        'total_students': Student.objects.count(),
        'total_staff': Staff.objects.count(),
        'total_owners': UserProfile.objects.filter(role='OWNER').count(),
        'active_listings': FranchiseListing.objects.filter(status='OPEN').count(),
        'recent_campuses': Campus.objects.select_related('owner__user').order_by('-created_at')[:10],
        'broadcasts': get_scoped_broadcasts(request.user).order_by('-created_at')[:5],
    }
    return render(request, 'authentication/admin_dashboard.html', ctx)


@login_required
@require_roles('OWNER')
def owner_dashboard(request):
    from .models import Student, Staff
    from fees.models import Payment
    from marketplace.models import FranchiseListing, FranchiseOffer

    profile = request.user.profile
    campuses = get_user_campuses(request.user)
    students_qs = Student.objects.filter(campus__in=campuses)
    staff_qs = Staff.objects.filter(campus__in=campuses)
    pending_payments = Payment.objects.filter(
        campus__in=campuses, status='PENDING'
    ).count()
    my_listings = FranchiseListing.objects.filter(seller=profile)
    received_offers = FranchiseOffer.objects.filter(
        listing__seller=profile, status='PENDING'
    ).count()

    ctx = {
        'profile': profile,
        'campuses': campuses,
        'total_students': students_qs.count(),
        'total_staff': staff_qs.count(),
        'pending_payments': pending_payments,
        'my_listings': my_listings,
        'received_offers': received_offers,
        'broadcasts': get_scoped_broadcasts(request.user).order_by('-created_at')[:5],
    }
    return render(request, 'authentication/owner_dashboard.html', ctx)


# ─── Broadcasts ──────────────────────────────────────────────

@login_required
def broadcast_alerts(request):
    profile = request.user.profile
    role = profile.role

    if request.method == 'POST':
        action = request.POST.get('action')

        if action == 'delete_all':
            get_scoped_broadcasts(request.user, include_system_wide=False)\
                .filter(author=request.user, is_draft=False).delete()
            messages.success(request, 'Broadcast history cleared.')
            return redirect('broadcast')

        if action == 'delete_single':
            broadcast_id = request.POST.get('broadcast_id')
            Broadcast.objects.filter(id=broadcast_id, author=request.user).delete()
            return redirect('broadcast')

        title = request.POST.get('title', '').strip()
        message_body = request.POST.get('message', '').strip()
        if title and message_body:
            campus_for_broadcast = None
            scope = request.POST.get('scope', 'specific')

            if role == 'STAFF':
                try:
                    campus_for_broadcast = request.user.staff_record.campus
                except Exception:
                    campus_for_broadcast = None
            elif scope == 'all' and (role == 'SUPERADMIN' or request.user.is_superuser):
                campus_for_broadcast = None  # system-wide broadcast
            else:
                campus_id = request.POST.get('campus')
                if campus_id:
                    campus_for_broadcast = get_user_campuses(request.user).filter(
                        pk=campus_id
                    ).first()
                if campus_for_broadcast is None:
                    messages.error(request, 'Please select a target campus or choose "All Campuses".')
                    return redirect('broadcast')
            Broadcast.objects.create(
                title=title,
                audience=request.POST.get('target', 'All'),
                body=message_body,
                author=request.user.profile,
                is_draft=(action == 'save_draft'),
                campus=campus_for_broadcast,
            )
            messages.success(
                request,
                'Draft saved.' if action == 'save_draft' else 'Broadcast sent.'
            )
            return redirect('broadcast')

    history = get_scoped_broadcasts(request.user).filter(
        is_draft=False
    ).order_by('-created_at')
    drafts = Broadcast.objects.filter(
        author=request.user.profile, is_draft=True
    ).order_by('-created_at')
    return render(request, 'authentication/broadcast.html', {
        'history': history,
        'drafts': drafts,
        'campuses': get_user_campuses(request.user),
    })


# ─── Profile ─────────────────────────────────────────────────

@login_required
def profile(request):
    return render(request, 'authentication/profile.html', {'user': request.user})


# ─── User management ─────────────────────────────────────────

@login_required
@require_roles('OWNER', 'SUPERADMIN')
def admin_create_user(request):
    profile = request.user.profile
    if profile.role == 'SUPERADMIN' or request.user.is_superuser:
        campuses = Campus.objects.all()
    else:
        campuses = Campus.objects.filter(owner=profile)

    if request.method == 'POST':
        from .models import Student, Staff
        username = request.POST.get('username', '').strip()
        first_name = request.POST.get('first_name', '').strip()
        last_name = request.POST.get('last_name', '').strip()
        email = request.POST.get('email', '').strip()
        password = request.POST.get('password', '')
        role = request.POST.get('role', '')
        campus_id = request.POST.get('campus', '')

        errors = []
        if not username:
            errors.append('Username is required.')
        elif User.objects.filter(username=username).exists():
            errors.append('Username already taken.')
        if not password or len(password) < 6:
            errors.append('Password must be at least 6 characters.')
        if role not in ('STUDENT', 'STAFF'):
            errors.append('Role must be STUDENT or STAFF.')

        campus = None
        if campus_id:
            campus = campuses.filter(pk=campus_id).first()
            if campus is None:
                errors.append('Invalid campus.')
        else:
            errors.append('Campus is required.')

        grade_level = None
        roll_number = ''
        designation = ''
        section = request.POST.get('section', 'A').strip() or 'A'

        if role == 'STUDENT':
            grade_level_raw = request.POST.get('grade_level', '').strip()
            roll_number = request.POST.get('roll_number', '').strip()
            if not grade_level_raw:
                errors.append('Grade level is required for students.')
            else:
                try:
                    grade_level = int(grade_level_raw)
                    if not (1 <= grade_level <= 12):
                        errors.append('Grade level must be between 1 and 12.')
                except ValueError:
                    errors.append('Grade level must be a number.')
            if not roll_number:
                errors.append('Roll number is required for students.')
            elif campus and Student.objects.filter(campus=campus, roll_number=roll_number).exists():
                errors.append('This roll number is already used in that campus.')
        elif role == 'STAFF':
            designation = request.POST.get('designation', '').strip()
            if not designation:
                errors.append('Designation is required for staff.')

        if errors:
            for e in errors:
                messages.error(request, e)
            return render(request, 'authentication/admin_create_user.html', {
                'campuses': campuses,
            })

        with transaction.atomic():
            user = User.objects.create_user(
                username=username,
                email=email,
                password=password,
                first_name=first_name,
                last_name=last_name,
            )
            up, _ = UserProfile.objects.get_or_create(user=user)
            up.role = role
            up.save()

            if role == 'STUDENT':
                Student.objects.create(
                    user=user,
                    campus=campus,
                    grade_level=grade_level,
                    section=section,
                    roll_number=roll_number,
                )
            elif role == 'STAFF':
                Staff.objects.create(
                    user=user,
                    campus=campus,
                    designation=designation,
                )

        messages.success(
            request,
            f'User @{username} ({role}) created successfully.'
        )
        return redirect('admin_create_user')

    return render(request, 'authentication/admin_create_user.html', {
        'campuses': campuses,
    })


@login_required
@require_roles('OWNER', 'SUPERADMIN')
def campus_list(request):
    from django.db.models import Count
    profile = request.user.profile
    if profile.role == 'SUPERADMIN' or request.user.is_superuser:
        campuses = Campus.objects.all()
    else:
        campuses = get_user_campuses(request.user)
    campuses = campuses.annotate(
        student_count=Count('students', distinct=True),
        staff_count=Count('staff', distinct=True),
    ).select_related('owner__user').order_by('name')

    q = request.GET.get('q', '').strip()
    if q:
        campuses = campuses.filter(
            Q(name__icontains=q) |
            Q(address__icontains=q) |
            Q(owner__user__first_name__icontains=q) |
            Q(owner__user__last_name__icontains=q) |
            Q(owner__user__email__icontains=q)
        )

    return render(request, 'authentication/campus_list.html', {
        'campuses': campuses,
        'q': q,
    })


@login_required
@require_roles('OWNER', 'SUPERADMIN')
def campus_create(request):
    if request.method == 'POST':
        form = CampusCreateForm(request.POST, user=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, 'Campus created successfully.')
            return redirect('campus_list')
    else:
        form = CampusCreateForm(user=request.user)
    return render(request, 'authentication/campus_create.html', {'form': form})


@login_required
@require_roles('OWNER', 'SUPERADMIN')
def campus_detail(request, pk):
    scoped_pks = get_user_campuses(request.user).values_list('pk', flat=True)
    campus = get_object_or_404(Campus, pk=pk, pk__in=scoped_pks)
    return render(request, 'authentication/campus_detail.html', {
        'campus': campus,
        'student_count': campus.students.count(),
        'staff_count': campus.staff.count(),
        'fee_type_count': campus.fee_types.count(),
        'broadcast_count': campus.broadcasts.count(),
    })


@login_required
@require_roles('OWNER', 'SUPERADMIN')
def campus_edit(request, pk):
    scoped_pks = get_user_campuses(request.user).values_list('pk', flat=True)
    campus = get_object_or_404(Campus, pk=pk, pk__in=scoped_pks)
    if request.method == 'POST':
        form = CampusEditForm(request.POST, instance=campus, user=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, 'Campus updated successfully.')
            return redirect('campus_detail', pk=campus.pk)
    else:
        form = CampusEditForm(instance=campus, user=request.user)
    return render(request, 'authentication/campus_edit.html', {
        'form': form,
        'campus': campus,
    })


@login_required
@require_roles('OWNER', 'SUPERADMIN')
def campus_delete(request, pk):
    scoped_pks = get_user_campuses(request.user).values_list('pk', flat=True)
    campus = get_object_or_404(Campus, pk=pk, pk__in=scoped_pks)

    if request.method == 'POST':
        campus.delete()
        messages.success(request, f'Campus "{campus.name}" deleted.')
        return redirect('campus_list')

    return render(request, 'authentication/campus_confirm_delete.html', {
        'campus': campus,
        'student_count':          campus.students.count(),
        'staff_count':            campus.staff.count(),
        'attendance_count':       campus.attendance_records.count(),
        'grade_count':            campus.grades.count(),
        'fee_type_count':         campus.fee_types.count(),
        'payment_count':          campus.payments.count(),
        'broadcast_count':        campus.broadcasts.count(),
        'behaviorpoint_count':    campus.behaviorpoint_set.count(),
        'resource_count':         campus.resourcelibraryitem_set.count(),
        'lessonplan_count':       campus.lessonplan_set.count(),
    })


@require_roles('OWNER', 'SUPERADMIN')
def manage_users(request):
    campuses = get_user_campuses(request.user)
    selected_campus_id = request.GET.get('campus_id')

    # Three manageable roles. SUPERADMIN never appears here.
    profiles = UserProfile.objects.filter(
        role__in=['OWNER', 'STAFF', 'STUDENT']
    ).select_related('user').prefetch_related(
        'user__staff_record__campus',
        'user__student_record__campus',
        'owned_campuses',
    ).distinct()

    # Scope to caller's campuses: staff in caller's campuses,
    # students in caller's campuses, or owners of caller's campuses.
    profiles = profiles.filter(
        Q(user__staff_record__campus__in=campuses) |
        Q(user__student_record__campus__in=campuses) |
        Q(owned_campuses__in=campuses)
    ).distinct()

    if selected_campus_id:
        profiles = profiles.filter(
            Q(user__staff_record__campus_id=selected_campus_id) |
            Q(user__student_record__campus_id=selected_campus_id) |
            Q(owned_campuses__id=selected_campus_id)
        ).distinct()

    return render(request, 'authentication/manage_users.html', {
        'users': profiles,
        'campuses': campuses,
        'selected_campus_id': selected_campus_id,
    })


def _can_edit_target(acting_user, target_user):
    if acting_user.is_superuser:
        return True
    try:
        acting_profile = acting_user.profile
    except UserProfile.DoesNotExist:
        return False
    if acting_profile.role != 'OWNER':
        return False
    try:
        target_campus = target_user.profile.campus
    except UserProfile.DoesNotExist:
        return False
    if target_campus is None:
        return False
    return get_user_campuses(acting_user).filter(pk=target_campus.pk).exists()


@login_required
@require_roles('OWNER', 'SUPERADMIN')
def edit_user(request, user_id):
    target_user = get_object_or_404(User, id=user_id)
    if not _can_edit_target(request.user, target_user):
        messages.error(request, 'Permission denied.')
        return redirect('manage_users')
    campuses = get_user_campuses(request.user)
    if request.method == 'POST':
        target_user.first_name = request.POST.get('first_name', '')
        target_user.last_name = request.POST.get('last_name', '')
        target_user.email = request.POST.get('email', '')
        campus_id = request.POST.get('campus_id')
        if campus_id and campuses.filter(pk=campus_id).exists():
            target_user.profile.campus_id = campus_id
            target_user.profile.save(update_fields=['campus'])
        role = request.POST.get('role')
        if role in ('STAFF', 'STUDENT') and target_user != request.user:
            target_user.profile.role = role
            target_user.profile.save(update_fields=['role'])
        target_user.save()
        messages.success(request, f"User {target_user.username} updated.")
        return redirect('manage_users')
    return render(request, 'authentication/edit_user.html', {
        'target_user': target_user,
        'campuses': campuses,
    })


@login_required
@require_roles('OWNER', 'SUPERADMIN')
def delete_user(request, user_id):
    target_user = get_object_or_404(User, id=user_id)
    if not _can_edit_target(request.user, target_user):
        messages.error(request, 'Permission denied.')
        return redirect('manage_users')
    if request.method == 'POST':
        if target_user == request.user:
            messages.error(request, "You cannot delete your own account.")
        else:
            target_user.delete()
            messages.success(request, f"User {target_user.username} deleted.")
    return redirect('manage_users')
