from django import forms
from django.contrib.auth.forms import UserCreationForm
from .models import User, PatientProfile

class PatientCreationForm(UserCreationForm):
    first_name = forms.CharField(max_length=30, required=True)
    last_name = forms.CharField(max_length=30, required=True)
    date_of_birth = forms.DateField(
        required=True,
        input_formats=[
            '%Y-%m-%d',   # 1990-05-15  (standard HTML date widget output)
            '%d/%m/%Y',   # 15/05/1990
            '%m/%d/%Y',   # 05/15/1990
            '%d-%m-%Y',   # 15-05-1990
            '%Y/%m/%d',   # 1990/05/15
        ],
        widget=forms.DateInput(
            attrs={'type': 'date', 'placeholder': 'YYYY-MM-DD'},
            format='%Y-%m-%d',
        ),
    )
    emergency_contact = forms.CharField(max_length=100, required=False)
    address = forms.CharField(widget=forms.Textarea, required=False)

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ('username', 'first_name', 'last_name',)

    def save(self, commit=True):
        user = super().save(commit=False)
        user.role = 'patient'
        user.first_name = self.cleaned_data['first_name']
        user.last_name = self.cleaned_data['last_name']
        if commit:
            user.save()
            PatientProfile.objects.create(
                user=user,
                date_of_birth=self.cleaned_data['date_of_birth'],
                emergency_contact=self.cleaned_data['emergency_contact'],
                address=self.cleaned_data['address'],
                # assigned_doctor will be set in the view
            )
        return user