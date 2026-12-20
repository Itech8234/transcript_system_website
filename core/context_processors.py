"""
Template context shared by every page: institution identity, navigation counts and role flags.
"""
from django.utils import timezone


def app_shell(request):
    from core.access import is_admin, is_manager, is_staff_member

    context = {
        'institution': None,
        'nav_pending_transcripts': 0,
        'nav_awaiting_results': 0,
        'nav_total_students': 0,
        'nav_unread_activity': 0,
        'is_admin_user': False,
        'is_manager_user': False,
        'is_staff_user': False,
        'is_student_user': False,
        'today': timezone.localdate(),
    }

    user = getattr(request, 'user', None)
    if user and user.is_authenticated:
        context['is_admin_user'] = is_admin(user)
        context['is_manager_user'] = is_manager(user)
        context['is_staff_user'] = is_staff_member(user)
        context['is_student_user'] = getattr(user, 'role', None) == 'student'

    try:
        from core.models import InstitutionInfo
        context['institution'] = InstitutionInfo.objects.first()
    except Exception:
        pass

    if context['is_staff_user']:
        try:
            from transcripts.models import TranscriptRequest
            from results.models import Result
            from students.models import StudentProfile

            context['nav_pending_transcripts'] = TranscriptRequest.objects.filter(
                status__in=['pending', 'under_review', 'processing']
            ).count()
            context['nav_awaiting_results'] = Result.objects.filter(
                result_status__in=['submitted', 'verified', 'approved']
            ).count()
            context['nav_total_students'] = StudentProfile.objects.count()
            context['nav_unread_activity'] = context['nav_pending_transcripts'] + context['nav_awaiting_results']
        except Exception:
            pass

    return context
