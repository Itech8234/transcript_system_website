"""
Role-based access helpers for the transcript system UI.
"""
from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied

STAFF_ROLES = ('super_admin', 'registrar', 'academic_staff')
ADMIN_ROLES = ('super_admin',)
MANAGER_ROLES = ('super_admin', 'registrar')


def is_admin(user):
    return bool(
        user
        and user.is_authenticated
        and (getattr(user, 'is_superuser', False) or getattr(user, 'role', None) == 'super_admin')
    )


def is_manager(user):
    return is_admin(user) or (user.is_authenticated and getattr(user, 'role', None) == 'registrar')


def is_staff_member(user):
    return is_admin(user) or (
        user.is_authenticated and getattr(user, 'role', None) in ('registrar', 'academic_staff')
    )


def role_required(*roles):
    """Allow only the given roles (superusers always pass)."""
    def decorator(view):
        @wraps(view)
        @login_required
        def wrapper(request, *args, **kwargs):
            if not (is_admin(request.user) or getattr(request.user, 'role', None) in roles):
                raise PermissionDenied('You do not have permission to access this page.')
            return view(request, *args, **kwargs)
        return wrapper
    return decorator


def staff_required(view):
    @wraps(view)
    @login_required
    def wrapper(request, *args, **kwargs):
        if not is_staff_member(request.user):
            raise PermissionDenied('Staff access is required for this page.')
        return view(request, *args, **kwargs)
    return wrapper


def manager_required(view):
    @wraps(view)
    @login_required
    def wrapper(request, *args, **kwargs):
        if not is_manager(request.user):
            raise PermissionDenied('Registrar access is required for this action.')
        return view(request, *args, **kwargs)
    return wrapper
