from django import forms


class CartAddForm(forms.Form):
    quantity = forms.IntegerField(min_value=1, max_value=10000, initial=1)


class CartUpdateForm(forms.Form):
    quantity = forms.IntegerField(min_value=0, max_value=10000)
