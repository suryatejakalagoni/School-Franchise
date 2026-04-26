import re
from django.db import models
from django.contrib.auth.models import User


# ── Role constants ────────────────────────────────────────────────────────────

ROLE_SUPERADMIN = 'SUPERADMIN'
ROLE_OWNER = 'OWNER'
ROLE_STAFF = 'STAFF'
ROLE_STUDENT = 'STUDENT'
ROLE_CHOICES = [
    (ROLE_SUPERADMIN, 'Super Admin'),
    (ROLE_OWNER, 'Owner'),
    (ROLE_STAFF, 'Staff'),
    (ROLE_STUDENT, 'Student'),
]


class UserProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default=ROLE_STUDENT)
    phone = models.CharField(max_length=15, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.user.username} ({self.role})"


class Campus(models.Model):
    """
    A single physical school location. owner must be a UserProfile with role=OWNER.
    code is auto-generated on first save if blank: first 4 uppercase letters of name
    padded with X + 3-digit incrementing suffix ensuring uniqueness.
    """
    name = models.CharField(max_length=120)
    code = models.CharField(max_length=20, unique=True, blank=True)
    city = models.CharField(max_length=80)
    owner = models.ForeignKey(
        UserProfile,
        on_delete=models.CASCADE,
        related_name='owned_campuses',
    )
    previous_owner = models.ForeignKey(
        UserProfile,
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name='previously_owned_campuses',
    )
    address = models.TextField(blank=True)
    phone = models.CharField(max_length=15, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        if not self.code:
            prefix = re.sub(r'[^A-Z]', '', self.name.upper())[:4].ljust(4, 'X')
            n = 1
            while True:
                candidate = f"{prefix}-{n:03d}"
                qs = Campus.objects.filter(code=candidate)
                if self.pk:
                    qs = qs.exclude(pk=self.pk)
                if not qs.exists():
                    self.code = candidate
                    break
                n += 1
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.code} — {self.name}"


class Student(models.Model):
    user = models.OneToOneField(
        User, on_delete=models.CASCADE, related_name='student_record'
    )
    campus = models.ForeignKey(
        Campus, on_delete=models.CASCADE, related_name='students'
    )
    grade_level = models.IntegerField()
    section = models.CharField(max_length=5, default='A')
    roll_number = models.CharField(max_length=20)
    date_of_birth = models.DateField(null=True, blank=True)
    guardian_name = models.CharField(max_length=120, blank=True)
    guardian_phone = models.CharField(max_length=15, blank=True)
    mentor = models.ForeignKey(
        'Staff',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='mentees',
        help_text='Assigned teacher/mentor for this student',
    )
    enrolled_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('campus', 'roll_number')

    def __str__(self):
        return f"{self.roll_number} — {self.user.get_full_name() or self.user.username}"


class Staff(models.Model):
    user = models.OneToOneField(
        User, on_delete=models.CASCADE, related_name='staff_record'
    )
    campus = models.ForeignKey(
        Campus, on_delete=models.CASCADE, related_name='staff'
    )
    designation = models.CharField(max_length=80)
    subjects = models.CharField(max_length=200, blank=True)
    assigned_students = models.ManyToManyField(
        Student, blank=True, related_name='mentors'
    )
    joined_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.user.get_full_name() or self.user.username} ({self.designation})"


class Attendance(models.Model):
    student = models.ForeignKey(
        Student, on_delete=models.CASCADE, related_name='attendance_records'
    )
    staff = models.ForeignKey(
        Staff, on_delete=models.SET_NULL, related_name='marked_attendance', null=True
    )
    campus = models.ForeignKey(
        Campus, on_delete=models.CASCADE, related_name='attendance_records'
    )
    date = models.DateField()
    status = models.CharField(
        max_length=10,
        choices=[('PRESENT', 'Present'), ('ABSENT', 'Absent'), ('LATE', 'Late')],
    )
    note = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('student', 'date')


class Grade(models.Model):
    student = models.ForeignKey(
        Student, on_delete=models.CASCADE, related_name='grades'
    )
    staff = models.ForeignKey(
        Staff, on_delete=models.SET_NULL, related_name='graded', null=True
    )
    campus = models.ForeignKey(
        Campus, on_delete=models.CASCADE, related_name='grades'
    )
    subject = models.CharField(max_length=80)
    score = models.DecimalField(max_digits=5, decimal_places=2)
    grade_label = models.CharField(max_length=3, blank=True)
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('student', 'subject')

    def save(self, *args, **kwargs):
        s = float(self.score)
        if s >= 90:
            self.grade_label = 'A'
        elif s >= 80:
            self.grade_label = 'B'
        elif s >= 70:
            self.grade_label = 'C'
        elif s >= 60:
            self.grade_label = 'D'
        else:
            self.grade_label = 'F'
        super().save(*args, **kwargs)


