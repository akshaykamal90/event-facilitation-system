from django.urls import path
from . import views

urlpatterns = [
    path('', views.EventListView.as_view(), name='event_list'),
    path('create/', views.EventCreateView.as_view(), name='event_create'),
    path('<int:pk>/', views.EventDetailView.as_view(), name='event_detail'),
    path('<int:pk>/approve/', views.approve_event, name='approve_event'),
    path('<int:pk>/register/', views.register_event, name='register_event'),
    path('<int:pk>/feedback/', views.submit_feedback, name='submit_feedback'),
    path('<int:pk>/feedback-summary/', views.feedback_summary, name='feedback_summary'),
    path('<int:pk>/participants/', views.manage_participants, name='manage_participants'),
    path('admin-dashboard/', views.admin_dashboard, name='admin_dashboard'),
    path('teacher-dashboard/', views.teacher_dashboard, name='teacher_dashboard'),
    path('student-dashboard/', views.student_dashboard, name='student_dashboard'),
    path('parent-dashboard/', views.parent_dashboard, name='parent_dashboard'),
    path('notifications/<int:pk>/read/', views.mark_notification_read, name='mark_notification_read'),
]
