from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.views.generic import ListView, CreateView, DetailView
from django.urls import reverse_lazy, reverse
from django.utils import timezone
from django.db.models import Avg
from django.contrib.auth.models import User, Group
from django.contrib.auth.views import LoginView
from django.contrib.auth.forms import UserCreationForm
from django.contrib import messages
from .models import Event, Registration, Feedback, Notification
from .forms import EventForm, FeedbackForm

def register(request):
    if request.method == "POST":
        form = UserCreationForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect('login')
    else:
        form = UserCreationForm()
    return render(request, "register.html", {"form": form})



def get_user_role(user):
    """Return user role for session-based auth."""
    if user.is_superuser or user.groups.filter(name='Admin').exists():
        return 'admin'
    if user.groups.filter(name='Teacher').exists():
        return 'teacher'
    if user.groups.filter(name='Parent').exists():
        return 'parent'
    if user.groups.filter(name='Student').exists():
        return 'student'
    return 'student'   # default fallback



class CustomLoginView(LoginView):
    template_name = 'registration/login.html'

    def form_valid(self, form):
        response = super().form_valid(form)  # logs user in normally
        role = get_user_role(self.request.user)

        self.request.session['role'] = role
        self.request.session['username'] = self.request.user.username

                # Redirect by role
        if role == 'admin':
            return redirect('/events/admin-dashboard/')
        elif role == 'teacher':
            return redirect('/events/')
        elif role == 'parent':
            try:
                return redirect(reverse('parent_dashboard'))
            except:
                return redirect('/events/')
        elif role == 'student':
            return redirect('/events/')

        return response



def is_admin(user):
    return bool(user.is_authenticated and (user.is_superuser or user.groups.filter(name='Admin').exists()))

def is_teacher(user):
    return bool(user.is_authenticated and user.groups.filter(name='Teacher').exists())

def is_student(user):
    return bool(user.is_authenticated and user.groups.filter(name='Student').exists())

def is_parent(user):
    return bool(user.is_authenticated and user.groups.filter(name='Parent').exists())

from django.contrib.auth import logout
from django.views import View

class CustomLogoutView(View):
    def get(self, request):
        # Completely destroy user session
        logout(request)
        request.session.flush()
        return redirect('/accounts/login/')





class EventListView(LoginRequiredMixin, ListView):
    model = Event
    template_name = 'event_facilitation/event_list.html'
    context_object_name = 'events'
    paginate_by = 10

    def get_queryset(self):
        user = self.request.user

        qs = Event.objects.select_related(
            'department', 'venue'
        ).prefetch_related(
            'coordinators', 'resources_needed'
        )

        if not is_admin(user):
            qs = qs.filter(status__in=['approved', 'completed'])

        qs = qs.order_by('date')
        events = list(qs)

        if is_teacher(user):
            for e in events:
                e.is_coordinator = e.coordinators.filter(id=user.id).exists()
        else:
            for e in events:
                e.is_coordinator = False

        return events

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['today'] = timezone.now().date()
        context['upcoming_events'] = [
            e for e in self.object_list if e.date >= timezone.now().date()
        ]
        context['overall_avg_rating'] = Event.objects.filter(
            feedbacks__isnull=False
        ).aggregate(
            Avg('feedbacks__rating')
        )['feedbacks__rating__avg'] or 0

        return context



class EventDetailView(LoginRequiredMixin, DetailView):
    model = Event
    template_name = 'event_facilitation/event_detail.html'
    context_object_name = 'event'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        event = self.object
        user = self.request.user

        context['is_registered'] = Registration.objects.filter(
            event=event, participant=user
        ).exists()

        context['feedback_exists'] = Feedback.objects.filter(
            event=event, user=user
        ).exists()

        context['is_coordinator'] = (
            event.coordinators.filter(id=user.id).exists()
            if is_teacher(user) else False
        )

        return context



