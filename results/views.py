"""
Result entry and workflow views: draft → submitted → verified → approved → published.
"""
from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from core.access import is_admin, is_manager, is_staff_member, staff_required
from core.utils import htmx_response, log_action, wants_htmx

from academics.models import AcademicSession, Semester
from courses.models import Course

from .forms import ResultForm
from .models import Result, ResultHistory, ResultStatus


def result_list(request):
    if not request.user.is_authenticated:
        return redirect('accounts:login')
    if request.user.role == 'student':
        return redirect('results:my_results')

    queryset = (
        Result.objects.select_related(
            'course', 'course__department', 'academic_session', 'semester', 'academic_level', 'entered_by'
        ).order_by('-academic_session__start_date', 'course__course_code')
    )
    query = (request.GET.get('q') or '').strip()
    status = (request.GET.get('status') or '').strip()
    session = (request.GET.get('session') or '').strip()
    semester = (request.GET.get('semester') or '').strip()

    if query:
        queryset = queryset.filter(
            Q(course__course_code__icontains=query) | Q(course__course_title__icontains=query)
        )
    if status:
        queryset = queryset.filter(result_status=status)
    if session:
        queryset = queryset.filter(academic_session_id=session)
    if semester:
        queryset = queryset.filter(semester_id=semester)

    page = Paginator(queryset, 14).get_page(request.GET.get('page'))
    context = {
        'page_obj': page, 'rows': page.object_list, 'q': query, 'status': status,
        'session': session, 'semester': semester,
        'sessions': AcademicSession.objects.order_by('-start_date'),
        'semesters': Semester.objects.select_related('session').order_by('-session__start_date', 'ordinal'),
        'counts': {
            'draft': Result.objects.filter(result_status='draft').count(),
            'submitted': Result.objects.filter(result_status='submitted').count(),
            'verified': Result.objects.filter(result_status='verified').count(),
            'approved': Result.objects.filter(result_status='approved').count(),
            'published': Result.objects.filter(result_status='published').count(),
        },
        'workflow_steps': [
            ('draft', 'Draft'), ('submitted', 'Submitted'), ('verified', 'Verified'),
            ('approved', 'Approved'), ('published', 'Published'),
        ],
        'active_nav': 'results',
    }
    template = 'results/_list_panel.html' if request.headers.get('HX-Request') == 'true' else 'results/list.html'
    return render(request, template, context)


def my_results(request):
    if not request.user.is_authenticated:
        return redirect('accounts:login')
    if request.user.role != 'student':
        return redirect('results:list')

    from collections import OrderedDict
    from gpa_calculator.services import calculate_cgpa, calculate_semester_gpa

    results = list(
        Result.objects.filter(
            course__enrollments__student=request.user,
            result_status='published',
        ).select_related('course', 'academic_session', 'semester').distinct()
        .order_by('academic_session__start_date', 'semester__ordinal', 'course__course_code')
    )
    groups = OrderedDict()
    for result in results:
        key = (result.academic_session_id, result.semester_id)
        if key not in groups:
            groups[key] = {
                'session': result.academic_session, 'semester': result.semester,
                'results': [], 'credits': 0, 'points': 0,
            }
        row = groups[key]
        row['results'].append(result)
        row['credits'] += result.course.credit_units
        row['points'] += float(result.grade_point or 0) * result.course.credit_units

    for row in groups.values():
        row['gpa'] = round(row['points'] / row['credits'], 2) if row['credits'] else 0

    try:
        cgpa = calculate_cgpa(request.user)
    except Exception:
        cgpa = {'cumulative_gpa': 0, 'total_credits_registered': 0, 'total_credits_earned': 0}

    return render(request, 'results/my_results.html', {
        'groups': list(groups.values()),
        'cgpa': cgpa,
        'result_count': len(results),
        'active_nav': 'results',
    })


def _can_view(user, result):
    if is_staff_member(user):
        return True
    return user.role == 'student' and result.result_status == 'published' and result.course.enrollments.filter(student=user).exists()


