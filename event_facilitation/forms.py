from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User, Group
from django.core.exceptions import ValidationError
from django.utils import timezone  # Add this import for timezone.now()
from .models import Event, Registration, Feedback, Notification, RATING_CHOICES  # Import RATING_CHOICES if defined in models

class EventForm(forms.ModelForm):
    """
    Form for event creation/proposal.
    PDF: Teacher - Propose events; Admin - Create/approve (form for basics).
    Excludes: status, admin_notes, approved_by (Admin sets); includes logistics for allocation.
    Validation: Future date, valid groups.
    """
    class Meta:
        model = Event
        fields = [
            'name', 'event_type', 'department', 'date', 'time', 'duration',
            'venue', 'coordinators', 'participant_groups', 'registration_required', 'resources_needed'
        ]
        widgets = {
            'date': forms.DateInput(attrs={'type': 'date', 'min': timezone.now().date()}),
            'time': forms.TimeInput(attrs={'type': 'time'}),
            'duration': forms.TimeInput(attrs={'type': 'time', 'step': '3600'}),  # Hour steps
            'participant_groups': forms.TextInput(attrs={'placeholder': 'e.g., students,teachers'}),
            'coordinators': forms.CheckboxSelectMultiple,  # Multi-select for teachers
            'resources_needed': forms.CheckboxSelectMultiple,
        }
        labels = {
            'name': 'Event Name',
            'event_type': 'Event Type',
            'department': 'Organizing Department',
            'date': 'Event Date',
            'time': 'Start Time',
            'duration': 'Duration',
            'venue': 'Venue',
            'coordinators': 'Coordinators (Teachers)',
            'participant_groups': 'Participant Groups',
            'registration_required': 'Registration Required?',
            'resources_needed': 'Resources Needed',
        }

    def clean_date(self):
        date = self.cleaned_data['date']
        if date < timezone.now().date():
            raise ValidationError("Event date must be in the future.")
        return date

    def clean_participant_groups(self):
        groups = self.cleaned_data['participant_groups']
        if groups:
            valid_groups = {'students', 'teachers', 'parents'}
            group_list = [g.strip().lower() for g in groups.split(',')]
            invalid = set(group_list) - valid_groups
            if invalid:
                raise ValidationError(f"Invalid groups: {', '.join(invalid)}. Use: students, teachers, parents.")
        return groups

class RegistrationForm(forms.ModelForm):
    """
    Form for student registration (minimal; extend for notes/extra info).
    PDF: Student - Register/unregister; Registration requirements.
    """
    class Meta:
        model = Registration
        fields = []  # View creates; add 'notes' if needed
        # If adding fields: widgets for user-friendly input

    def __init__(self, *args, **kwargs):
        self.event = kwargs.pop('event', None)
        super().__init__(*args, **kwargs)

    def clean(self):
        cleaned_data = super().clean()
        if self.event and self.event.registration_required:
            # Eligibility check (move to view if complex)
            allowed = self.event.get_participant_groups_list()
            if 'students' not in [g.lower() for g in allowed]:
                raise ValidationError("You are not eligible for this event.")
        return cleaned_data

class FeedbackForm(forms.ModelForm):
    """
    Form for feedback submission.
    PDF: Student/Parent - Submit feedback; Feedback collection.
    Validation: Rating 1-5; comments optional.
    """
    class Meta:
        model = Feedback
        fields = ['rating', 'comments']
        widgets = {
            'rating': forms.RadioSelect(choices=RATING_CHOICES),  # 1-5 radio buttons
            'comments': forms.Textarea(attrs={'rows': 4, 'placeholder': 'Share your thoughts...'}),
        }
        labels = {
            'rating': 'Rating (1-5)',
            'comments': 'Comments',
        }

    def clean_rating(self):
        rating = self.cleaned_data['rating']
        if not 1 <= rating <= 5:
            raise ValidationError("Rating must be between 1 and 5.")
        return rating

class NotificationForm(forms.ModelForm):
    """
    Optional: For custom notifications (e.g., Parents send success feedback).
    PDF: Automated notifications; Parent - Event success feedback.
    """
    class Meta:
        model = Notification
        fields = ['message']
        widgets = {
            'message': forms.Textarea(attrs={'rows': 3, 'placeholder': 'Custom alert message...'}),
        }
        labels = {'message': 'Alert Message'}

# Bonus: User Registration Form (for Students/Teachers/Parents signup)
class CustomUserCreationForm(UserCreationForm):
    """
    Extend for role assignment during signup.
    PDF: User roles (Student/Teacher/Parent).
    """
    role = forms.ChoiceField(choices=[('Student', 'Student'), ('Teacher', 'Teacher'), ('Parent', 'Parent')])

    class Meta:
        model = User
        fields = ('username', 'email', 'password1', 'password2', 'role')

    def save(self, commit=True):
        user = super().save(commit=False)
        if commit:
            user.save()
            role_group, _ = Group.objects.get_or_create(name=self.cleaned_data['role'])
            user.groups.add(role_group)
        return user