"""
Reports and CSV export views.
"""
from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db.models import Avg, Count, Q, Sum
from django.shortcuts import redirect, render

from core.access import is_admin, is_manager, is_staff_member
from core.utils import csv_response, log_action

from accounts.models import Account
from academics.models import AcademicLevel, Department, Faculty, Programme
from audit.models import AuditLog
from courses.models import Course
from enrollments.models import Enrollment
from results.models import Result
from students.models import StudentProfile
from transcripts.models import TranscriptIssuance, TranscriptRequest

from .models import Report, ReportExportFormat


def _student_rows():
    rows = []
    for profile in StudentProfile.objects.select_related(
        'user', 'faculty', 'department', 'programme', 'academic_level'
    ).order_by('user__last_name', 'user__first_name'):
        rows.append([
            profile.matriculation_number,
            profile.user.get_full_name(),
            profile.user.email,
            profile.faculty.name if profile.faculty else '',
            profile.department.name if profile.department else '',
            profile.programme.name if profile.programme else '',
            profile.academic_level.name if profile.academic_level else '',
            profile.admission_year,
            profile.get_student_status_display(),
        ])
    return rows


def _course_rows():
    rows = []
    for course in Course.objects.select_related('department', 'academic_level', 'semester', 'academic_session').order_by('course_code'):
        rows.append([
            course.course_code,
            course.course_title,
            course.credit_units,
            course.department.name if course.department else '',
            course.academic_level.name if course.academic_level else '',
            course.semester.name if course.semester else '',
            course.academic_session.name if course.academic_session else '',
            course.get_course_type_display(),
            'Active' if course.is_active else 'Inactive',
        ])
    return rows


def _enrollment_rows():
    rows = []
    for enrollment in Enrollment.objects.select_related(
        'student', 'course', 'academic_session', 'semester'
    ).order_by('-academic_session__start_date', 'student__last_name'):
        rows.append([
            enrollment.student.get_full_name(),
            enrollment.student.matriculation_number,
            enrollment.course.course_code,
            enrollment.course.course_title,
            enrollment.academic_session.name,
            enrollment.semester.name,
            enrollment.credit_units,
            enrollment.get_enrollment_status_display(),
            enrollment.grade or '',
        ])
    return rows


def _result_rows():
    rows = []
    for result in Result.objects.select_related(
        'course', 'academic_session', 'semester', 'academic_level', 'department', 'entered_by'
    ).order_by('-academic_session__start_date', 'course__course_code'):
        rows.append([
            result.course.course_code,
            result.course.course_title,
            result.academic_session.name,
            result.semester.name,
            result.academic_level.name,
            result.continuous_assessment or '',
            result.examination or '',
            result.total_score or '',
            result.grade,
            result.grade_point or '',
            result.get_result_status_display(),
            result.entered_by.get_full_name() if result.entered_by else '',
        ])
    return rows


def _transcript_rows():
    rows = []
    for item in TranscriptRequest.objects.select_related('student', 'processed_by').order_by('-request_date'):
        rows.append([
            item.transcript_reference or '',
            item.student.get_full_name(),
            item.student.matriculation_number,
            item.get_purpose_display(),
            item.destination,
            item.get_status_display(),
            item.request_date.strftime('%Y-%m-%d %H:%M') if item.request_date else '',
            item.processed_by.get_full_name() if item.processed_by else '',
        ])
    return rows


def _gpa_rows():
    from gpa_calculator.services import calculate_cgpa

    rows = []
    for profile in StudentProfile.objects.select_related('user', 'department', 'programme', 'academic_level').order_by('user__last_name'):
        try:
            cgpa = calculate_cgpa(profile.user)
        except Exception:
            cgpa = {'cumulative_gpa': 0, 'total_credits_registered': 0, 'total_credits_earned': 0}
        rows.append([
            profile.matriculation_number,
            profile.user.get_full_name(),
            profile.department.name if profile.department else '',
            profile.academic_level.name if profile.academic_level else '',
            f"{cgpa['cumulative_gpa']:.2f}",
            cgpa['total_credits_registered'],
            cgpa['total_credits_earned'],
        ])
    return rows


def _audit_rows():
    rows = []
    for entry in AuditLog.objects.select_related('user').order_by('-timestamp'):
        rows.append([
            entry.timestamp.strftime('%Y-%m-%d %H:%M:%S'),
            entry.user.get_full_name() if entry.user else 'System',
            entry.get_action_display(),
            entry.entity_type,
            entry.entity_id,
            entry.description,
            entry.ip_address or '',
        ])
    return rows


