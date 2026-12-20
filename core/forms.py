from django import forms

from core.models import InstitutionBranding, InstitutionInfo


class InstitutionForm(forms.ModelForm):
    class Meta:
        model = InstitutionInfo
        fields = ['name', 'address', 'phone', 'email', 'website', 'logo', 'established_year']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'input'}),
            'address': forms.Textarea(attrs={'class': 'input', 'rows': 3}),
            'phone': forms.TextInput(attrs={'class': 'input'}),
            'email': forms.EmailInput(attrs={'class': 'input'}),
            'website': forms.URLInput(attrs={'class': 'input'}),
            'established_year': forms.NumberInput(attrs={'class': 'input'}),
            'logo': forms.ClearableFileInput(attrs={'class': 'input'}),
        }


class BrandingForm(forms.ModelForm):
    class Meta:
        model = InstitutionBranding
        fields = ['primary_color', 'secondary_color', 'accent_color', 'font_family']
        widgets = {
            'primary_color': forms.TextInput(attrs={'class': 'input', 'type': 'color'}),
            'secondary_color': forms.TextInput(attrs={'class': 'input', 'type': 'color'}),
            'accent_color': forms.TextInput(attrs={'class': 'input', 'type': 'color'}),
            'font_family': forms.TextInput(attrs={'class': 'input'}),
        }
