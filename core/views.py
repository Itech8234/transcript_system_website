"""
Core views: dashboard, global search and system settings.
"""
from django.contrib import messages
from django.db.models import Count, Q
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from core.access import is_admin, is_staff_member, staff_required
from core.forms import BrandingForm, InstitutionForm
from core.models import InstitutionBranding, InstitutionInfo, SystemSettings
from core.utils import log_action

from accounts.models import Account
from academics.models import AcademicLevel, Department, Programme
from audit.models import AuditLog
from courses.models import Course
from enrollments.models import Enrollment
from results.models import GradePointConfig, Result
from students.models import StudentProfile
from transcripts.models import TranscriptRequest


def home(request):
    if request.user.is_authenticated:
        return redirect('core:dashboard')
    return redirect('accounts:login')


def _student_context(user):
    from gpa_calculator.services import calculate_cgpa, calculate_semester_gpa

    profile = getattr(user, 'student_profile', None)
    cgpa = {'cumulative_gpa': 0, 'total_credits_registered': 0, 'total_credits_earned': 0}
    try:
        cgpa = calculate_cgpa(user)
    except Exception:
        pass

    enrollments = (
        Enrollment.objects.filter(student=user)
        .select_related('course', 'course__department', 'academic_session', 'semester')
        .order_by('-academic_session__start_date', 'semester__ordinal', 'course__course_code')
    )
    results = {
        r.course_id: r
        for r in Result.objects.filter(
            course_id__in=[e.course_id for e in enrollments]
        ).select_related('course')
    }

    current_enrollments = list(enrollments[:6])
    for enrollment in current_enrollments:
        enrollment.result_record = results.get(enrollment.course_id)

    semester_keys = []
    seen = set()
    for enrollment in enrollments:
        key = (enrollment.academic_session_id, enrollment.semester_id)
        if key not in seen:
            seen.add(key)
            semester_keys.append((enrollment.academic_session, enrollment.semester))

    gpa_trend = []
    for session, semester in semester_keys[:8]:
        try:
            snapshot = calculate_semester_gpa(user, session, semester)
        except Exception:
            snapshot = {'semester_gpa': 0, 'total_credits_registered': 0, 'total_credits_earned': 0}
        gpa_trend.append({
            'label': f"{session.name} · {semester.name}",
            'short': session.name.split('/')[0][-2:] + '·' + semester.name[:1],
            'gpa': snapshot['semester_gpa'],
            'credits': snapshot['total_credits_registered'],
        })

    requests = TranscriptRequest.objects.filter(student=user).order_by('-request_date')[:5]

    return {
        'profile': profile,
        'cgpa': cgpa,
        'current_enrollments': current_enrollments,
        'gpa_trend': gpa_trend,
        'transcript_requests': requests,
        'student_results': Result.objects.filter(
            course__enrollments__student=user
        ).select_related('course').order_by('-published_at', '-created_at')[:6],
        'has_records': bool(semester_keys),
    }


def _staff_context(request):
    now = timezone.now()
    total_students = StudentProfile.objects.count()
    active_students = StudentProfile.objects.filter(student_status='active').count()
    total_courses = Course.objects.filter(is_active=True).count()
    pending_requests = TranscriptRequest.objects.filter(
        status__in=['pending', 'under_review', 'processing']
    ).count()
    awaiting = Result.objects.filter(result_status__in=['submitted', 'verified', 'approved'])

    status_counts = {
        row['status']: row['n']
        for row in TranscriptRequest.objects.values('status').annotate(n=Count('id'))
    }
    total_requests = sum(status_counts.values()) or 0

    pipeline = []
    for key, label in [
        ('pending', 'Pending'), ('under_review', 'Under review'), ('approved', 'Approved'),
        ('processing', 'Processing'), ('completed', 'Completed'), ('rejected', 'Rejected'),
    ]:
        count = status_counts.get(key, 0)
        pipeline.append({
            'key': key, 'label': label, 'count': count,
            'pct': round((count / total_requests) * 100) if total_requests else 0,
        })

    level_rows = list(
        StudentProfile.objects.values('academic_level__name')
        .annotate(n=Count('id')).order_by('-n')[:6]
    )
    level_max = max([row['n'] for row in level_rows], default=1)
    levels = [
        {
            'label': row['academic_level__name'] or 'Unassigned',
            'count': row['n'],
            'pct': round((row['n'] / level_max) * 100) if level_max else 0,
        }
        for row in level_rows
    ]

    recent_students = (
        StudentProfile.objects.select_related('user', 'department', 'programme', 'academic_level')
        .order_by('-created_at')[:6]
    )

    recent_activity = AuditLog.objects.select_related('user').order_by('-timestamp')[:8]
    recent_requests = (
        TranscriptRequest.objects.select_related('student')
        .order_by('-request_date')[:6]
    )

    monthly = []
    for offset in range(5, -1, -1):
        month = (now - timezone.timedelta(days=offset * 30)).replace(day=1)
        count = StudentProfile.objects.filter(
            created_at__year=month.year, created_at__month=month.month
        ).count()
        monthly.append({'label': month.strftime('%b'), 'count': count})
    month_max = max([row['count'] for row in monthly], default=1)

    return {
        'stats': [
            {'label': 'Total students', 'value': total_students, 'sub': f'{active_students} active',
             'tone': 'brand', 'icon': 'users', 'href': reverse('students:list')},
            {'label': 'Active courses', 'value': total_courses, 'sub': 'Current catalogue',
             'tone': 'sky', 'icon': 'book', 'href': reverse('courses:list')},
            {'label': 'Pending transcripts', 'value': pending_requests, 'sub': 'Awaiting action',
             'tone': 'amber', 'icon': 'document', 'href': reverse('transcripts:list') + '?status=pending'},
            {'label': 'Results in workflow', 'value': awaiting.count(), 'sub': 'Submitted or approved',
             'tone': 'emerald', 'icon': 'chart', 'href': reverse('results:list') + '?status=submitted'},
        ],
        'pipeline': pipeline,
        'total_requests': total_requests,
        'levels': levels,
        'recent_students': recent_students,
        'recent_activity': recent_activity,
        'recent_requests': recent_requests,
        'awaiting_results': awaiting.select_related('course', 'academic_session', 'semester')[:6],
        'monthly': monthly,
        'month_max': month_max or 1,
        'completion_rate': round((status_counts.get('completed', 0) / total_requests) * 100) if total_requests else 0,
    }