class EventCreateView(LoginRequiredMixin, UserPassesTestMixin, CreateView):
    model = Event
    form_class = EventForm
    template_name = 'event_facilitation/event_form.html'
    success_url = reverse_lazy('event_list')

    def test_func(self):
        return is_admin(self.request.user) or is_teacher(self.request.user)

    def form_valid(self, form):
        event = form.save(commit=False)
        event.created_by = self.request.user

        if is_teacher(self.request.user):
            event.status = 'pending'

        event.save()
        form.save_m2m()

        if is_admin(self.request.user) and event.venue:
            event.venue.is_available = False
            event.venue.save()

        return super().form_valid(form)


@login_required
@user_passes_test(is_admin)
def approve_event(request, pk):
    event = get_object_or_404(Event, pk=pk)

    if request.method == 'POST':
        event.status = 'approved'
        event.approved_by = request.user
        event.admin_notes = request.POST.get('admin_notes', '')
        event.save()

        if event.venue:
            event.venue.is_available = False
            event.venue.save()

        messages.success(request, f"Event '{event.name}' approved successfully!")

        return redirect('admin_dashboard')

    return render(request, 'event_facilitation/approve_form.html', {'event': event})



@login_required
@user_passes_test(is_teacher)
def manage_participants(request, pk):
    event = get_object_or_404(Event, pk=pk)

    if not event.coordinators.filter(id=request.user.id).exists():
        return redirect('event_list')

    registrations = event.registrations.all()

    if request.method == 'POST':
        reg_id = request.POST.get('reg_id')
        if reg_id:
            reg = Registration.objects.get(id=reg_id)
            reg.is_confirmed = not reg.is_confirmed
            reg.save()
        return redirect('manage_participants', pk=pk)

    return render(request, 'event_facilitation/participants.html', {
        'event': event,
        'registrations': registrations
    })

@login_required
@user_passes_test(is_student)
def register_event(request, pk):
    event = get_object_or_404(Event, pk=pk, status='approved')

    allowed = [g.lower() for g in event.get_participant_groups_list()]
    if 'students' not in allowed and 'all' not in allowed:
        return redirect('event_list')

    existing = Registration.objects.filter(event=event, participant=request.user)
    if existing.exists():
        existing.delete()
        msg = "Unregistered successfully."
    else:
        Registration.objects.create(event=event, participant=request.user)
        msg = "Registered successfully."

    Notification.objects.create(
        user=request.user,
        event=event,
        message=msg
    )

    return redirect('event_detail', pk=pk)


@login_required
def submit_feedback(request, pk):
    event = get_object_or_404(Event, pk=pk)

    if event.status != 'completed':
        return redirect('event_list')

    allowed_groups = [g.lower() for g in event.get_participant_groups_list()]
    user_groups = [g.lower() for g in request.user.groups.values_list('name', flat=True)]

    if not any(g in allowed_groups for g in user_groups):
        return redirect('event_list')

    if Feedback.objects.filter(event=event, user=request.user).exists():
        return redirect('event_list')

    if request.method == 'POST':
        form = FeedbackForm(request.POST)
        if form.is_valid():
            feedback = form.save(commit=False)
            feedback.event = event
            feedback.user = request.user
            feedback.save()

            admin_user = User.objects.filter(groups__name='Admin').first()
            if admin_user:
                Notification.objects.create(
                    user=admin_user,
                    event=event,
                    message=f"New feedback submitted for '{event.name}'."
                )

            return redirect('event_list')
    else:
        form = FeedbackForm()

    return render(request, 'event_facilitation/feedback_form.html', {
        'form': form,
        'event': event
    })

from django.db.models import Count

@login_required
def feedback_summary(request, pk):
    event = get_object_or_404(Event, pk=pk)


    if is_teacher(request.user):
        if not event.coordinators.filter(id=request.user.id).exists():
            return redirect('event_list')

    # Get all feedback entries
    feedback_list = Feedback.objects.filter(event=event).select_related('user')

    # Calculate average rating and count
    summary = feedback_list.aggregate(
        avg_rating=Avg('rating'),
        count=Count('id')
    )

    return render(request, 'event_facilitation/feedback_summary.html', {
        'event': event,
        'feedback_list': feedback_list,
        'summary': summary,
    })

