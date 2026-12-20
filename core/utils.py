"""
Small shared helpers used by the UI views.
"""
import csv
import json
from decimal import Decimal, InvalidOperation

from django.http import HttpResponse, JsonResponse


def wants_htmx(request):
    return request.headers.get('HX-Request') == 'true'


def htmx_response(message=None, *, refresh=False, redirect=None, toast_type='success', status=204):
    """Return a 204 response with HX-Trigger events understood by static/js/app.js."""
    response = HttpResponse(status=status)
    triggers = {}
    if message:
        triggers['toast'] = {'type': toast_type, 'message': message}
    if refresh:
        triggers['refresh'] = True
    if redirect:
        triggers['redirect'] = redirect
    if triggers:
        response['HX-Trigger'] = json.dumps(triggers)
    return response


def form_error_response(form, template, context):
    """Re-render a modal form with validation errors for HTMX requests."""
    from django.shortcuts import render
    context = {**context, 'form': form}
    return render(template, context, status=200)


def get_client_ip(request):
    forwarded = request.META.get('HTTP_X_FORWARDED_FOR')
    if forwarded:
        return forwarded.split(',')[0].strip()
    return request.META.get('REMOTE_ADDR')


def log_action(user, action, entity_type, entity_id='', description='', request=None, old_values=None, new_values=None):
    """Best-effort audit logging that never breaks a request."""
    try:
        from audit.models import AuditLog
        AuditLog.objects.create(
            user=user if getattr(user, 'is_authenticated', False) else None,
            action=action,
            entity_type=entity_type,
            entity_id=str(entity_id or ''),
            description=description,
            ip_address=get_client_ip(request) if request else None,
            old_values=json.dumps(old_values, default=str) if old_values else '',
            new_values=json.dumps(new_values, default=str) if new_values else '',
        )
    except Exception:
        pass


def csv_response(filename, headers, rows):
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    writer = csv.writer(response)
    writer.writerow(headers)
    for row in rows:
        writer.writerow(row)
    return response


def to_decimal(value, default=Decimal('0')):
    try:
        return Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        return default


def json_ok(**payload):
    return JsonResponse({'ok': True, **payload})


def initials_for(user):
    if not user:
        return '?'
    name = user.get_full_name().strip() if hasattr(user, 'get_full_name') else ''
    if not name:
        name = getattr(user, 'email', '') or '?'
    parts = [p for p in name.replace('@', ' ').replace('.', ' ').split() if p]
    if len(parts) >= 2:
        return (parts[0][0] + parts[1][0]).upper()
    return name[:2].upper()
