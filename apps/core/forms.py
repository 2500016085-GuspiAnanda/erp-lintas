from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UserCreationForm

from .models import Company


class SignupForm(UserCreationForm):
    email = forms.EmailField(label="Email")

    class Meta(UserCreationForm.Meta):
        model = get_user_model()
        fields = ("username", "email")


class CompanyForm(forms.ModelForm):
    class Meta:
        model = Company
        fields = ("name", "npwp", "address")
        widgets = {"address": forms.Textarea(attrs={"rows": 3})}
