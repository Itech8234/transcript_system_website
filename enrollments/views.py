"""
Course registration views.
"""
from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from core.access import is_staff_member, staff_required
from core.utils import log_action

from academics.models import AcademicSession, Semester
from students.models import StudentProfile

from .forms import EnrollmentForm
from .models import Enrollment


def enrollment_list(request):
    if not request.user.is_authenticated:
        from django.contrib.auth.views import redirect_to_login
        return redirect_to_login(request.get_full_path())

    queryset = (
        Enrollment.objects.select_related(
            'student', 'course', 'course__department', 'academic_session', 'semester'
        ).order_by('-academic_session__start_date', 'student__last_name', 'course__course_code')
    )
    if request.user.role == 'student':
        queryset = queryset.filter(student=request.user)

    query = (request.GET.get('q') or '').strip()
    status = (request.GET.get('status') or '').strip()
    session = (request.GET.get('session') or '').strip()
    semester = (request.GET.get('semester') or '').strip()

    if query:
        queryset = queryset.filter(
            Q(student__first_name__icontains=query)
            | Q(student__last_name__icontains=query)
            | Q(student__matriculation_number__icontains=query)
            | Q(course__course_code__icontains=query)
            | Q(course__course_title__icontains=query)
        )
    if status:
        queryset = queryset.filter(enrollment_status=status)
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
        'active_nav': 'enrollments',
        'is_student_view': request.user.role == 'student',
    }
    template = 'enrollments/_list_panel.html' if request.headers.get('HX-Request') == 'true' else 'enrollments/list.html'
    return render(request, template, context)


@staff_required
def enrollment_create(request):
    form = EnrollmentForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        enrollment = form.save()
        log_action(request.user, 'result_entry', 'enrollment', enrollment.pk,
                   f'Registered {enrollment.student.get_full_name()} for {enrollment.course.course_code}', request)
        messages.success(request, 'Enrollment created successfully.')
        return redirect('enrollments:list')
    return render(request, 'enrollments/form.html', {'form': form, 'mode': 'create', 'active_nav': 'enrollments'})


@staff_required
def enrollment_edit(request, pk):
    enrollment = get_object_or_404(Enrollment, pk=pk)
    form = EnrollmentForm(request.POST or None, instance=enrollment)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Enrollment updated.')
        return redirect('enrollments:list')
    return render(request, 'enrollments/form.html', {
        'form': form, 'enrollment': enrollment, 'mode': 'edit', 'active_nav': 'enrollments',
    })


@require_POST
def enrollment_delete(request, pk):
    if not is_staff_member(request.user):
        raise PermissionDenied('Staff access is required.')
    enrollment = get_object_or_404(Enrollment, pk=pk)
    enrollment.delete()
    messages.success(request, 'Enrollment removed.')
    return redirect('enrollments:list')
