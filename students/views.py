"""
Student management views: searchable directory, academic record and profile editing.
"""
from collections import OrderedDict

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from core.access import is_admin, is_manager, is_staff_member, manager_required, staff_required
from core.utils import log_action

from academics.models import Department
from enrollments.models import Enrollment
from results.models import Result
from transcripts.models import TranscriptRequest

from .forms import StudentForm
from .models import StudentProfile


def _cgpa(student):
    try:
        from gpa_calculator.services import calculate_cgpa
        return calculate_cgpa(student)
    except Exception:
        return {'cumulative_gpa': 0, 'total_credits_registered': 0, 'total_credits_earned': 0}


@staff_required
def student_list(request):
    queryset = (
        StudentProfile.objects.select_related(
            'user', 'faculty', 'department', 'programme', 'academic_level', 'current_academic_session'
        ).order_by('user__last_name', 'user__first_name')
    )
    query = (request.GET.get('q') or '').strip()
    status = (request.GET.get('status') or '').strip()
    department = (request.GET.get('department') or '').strip()
    level = (request.GET.get('level') or '').strip()

    if query:
        queryset = queryset.filter(
            Q(user__first_name__icontains=query)
            | Q(user__last_name__icontains=query)
            | Q(user__email__icontains=query)
            | Q(matriculation_number__icontains=query)
        )
    if status:
        queryset = queryset.filter(student_status=status)
    if department:
        queryset = queryset.filter(department_id=department)
    if level:
        queryset = queryset.filter(academic_level_id=level)

    page = Paginator(queryset, 12).get_page(request.GET.get('page'))
    for profile in page.object_list:
        profile.cgpa_value = _cgpa(profile.user)['cumulative_gpa']

    context = {
        'page_obj': page,
        'rows': page.object_list,
        'q': query,
        'status': status,
        'department': department,
        'level': level,
        'departments': Department.objects.order_by('name'),
        'active_nav': 'students',
        'total_count': StudentProfile.objects.count(),
    }
    template = 'students/_list_panel.html' if request.headers.get('HX-Request') == 'true' else 'students/list.html'
    return render(request, template, context)


def _can_view(user, profile):
    return is_staff_member(user) or (getattr(user, 'role', None) == 'student' and profile.user_id == user.id)


def student_detail(request, pk):
    profile = get_object_or_404(
        StudentProfile.objects.select_related(
            'user', 'faculty', 'department', 'programme', 'academic_level',
            'current_academic_session', 'current_semester',
        ),
        pk=pk,
    )
    if not _can_view(request.user, profile):
        raise PermissionDenied('You can only view your own academic record.')

    enrollments = list(
        Enrollment.objects.filter(student=profile.user)
        .select_related('course', 'academic_session', 'semester')
        .order_by('academic_session__start_date', 'semester__ordinal', 'course__course_code')
    )
    results = {
        r.course_id: r
        for r in Result.objects.filter(course_id__in=[e.course_id for e in enrollments])
        .select_related('course')
    }

    groups = OrderedDict()
    for enrollment in enrollments:
        key = (enrollment.academic_session_id, enrollment.semester_id)
        if key not in groups:
            groups[key] = {
                'session': enrollment.academic_session,
                'semester': enrollment.semester,
                'enrollments': [],
                'credits': 0,
                'earned': 0,
                'gpa': 0,
            }
        row = groups[key]
        enrollment.result_record = results.get(enrollment.course_id)
        row['enrollments'].append(enrollment)
        row['credits'] += enrollment.credit_units
        if enrollment.result_record and (enrollment.result_record.grade_point or 0) > 0:
            row['earned'] += enrollment.credit_units

    from gpa_calculator.services import calculate_semester_gpa
    for (session_id, semester_id), row in groups.items():
        try:
            snapshot = calculate_semester_gpa(profile.user, row['session'], row['semester'])
            row['gpa'] = snapshot['semester_gpa']
        except Exception:
            row['gpa'] = 0

    cgpa = _cgpa(profile.user)
    gpa_trend = [
        {
            'label': f"{row['session'].name} · {row['semester'].name}",
            'short': row['session'].name.split('/')[0][-2:] + '·' + row['semester'].name[:1],
            'gpa': row['gpa'],
        }
        for row in groups.values()
    ]

    context = {
        'profile': profile,
        'student': profile.user,
        'cgpa': cgpa,
        'groups': list(groups.values()),
        'gpa_trend': gpa_trend,
        'transcript_requests': TranscriptRequest.objects.filter(student=profile.user).order_by('-request_date')[:6],
        'history': profile.history.select_related('changed_by').order_by('-change_date')[:6],
        'emergency_contacts': profile.emergency_contacts.all(),
        'can_edit': is_manager(request.user),
        'is_own_record': request.user.id == profile.user_id,
        'active_nav': 'students',
    }
    return render(request, 'students/detail.html', context)


def my_record(request):
    profile = getattr(request.user, 'student_profile', None)
    if profile is None:
        messages.info(request, 'Your student profile is still being prepared. Contact the registry.')
        return redirect('core:dashboard')
    return redirect('students:detail', pk=profile.pk)


@manager_required
def student_create(request):
    form = StudentForm(request.POST or None, request.FILES or None)
    if request.method == 'POST' and form.is_valid():
        profile = form.save()
        log_action(request.user, 'student_create', 'student', profile.pk,
                   f'Created student {profile.user.get_full_name()}', request)
        messages.success(request, f'Student “{profile.user.get_full_name()}” created successfully.')
        return redirect('students:detail', pk=profile.pk)

    return render(request, 'students/form.html', {
        'form': form, 'mode': 'create', 'active_nav': 'students',
    })


@manager_required
def student_edit(request, pk):
    profile = get_object_or_404(StudentProfile.objects.select_related('user'), pk=pk)
    form = StudentForm(request.POST or None, request.FILES or None, instance=profile)
    if request.method == 'POST' and form.is_valid():
        profile = form.save()
        log_action(request.user, 'student_modify', 'student', profile.pk,
                   f'Updated student {profile.user.get_full_name()}', request)
        messages.success(request, 'Student record updated.')
        return redirect('students:detail', pk=profile.pk)

    return render(request, 'students/form.html', {
        'form': form, 'profile': profile, 'mode': 'edit', 'active_nav': 'students',
    })


@require_POST
def student_delete(request, pk):
    if not is_admin(request.user):
        raise PermissionDenied('Only an administrator can remove a student record.')
    profile = get_object_or_404(StudentProfile, pk=pk)
    name = profile.user.get_full_name()
    user = profile.user
    user.delete()
    log_action(request.user, 'user_deactivate', 'student', pk, f'Deleted student {name}', request)
    messages.success(request, f'Student “{name}” removed.')
    return redirect('students:list')
