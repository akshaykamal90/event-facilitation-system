from django.contrib import admin
from django.utils.html import format_html
from .models import Department, Venue, Resource, Event, Registration, Feedback, Notification

@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ['name']
    search_fields = ['name']
    list_filter = []

@admin.register(Venue)
class VenueAdmin(admin.ModelAdmin):
    list_display = ['name', 'capacity', 'is_available']
    list_filter = ['is_available']
    search_fields = ['name']
    list_editable = ['is_available']

@admin.register(Resource)
class ResourceAdmin(admin.ModelAdmin):
    list_display = ['name', 'quantity_available']
    search_fields = ['name']
    list_editable = ['quantity_available']
@admin.register(Event)
class EventAdmin(admin.ModelAdmin):
    """
    Enhanced admin for Events: Supports approval workflow, resource/venue allocation,
    and quick views for management review (e.g., participant counts, avg feedback).
    Maps to PDF: Admin features - Create/approve events, allocate venues/resources,
    view event calendar (list by date), review success (feedback aggregate).
    """
    list_display = [
        'name', 'event_type', 'department', 'date', 'status', 'created_by',
        'participant_count', 'avg_rating'
    ]
    list_filter = ['status', 'event_type', 'department', 'date', 'registration_required']
    search_fields = ['name', 'admin_notes', 'created_by__username']
    readonly_fields = ['created_at', 'updated_at']
    filter_horizontal = ['coordinators', 'resources_needed']
    date_hierarchy = 'date'

    fieldsets = (
        ('Event Basics', {
            'fields': ('name', 'event_type', 'department', 'date', 'time', 'duration')
        }),
        ('Logistics & Allocation', {
            'fields': ('venue', 'resources_needed', 'registration_required', 'participant_groups')
        }),
        ('People & Workflow', {
            'fields': ('coordinators', 'created_by', 'approved_by', 'status', 'admin_notes')
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )

    def participant_count(self, obj):
        """Quick stat: Number of registrations for success review."""
        return obj.registrations.count()
    participant_count.short_description = 'Registrations'

    def avg_rating(self, obj):
        """Avg feedback rating for management review."""
        feedbacks = obj.feedbacks.all()
        if feedbacks:
            avg = sum(f.rating for f in feedbacks) / feedbacks.count()
            return f"{avg:.1f}/5"
        return "N/A"
    avg_rating.short_description = 'Avg Feedback'

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        if not request.user.is_superuser and not request.user.groups.filter(name='Admin').exists():
            qs = qs.filter(status__in=['approved', 'completed'])
        return qs

@admin.register(Registration)
class RegistrationAdmin(admin.ModelAdmin):
    """
    For Teachers/Admins: Manage participant lists.
    Maps to PDF: Teacher - Manage participant lists; Student registration workflow.
    """
    list_display = ['participant', 'event', 'registered_at', 'is_confirmed']
    list_filter = ['event__status', 'is_confirmed', 'registered_at']
    search_fields = ['participant__username', 'event__name']
    list_editable = ['is_confirmed']
    readonly_fields = ['registered_at']

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        if request.user.groups.filter(name='Teacher').exists():
            # Teachers see only their coordinated events
            qs = qs.filter(event__coordinators=request.user)
        return qs

@admin.register(Feedback)
class FeedbackAdmin(admin.ModelAdmin):
    """
    For Management/Admin: Review event success via feedback.
    Maps to PDF: Student/Parent - Submit feedback; Management review success.
    """
    list_display = ['user', 'event', 'rating', 'submitted_at']
    list_filter = ['event__status', 'rating', 'submitted_at']
    search_fields = ['user__username', 'event__name', 'comments']
    readonly_fields = ['submitted_at']
    date_hierarchy = 'submitted_at'

    fieldsets = (
        ('Feedback Details', {
            'fields': ('event', 'user', 'rating', 'comments')
        }),
        ('Timestamp', {
            'fields': ('submitted_at',),
            'classes': ('collapse',)
        }),
    )

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        if not request.user.groups.filter(name='Admin').exists():
            # Limit to user's feedbacks or public
            qs = qs.filter(event__status='completed')
        return qs

@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    """
    For all roles: Track notifications (in-app + email logs).
    Maps to PDF: Automated notifications; Parent/Student - Receive notifications.
    """
    list_display = ['user', 'event', 'message', 'is_read', 'sent_at']
    list_filter = ['is_read', 'sent_at', 'user__groups']
    search_fields = ['message', 'user__username']
    readonly_fields = ['sent_at']
    date_hierarchy = 'sent_at'
    actions = ['mark_as_read']  # Bulk action

    def mark_as_read(self, request, queryset):
        updated = queryset.update(is_read=True)
        self.message_user(request, f'{updated} notifications marked as read.')
    mark_as_read.short_description = 'Mark selected as read'

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        if request.user.is_authenticated:
            # Users see their own + if Admin, all
            if not request.user.groups.filter(name='Admin').exists():
                qs = qs.filter(user=request.user)
        return qs