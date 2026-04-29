from django import forms
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
from django.contrib.auth.models import User
from .models import Transaction, Budget, SavingsGoal, UserProfile


class CustomUserCreationForm(UserCreationForm):
    email = forms.EmailField(required=True)
    first_name = forms.CharField(max_length=50, required=True)
    last_name = forms.CharField(max_length=50, required=False)

    class Meta:
        model = User
        fields = ('username', 'first_name', 'last_name', 'email', 'password1', 'password2')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.update({'class': 'form-control'})


class CustomAuthenticationForm(AuthenticationForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.update({'class': 'form-control'})


class TransactionForm(forms.ModelForm):
    class Meta:
        model = Transaction
        fields = ['date', 'transaction_type', 'category', 'amount',
                  'payment_method', 'merchant', 'description', 'notes', 'is_recurring']
        widgets = {
            'date': forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
            'transaction_type': forms.Select(attrs={'class': 'form-select', 'id': 'id_transaction_type'}),
            'category': forms.TextInput(attrs={'class': 'form-control', 'list': 'categoryList', 'id': 'id_category'}),
            'amount': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01', 'min': '0'}),
            'payment_method': forms.Select(attrs={'class': 'form-select'}),
            'merchant': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Amazon, Zomato'}),
            'description': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Short description'}),
            'notes': forms.Textarea(attrs={'class': 'form-control', 'rows': 2}),
            'is_recurring': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['merchant'].required = False
        self.fields['description'].required = False
        self.fields['notes'].required = False


class BudgetForm(forms.ModelForm):
    class Meta:
        model = Budget
        fields = ['category', 'monthly_limit', 'month', 'year', 'alert_threshold']
        widgets = {
            'category': forms.TextInput(attrs={'class': 'form-control', 'list': 'categoryList'}),
            'monthly_limit': forms.NumberInput(attrs={'class': 'form-control', 'step': '100'}),
            'month': forms.Select(attrs={'class': 'form-select'},
                                  choices=[(i, f"{i:02d}") for i in range(1, 13)]),
            'year': forms.NumberInput(attrs={'class': 'form-control', 'min': '2020', 'max': '2030'}),
            'alert_threshold': forms.NumberInput(attrs={'class': 'form-control', 'min': '50', 'max': '100'}),
        }


class SavingsGoalForm(forms.ModelForm):
    class Meta:
        model = SavingsGoal
        fields = ['name', 'target_amount', 'current_amount', 'target_date', 'icon', 'color']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control'}),
            'target_amount': forms.NumberInput(attrs={'class': 'form-control', 'step': '1000'}),
            'current_amount': forms.NumberInput(attrs={'class': 'form-control', 'step': '100'}),
            'target_date': forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
            'icon': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. house, car, piggy-bank'}),
            'color': forms.TextInput(attrs={'type': 'color', 'class': 'form-control form-control-color'}),
        }


class CSVUploadForm(forms.Form):
    csv_file = forms.FileField(
        label='Upload CSV Dataset',
        widget=forms.FileInput(attrs={'class': 'form-control', 'accept': '.csv'})
    )


class UserProfileForm(forms.ModelForm):
    class Meta:
        model = UserProfile
        fields = ['monthly_budget', 'currency']
        widgets = {
            'monthly_budget': forms.NumberInput(attrs={'class': 'form-control', 'step': '1000'}),
            'currency': forms.Select(attrs={'class': 'form-select'},
                                     choices=[('INR', '₹ Indian Rupee'), ('USD', '$ US Dollar'),
                                              ('EUR', '€ Euro'), ('GBP', '£ British Pound')]),
        }
