"""
Transcript request and issuance views.

Workflow: pending → under_review → approved → completed (issued), or rejected.
PDF generation is handled by transcripts.services.TranscriptEngine.
"""
import os

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from core.access import is_manager, is_staff_member, manager_required
from core.utils import htmx_response, log_action, wants_htmx

from academics.models import AcademicSession
from .forms import TranscriptRequestForm
from .models import (
    TranscriptIssuance, TranscriptRequest, TranscriptRequestStatus, TranscriptVerification,
)
from .services import TranscriptEngine


def _can_view(user, request_obj):
    return is_staff_member(user) or request_obj.student_id == user.id


def transcript_list(request):
    if not request.user.is_authenticated:
        return redirect('accounts:login')

    queryset = (
        TranscriptRequest.objects.select_related('student', 'processed_by')
        .order_by('-request_date')
    )
    if request.user.role == 'student':
        queryset = queryset.filter(student=request.user)

    query = (request.GET.get('q') or '').strip()
    status = (request.GET.get('status') or '').strip()
    purpose = (request.GET.get('purpose') or '').strip()

    if query:
        queryset = queryset.filter(
            Q(transcript_reference__icontains=query)
            | Q(student__first_name__icontains=query)
            | Q(student__last_name__icontains=query)
            | Q(student__matriculation_number__icontains=query)
            | Q(destination__icontains=query)
        )
    if status:
        queryset = queryset.filter(status=status)
    if purpose:
        queryset = queryset.filter(purpose=purpose)

    page = Paginator(queryset, 12).get_page(request.GET.get('page'))
    counts = {
        key: queryset.model.objects.filter(**({'student': request.user} if request.user.role == 'student' else {})).filter(status=key).count()
        for key in ['pending', 'under_review', 'approved', 'processing', 'completed', 'rejected']
    }

    context = {
        'page_obj': page,
        'rows': page.object_list,
        'q': query,
        'status': status,
        'purpose': purpose,
        'counts': counts,
        'status_steps': [
            ('pending', 'Pending'), ('under_review', 'Under review'), ('approved', 'Approved'),
            ('processing', 'Processing'), ('completed', 'Completed'), ('rejected', 'Rejected'),
        ],
        'active_nav': 'transcripts',
        'is_student_view': request.user.role == 'student',
    }
    from transcripts.models import TranscriptRequestPurpose
    context['purpose_choices'] = TranscriptRequestPurpose.choices
    template = 'transcripts/_list_panel.html' if request.headers.get('HX-Request') == 'true' else 'transcripts/list.html'
    return render(request, template, context)


def transcript_create(request):
    if not request.user.is_authenticated:
        return redirect('accounts:login')

    is_student = request.user.role == 'student'
    form = TranscriptRequestForm(
        request.POST or None,
        allow_student_choice=not is_student,
    )
    if request.method == 'POST' and form.is_valid():
        obj = form.save(commit=False)
        obj.student = request.user if is_student else form.cleaned_data['student']
        obj.requested_by = request.user
        obj.status = TranscriptRequestStatus.PENDING
        obj.save()
        log_action(request.user, 'transcript_request', 'transcript_request', obj.pk,
                   f'Created transcript request for {obj.student.get_full_name()}', request)
        messages.success(request, 'Transcript request submitted. The registry will review it shortly.')
        return redirect('transcripts:detail', pk=obj.pk)

    return render(request, 'transcripts/create.html', {
        'form': form,
        'is_student_view': is_student,
        'active_nav': 'transcripts',
    })


def transcript_detail(request, pk):
    obj = get_object_or_404(
        TranscriptRequest.objects.select_related('student', 'processed_by', 'requested_by'),
        pk=pk,
    )
    if not _can_view(request.user, obj):
        raise PermissionDenied('You can only view your own transcript requests.')

    issuance = getattr(obj, 'issuance_record', None)
    verification = getattr(issuance, 'verification', None) if issuance else None

    timeline = [
        {'key': 'pending', 'label': 'Request submitted', 'done': True, 'timestamp': obj.request_date},
        {'key': 'under_review', 'label': 'Under review', 'done': obj.status in ('under_review', 'approved', 'processing', 'completed'),
         'timestamp': None},
        {'key': 'approved', 'label': 'Approved', 'done': obj.status in ('approved', 'processing', 'completed'),
         'timestamp': obj.decision_date if obj.status in ('approved', 'processing', 'completed') else None},
        {'key': 'completed', 'label': 'Issued', 'done': obj.status == 'completed',
         'timestamp': obj.pdf_generated_at or (issuance.issue_date if issuance else None)},
    ]

    return render(request, 'transcripts/detail.html', {
        'transcript': obj,
        'issuance': issuance,
        'verification': verification,
        'timeline': timeline,
        'is_owner': obj.student_id == request.user.id,
        'can_manage': is_manager(request.user),
        'can_process': is_staff_member(request.user),
        'active_nav': 'transcripts',
    })


TRANSITIONS = {
    'review': ('pending', 'under_review', 'transcript_review', 'Request moved under review.'),
    'approve': (('pending', 'under_review'), 'approved', 'transcript_approve', 'Transcript request approved.'),
    'reject': (('pending', 'under_review', 'approved'), 'rejected', 'transcript_reject', 'Transcript request rejected.'),
    'process': ('approved', 'processing', 'transcript_process', 'Transcript moved to processing.'),
}


