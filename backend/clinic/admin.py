from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import User, Branch, Doctor, Patient


class Accounts(UserAdmin):
    add_fieldsets = UserAdmin.add_fieldsets + (
        ("MedLife", {"fields": ("email", "first_name", "role", "branch", "supabase_id")}),
    )
    list_display = ("username", "email", "role", "branch", "is_active")
    list_filter = ("branch", "role", "is_active")
    fieldsets = UserAdmin.fieldsets + (("MedLife", {"fields": ("role", "branch", "supabase_id")}),)


admin.site.register(User, Accounts)
admin.site.site_header = "MedLife administration"
admin.site.site_title = "MedLife"
admin.site.index_title = "Access and branch management"


@admin.register(Branch)
class BranchAdmin(admin.ModelAdmin):
    list_display = ("name", "address")
    search_fields = ("name", "address")


@admin.register(Doctor)
class DoctorAdmin(admin.ModelAdmin):
    list_display = ("name", "specialty", "supabase_id", "is_active", "account")
    list_filter = ("specialty", "is_active")
    search_fields = ("name",)


@admin.register(Patient)
class PatientAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "account")
    search_fields = ("name", "phone")


from .models import Audit


@admin.register(Audit)
class AuditAdmin(admin.ModelAdmin):
    list_display = ("created", "actor", "action", "target", "branch")
    list_filter = ("branch", "action")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


from django.utils import timezone
from .models import BookingEmail


@admin.register(BookingEmail)
class DeliveryAdmin(admin.ModelAdmin):
    list_display = ("id", "event", "status", "attempts", "created", "due", "sent", "error")
    list_filter = ("status", "event")
    fields = readonly_fields = list_display
    actions = ("retry_failed",)

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def lookup_allowed(self, lookup, value, request=None):
        return lookup in {"event", "status", "event__exact", "status__exact"}

    def has_retry_permission(self, request):
        return self.has_view_permission(request) and request.user.has_perm("clinic.retry_bookingemail")

    @admin.action(permissions=["retry"], description="Retry selected failed deliveries")
    def retry_failed(self, request, queryset):
        count = queryset.filter(status="failed").update(status="pending", due=timezone.now(), failures=0, error="")
        self.message_user(request, f"Queued {count} failed deliveries.")
