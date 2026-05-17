from django.contrib import admin
from .models import (
    UserProfile, Campus, Student, Staff,
    Attendance, Grade, FeeType, Payment,
    Broadcast, FranchiseListing, FranchiseOffer,
)

admin.site.register(UserProfile)
admin.site.register(Campus)
admin.site.register(Student)
admin.site.register(Staff)
admin.site.register(Attendance)
admin.site.register(Grade)
admin.site.register(FeeType)
admin.site.register(Payment)
admin.site.register(Broadcast)
admin.site.register(FranchiseListing)
admin.site.register(FranchiseOffer)