REPORTS = {
    'students': {
        'title': 'Student register',
        'description': 'Every student profile with placement, programme and status.',
        'icon': 'users',
        'filename': 'students.csv',
        'headers': ['Matriculation', 'Name', 'Email', 'Faculty', 'Department', 'Programme', 'Level', 'Admission year', 'Status'],
        'rows': _student_rows,
        'admin_only': False,
    },
    'courses': {
        'title': 'Course catalogue',
        'description': 'All courses with credit units and academic placement.',
        'icon': 'book',
        'filename': 'courses.csv',
        'headers': ['Code', 'Title', 'Units', 'Department', 'Level', 'Semester', 'Session', 'Type', 'Status'],
        'rows': _course_rows,
        'admin_only': False,
    },
    'enrollments': {
        'title': 'Course registrations',
        'description': 'Student-to-course registrations with grades where available.',
        'icon': 'clipboard',
        'filename': 'enrollments.csv',
        'headers': ['Student', 'Matriculation', 'Course code', 'Course title', 'Session', 'Semester', 'Units', 'Status', 'Grade'],
        'rows': _enrollment_rows,
        'admin_only': False,
    },
    'results': {
        'title': 'Result register',
        'description': 'Scores, grades and workflow status for every result.',
        'icon': 'chart',
        'filename': 'results.csv',
        'headers': ['Course code', 'Course title', 'Session', 'Semester', 'Level', 'CA', 'Exam', 'Total', 'Grade', 'Points', 'Status', 'Entered by'],
        'rows': _result_rows,
        'admin_only': False,
    },
    'transcripts': {
        'title': 'Transcript requests',
        'description': 'Request history with purpose, destination and status.',
        'icon': 'document',
        'filename': 'transcripts.csv',
        'headers': ['Reference', 'Student', 'Matriculation', 'Purpose', 'Destination', 'Status', 'Requested', 'Processed by'],
        'rows': _transcript_rows,
        'admin_only': False,
    },
    'gpa': {
        'title': 'GPA & CGPA report',
        'description': 'Cumulative grade point averages and credit totals per student.',
        'icon': 'award',
        'filename': 'gpa.csv',
        'headers': ['Matriculation', 'Student', 'Department', 'Level', 'CGPA', 'Credits registered', 'Credits earned'],
        'rows': _gpa_rows,
        'admin_only': False,
    },
    'audit': {
        'title': 'Audit trail',
        'description': 'A complete chronological record of system actions.',
        'icon': 'shield',
        'filename': 'audit-log.csv',
        'headers': ['Timestamp', 'User', 'Action', 'Entity type', 'Entity ID', 'Description', 'IP address'],
        'rows': _audit_rows,
        'admin_only': True,
    },
}


def report_index(request):
    if not request.user.is_authenticated:
        return redirect('accounts:login')
    if not is_staff_member(request.user):
        raise PermissionDenied('Staff access is required for reports.')

    cards = []
    for key, spec in REPORTS.items():
        if spec['admin_only'] and not is_admin(request.user):
            continue
        cards.append({
            'key': key,
            'title': spec['title'],
            'description': spec['description'],
            'icon': spec['icon'],
            'count': len(spec['rows']()),
            'url': f'/reports/export/{key}/',
        })

    stats = {
        'students': StudentProfile.objects.count(),
        'active_students': StudentProfile.objects.filter(student_status='active').count(),
        'courses': Course.objects.filter(is_active=True).count(),
        'enrollments': Enrollment.objects.count(),
        'results': Result.objects.count(),
        'published': Result.objects.filter(result_status='published').count(),
        'transcripts': TranscriptRequest.objects.count(),
        'issued': TranscriptRequest.objects.filter(status='completed').count(),
        'audit_events': AuditLog.objects.count(),
    }

    return render(request, 'reports/index.html', {
        'cards': cards,
        'stats': stats,
        'recent_reports': Report.objects.select_related('generated_by').order_by('-generation_date')[:6],
        'active_nav': 'reports',
    })


def export_report(request, kind):
    if not request.user.is_authenticated:
        return redirect('accounts:login')
    spec = REPORTS.get(kind)
    if spec is None:
        raise PermissionDenied('Unknown report.')
    if spec['admin_only'] and not is_admin(request.user):
        raise PermissionDenied('Administrator access is required for this report.')
    if not is_staff_member(request.user):
        raise PermissionDenied('Staff access is required for reports.')

    rows = spec['rows']()
    Report.objects.create(
        title=spec['title'],
        report_type=kind if kind in dict(Report._meta.get_field('report_type').choices) else 'student_population',
        description=spec['description'],
        generated_by=request.user,
        record_count=len(rows),
        export_format=ReportExportFormat.CSV,
    )
    log_action(request.user, 'report_export', 'report', kind,
               f'Exported {spec["title"]} ({len(rows)} rows)', request)
    return csv_response(spec['filename'], spec['headers'], rows)
