import sys
import os

forms_path = r'c:\Healthcare\core\forms.py'
new_forms = """
from .models import User, PatientProfile, DoctorAvailability, Appointment

class DoctorAvailabilityForm(forms.ModelForm):
    class Meta:
        model = DoctorAvailability
        fields = ['day_of_week', 'start_time', 'end_time']
        widgets = {
            'start_time': forms.TimeInput(attrs={'type': 'time'}),
            'end_time': forms.TimeInput(attrs={'type': 'time'}),
        }

    def clean(self):
        cleaned_data = super().clean()
        start_time = cleaned_data.get('start_time')
        end_time = cleaned_data.get('end_time')

        if start_time and end_time and start_time >= end_time:
            raise forms.ValidationError("End time must be after start time.")
        return cleaned_data

class AppointmentBookingForm(forms.ModelForm):
    class Meta:
        model = Appointment
        fields = ['date', 'time']
        widgets = {
            'date': forms.DateInput(attrs={'type': 'date'}), 
            'time': forms.Select(), 
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        from datetime import date
        self.fields['date'].widget.attrs['min'] = date.today().strftime('%Y-%m-%d')
"""

try:
    with open(forms_path, 'r', encoding='utf-8') as f:
        content = f.read()
    
    if 'DoctorAvailabilityForm' not in content:
        # Replace the import
        content = content.replace('from .models import User, PatientProfile', 'from .models import User, PatientProfile, DoctorAvailability, Appointment')
        # Append classes
        with open(forms_path, 'w', encoding='utf-8') as f:
            f.write(content + new_forms)
        print("Forms updated successfully")
    else:
        print("Forms already exist")
except Exception as e:
    print(f"Error: {e}")
    sys.exit(1)
