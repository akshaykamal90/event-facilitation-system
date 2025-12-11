from django.contrib.auth.models import Group

def role_context(request):
    """
    Adds role booleans to every template (e.g., {% if is_teacher %}...{% endif %}).
    Simple group check – no DB overhead.
    """
    context = {}
    if request.user.is_authenticated:
        context['is_admin'] = request.user.is_superuser or request.user.groups.filter(name='Admin').exists()
        context['is_teacher'] = request.user.groups.filter(name='Teacher').exists()
        context['is_student'] = request.user.groups.filter(name='Student').exists()
        context['is_parent'] = request.user.groups.filter(name='Parent').exists()
    else:
        context = {'is_admin': False, 'is_teacher': False, 'is_student': False, 'is_parent': False}
    return context