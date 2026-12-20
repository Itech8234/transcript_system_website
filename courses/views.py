"""
Course catalogue views.
"""
from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from core.access import is_manager, is_staff_member, manager_required, staff_required
from core.utils import log_action

from academics.models import AcademicLevel, AcademicSession, Department, Semester
from enrollments.models import Enrollment
from results.models import Result

from .forms import CourseForm
from .models import Course


@staff_required
def course_list(request):
    queryset = (
        Course.objects.select_related('department', 'academic_level', 'semester', 'academic_session', 'programme')
        .annotate(enrollment_count=Count('enrollments'))
        .order_by('course_code')
    )
    query = (request.GET.get('q') or '').strip()
    department = (request.GET.get('department') or '').strip()
    level = (request.GET.get('level') or '').strip()
    session = (request.GET.get('session') or '').strip()

    if query:
        queryset = queryset.filter(Q(course_code__icontains=query) | Q(course_title__icontains=query))
    if department:
        queryset = queryset.filter(department_id=department)
    if level:
        queryset = queryset.filter(academic_level_id=level)
    if session:
        queryset = queryset.filter(academic_session_id=session)

    page = Paginator(queryset, 12).get_page(request.GET.get('page'))
    context = {
        'page_obj': page, 'rows': page.object_list, 'q': query,
        'department': department, 'level': level, 'session': session,
        'departments': Department.objects.order_by('name'),
        'levels': AcademicLevel.objects.order_by('level_number'),
        'sessions': AcademicSession.objects.order_by('-start_date'),
        'total_count': Course.objects.count(),
        'active_nav': 'courses',
    }
    template = 'courses/_list_panel.html' if request.headers.get('HX-Request') == 'true' else 'courses/list.html'
    return render(request, template, context)


def course_detail(request, pk):
    course = get_object_or_404(
        Course.objects.select_related('department', 'programme', 'academic_level', 'semester', 'academic_session'),
        pk=pk,
    )
    enrollments = (
        Enrollment.objects.filter(course=course)
        .select_related('student', 'academic_session', 'semester')
        .order_by('student__last_name', 'student__first_name')
    )
    if request.user.role == 'student':
        enrollments = enrollments.filter(student=request.user)
    results = Result.objects.filter(course=course).select_related('entered_by').order_by('-created_at')

    return render(request, 'courses/detail.html', {
        'course': course,
        'enrollments': enrollments,
        'results': results,
        'enrollment_count': Enrollment.objects.filter(course=course).count(),
        'can_manage': is_manager(request.user),
        'active_nav': 'courses',
    })


@manager_required
def course_create(request):
    form = CourseForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        course = form.save()
        log_action(request.user, 'course_create', 'course', course.pk,
                   f'Created course {course.course_code}', request)
        messages.success(request, f'Course “{course.course_code}” created.')
        return redirect('courses:detail', pk=course.pk)
    return render(request, 'courses/form.html', {'form': form, 'mode': 'create', 'active_nav': 'courses'})


@manager_required
def course_edit(request, pk):
    course = get_object_or_404(Course, pk=pk)
    form = CourseForm(request.POST or None, instance=course)
    if request.method == 'POST' and form.is_valid():
        course = form.save()
        log_action(request.user, 'course_modify', 'course', course.pk,
                   f'Updated course {course.course_code}', request)
        messages.success(request, 'Course updated.')
        return redirect('courses:detail', pk=course.pk)
    return render(request, 'courses/form.html', {'form': form, 'course': course, 'mode': 'edit', 'active_nav': 'courses'})


@require_POST
def course_delete(request, pk):
    if not is_manager(request.user):
        raise PermissionDenied('Registrar access is required.')
    course = get_object_or_404(Course, pk=pk)
    label = course.course_code
    course.delete()
    messages.success(request, f'Course “{label}” removed.')
    return redirect('courses:list')
