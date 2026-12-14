from django import forms
from django.conf import settings
from .models import Order

class CheckoutForm(forms.Form):
    name = forms.CharField(label='Nume și prenume', max_length=150)
    email = forms.EmailField(label='Email')
    phone = forms.RegexField(label='Telefon', regex=r'^\+?[0-9 ()-]{7,30}$', max_length=30)
    payment_method = forms.ChoiceField(label='Metodă de plată', choices=Order.Payment.choices)
    checkout_token = forms.UUIDField(widget=forms.HiddenInput)
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if not settings.PAYMENT_SIMULATOR_ENABLED:
            self.fields['payment_method'].choices = [(Order.Payment.PICKUP, Order.Payment.PICKUP.label)]