@login_required
@user_passes_test(is_admin)
def admin_dashboard(request):
    total_events = Event.objects.count()
    pending_events = Event.objects.filter(status='pending').count()
    approved_events = Event.objects.filter(status='approved').count()
    completed_events = Event.objects.filter(status='completed').count()

    # List of pending events for approval
    pending_list = Event.objects.filter(status='pending').order_by('date')

    # Upcoming events
    upcoming = Event.objects.filter(status='approved', date__gte=timezone.now().date()).order_by('date')

    # Recently completed events
    completed_list = Event.objects.filter(status='completed').order_by('-date')[:5]

    return render(request, 'event_facilitation/admin_dashboard.html', {
        'total_events': total_events,
        'pending_events': pending_events,
        'approved_events': approved_events,
        'completed_events': completed_events,
        'pending_list': pending_list,
        'upcoming': upcoming,
        'completed_list': completed_list,
    })


@login_required
@user_passes_test(is_teacher)
def teacher_dashboard(request):
    user = request.user

    # Events created by teacher (pending)
    pending_events = Event.objects.filter(
        created_by=user,
        status='pending'
    ).order_by('date')

    # Events where teacher is coordinator
    coordinating_events = Event.objects.filter(
        coordinators=user,
        status='approved'
    ).order_by('date')

    # Upcoming events (teacher-related)
    upcoming = Event.objects.filter(
        coordinators=user,
        status='approved',
        date__gte=timezone.now().date()
    ).order_by('date')

    # Recently completed events coordinated by teacher
    completed_events = Event.objects.filter(
        coordinators=user,
        status='completed'
    ).order_by('-date')[:5]

    # Notifications for teachers
    notifications = Notification.objects.filter(user=user, is_read=False).order_by('-sent_at')

    return render(request, 'event_facilitation/teacher_dashboard.html', {
        'pending_events': pending_events,
        'coordinating_events': coordinating_events,
        'upcoming': upcoming,
        'completed_events': completed_events,
        'notifications': notifications,
    })

@login_required
@user_passes_test(is_student)
def student_dashboard(request):
    user = request.user

    # Events student registered for
    registered_events = Event.objects.filter(
        registrations__participant=user
    ).order_by('date')

    # Upcoming events the student is registered for
    upcoming_registered = registered_events.filter(
        status='approved',
        date__gte=timezone.now().date()
    ).order_by('date')

    # Events available for registration
    available_events = Event.objects.filter(
        status='approved',
        date__gte=timezone.now().date()
    ).exclude(
        registrations__participant=user
    ).order_by('date')

    # Completed events student attended
    completed_events = registered_events.filter(
        status='completed'
    ).order_by('-date')

    # Student notifications
    notifications = Notification.objects.filter(
        user=user, is_read=False
    ).order_by('-sent_at')

    return render(request, 'event_facilitation/student_dashboard.html', {
        'registered_events': registered_events,
        'upcoming_registered': upcoming_registered,
        'available_events': available_events,
        'completed_events': completed_events,
        'notifications': notifications,
    })

@login_required
@user_passes_test(is_parent)
def parent_dashboard(request):
    notifications = request.user.notifications.filter(is_read=False).order_by('-sent_at')
    avg_success = Feedback.objects.aggregate(Avg('rating'))['rating__avg'] or 0

    return render(request, 'event_facilitation/parent_dashboard.html', {
        'notifications': notifications,
        'avg_success': avg_success
    })

@login_required
def mark_notification_read(request, pk):
    notif = get_object_or_404(Notification, pk=pk, user=request.user)
    notif.is_read = True
    notif.save()
    return redirect('parent_dashboard')