def result_detail(request, pk):
    result = get_object_or_404(
        Result.objects.select_related(
            'course', 'course__department', 'academic_session', 'semester',
            'academic_level', 'programme', 'entered_by',
        ),
        pk=pk,
    )
    if not _can_view(request.user, result):
        raise PermissionDenied('You cannot view this result.')

    status_order = ['draft', 'submitted', 'verified', 'approved', 'published']
    current_index = status_order.index(result.result_status) if result.result_status in status_order else 0
    trail_spec = [
        ('draft', 'Draft', result.entered_at),
        ('submitted', 'Submitted', result.submitted_at),
        ('verified', 'Verified', result.verified_at),
        ('approved', 'Approved', result.approved_at),
        ('published', 'Published', result.published_at),
    ]
    workflow_trail = [
        {
            'key': key,
            'label': label,
            'timestamp': timestamp,
            'done': index < current_index,
            'current': index == current_index,
        }
        for index, (key, label, timestamp) in enumerate(trail_spec)
    ]

    return render(request, 'results/detail.html', {
        'result': result,
        'history': result.history.select_related('changed_by').order_by('-change_date'),
        'workflow_trail': workflow_trail,
        'can_edit': is_staff_member(request.user) and result.result_status == 'draft',
        'can_submit': is_staff_member(request.user) and result.result_status == 'draft',
        'can_verify': is_manager(request.user) and result.result_status == 'submitted',
        'can_approve': is_manager(request.user) and result.result_status == 'verified',
        'can_publish': is_manager(request.user) and result.result_status == 'approved',
        'active_nav': 'results',
    })


@staff_required
def result_create(request):
    initial = {}
    course_id = request.GET.get('course')
    if course_id:
        initial['course'] = course_id
    form = ResultForm(request.POST or None, initial=initial)
    if request.method == 'POST' and form.is_valid():
        result = form.save(commit=False)
        result.entered_by = request.user
        result.result_status = 'draft'
        result.save()
        log_action(request.user, 'result_entry', 'result', result.pk,
                   f'Entered result for {result.course.course_code}', request)
        messages.success(request, 'Result saved as a draft.')
        return redirect('results:detail', pk=result.pk)
    return render(request, 'results/form.html', {'form': form, 'mode': 'create', 'active_nav': 'results'})


@staff_required
def result_edit(request, pk):
    result = get_object_or_404(Result, pk=pk)
    if result.result_status != 'draft' and not is_admin(request.user):
        messages.error(request, 'Only draft results can be edited. Approved results are locked.')
        return redirect('results:detail', pk=result.pk)

    form = ResultForm(request.POST or None, instance=result)
    if request.method == 'POST' and form.is_valid():
        result = form.save()
        log_action(request.user, 'result_modify', 'result', result.pk,
                   f'Updated result for {result.course.course_code}', request)
        messages.success(request, 'Result updated.')
        return redirect('results:detail', pk=result.pk)
    return render(request, 'results/form.html', {
        'form': form, 'result': result, 'mode': 'edit', 'active_nav': 'results',
    })


TRANSITIONS = {
    'submit': ('draft', 'submitted', 'result_submit', 'submitted_at', 'Result submitted for verification.'),
    'verify': ('submitted', 'verified', 'result_approve', 'verified_at', 'Result verified.'),
    'approve': ('verified', 'approved', 'result_approve', 'approved_at', 'Result approved.'),
    'publish': ('approved', 'published', 'result_publish', 'published_at', 'Result published to the student.'),
}


@require_POST
def result_workflow(request, pk):
    if not is_staff_member(request.user):
        raise PermissionDenied('Staff access is required.')
    result = get_object_or_404(Result, pk=pk)
    action = request.POST.get('action', '')
    transition = TRANSITIONS.get(action)
    if not transition:
        messages.error(request, 'Unknown workflow action.')
        return redirect('results:detail', pk=result.pk)

    required_status, next_status, audit_action, timestamp_field, message = transition
    if action in ('verify', 'approve', 'publish') and not is_manager(request.user):
        raise PermissionDenied('Registrar access is required for this action.')
    if result.result_status != required_status:
        messages.error(request, f'This result is “{result.get_result_status_display()}” and cannot move to that stage.')
        return redirect('results:detail', pk=result.pk)

    previous = result.result_status
    result.result_status = next_status
    setattr(result, timestamp_field, timezone.now())
    result.save()

    ResultHistory.objects.create(
        result=result,
        previous_status=previous,
        new_status=next_status,
        changed_by=request.user,
        reason=f'Workflow action: {action}',
        previous_total_score=result.total_score,
        previous_grade=result.grade,
    )
    log_action(request.user, audit_action, 'result', result.pk,
               f'{result.course.course_code}: {previous} → {next_status}', request)

    if wants_htmx(request):
        from django.urls import reverse
        return htmx_response(message, redirect=reverse('results:detail', args=[result.pk]))
    messages.success(request, message)
    return redirect('results:detail', pk=result.pk)


@require_POST
def result_delete(request, pk):
    if not is_admin(request.user):
        raise PermissionDenied('Only an administrator can delete a result.')
    result = get_object_or_404(Result, pk=pk)
    course = result.course.course_code
    result.delete()
    messages.success(request, f'Result for “{course}” deleted.')
    return redirect('results:list')
