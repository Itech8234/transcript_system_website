"""
Template filters and tags for the UI layer.
"""
import json

from django import template

register = template.Library()


@register.filter
def initials(value):
    if not value:
        return '?'
    if hasattr(value, 'get_full_name'):
        name = value.get_full_name()
    else:
        name = str(value)
    name = name.replace('@', ' ').replace('.', ' ').strip()
    parts = [p for p in name.split() if p]
    if len(parts) >= 2:
        return (parts[0][0] + parts[1][0]).upper()
    return name[:2].upper()


@register.filter
def badge(value):
    """Map a status value to Tailwind badge classes."""
    key = str(value or '').lower().replace(' ', '_')
    mapping = {
        'draft': 'bg-slate-100 text-slate-600 ring-slate-200',
        'submitted': 'bg-amber-50 text-amber-700 ring-amber-200',
        'verified': 'bg-sky-50 text-sky-700 ring-sky-200',
        'approved': 'bg-indigo-50 text-indigo-700 ring-indigo-200',
        'published': 'bg-emerald-50 text-emerald-700 ring-emerald-200',
        'pending': 'bg-amber-50 text-amber-700 ring-amber-200',
        'under_review': 'bg-sky-50 text-sky-700 ring-sky-200',
        'processing': 'bg-indigo-50 text-indigo-700 ring-indigo-200',
        'rejected': 'bg-rose-50 text-rose-700 ring-rose-200',
        'completed': 'bg-emerald-50 text-emerald-700 ring-emerald-200',
        'issued': 'bg-emerald-50 text-emerald-700 ring-emerald-200',
        'active': 'bg-emerald-50 text-emerald-700 ring-emerald-200',
        'graduated': 'bg-indigo-50 text-indigo-700 ring-indigo-200',
        'suspended': 'bg-amber-50 text-amber-700 ring-amber-200',
        'withdrawn': 'bg-rose-50 text-rose-700 ring-rose-200',
        'deactivated': 'bg-slate-100 text-slate-500 ring-slate-200',
        'enrolled': 'bg-sky-50 text-sky-700 ring-sky-200',
        'dropped': 'bg-rose-50 text-rose-700 ring-rose-200',
        'core': 'bg-brand-50 text-brand-700 ring-brand-200',
        'elective': 'bg-violet-50 text-violet-700 ring-violet-200',
        'super_admin': 'bg-brand-50 text-brand-700 ring-brand-200',
        'registrar': 'bg-indigo-50 text-indigo-700 ring-indigo-200',
        'academic_staff': 'bg-sky-50 text-sky-700 ring-sky-200',
        'student': 'bg-slate-100 text-slate-600 ring-slate-200',
    }
    return mapping.get(key, 'bg-slate-100 text-slate-600 ring-slate-200')


@register.filter
def humanize_key(value):
    return str(value or '').replace('_', ' ').replace('-', ' ').title()


@register.filter
def get_item(mapping, key):
    if mapping is None:
        return None
    try:
        return mapping.get(key)
    except AttributeError:
        try:
            return mapping[key]
        except Exception:
            return None


@register.filter
def attr(obj, name):
    return getattr(obj, name, '')


@register.filter
def resolve(obj, path):
    """Resolve a dotted attribute path, e.g. faculty.name."""
    for part in str(path).split('.'):
        if obj is None:
            return ''
        obj = getattr(obj, part, '')
        if callable(obj):
            try:
                obj = obj()
            except Exception:
                return ''
    return obj


@register.filter
def percentage(value, total):
    try:
        return round((float(value) / float(total)) * 100, 1) if total else 0
    except (TypeError, ValueError, ZeroDivisionError):
        return 0


@register.filter
def json_pretty(value):
    if not value:
        return ''
    try:
        return json.dumps(json.loads(value), indent=2)
    except Exception:
        return value


@register.simple_tag(takes_context=True)
def querystring(context, **kwargs):
    query = context['request'].GET.copy()
    for key, value in kwargs.items():
        if value in (None, ''):
            query.pop(key, None)
        else:
            query[key] = value
    return query.urlencode()


@register.simple_tag
def field_class(kind='text'):
    base = 'w-full rounded-xl border border-slate-200 bg-white px-3.5 py-2.5 text-sm text-slate-900 shadow-sm transition placeholder:text-slate-400 focus:border-brand-500 focus:outline-none focus:ring-4 focus:ring-brand-500/10'
    if kind == 'checkbox':
        return 'h-4 w-4 rounded border-slate-300 text-brand-600 focus:ring-brand-500'
    return base
