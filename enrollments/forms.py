from django import forms

from accounts.models import Account
from academics.models import AcademicSession, Semester
from courses.models import Course
from enrollments.models import Enrollment


INPUT = (
    'w-full rounded-xl border border-slate-200 bg-white px-3.5 py-2.5 text-sm text-slate-900 '
    'shadow-sm transition placeholder:text-slate-400 focus:border-brand-500 focus:outline-none '
    'focus:ring-4 focus:ring-brand-500/10'
)
SELECT = INPUT + ' pr-9'


class EnrollmentForm(forms.ModelForm):
    class Meta:
        model = Enrollment
        fields = ['student', 'course', 'academic_session', 'semester', 'enrollment_status', 'credit_units', 'earned_credits', 'notes']
        widgets = {
            'student': forms.Select(attrs={'class': SELECT}),
            'course': forms.Select(attrs={'class': SELECT}),
            'academic_session': forms.Select(attrs={'class': SELECT}),
            'semester': forms.Select(attrs={'class': SELECT}),
            'enrollment_status': forms.Select(attrs={'class': SELECT}),
            'credit_units': forms.NumberInput(attrs={'class': INPUT, 'min': 1}),
            'earned_credits': forms.NumberInput(attrs={'class': INPUT, 'min': 0}),
            'notes': forms.Textarea(attrs={'class': INPUT, 'rows': 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['student'].queryset = Account.objects.filter(role='student').order_by('last_name', 'first_name')
        self.fields['student'].label_from_instance = lambda obj: f'{obj.get_full_name()} · {obj.matriculation_number or obj.email}'
        self.fields['course'].queryset = Course.objects.filter(is_active=True).select_related('department').order_by('course_code')
        self.fields['course'].label_from_instance = lambda obj: f'{obj.course_code} — {obj.course_title}'
        for name in ('student', 'course', 'academic_session', 'semester'):
            self.fields[name].empty_label = '— Select —'
        self.fields['credit_units'].required = False
        self.fields['earned_credits'].required = False

    def clean(self):
        cleaned = super().clean()
        student = cleaned.get('student')
        course = cleaned.get('course')
        session = cleaned.get('academic_session')
        semester = cleaned.get('semester')
        if student and course and session and semester:
            qs = Enrollment.objects.filter(student=student, course=course, academic_session=session, semester=semester)
            if self.instance.pk:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                self.add_error(None, 'This student is already enrolled in this course for the selected session and semester.')
        return cleaned

    def save(self, commit=True):
        enrollment = super().save(commit=False)
        if not enrollment.credit_units:
            enrollment.credit_units = enrollment.course.credit_units
        if enrollment.enrollment_status == 'completed':
            if enrollment.earned_credits is None:
                enrollment.earned_credits = enrollment.credit_units
        else:
            enrollment.earned_credits = enrollment.earned_credits or 0
        if commit:
            enrollment.save()
        return enrollment
