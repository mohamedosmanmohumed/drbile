from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from .models import Country, PaymentMethod, ExchangeRate, AdminContact, OrderVerification, ProductAcceptance

class AdminContactForm(forms.ModelForm):
    class Meta:
        model = AdminContact
        fields = ['name', 'contact_type', 'contact_number', 'is_active']
        widgets = {
            'contact_type': forms.Select(choices=AdminContact.CONTACT_TYPES),
        }

class ExchangeRateForm(forms.ModelForm):
    class Meta:
        model = ExchangeRate
        fields = ['rate']
        widgets = {
            'rate': forms.NumberInput(attrs={'step': '0.01', 'min': '0'}),
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['rate'].label = "1 USD = SLSH"

class PaymentMethodForm(forms.ModelForm):
    class Meta:
        model = PaymentMethod
        fields = [
            'name',
            'countries',
            'is_active',
            'ussd_code',
            'slsh_ussd_code',
            'merchant_number',
            'phone_command_template',
            'usd_command_template',
            'slsh_command_template',
        ]
        widgets = {
            'countries': forms.CheckboxSelectMultiple(),
            'ussd_code': forms.TextInput(attrs={'placeholder': 'e.g., 880'}),
            'slsh_ussd_code': forms.TextInput(attrs={'placeholder': 'e.g., 717'}),
            'merchant_number': forms.TextInput(attrs={'placeholder': 'e.g., 8197777'}),
            'phone_command_template': forms.Textarea(attrs={'rows': 2, 'placeholder': 'Legacy / generic template (optional)'}),
            'usd_command_template': forms.Textarea(attrs={'rows': 2, 'placeholder': 'Optional. e.g., *880*8197777*{amount}#'}),
            'slsh_command_template': forms.Textarea(attrs={'rows': 2, 'placeholder': 'Optional. e.g., *717#{phone}*{amount}#'}),
        }

    def save(self, commit=True):
        """
        Auto-build USD/SLSH command templates from USSD + merchant
        when the admin only fills those simple fields.
        """
        instance = super().save(commit=False)

        ussd_code = self.cleaned_data.get('ussd_code') or ''
        slsh_ussd_code = self.cleaned_data.get('slsh_ussd_code') or ''
        merchant = self.cleaned_data.get('merchant_number') or ''

        # Build a default pattern like *880*8197777*{amount}#
        if not instance.usd_command_template and ussd_code and merchant:
            instance.usd_command_template = f"*{ussd_code}*{merchant}*{{amount}}#"

        # For SLSH, prefer a dedicated SLSH USSD code, else fall back to the main one
        if not instance.slsh_command_template and merchant:
            code = slsh_ussd_code or ussd_code
            if code:
                instance.slsh_command_template = f"*{code}*{merchant}*{{amount}}#"

        if commit:
            instance.save()
            self.save_m2m()
        return instance

class OrderVerificationForm(forms.ModelForm):
    class Meta:
        model = OrderVerification
        fields = ['is_verified', 'notes']
        widgets = {
            'notes': forms.Textarea(attrs={'rows': 3}),
        }

class ProductAcceptanceForm(forms.ModelForm):
    class Meta:
        model = ProductAcceptance
        fields = ['is_accepted', 'notes']
        widgets = {
            'notes': forms.Textarea(attrs={'rows': 3}),
        }