def dashboard(request):
    if not request.user.is_authenticated:
        return redirect('accounts:login')

    context = {'active_nav': 'dashboard'}
    if request.user.role == 'student':
        context.update(_student_context(request.user))
        context['mode'] = 'student'
        template = 'core/dashboard_student.html'
    else:
        context.update(_staff_context(request))
        context['mode'] = 'staff'
        template = 'core/dashboard_staff.html'
    return render(request, template, context)


def search(request):
    if not request.user.is_authenticated:
        return redirect('accounts:login')

    query = (request.GET.get('q') or '').strip()
    groups = []
    if len(query) >= 2:
        if is_staff_member(request.user):
            students = StudentProfile.objects.select_related('user', 'department').filter(
                Q(user__first_name__icontains=query)
                | Q(user__last_name__icontains=query)
                | Q(user__email__icontains=query)
                | Q(matriculation_number__icontains=query)
            )[:5]
            courses = Course.objects.filter(
                Q(course_code__icontains=query) | Q(course_title__icontains=query)
            )[:5]
            transcripts = TranscriptRequest.objects.select_related('student').filter(
                Q(transcript_reference__icontains=query)
                | Q(student__first_name__icontains=query)
                | Q(student__last_name__icontains=query)
            )[:4]
        else:
            students = StudentProfile.objects.select_related('user').filter(user=request.user)[:1]
            courses = Course.objects.filter(
                Q(course_code__icontains=query) | Q(course_title__icontains=query)
            )[:4]
            transcripts = TranscriptRequest.objects.filter(
                student=request.user, transcript_reference__icontains=query
            )[:4]

        if students:
            groups.append({'label': 'Students', 'icon': 'users', 'items': [
                {'title': s.user.get_full_name(), 'meta': s.matriculation_number or s.user.email,
                 'href': reverse('students:detail', args=[s.pk])} for s in students
            ]})
        if courses:
            groups.append({'label': 'Courses', 'icon': 'book', 'items': [
                {'title': f'{c.course_code} — {c.course_title}', 'meta': f'{c.credit_units} credit units',
                 'href': reverse('courses:detail', args=[c.pk])} for c in courses
            ]})
        if transcripts:
            groups.append({'label': 'Transcripts', 'icon': 'document', 'items': [
                {'title': t.transcript_reference or f'Request #{t.pk}',
                 'meta': t.student.get_full_name() if is_staff_member(request.user) else t.get_status_display(),
                 'href': reverse('transcripts:detail', args=[t.pk])} for t in transcripts
            ]})

    return render(request, 'core/search_results.html', {'query': query, 'groups': groups})


def settings_view(request):
    if not is_admin(request.user):
        from django.core.exceptions import PermissionDenied
        raise PermissionDenied

    institution = InstitutionInfo.objects.first()
    if institution is None:
        institution = InstitutionInfo.objects.create(name='Your Institution')
    branding, _ = InstitutionBranding.objects.get_or_create(institution=institution)

    institution_form = InstitutionForm(instance=institution)
    branding_form = BrandingForm(instance=branding)

    if request.method == 'POST':
        section = request.POST.get('section')
        if section == 'institution':
            institution_form = InstitutionForm(request.POST, request.FILES, instance=institution)
            if institution_form.is_valid():
                institution_form.save()
                log_action(request.user, 'settings_modify', 'institution', institution.pk,
                           'Institution profile updated', request)
                messages.success(request, 'Institution profile updated.')
                return redirect('core:settings')
        elif section == 'branding':
            branding_form = BrandingForm(request.POST, instance=branding)
            if branding_form.is_valid():
                branding_form.save()
                messages.success(request, 'Branding updated.')
                return redirect('core:settings')

    context = {
        'institution': institution,
        'branding': branding,
        'institution_form': institution_form,
        'branding_form': branding_form,
        'grade_configs': GradePointConfig.objects.order_by('-min_score'),
        'system_settings': SystemSettings.objects.order_by('key'),
        'active_nav': 'settings',
    }
    return render(request, 'core/settings.html', context)


@require_POST
def update_setting(request, pk):
    if not is_admin(request.user):
        from django.core.exceptions import PermissionDenied
        raise PermissionDenied
    setting = SystemSettings.objects.filter(pk=pk).first()
    if setting:
        setting.value = request.POST.get('value', '')
        setting.updated_by = request.user
        setting.save()
        messages.success(request, f'Setting “{setting.key}” updated.')
    return redirect('core:settings')
