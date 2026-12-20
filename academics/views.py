"""
Academic structure management: faculties, departments, programmes, levels, sessions and semesters.
"""
from django.http import HttpResponse
from django.shortcuts import render
from django.urls import reverse
from django.utils.html import escape

from core.access import role_required
from core.crud import EntityConfig, entity_delete, entity_form, entity_table, page_for
from core.utils import wants_htmx

from .models import AcademicLevel, AcademicSession, Department, Faculty, Programme, Semester


def _single_active(model):
    def apply(obj, request):
        if getattr(obj, 'is_active', False):
            model.objects.exclude(pk=obj.pk).update(is_active=False)
    return apply


def _set_institution(obj, request):
    from core.models import InstitutionInfo
    if not obj.institution_id:
        obj.institution = InstitutionInfo.objects.first()


FACULTIES = EntityConfig(
    key='faculties', model=Faculty, title='Faculties', singular='Faculty',
    list_url_name='academics:overview', icon='building',
    description='Top-level academic divisions of the institution.',
    fields=(
        {'name': 'name', 'label': 'Faculty name', 'type': 'text', 'required': True, 'span': 'full', 'placeholder': 'e.g. Faculty of Science'},
        {'name': 'code', 'label': 'Code', 'type': 'text', 'placeholder': 'e.g. SCI'},
        {'name': 'description', 'label': 'Description', 'type': 'textarea', 'span': 'full'},
        {'name': 'is_active', 'label': 'Active faculty', 'type': 'checkbox'},
    ),
    columns=(
        {'attr': 'name', 'label': 'Faculty'},
        {'attr': 'code', 'label': 'Code'},
        {'attr': 'departments.count', 'label': 'Departments'},
        {'attr': 'is_active', 'label': 'Active', 'type': 'bool'},
    ),
    search_fields=('name', 'code'),
    order_by='name',
    before_save=_set_institution,
)

DEPARTMENTS = EntityConfig(
    key='departments', model=Department, title='Departments', singular='Department',
    list_url_name='academics:overview', icon='layers',
    description='Departments sit inside a faculty and own programmes and courses.',
    fields=(
        {'name': 'name', 'label': 'Department name', 'type': 'text', 'required': True, 'span': 'full'},
        {'name': 'code', 'label': 'Code', 'type': 'text'},
        {'name': 'faculty', 'label': 'Faculty', 'type': 'select'},
        {'name': 'description', 'label': 'Description', 'type': 'textarea', 'span': 'full'},
        {'name': 'is_active', 'label': 'Active department', 'type': 'checkbox'},
    ),
    columns=(
        {'attr': 'name', 'label': 'Department'},
        {'attr': 'faculty.name', 'label': 'Faculty'},
        {'attr': 'code', 'label': 'Code'},
        {'attr': 'is_active', 'label': 'Active', 'type': 'bool'},
    ),
    search_fields=('name', 'code', 'faculty__name'),
    select_related=('faculty',),
    order_by='name',
)

PROGRAMMES = EntityConfig(
    key='programmes', model=Programme, title='Programmes', singular='Programme',
    list_url_name='academics:overview', icon='cap',
    description='Degree and diploma programmes offered by each department.',
    fields=(
        {'name': 'name', 'label': 'Programme name', 'type': 'text', 'required': True, 'span': 'full'},
        {'name': 'code', 'label': 'Code', 'type': 'text'},
        {'name': 'department', 'label': 'Department', 'type': 'select'},
        {'name': 'programme_type', 'label': 'Mode of study', 'type': 'select'},
        {'name': 'duration_years', 'label': 'Duration (years)', 'type': 'number', 'step': '1'},
        {'name': 'admission_requirements', 'label': 'Admission requirements', 'type': 'textarea', 'span': 'full'},
        {'name': 'is_active', 'label': 'Active programme', 'type': 'checkbox'},
    ),
    columns=(
        {'attr': 'name', 'label': 'Programme'},
        {'attr': 'department.name', 'label': 'Department'},
        {'attr': 'get_programme_type_display', 'label': 'Mode'},
        {'attr': 'duration_years', 'label': 'Years'},
        {'attr': 'is_active', 'label': 'Active', 'type': 'bool'},
    ),
    search_fields=('name', 'code', 'department__name'),
    select_related=('department',),
    order_by='name',
)

LEVELS = EntityConfig(
    key='levels', model=AcademicLevel, title='Academic levels', singular='Level',
    list_url_name='academics:overview', icon='layers',
    description='Levels or years of study used by courses and student records.',
    fields=(
        {'name': 'name', 'label': 'Level name', 'type': 'text', 'required': True, 'placeholder': 'e.g. 100 Level'},
        {'name': 'level_number', 'label': 'Level number', 'type': 'number', 'step': '1'},
        {'name': 'description', 'label': 'Description', 'type': 'textarea', 'span': 'full'},
    ),
    columns=(
        {'attr': 'name', 'label': 'Level'},
        {'attr': 'level_number', 'label': 'Number'},
        {'attr': 'description', 'label': 'Description'},
    ),
    search_fields=('name', 'description'),
    order_by='level_number',
)

