from django.db import models
from django.contrib.auth.models import User
from authentication.models import Campus


class BehaviorPoint(models.Model):
    """Tracks behavioral points awarded/deducted by teachers for students."""

    ACTION_CHOICES = [
        ('award', 'Points Awarded'),
        ('deduct', 'Points Deducted'),
    ]

    teacher = models.ForeignKey(User, on_delete=models.CASCADE, related_name='behavior_given')
    student = models.ForeignKey(User, on_delete=models.CASCADE, related_name='behavior_received')
    points = models.IntegerField(help_text="Positive = award, Negative = deduction")
    action = models.CharField(max_length=10, choices=ACTION_CHOICES)
    reason = models.CharField(max_length=255)
    category = models.CharField(max_length=50, choices=[
        ('participation', 'Class Participation'),
        ('discipline', 'Positive Discipline'),
        ('achievement', 'Academic Achievement'),
        ('teamwork', 'Teamwork & Collaboration'),
        ('attendance', 'Attendance Punctuality'),
        ('misconduct', 'Misconduct'),
        ('late_work', 'Late/Missing Work'),
        ('other', 'Other'),
    ], default='participation')
    campus = models.ForeignKey(Campus, on_delete=models.SET_NULL, null=True, blank=True)
    timestamp = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-timestamp']

    def __str__(self):
        return f"{self.action.upper()} {self.points}pts → {self.student.username} by {self.teacher.username}"


class ResourceLibraryItem(models.Model):
    """Study materials, PDFs, and video links uploaded by teachers."""

    RESOURCE_TYPE_CHOICES = [
        ('pdf', 'PDF Document'),
        ('video', 'Video Link'),
        ('link', 'External Link'),
        ('image', 'Image / Diagram'),
        ('presentation', 'Presentation'),
    ]

    teacher = models.ForeignKey(User, on_delete=models.CASCADE, related_name='resources')
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    resource_type = models.CharField(max_length=20, choices=RESOURCE_TYPE_CHOICES)
    file = models.FileField(upload_to='resource_library/', blank=True, null=True)
    external_url = models.URLField(blank=True, null=True)
    subject = models.CharField(max_length=100)
    campus = models.ForeignKey(Campus, on_delete=models.SET_NULL, null=True, blank=True,
                                help_text="Branch/Campus this resource is assigned to")
    target_class = models.CharField(max_length=50, blank=True, help_text="e.g. Grade 10A")
    is_published = models.BooleanField(default=True)
    download_count = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"[{self.resource_type.upper()}] {self.title} — {self.subject}"


class LessonPlan(models.Model):
    """Teacher lesson plan entries mapped to a calendar."""

    STATUS_CHOICES = [
        ('planned', 'Planned'),
        ('in_progress', 'In Progress'),
        ('completed', 'Completed'),
        ('skipped', 'Skipped / Rescheduled'),
    ]

    teacher = models.ForeignKey(User, on_delete=models.CASCADE, related_name='lesson_plans')
    title = models.CharField(max_length=200)
    subject = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    date = models.DateField()
    duration_minutes = models.PositiveIntegerField(default=45)
    campus = models.ForeignKey(Campus, on_delete=models.SET_NULL, null=True, blank=True)
    target_class = models.CharField(max_length=50, blank=True)
    status = models.CharField(max_length=15, choices=STATUS_CHOICES, default='planned')
    syllabus_topic = models.CharField(max_length=200, blank=True)
    completion_note = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['date']

    def __str__(self):
        return f"{self.subject}: {self.title} on {self.date} ({self.status})"


class ParentMessage(models.Model):
    """Secure 1-on-1 messaging between teachers and parents."""

    teacher = models.ForeignKey(User, on_delete=models.CASCADE, related_name='teacher_messages')
    parent_email = models.EmailField(help_text="Parent's contact email")
    parent_name = models.CharField(max_length=100)
    student_ref = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True,
                                     related_name='parent_thread', help_text="Student this message concerns")
    subject = models.CharField(max_length=200)
    body = models.TextField()
    is_read = models.BooleanField(default=False)
    reply_to = models.ForeignKey('self', on_delete=models.SET_NULL, null=True, blank=True,
                                  related_name='replies')
    sent_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-sent_at']

    def __str__(self):
        return f"MSG from {self.teacher.username} to {self.parent_name} | {self.subject}"
