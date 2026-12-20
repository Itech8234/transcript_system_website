"""
Accounts views: email login with lockout, profile, password and user administration.
"""
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import PasswordChangeForm
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from core.access import is_admin
from core.utils import get_client_ip, htmx_response, log_action, wants_htmx

from .forms import AccountForm, LoginForm, ProfileForm, StudentProfileForm
from .models import Account, StaffAccount, StudentAccount


def login_view(request):
    if request.user.is_authenticated:
        return redirect('core:dashboard')

    form = LoginForm(request.POST or None)
    next_url = request.GET.get('next') or request.POST.get('next') or ''

    if request.method == 'POST' and form.is_valid():
        email = form.cleaned_data['email'].strip()
        password = form.cleaned_data['password']
        account = Account.objects.filter(email__iexact=email).first()

        if account and account.lock_until and account.lock_until > timezone.now():
            wait = int((account.lock_until - timezone.now()).total_seconds() // 60) + 1
            form.add_error(None, f'This account is temporarily locked. Try again in about {wait} minute(s).')
        else:
            user = authenticate(request, username=email, password=password)
            if user is not None:
                if not user.is_active:
                    form.add_error(None, 'This account has been deactivated. Contact the registry.')
                else:
                    login(request, user)
                    user.last_ip_address = get_client_ip(request)
                    user.save(update_fields=['last_ip_address'])
                    if hasattr(user, 'reset_login_attempts'):
                        user.reset_login_attempts()
                    if not form.cleaned_data.get('remember_me'):
                        request.session.set_expiry(0)
                    log_action(user, 'login', 'account', user.pk, 'Signed in', request)
                    return redirect(next_url or 'core:dashboard')
            else:
                if account:
                    account.increment_login_attempts()
                    if account.lock_until and account.lock_until > timezone.now():
                        form.add_error(None, 'Too many failed attempts. This account is locked for 30 minutes.')
                    log_action(account, 'failed_login', 'account', account.pk, 'Failed sign-in attempt', request)
                form.add_error(None, 'Invalid email address or password.')

    return render(request, 'accounts/login.html', {'form': form, 'next': next_url})


def logout_view(request):
    if request.user.is_authenticated:
        log_action(request.user, 'logout', 'account', request.user.pk, 'Signed out', request)
    logout(request)
    return redirect('accounts:login')


@login_required
def profile_view(request):
    profile = getattr(request.user, 'student_profile', None)
    account_form = ProfileForm(instance=request.user)
    profile_form = StudentProfileForm(instance=profile) if profile else None

    if request.method == 'POST':
        section = request.POST.get('section', 'account')
        if section == 'student' and profile:
            profile_form = StudentProfileForm(request.POST, request.FILES, instance=profile)
            if profile_form.is_valid():
                profile_form.save()
                messages.success(request, 'Personal details updated.')
                return redirect('accounts:profile')
        else:
            account_form = ProfileForm(request.POST, request.FILES, instance=request.user)
            if account_form.is_valid():
                account = account_form.save(commit=False)
                account.username = account.email
                account.save()
                messages.success(request, 'Account details updated.')
                return redirect('accounts:profile')

    return render(request, 'accounts/profile.html', {
        'account_form': account_form,
        'profile_form': profile_form,
        'profile': profile,
        'active_nav': 'profile',
    })


@login_required
def password_change(request):
    form = PasswordChangeForm(request.user, request.POST or None)
    if request.method == 'POST' and form.is_valid():
        user = form.save()
        update_session_auth_hash(request, user)
        log_action(user, 'user_modify', 'account', user.pk, 'Password changed', request)
        messages.success(request, 'Your password has been updated.')
        return redirect('accounts:profile')
    for field in form.fields.values():
        field.widget.attrs['class'] = (
            'w-full rounded-xl border border-slate-200 bg-white px-3.5 py-2.5 text-sm text-slate-900 '
            'shadow-sm transition focus:border-brand-500 focus:outline-none focus:ring-4 focus:ring-brand-500/10'
        )
    return render(request, 'accounts/password_change.html', {'form': form, 'active_nav': 'profile'})


def _require_admin(request):
    if not is_admin(request.user):
        from django.core.exceptions import PermissionDenied
        raise PermissionDenied('Administrator access is required.')


@login_required
def user_list(request):
    _require_admin(request)
    queryset = Account.objects.all().order_by('-date_joined')
    query = (request.GET.get('q') or '').strip()
    role = (request.GET.get('role') or '').strip()
    status = (request.GET.get('status') or '').strip()
    if query:
        queryset = queryset.filter(
            Q(first_name__icontains=query) | Q(last_name__icontains=query)
            | Q(email__icontains=query) | Q(matriculation_number__icontains=query)
        )
    if role:
        queryset = queryset.filter(role=role)
    if status == 'active':
        queryset = queryset.filter(is_active=True)
    elif status == 'inactive':
        queryset = queryset.filter(is_active=False)

    page = Paginator(queryset, 12).get_page(request.GET.get('page'))
    return render(request, 'accounts/user_list.html', {
        'page_obj': page, 'rows': page.object_list, 'q': query,
        'role': role, 'status': status, 'active_nav': 'users',
    })


@login_required
def user_form(request, pk=None):
    _require_admin(request)
    account = get_object_or_404(Account, pk=pk) if pk else None
    form = AccountForm(request.POST or None, request.FILES or None, instance=account)

    if request.method == 'POST' and form.is_valid():
        saved = form.save()
        _sync_profiles(saved)
        log_action(
            request.user,
            'user_create' if not account else 'user_modify',
            'account', saved.pk,
            f'{"Created" if not account else "Updated"} account {saved.email}',
            request,
        )
        messages.success(request, f'Account “{saved.get_full_name() or saved.email}” saved.')
        return redirect('accounts:user_list')

    return render(request, 'accounts/user_form.html', {
        'form': form, 'account': account, 'active_nav': 'users',
    })


def _sync_profiles(account):
    """Keep the student/staff side tables aligned with the account role and identifiers."""
    if account.role == 'student':
        fallback = account.matriculation_number or f'STU{account.pk:05d}'
        student_account, _ = StudentAccount.objects.get_or_create(
            user=account, defaults={'student_id': fallback, 'admission_year': timezone.localdate().year},
        )
        if account.matriculation_number and student_account.student_id != account.matriculation_number:
            student_account.student_id = account.matriculation_number
            student_account.save(update_fields=['student_id'])
        profile = getattr(account, 'student_profile', None)
        if profile and account.matriculation_number and profile.matriculation_number != account.matriculation_number:
            profile.matriculation_number = account.matriculation_number
            profile.save(update_fields=['matriculation_number'])
    elif account.role == 'academic_staff':
        StaffAccount.objects.get_or_create(
            user=account,
            defaults={
                'employee_id': account.employee_id or f'STF{account.pk:05d}',
                'hire_date': timezone.localdate(),
            },
        )


@login_required
@require_POST
def user_toggle(request, pk):
    _require_admin(request)
    account = get_object_or_404(Account, pk=pk)
    if account.pk == request.user.pk:
        return htmx_response('You cannot deactivate your own account.', toast_type='error')
    account.is_active = not account.is_active
    account.save(update_fields=['is_active'])
    action = 'activated' if account.is_active else 'deactivated'
    log_action(request.user, 'user_deactivate', 'account', account.pk, f'Account {action}', request)
    return htmx_response(f'Account {action}.', refresh=True)
