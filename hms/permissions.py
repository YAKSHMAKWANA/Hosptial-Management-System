from functools import wraps
from django.shortcuts import redirect
from django.core.exceptions import PermissionDenied
from .models import UserProfile


def get_user_role(user):

    if not user.is_authenticated:
        return None

    if user.is_superuser:
        return 'Admin'

    try:
        role = user.profile.role

        # Admin access requires superuser permission
        if role == 'Admin':
            return None

        return role

    except UserProfile.DoesNotExist:
        return None


def role_required(*allowed_roles):

    def decorator(view_func):

        @wraps(view_func)
        def wrapper(request, *args, **kwargs):

            if not request.user.is_authenticated:
                return redirect('login')

            role = get_user_role(request.user)

            if role not in allowed_roles:
                raise PermissionDenied

            return view_func(request, *args, **kwargs)

        return wrapper

    return decorator