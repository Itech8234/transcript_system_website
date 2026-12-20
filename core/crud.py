"""
A tiny declarative CRUD engine used by the academic structure screens.

Each entity is described with an EntityConfig; the engine builds a ModelForm,
renders a shared modal and returns HTMX-friendly responses.
"""
from dataclasses import dataclass, field as dataclass_field

from django import forms
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.contrib import messages

from core.access import is_admin
from core.utils import htmx_response, wants_htmx


INPUT_CLASS = (
    'w-full rounded-xl border border-slate-200 bg-white px-3.5 py-2.5 text-sm text-slate-900 '
    'shadow-sm transition placeholder:text-slate-400 focus:border-brand-500 focus:outline-none '
    'focus:ring-4 focus:ring-brand-500/10'
)
SELECT_CLASS = INPUT_CLASS + ' pr-9'
CHECKBOX_CLASS = 'h-4 w-4 rounded border-slate-300 text-brand-600 focus:ring-brand-500'


@dataclass
class EntityConfig:
    key: str
    model: object
    title: str
    singular: str
    list_url_name: str
    description: str = ''
    fields: tuple = dataclass_field(default_factory=tuple)
    columns: tuple = dataclass_field(default_factory=tuple)
    search_fields: tuple = dataclass_field(default_factory=tuple)
    filters: tuple = dataclass_field(default_factory=tuple)
    order_by: str = 'id'
    per_page: int = 10
    select_related: tuple = dataclass_field(default_factory=tuple)
    icon: str = 'folder'
    before_save: object = None


def _widget_for(spec):
    kind = spec.get('type', 'text')
    attrs = {
        'class': CHECKBOX_CLASS if kind == 'checkbox' else (SELECT_CLASS if kind == 'select' else INPUT_CLASS),
        'placeholder': spec.get('placeholder', ''),
    }
    attrs.update(spec.get('attrs', {}))
    if kind == 'textarea':
        return forms.Textarea(attrs={**attrs, 'rows': spec.get('rows', 3)})
    if kind == 'select':
        return forms.Select(attrs=attrs)
    if kind == 'checkbox':
        return forms.CheckboxInput(attrs=attrs)
    if kind == 'date':
        return forms.DateInput(attrs={**attrs, 'type': 'date'}, format='%Y-%m-%d')
    if kind == 'number':
        return forms.NumberInput(attrs={**attrs, 'step': spec.get('step', 'any')})
    if kind == 'email':
        return forms.EmailInput(attrs=attrs)
    if kind == 'password':
        return forms.PasswordInput(attrs=attrs)
    return forms.TextInput(attrs=attrs)


def build_form(config):
    widget_map = {spec['name']: _widget_for(spec) for spec in config.fields}
    label_map = {spec['name']: spec.get('label', spec['name'].replace('_', ' ').title()) for spec in config.fields}
    help_map = {spec['name']: spec.get('help') for spec in config.fields if spec.get('help')}

    class Meta:
        model = config.model
        fields = [spec['name'] for spec in config.fields]
        widgets = widget_map
        labels = label_map
        help_texts = help_map

    return type(f'{config.model.__name__}UiForm', (forms.ModelForm,), {'Meta': Meta})


def form_fields(form, config):
    rows = []
    for spec in config.fields:
        if spec['name'] in form.fields:
            field = form[spec['name']]
            if spec.get('type') == 'select' and isinstance(field.field, forms.ModelChoiceField):
                field.field.empty_label = spec.get('empty_label', '— Select —')
            rows.append({**spec, 'field': field})
    return rows


def filter_queryset(config, request):
    queryset = config.model.objects.all()
    if config.select_related:
        queryset = queryset.select_related(*config.select_related)

    query = (request.GET.get('q') or '').strip()
    if query and config.search_fields:
        condition = Q()
        for name in config.search_fields:
            condition |= Q(**{f'{name}__icontains': query})
        queryset = queryset.filter(condition)

    for param, lookup in config.filters:
        value = (request.GET.get(param) or '').strip()
        if value:
            queryset = queryset.filter(**{lookup: value})

    return queryset.order_by(config.order_by), query


def page_for(config, request):
    queryset, query = filter_queryset(config, request)
    paginator = Paginator(queryset, config.per_page)
    return paginator.get_page(request.GET.get('page')), query


def entity_table(request, config, template='academics/entity_table.html', extra=None):
    page, query = page_for(config, request)
    context = {
        'cfg': config,
        'page_obj': page,
        'rows': page.object_list,
        'q': query,
        'can_manage': is_admin(request.user),
        **(extra or {}),
    }
    return render(request, template, context)


def entity_form(request, config, instance=None, action_url='', title=None, success_url=None):
    FormClass = build_form(config)
    form = FormClass(request.POST or None, request.FILES or None, instance=instance)

    if request.method == 'POST' and form.is_valid():
        obj = form.save(commit=False)
        if config.before_save:
            config.before_save(obj, request)
        obj.save()
        message = f'{config.singular} {"updated" if instance else "created"} successfully.'
        if wants_htmx(request):
            return htmx_response(message, refresh=True)
        messages.success(request, message)
        return redirect(success_url or config.list_url_name)

    context = {
        'cfg': config,
        'form': form,
        'fields': form_fields(form, config),
        'instance': instance,
        'action_url': action_url,
        'modal_title': title or (f'Edit {config.singular}' if instance else f'New {config.singular}'),
        'submit_label': 'Save changes' if instance else f'Create {config.singular.lower()}',
    }
    return render(request, 'partials/modal_form.html', context)


def entity_delete(request, config, pk, success_url=None):
    if request.method != 'POST':
        from django.http import HttpResponseNotAllowed
        return HttpResponseNotAllowed(['POST'])
    obj = get_object_or_404(config.model, pk=pk)
    label = str(obj)
    obj.delete()
    message = f'{config.singular} “{label}” deleted.'
    if wants_htmx(request):
        return htmx_response(message, refresh=True)
    messages.success(request, message)
    return redirect(success_url or config.list_url_name)
