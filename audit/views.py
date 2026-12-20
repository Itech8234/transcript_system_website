"""
Audit trail views — administrator-only access to the system activity log.
"""
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.shortcuts import redirect, render
from django.utils import timezone

from core.access import is_admin

from accounts.models import Account
from .models import AuditLog


def audit_list(request):
    if not request.user.is_authenticated:
        return redirect('accounts:login')
    if not is_admin(request.user):
        from django.core.exceptions import PermissionDenied
        raise PermissionDenied('Administrator access is required for the audit trail.')

    queryset = AuditLog.objects.select_related('user').order_by('-timestamp')
    query = (request.GET.get('q') or '').strip()
    action = (request.GET.get('action') or '').strip()
    actor = (request.GET.get('user') or '').strip()
    window = (request.GET.get('window') or '').strip()

    if query:
        queryset = queryset.filter(
            Q(description__icontains=query)
            | Q(entity_type__icontains=query)
            | Q(entity_id__icontains=query)
            | Q(user__first_name__icontains=query)
            | Q(user__last_name__icontains=query)
            | Q(user__email__icontains=query)
        )
    if action:
        queryset = queryset.filter(action=action)
    if actor:
        queryset = queryset.filter(user_id=actor)
    if window == 'today':
        queryset = queryset.filter(timestamp__date=timezone.localdate())
    elif window == 'week':
        queryset = queryset.filter(timestamp__gte=timezone.now() - timezone.timedelta(days=7))
    elif window == 'month':
        queryset = queryset.filter(timestamp__gte=timezone.now() - timezone.timedelta(days=30))

    page = Paginator(queryset, 20).get_page(request.GET.get('page'))

    today = timezone.localdate()
    stats = {
        'total': AuditLog.objects.count(),
        'today': AuditLog.objects.filter(timestamp__date=today).count(),
        'failed_logins': AuditLog.objects.filter(action='failed_login').count(),
        'transcripts': AuditLog.objects.filter(action__startswith='transcript').count(),
    }

    action_counts = (
        AuditLog.objects.values('action')
        .annotate(n=Count('id'))
        .order_by('-n')[:6]
    )

    return render(request, 'audit/list.html', {
        'page_obj': page,
        'rows': page.object_list,
        'q': query,
        'action': action,
        'actor': actor,
        'window': window,
        'stats': stats,
        'action_counts': action_counts,
        'action_choices': AuditLog.ACTION_TYPES,
        'users': Account.objects.order_by('first_name', 'last_name'),
        'active_nav': 'audit',
    })
