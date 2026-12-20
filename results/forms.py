from decimal import Decimal

from django import forms

from academics.models import Programme
from courses.models import Course
from results.models import GradePointConfig, Result


INPUT = (
    'w-full rounded-xl border border-slate-200 bg-white px-3.5 py-2.5 text-sm text-slate-900 '
    'shadow-sm transition placeholder:text-slate-400 focus:border-brand-500 focus:outline-none '
    'focus:ring-4 focus:ring-brand-500/10'
)
SELECT = INPUT + ' pr-9'


class ResultForm(forms.ModelForm):
    class Meta:
        model = Result
        fields = ['course', 'continuous_assessment', 'examination', 'remarks']
        widgets = {
            'course': forms.Select(attrs={'class': SELECT}),
            'continuous_assessment': forms.NumberInput(attrs={'class': INPUT, 'min': 0, 'max': 100, 'step': '0.01', 'placeholder': 'e.g. 25'}),
            'examination': forms.NumberInput(attrs={'class': INPUT, 'min': 0, 'max': 100, 'step': '0.01', 'placeholder': 'e.g. 55'}),
            'remarks': forms.Textarea(attrs={'class': INPUT, 'rows': 3, 'placeholder': 'Optional moderator remarks'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        queryset = Course.objects.select_related('department', 'programme').order_by('course_code')
        if self.instance.pk:
            queryset = Course.objects.filter(pk=self.instance.course_id) | queryset
        self.fields['course'].queryset = queryset
        self.fields['course'].label_from_instance = lambda obj: f'{obj.course_code} — {obj.course_title} ({obj.credit_units} units)'
        self.fields['course'].empty_label = '— Select a course —'

    def clean(self):
        cleaned = super().clean()
        ca = cleaned.get('continuous_assessment') or Decimal('0')
        exam = cleaned.get('examination') or Decimal('0')
        total = ca + exam
        if total > 100:
            self.add_error(None, 'Continuous assessment and examination scores cannot add up to more than 100.')
        course = cleaned.get('course')
        if course:
            existing = Result.objects.filter(
                course=course,
                academic_level=course.academic_level,
                academic_session=course.academic_session,
                semester=course.semester,
                department=course.department,
            )
            if self.instance.pk:
                existing = existing.exclude(pk=self.instance.pk)
            if existing.exists():
                self.add_error('course', 'A result already exists for this course, session and semester.')
        return cleaned

    def save(self, commit=True):
        result = super().save(commit=False)
        course = result.course
        result.department = course.department
        result.programme = course.programme or course.department.programmes.first() or Programme.objects.first()
        result.academic_level = course.academic_level
        result.academic_session = course.academic_session
        result.semester = course.semester
        result.year = course.academic_session.start_date.year if course.academic_session_id else result.year or 2024

        ca = result.continuous_assessment or Decimal('0')
        exam = result.examination or Decimal('0')
        result.total_score = ca + exam

        config = GradePointConfig.objects.filter(
            min_score__lte=result.total_score, max_score__gte=result.total_score
        ).order_by('-min_score').first()
        if config:
            result.grade = config.grade
            result.grade_point = config.grade_point
            result.grade_remark = config.grade_remark
        else:
            from gpa_calculator.services import classify_grade
            classified = classify_grade(float(result.total_score))
            result.grade = classified['grade']
            result.grade_point = Decimal(str(classified['grade_point']))
            result.grade_remark = classified['grade_remark']

        if commit:
            result.save()
        return result
