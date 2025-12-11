from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone


# Department

class Department(models.Model):
    name = models.CharField(max_length=100, unique=True, help_text="e.g., Science Department")
   
    def __str__(self):
        return self.name

    class Meta:
        verbose_name_plural = "Departments"

# Venue

class Venue(models.Model):
    name = models.CharField(max_length=100, help_text="e.g., Main Hall")
    capacity = models.PositiveIntegerField(help_text="Max capacity")
    is_available = models.BooleanField(default=True, help_text="Available for booking?")
   
    def __str__(self):
        return self.name
   
    class Meta:
        verbose_name_plural = "Venues"

# Resource

class Resource(models.Model):
    name = models.CharField(max_length=100, help_text="e.g., Projector")
    quantity_available = models.PositiveIntegerField(default=1, help_text="Available quantity")
   
    def __str__(self):
        return self.name
   
    class Meta:
        verbose_name_plural = "Resources"


# Event

class Event(models.Model):
    EVENT_TYPES = [
        ('workshop', 'Workshop'),
        ('seminar', 'Seminar'),
        ('cultural_fest', 'Cultural Fest'),
        ('sports_event', 'Sports Event'),
        ('club_event', 'Club Event'),
        ('exam_related', 'Exam-Related Event'),
    ]
   
    EVENT_STATUS_CHOICES = [
        ("pending", "Pending Approval"),
        ("approved", "Approved"),
        ("rejected", "Rejected"),
        ("completed", "Completed"),
        ("cancelled", "Cancelled"),
    ]
   
    name = models.CharField(max_length=200, help_text="Event name")
    event_type = models.CharField(max_length=50, choices=EVENT_TYPES, help_text="Event type")
    department = models.ForeignKey(Department, on_delete=models.SET_NULL, null=True, blank=True,
                                   help_text="Organizing department")
    date = models.DateField(help_text="Event date")
    time = models.TimeField(help_text="Start time")
    duration = models.DurationField(help_text="Duration, e.g., 02:00:00")
    venue = models.ForeignKey(Venue, on_delete=models.SET_NULL, null=True, blank=True,
                              help_text="Allocated venue")
    coordinators = models.ManyToManyField(User,related_name='coordinated_events',blank=True,limit_choices_to={'groups__name': 'Teacher'},
                                          help_text="Coordinating teachers (filtered to Teacher group)")
    created_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name='created_events',
                                   help_text="Proposer (e.g., Teacher)")
    approved_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True,
                                    related_name='approved_events', help_text="Approver (Admin)")
    registration_required = models.BooleanField(default=False, help_text="Require registration?")
    resources_needed = models.ManyToManyField(Resource, blank=True, help_text="Needed resources")
    participant_groups = models.CharField(
        max_length=100, blank=True,
        help_text="Target groups (comma-separated, e.g., students,teachers,parents)"
    )  # Changed back for multiples; choices if single preferred
    status = models.CharField(max_length=20, choices=EVENT_STATUS_CHOICES, default="pending",
                              help_text="Current status")
    admin_notes = models.TextField(blank=True, help_text="Approval/rejection notes")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
   
    class Meta:
        ordering = ['date']
        verbose_name_plural = "Events"
   
    def __str__(self):
        return f"{self.name} ({self.date})"

    def get_participant_groups_list(self):
        """Helper: Split for checks (e.g., in registration views)."""
        if not self.participant_groups:
            return []
        return [g.strip() for g in self.participant_groups.split(',')]

# Registration

class Registration(models.Model):
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name='registrations')
    participant = models.ForeignKey(User, on_delete=models.CASCADE, related_name='event_registrations')
    registered_at = models.DateTimeField(default=timezone.now)
    is_confirmed = models.BooleanField(default=False, help_text="Confirmed by coordinator?")
   
    class Meta:
        unique_together = ('event', 'participant')
        verbose_name_plural = "Registrations"
   
    def __str__(self):
        return f"{self.participant.username} for {self.event.name}"

# Feedback

RATING_CHOICES = [(i, str(i)) for i in range(1, 6)]  # 1-5 stars, reusable

class Feedback(models.Model):
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name='feedbacks')
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='event_feedbacks')
    rating = models.PositiveSmallIntegerField(choices=RATING_CHOICES, help_text="1=Poor, 5=Excellent")
    comments = models.TextField(blank=True, help_text="Additional comments")
    submitted_at = models.DateTimeField(default=timezone.now)
   
    class Meta:
        unique_together = ('event', 'user')
        ordering = ['-submitted_at']
        verbose_name_plural = "Feedbacks"
   
    def __str__(self):
        return f"Feedback from {self.user.username} for {self.event.name}"


# Notification (New: For in-app alerts + email logging)

class Notification(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='notifications')
    event = models.ForeignKey(Event, on_delete=models.SET_NULL, null=True, blank=True,
                              help_text="Linked event, if applicable")
    message = models.CharField(max_length=255, help_text="e.g., 'Event approved: Join now!'")
    is_read = models.BooleanField(default=False)
    sent_at = models.DateTimeField(auto_now_add=True)
   
    class Meta:
        ordering = ['-sent_at']
        verbose_name_plural = "Notifications"
   
    def __str__(self):
        return f"To {self.user.username}: {self.message[:50]}..."  # Truncated for readability