SESSIONS = EntityConfig(
    key='sessions', model=AcademicSession, title='Academic sessions', singular='Session',
    list_url_name='academics:overview', icon='calendar',
    description='Academic years such as 2024/2025. Only one session can be active.',
    fields=(
        {'name': 'name', 'label': 'Session name', 'type': 'text', 'required': True, 'placeholder': 'e.g. 2024/2025'},
        {'name': 'start_date', 'label': 'Start date', 'type': 'date'},
        {'name': 'end_date', 'label': 'End date', 'type': 'date'},
        {'name': 'is_active', 'label': 'Current active session', 'type': 'checkbox'},
    ),
    columns=(
        {'attr': 'name', 'label': 'Session'},
        {'attr': 'start_date', 'label': 'Starts', 'type': 'date'},
        {'attr': 'end_date', 'label': 'Ends', 'type': 'date'},
        {'attr': 'is_active', 'label': 'Active', 'type': 'bool'},
    ),
    search_fields=('name',),
    order_by='-start_date',
    before_save=_single_active(AcademicSession),
)

SEMESTERS = EntityConfig(
    key='semesters', model=Semester, title='Semesters', singular='Semester',
    list_url_name='academics:overview', icon='calendar',
    description='Semesters within an academic session. Only one semester can be active.',
    fields=(
        {'name': 'name', 'label': 'Semester name', 'type': 'text', 'required': True, 'placeholder': 'e.g. First Semester'},
        {'name': 'session', 'label': 'Session', 'type': 'select'},
        {'name': 'ordinal', 'label': 'Order', 'type': 'number', 'step': '1'},
        {'name': 'start_date', 'label': 'Start date', 'type': 'date'},
        {'name': 'end_date', 'label': 'End date', 'type': 'date'},
        {'name': 'is_active', 'label': 'Current active semester', 'type': 'checkbox'},
    ),
    columns=(
        {'attr': 'name', 'label': 'Semester'},
        {'attr': 'session.name', 'label': 'Session'},
        {'attr': 'ordinal', 'label': 'Order'},
        {'attr': 'start_date', 'label': 'Starts', 'type': 'date'},
        {'attr': 'is_active', 'label': 'Active', 'type': 'bool'},
    ),
    search_fields=('name', 'session__name'),
    select_related=('session',),
    order_by='-session__start_date',
    before_save=_single_active(Semester),
)

CONFIGS = {
    'faculties': FACULTIES,
    'departments': DEPARTMENTS,
    'programmes': PROGRAMMES,
    'levels': LEVELS,
    'sessions': SESSIONS,
    'semesters': SEMESTERS,
}


def _config(key):
    from django.http import Http404
    config = CONFIGS.get(key)
    if config is None:
        raise Http404('Unknown academic entity.')
    return config


@role_required('super_admin')
def overview(request):
    tab = request.GET.get('tab', 'faculties')
    config = _config(tab)
    page, query = page_for(config, request)
    counts = {
        'faculties': Faculty.objects.count(),
        'departments': Department.objects.count(),
        'programmes': Programme.objects.count(),
        'levels': AcademicLevel.objects.count(),
        'sessions': AcademicSession.objects.count(),
        'semesters': Semester.objects.count(),
    }
    context = {
        'cfg': config, 'page_obj': page, 'rows': page.object_list, 'q': query,
        'tab': tab, 'counts': counts, 'active_nav': 'academics',
        'configs': CONFIGS,
    }
    if wants_htmx(request):
        return render(request, 'academics/_entity_panel.html', context)
    return render(request, 'academics/overview.html', context)


@role_required('super_admin')
def entity_table_view(request, key):
    config = _config(key)
    return entity_table(request, config, template='academics/_entity_panel.html', extra={'tab': key})


@role_required('super_admin')
def entity_create(request, key):
    config = _config(key)
    return entity_form(
        request, config,
        action_url=reverse('academics:entity_create', args=[key]),
        success_url=reverse('academics:overview') + f'?tab={key}',
    )


@role_required('super_admin')
def entity_edit(request, key, pk):
    from django.shortcuts import get_object_or_404
    config = _config(key)
    instance = get_object_or_404(config.model, pk=pk)
    return entity_form(
        request, config, instance=instance,
        action_url=reverse('academics:entity_edit', args=[key, pk]),
        success_url=reverse('academics:overview') + f'?tab={key}',
    )


@role_required('super_admin')
def entity_remove(request, key, pk):
    config = _config(key)
    return entity_delete(
        request, config, pk,
        success_url=reverse('academics:overview') + f'?tab={key}',
    )


def _options(queryset, selected=''):
    rows = ['<option value="">— Select —</option>']
    for item in queryset:
        marker = ' selected' if str(item.pk) == str(selected) else ''
        rows.append(f'<option value="{item.pk}"{marker}>{escape(str(item))}</option>')
    return HttpResponse(''.join(rows))


@role_required('super_admin', 'registrar')
def department_options(request):
    faculty = request.GET.get('faculty') or request.GET.get('id_faculty')
    queryset = Department.objects.filter(is_active=True)
    if faculty:
        queryset = queryset.filter(faculty_id=faculty)
    return _options(queryset.order_by('name'), request.GET.get('selected'))


@role_required('super_admin', 'registrar')
def programme_options(request):
    department = request.GET.get('department') or request.GET.get('id_department')
    queryset = Programme.objects.filter(is_active=True)
    if department:
        queryset = queryset.filter(department_id=department)
    return _options(queryset.order_by('name'), request.GET.get('selected'))
