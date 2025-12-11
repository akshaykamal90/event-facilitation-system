from django.contrib import admin
from django.urls import path, include
from event_facilitation import views as ef_views
from event_facilitation.views import CustomLogoutView



urlpatterns = [
    path('admin/', admin.site.urls),
    path('', ef_views.CustomLoginView.as_view(), name='home'),
    path('accounts/logout/', CustomLogoutView.as_view(), name='logout'),
    path('accounts/login/', ef_views.CustomLoginView.as_view(), name='login'),
    path('accounts/', include('django.contrib.auth.urls')),
    path('events/', include('event_facilitation.urls')),
]
