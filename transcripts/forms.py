from django import forms

from accounts.models import Account
from transcripts.models import TranscriptRequest, TranscriptRequestPurpose


INPUT = (
    'w-full rounded-xl border border-slate-200 bg-white px-3.5 py-2.5 text-sm text-slate-900 '
    'shadow-sm transition placeholder:text-slate-400 focus:border-brand-500 focus:outline-none '
    'focus:ring-4 focus:ring-brand-500/10'
)
SELECT = INPUT + ' pr-9'


class TranscriptRequestForm(forms.ModelForm):
    student = forms.ModelChoiceField(
        queryset=Account.objects.filter(role='student').order_by('last_name', 'first_name'),
        required=False,
        label='Student',
        widget=forms.Select(attrs={'class': SELECT}),
    )

    class Meta:
        model = TranscriptRequest
        fields = ['purpose', 'destination', 'recipient_details', 'reason']
        widgets = {
            'purpose': forms.Select(attrs={'class': SELECT}),
            'destination': forms.TextInput(attrs={'class': INPUT, 'placeholder': 'e.g. University of Lagos, Admissions Office'}),
            'recipient_details': forms.Textarea(attrs={'class': INPUT, 'rows': 3, 'placeholder': 'Recipient name, address or email'}),
            'reason': forms.TextInput(attrs={'class': INPUT, 'placeholder': 'Optional note for the registry'}),
        }

    def __init__(self, *args, allow_student_choice=False, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['purpose'].choices = TranscriptRequestPurpose.choices
        self.fields['student'].required = allow_student_choice
        if allow_student_choice:
            self.fields['student'].label_from_instance = (
                lambda obj: f'{obj.get_full_name()} · {obj.matriculation_number or obj.email}'
            )
            self.fields['student'].empty_label = '— Select a student —'
        else:
            self.fields.pop('student')
        self.fields['destination'].required = True

    def clean_destination(self):
        value = (self.cleaned_data.get('destination') or '').strip()
        if not value:
            raise forms.ValidationError('Tell us where the transcript should be sent.')
        return value
