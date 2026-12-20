from django import forms

from academics.models import AcademicLevel, AcademicSession, Department, Programme, Semester
from courses.models import Course, CourseType


INPUT = (
    'w-full rounded-xl border border-slate-200 bg-white px-3.5 py-2.5 text-sm text-slate-900 '
    'shadow-sm transition placeholder:text-slate-400 focus:border-brand-500 focus:outline-none '
    'focus:ring-4 focus:ring-brand-500/10'
)
SELECT = INPUT + ' pr-9'


class CourseForm(forms.ModelForm):
    class Meta:
        model = Course
        fields = [
            'course_code', 'course_title', 'course_description', 'credit_units',
            'department', 'programme', 'academic_level', 'semester', 'academic_session',
            'course_type', 'is_active',
        ]
        widgets = {
            'course_code': forms.TextInput(attrs={'class': INPUT, 'placeholder': 'e.g. CSC 301'}),
            'course_title': forms.TextInput(attrs={'class': INPUT, 'placeholder': 'Course title'}),
            'course_description': forms.Textarea(attrs={'class': INPUT, 'rows': 3}),
            'credit_units': forms.NumberInput(attrs={'class': INPUT, 'min': 1}),
            'department': forms.Select(attrs={'class': SELECT}),
            'programme': forms.Select(attrs={'class': SELECT}),
            'academic_level': forms.Select(attrs={'class': SELECT}),
            'semester': forms.Select(attrs={'class': SELECT}),
            'academic_session': forms.Select(attrs={'class': SELECT}),
            'course_type': forms.Select(attrs={'class': SELECT}),
            'is_active': forms.CheckboxInput(attrs={'class': 'h-4 w-4 rounded border-slate-300 text-brand-600 focus:ring-brand-500'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name in ('programme', 'department', 'academic_level', 'semester', 'academic_session'):
            self.fields[name].empty_label = '— Select —'
        self.fields['programme'].required = False
        self.fields['course_type'].choices = CourseType.choices
