from django import forms
from django.conf import settings
from .models import Order

class CheckoutForm(forms.Form):
    name = forms.CharField(label='Nume și prenume', max_length=150)
    email = forms.EmailField(label='Email')
    phone = forms.RegexField(label='Telefon', regex=r'^\+?[0-9 ()-]{7,30}$', max_length=30)
    county = forms.CharField(label='Județ / București', max_length=80)
    city = forms.CharField(label='Localitate', max_length=100)
    address = forms.CharField(label='Adresă de livrare', max_length=250, help_text='Stradă, număr, bloc, scară, etaj și apartament, după caz.')
    postal_code = forms.RegexField(label='Cod poștal', regex=r'^\d{6}$', max_length=6,
                                  error_messages={'invalid': 'Introdu un cod poștal de 6 cifre.'}, widget=forms.TextInput(attrs={'inputmode': 'numeric', 'autocomplete': 'postal-code'}))
    payment_method = forms.ChoiceField(label='Metodă de plată', choices=[])
    checkout_token = forms.UUIDField(widget=forms.HiddenInput)
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        choices = [(Order.Payment.COD, Order.Payment.COD.label)]
        if settings.PAYMENT_SIMULATOR_ENABLED:
            choices.append((Order.Payment.TEST, Order.Payment.TEST.label))
        self.fields['payment_method'].choices = choices
        for field, autocomplete in [('name', 'name'), ('email', 'email'), ('phone', 'tel'), ('county', 'address-level1'), ('city', 'address-level2'), ('address', 'street-address')]:
            self.fields[field].widget.attrs['autocomplete'] = autocomplete
