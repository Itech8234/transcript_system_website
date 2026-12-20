from django import forms
from django.utils import timezone

from academics.models import AcademicLevel, AcademicSession, Department, Faculty, Programme, Semester
from students.models import StudentProfile


INPUT = (
    'w-full rounded-xl border border-slate-200 bg-white px-3.5 py-2.5 text-sm text-slate-900 '
    'shadow-sm transition placeholder:text-slate-400 focus:border-brand-500 focus:outline-none '
    'focus:ring-4 focus:ring-brand-500/10'
)
SELECT = INPUT + ' pr-9'


class StudentForm(forms.ModelForm):
    first_name = forms.CharField(max_length=150, widget=forms.TextInput(attrs={'class': INPUT, 'placeholder': 'First name'}))
    last_name = forms.CharField(max_length=150, widget=forms.TextInput(attrs={'class': INPUT, 'placeholder': 'Last name'}))
    email = forms.EmailField(widget=forms.EmailInput(attrs={'class': INPUT, 'placeholder': 'student@institution.edu'}))
    password = forms.CharField(
        required=False, label='Temporary password',
        widget=forms.PasswordInput(attrs={'class': INPUT, 'placeholder': 'Minimum 8 characters'}),
        help_text='Required for new students. Leave blank when editing to keep the current password.',
    )

    class Meta:
        model = StudentProfile
        fields = [
            'matriculation_number', 'faculty', 'department', 'programme', 'academic_level',
            'admission_year', 'current_academic_session', 'current_semester', 'student_status',
            'date_of_birth', 'gender', 'phone_number', 'address',
        ]
        widgets = {
            'matriculation_number': forms.TextInput(attrs={'class': INPUT, 'placeholder': 'e.g. CSC/2024/001'}),
            'faculty': forms.Select(attrs={'class': SELECT}),
            'department': forms.Select(attrs={'class': SELECT}),
            'programme': forms.Select(attrs={'class': SELECT}),
            'academic_level': forms.Select(attrs={'class': SELECT}),
            'admission_year': forms.NumberInput(attrs={'class': INPUT, 'placeholder': '2024'}),
            'current_academic_session': forms.Select(attrs={'class': SELECT}),
            'current_semester': forms.Select(attrs={'class': SELECT}),
            'student_status': forms.Select(attrs={'class': SELECT}),
            'date_of_birth': forms.DateInput(attrs={'class': INPUT, 'type': 'date'}, format='%Y-%m-%d'),
            'gender': forms.Select(attrs={'class': SELECT}),
            'phone_number': forms.TextInput(attrs={'class': INPUT, 'placeholder': '+234 ...'}),
            'address': forms.Textarea(attrs={'class': INPUT, 'rows': 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name in ('faculty', 'department', 'programme', 'academic_level', 'current_academic_session', 'current_semester'):
            self.fields[name].required = False
            self.fields[name].empty_label = '— Select —'
        self.fields['student_status'].choices = StudentProfile._meta.get_field('student_status').choices
        self.fields['gender'].choices = [('', '— Select —')] + list(StudentProfile._meta.get_field('gender').choices)

        if self.instance and self.instance.pk:
            account = self.instance.user
            self.fields['first_name'].initial = account.first_name
            self.fields['last_name'].initial = account.last_name
            self.fields['email'].initial = account.email
            self.fields['password'].help_text = 'Leave blank to keep the current password.'

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        from accounts.models import Account
        qs = Account.objects.filter(email__iexact=email)
        if self.instance and self.instance.pk:
            qs = qs.exclude(pk=self.instance.user_id)
        if qs.exists():
            raise forms.ValidationError('An account with this email already exists.')
        return email

    def clean_matriculation_number(self):
        matric = (self.cleaned_data.get('matriculation_number') or '').strip()
        if not matric:
            raise forms.ValidationError('A matriculation number is required.')
        qs = StudentProfile.objects.filter(matriculation_number__iexact=matric)
        if self.instance and self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise forms.ValidationError('This matriculation number is already in use.')
        return matric

    def clean(self):
        cleaned = super().clean()
        password = cleaned.get('password')
        if not (self.instance and self.instance.pk) and not password:
            self.add_error('password', 'Set a temporary password for the new student.')
        if password and len(password) < 8:
            self.add_error('password', 'Use at least 8 characters.')
        return cleaned

    def save(self, commit=True):
        from accounts.models import Account, StudentAccount

        data = self.cleaned_data
        existing_profile = self.instance if self.instance and self.instance.pk else None

        if existing_profile:
            profile = existing_profile
            account = profile.user
        else:
            account = Account(role='student')

        account.first_name = data['first_name']
        account.last_name = data['last_name']
        account.email = data['email']
        account.username = data['email']
        account.matriculation_number = data['matriculation_number']
        account.role = 'student'
        account.is_active = data.get('student_status') != 'deactivated'
        if data.get('password'):
            account.set_password(data['password'])
        account.save()

        student_account = StudentAccount.objects.filter(user=account).first()
        if student_account is None:
            student_account = StudentAccount.objects.create(
                user=account,
                student_id=data['matriculation_number'],
                admission_year=data.get('admission_year') or timezone.localdate().year,
            )

        if not existing_profile:
            profile = StudentProfile.objects.filter(user=account).first()
            if profile is None:
                profile = StudentProfile(
                    user=account,
                    student_account=student_account,
                    matriculation_number=data['matriculation_number'],
                    admission_year=data.get('admission_year') or timezone.localdate().year,
                )

        for field in (
            'matriculation_number', 'faculty', 'department', 'programme', 'academic_level',
            'admission_year', 'current_academic_session', 'current_semester', 'student_status',
            'date_of_birth', 'gender', 'phone_number', 'address',
        ):
            setattr(profile, field, data.get(field))
        profile.student_account = student_account
        profile.save()

        student_account.student_id = data['matriculation_number']
        student_account.admission_year = data.get('admission_year') or timezone.localdate().year
        if data.get('current_academic_session'):
            student_account.current_session = data['current_academic_session'].name
        if data.get('current_semester'):
            student_account.current_semester = data['current_semester'].name
        student_account.save()
        return profile
