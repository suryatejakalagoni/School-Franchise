from django.contrib import admin
from .models import BehaviorPoint, ResourceLibraryItem, LessonPlan, ParentMessage


@admin.register(BehaviorPoint)
class BehaviorPointAdmin(admin.ModelAdmin):
    list_display = ['teacher', 'student', 'points', 'action', 'category', 'timestamp']
    list_filter = ['action', 'category']


@admin.register(ResourceLibraryItem)
class ResourceLibraryItemAdmin(admin.ModelAdmin):
    list_display = ['title', 'teacher', 'subject', 'resource_type', 'is_published', 'created_at']
    list_filter = ['resource_type', 'is_published']


@admin.register(LessonPlan)
class LessonPlanAdmin(admin.ModelAdmin):
    list_display = ['title', 'teacher', 'subject', 'date', 'status', 'target_class']
    list_filter = ['status', 'subject']


@admin.register(ParentMessage)
class ParentMessageAdmin(admin.ModelAdmin):
    list_display = ['subject', 'teacher', 'parent_name', 'parent_email', 'is_read', 'sent_at']
    list_filter = ['is_read']