class FeeType(models.Model):
    campus = models.ForeignKey(
        Campus, on_delete=models.CASCADE, related_name='fee_types'
    )
    name = models.CharField(max_length=80)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    due_date = models.DateField(null=True, blank=True)

    class Meta:
        unique_together = ('campus', 'name')

    def __str__(self):
        return f"{self.name} ({self.campus.code})"


class Payment(models.Model):
    student = models.ForeignKey(
        Student, on_delete=models.CASCADE, related_name='payments'
    )
    fee_type = models.ForeignKey(
        FeeType, on_delete=models.CASCADE, related_name='payments'
    )
    campus = models.ForeignKey(
        Campus, on_delete=models.CASCADE, related_name='payments'
    )
    amount_paid = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.CharField(
        max_length=10,
        choices=[('PAID', 'Paid'), ('PENDING', 'Pending'), ('PARTIAL', 'Partial')],
    )
    paid_on = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)


class Broadcast(models.Model):
    campus = models.ForeignKey(
        Campus,
        on_delete=models.CASCADE,
        related_name='broadcasts',
        null=True,
        blank=True,
    )
    author = models.ForeignKey(
        UserProfile, on_delete=models.CASCADE, related_name='broadcasts'
    )
    title = models.CharField(max_length=160)
    body = models.TextField()
    audience = models.CharField(
        max_length=20,
        choices=[
            ('ALL', 'All'),
            ('STAFF', 'Staff only'),
            ('STUDENTS', 'Students only'),
        ],
    )
    is_draft = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.title} → {self.campus.code}"


SEGMENT_CHOICES = [
    ('PRE_PRIMARY', 'Pre-Primary'),
    ('K12', 'K-12 School'),
    ('INTERNATIONAL', 'International Curriculum'),
    ('BUDGET', 'Budget / Low-Fee'),
    ('VOCATIONAL', 'Vocational / Skill'),
    ('RURAL', 'Rural / Community'),
    ('PREMIUM', 'Premium'),
    ('OTHER', 'Other'),
]


class FranchiseListing(models.Model):
    """
    Represents a whole franchise network available for acquisition.
    branch_count, total_students, total_staff are cached counts — call
    refresh_cached_counts() after setting campuses_included via M2M to keep
    them in sync. Ghost campuses have 0 students/staff; override manually
    after refresh if needed.
    """
    seller = models.ForeignKey(
        UserProfile, on_delete=models.CASCADE, related_name='listings'
    )
    LISTING_TYPE_CHOICES = [
        ('FOR_SALE', 'For Sale'),
        ('SEEKING_ACQUISITION', 'Seeking Acquisition'),
    ]
    listing_type = models.CharField(
        max_length=32,
        choices=LISTING_TYPE_CHOICES,
        default='FOR_SALE',
    )
    title = models.CharField(max_length=160)
    network_name = models.CharField(max_length=120)
    segment = models.CharField(max_length=40, choices=SEGMENT_CHOICES)
    campuses_included = models.ManyToManyField(Campus, related_name='in_listings')
    branch_count = models.IntegerField(default=0)
    total_students = models.IntegerField(default=0)
    total_staff = models.IntegerField(default=0)
    geography = models.CharField(max_length=120)
    asking_price_inr = models.DecimalField(max_digits=15, decimal_places=2)
    annual_revenue_inr = models.DecimalField(max_digits=15, decimal_places=2)
    ebitda_inr = models.DecimalField(
        max_digits=15, decimal_places=2, null=True, blank=True
    )
    founded_year = models.IntegerField()
    description = models.TextField()
    highlights = models.TextField(blank=True)
    status = models.CharField(
        max_length=15,
        choices=[
            ('OPEN', 'Open'),
            ('UNDER_OFFER', 'Under Offer'),
            ('CLOSED', 'Closed'),
        ],
        default='OPEN',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    def refresh_cached_counts(self):
        """Sync branch_count / total_students / total_staff from M2M + related counts.
        Call explicitly after .campuses_included.set(...) — M2M saves after instance save."""
        self.branch_count = self.campuses_included.count()
        self.total_students = sum(
            c.students.count() for c in self.campuses_included.all()
        )
        self.total_staff = sum(
            c.staff.count() for c in self.campuses_included.all()
        )
        self.save(update_fields=['branch_count', 'total_students', 'total_staff'])

    def __str__(self):
        return f"{self.network_name} ({self.branch_count} branches)"


class FranchiseOffer(models.Model):
    listing = models.ForeignKey(
        FranchiseListing, on_delete=models.CASCADE, related_name='offers'
    )
    buyer = models.ForeignKey(
        UserProfile, on_delete=models.CASCADE, related_name='offers_made'
    )
    offer_amount_inr = models.DecimalField(max_digits=15, decimal_places=2)
    message = models.TextField(blank=True)
    status = models.CharField(
        max_length=10,
        choices=[
            ('PENDING', 'Pending'),
            ('ACCEPTED', 'Accepted'),
            ('DECLINED', 'Declined'),
            ('WITHDRAWN', 'Withdrawn'),
        ],
        default='PENDING',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    responded_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"Offer #{self.pk} on {self.listing.network_name}"
