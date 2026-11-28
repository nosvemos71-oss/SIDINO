from django.contrib import admin

from .models import Grade


@admin.register(Grade)
class GradeAdmin(admin.ModelAdmin):
    list_display = ("enrollment", "name", "value", "is_valid", "created_at")
    list_filter = ("is_valid",)
    search_fields = (
        "name",
        "enrollment__student__username",
        "enrollment__student__first_name",
        "enrollment__student__last_name",
    )
