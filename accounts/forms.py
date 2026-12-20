from django import forms

from accounts.models import Account, UserRole
from students.models import StudentProfile


INPUT = (
    'w-full rounded-xl border border-slate-200 bg-white px-3.5 py-2.5 text-sm text-slate-900 '
    'shadow-sm transition placeholder:text-slate-400 focus:border-brand-500 focus:outline-none '
    'focus:ring-4 focus:ring-brand-500/10'
)


class LoginForm(forms.Form):
    email = forms.EmailField(
        label='Email address',
        widget=forms.EmailInput(attrs={
            'class': INPUT, 'placeholder': 'you@institution.edu', 'autocomplete': 'email', 'autofocus': True,
        }),
    )
    password = forms.CharField(
        label='Password',
        widget=forms.PasswordInput(attrs={
            'class': INPUT, 'placeholder': '••••••••', 'autocomplete': 'current-password',
        }),
    )
    remember_me = forms.BooleanField(required=False, initial=True)


class AccountForm(forms.ModelForm):
    password = forms.CharField(
        required=False, label='Password',
        widget=forms.PasswordInput(attrs={'class': INPUT, 'placeholder': 'Leave blank to keep current password'}),
        help_text='At least 8 characters. Leave blank when editing to keep the current password.',
    )
    confirm_password = forms.CharField(
        required=False, label='Confirm password',
        widget=forms.PasswordInput(attrs={'class': INPUT, 'placeholder': 'Repeat the password'}),
    )

    class Meta:
        model = Account
        fields = ['first_name', 'last_name', 'email', 'role', 'matriculation_number', 'employee_id', 'is_active']
        widgets = {
            'first_name': forms.TextInput(attrs={'class': INPUT, 'placeholder': 'First name'}),
            'last_name': forms.TextInput(attrs={'class': INPUT, 'placeholder': 'Last name'}),
            'email': forms.EmailInput(attrs={'class': INPUT, 'placeholder': 'name@institution.edu'}),
            'role': forms.Select(attrs={'class': INPUT}),
            'matriculation_number': forms.TextInput(attrs={'class': INPUT, 'placeholder': 'e.g. CSC/2024/001'}),
            'employee_id': forms.TextInput(attrs={'class': INPUT, 'placeholder': 'e.g. STF-0042'}),
            'is_active': forms.CheckboxInput(attrs={'class': 'h-4 w-4 rounded border-slate-300 text-brand-600 focus:ring-brand-500'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['role'].choices = UserRole.choices
        self.fields['matriculation_number'].required = False
        self.fields['employee_id'].required = False
        self.fields['is_active'].initial = True if not self.instance.pk else self.instance.is_active

    def clean(self):
        cleaned = super().clean()
        password = cleaned.get('password')
        confirm = cleaned.get('confirm_password')
        if password and len(password) < 8:
            self.add_error('password', 'Use at least 8 characters.')
        if password != confirm:
            self.add_error('confirm_password', 'The two passwords do not match.')
        email = cleaned.get('email')
        if email:
            qs = Account.objects.filter(email__iexact=email)
            if self.instance.pk:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                self.add_error('email', 'An account with this email already exists.')
        return cleaned

    def save(self, commit=True):
        account = super().save(commit=False)
        account.username = account.email
        password = self.cleaned_data.get('password')
        if password:
            account.set_password(password)
        if commit:
            account.save()
        return account


class ProfileForm(forms.ModelForm):
    class Meta:
        model = Account
        fields = ['first_name', 'last_name', 'email', 'profile_photo']
        widgets = {
            'first_name': forms.TextInput(attrs={'class': INPUT}),
            'last_name': forms.TextInput(attrs={'class': INPUT}),
            'email': forms.EmailInput(attrs={'class': INPUT}),
            'profile_photo': forms.ClearableFileInput(attrs={'class': 'block w-full text-sm text-slate-500'}),
        }


class StudentProfileForm(forms.ModelForm):
    class Meta:
        model = StudentProfile
        fields = ['phone_number', 'address', 'date_of_birth', 'gender', 'profile_photo']
        widgets = {
            'phone_number': forms.TextInput(attrs={'class': INPUT, 'placeholder': '+234 ...'}),
            'address': forms.Textarea(attrs={'class': INPUT, 'rows': 3}),
            'date_of_birth': forms.DateInput(attrs={'class': INPUT, 'type': 'date'}, format='%Y-%m-%d'),
            'gender': forms.Select(attrs={'class': INPUT}),
            'profile_photo': forms.ClearableFileInput(attrs={'class': 'block w-full text-sm text-slate-500'}),
        }
