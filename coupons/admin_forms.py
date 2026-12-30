from django import forms


class PercentageForm(forms.ModelForm):
    """Refuses percentages outside 1-100. A fixed-amount coupon may be any positive amount."""

    def clean(self):
        data = super().clean()
        field = 'discount_percentage' if 'discount_percentage' in self.fields else 'discount'
        value = data.get(field)
        if value is None:
            return data
        if data.get('discount_type') == 'fixed':
            if value < 1:
                self.add_error(field, 'Enter an amount of at least 1 EGP.')
        elif not 1 <= value <= 100 and not (value == 0 and data.get('is_free_shipping')):
            self.add_error(field, 'Enter a percentage from 1 to 100.')
        return data