@require_POST
def transcript_workflow(request, pk):
    if not is_staff_member(request.user):
        raise PermissionDenied('Staff access is required.')
    obj = get_object_or_404(TranscriptRequest, pk=pk)
    action = request.POST.get('action', '')
    transition = TRANSITIONS.get(action)
    if not transition:
        messages.error(request, 'Unknown workflow action.')
        return redirect('transcripts:detail', pk=obj.pk)

    required, next_status, audit_action, message = transition
    if action in ('approve', 'reject') and not is_manager(request.user):
        raise PermissionDenied('Registrar access is required for this decision.')
    if isinstance(required, tuple):
        allowed = obj.status in required
    else:
        allowed = obj.status == required
    if not allowed:
        messages.error(request, f'This request is “{obj.get_status_display()}” and cannot move to that stage.')
        return redirect('transcripts:detail', pk=obj.pk)

    obj.status = next_status
    if action in ('approve', 'reject'):
        obj.decision_date = timezone.now()
        obj.processed_by = request.user
    if action == 'reject':
        obj.rejection_reason = request.POST.get('rejection_reason', '').strip() or 'No reason provided.'
    obj.save()
    log_action(request.user, audit_action, 'transcript_request', obj.pk,
               f'{obj.transcript_reference or obj.pk}: {next_status}', request)

    if wants_htmx(request):
        return htmx_response(message, redirect=reverse('transcripts:detail', args=[obj.pk]))
    messages.success(request, message)
    return redirect('transcripts:detail', pk=obj.pk)


@require_POST
def transcript_generate(request, pk):
    if not is_manager(request.user):
        raise PermissionDenied('Registrar access is required to issue transcripts.')
    obj = get_object_or_404(TranscriptRequest, pk=pk)

    def finish(message, error=False):
        if wants_htmx(request):
            return htmx_response(
                message,
                redirect=reverse('transcripts:detail', args=[obj.pk]),
                toast_type='error' if error else 'success',
            )
        (messages.error if error else messages.success)(request, message)
        return redirect('transcripts:detail', pk=obj.pk)

    if obj.status not in ('approved', 'processing'):
        return finish('Only approved requests can be issued.', error=True)

    existing = getattr(obj, 'issuance_record', None)
    if existing:
        # Reissue: regenerate the PDF against the existing issuance record.
        template_data = TranscriptEngine.prepare_transcript_data(obj)
        pdf_result = TranscriptEngine.generate_pdf(obj, template_data)
        if not pdf_result['success']:
            return finish(f'PDF generation failed: {pdf_result.get("error", "unknown error")}', error=True)
        existing.pdf_file = pdf_result['pdf_file']
        existing.reissue_count += 1
        existing.issued_by = request.user
        existing.save()
        obj.pdf_file = existing.pdf_file.name
        obj.pdf_generated_at = timezone.now()
        obj.status = 'completed'
        obj.processed_by = request.user
        obj.save()
        log_action(request.user, 'transcript_generate', 'transcript_request', obj.pk,
                   f'Reissued transcript {existing.transcript_reference}', request)
        return finish('Transcript reissued and PDF regenerated.')

    result = TranscriptEngine.issue_transcript(obj, issued_by=request.user)
    if result['success']:
        log_action(request.user, 'transcript_generate', 'transcript_request', obj.pk,
                   f'Issued transcript {result["reference_number"]}', request)
        return finish(f'Transcript issued successfully · {result["reference_number"]}.')
    return finish(result.get('message', 'Transcript issuance failed.'), error=True)


def transcript_download(request, pk):
    obj = get_object_or_404(TranscriptRequest.objects.select_related('student'), pk=pk)
    if not _can_view(request.user, obj):
        raise PermissionDenied('You cannot download this transcript.')

    pdf_file = obj.pdf_file
    if not pdf_file and getattr(obj, 'issuance_record', None):
        pdf_file = obj.issuance_record.pdf_file
    if not pdf_file:
        raise Http404('No PDF is available for this transcript yet.')

    obj.download_count += 1
    obj.save(update_fields=['download_count'])
    filename = os.path.basename(pdf_file.name)
    return FileResponse(pdf_file.open('rb'), as_attachment=True, filename=filename, content_type='application/pdf')


def transcript_preview(request, pk):
    obj = get_object_or_404(TranscriptRequest.objects.select_related('student'), pk=pk)
    if not _can_view(request.user, obj):
        raise PermissionDenied('You cannot preview this transcript.')
    try:
        data = TranscriptEngine.prepare_transcript_data(obj)
    except Exception as exc:
        messages.error(request, f'Could not prepare transcript data: {exc}')
        return redirect('transcripts:detail', pk=obj.pk)
    return render(request, 'transcripts/preview.html', {'data': data, 'transcript': obj})


def verify_transcript(request, code):
    """Public verification endpoint — no authentication required."""
    verification = (
        TranscriptVerification.objects.select_related(
            'transcript_issuance', 'transcript_issuance__issued_to', 'transcript_issuance__transcript_request'
        )
        .filter(verification_code__iexact=code.strip())
        .first()
    )
    if verification is None:
        verification = (
            TranscriptVerification.objects.select_related(
                'transcript_issuance', 'transcript_issuance__issued_to', 'transcript_issuance__transcript_request'
            )
            .filter(transcript_issuance__transcript_reference__iexact=code.strip())
            .first()
        )

    return render(request, 'transcripts/verify.html', {
        'code': code,
        'verification': verification,
        'issuance': verification.transcript_issuance if verification else None,
        'is_valid': bool(verification and verification.verification_status),
    })
