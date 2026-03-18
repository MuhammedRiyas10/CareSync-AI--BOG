from django.contrib.auth.models import AbstractUser
from django.db import models

class User(AbstractUser):
    ROLE_CHOICES = (
        ('doctor', 'Doctor'),
        ('patient', 'Patient'),
    )
    role = models.CharField(max_length=10, choices=ROLE_CHOICES, default='patient')
    
    def __str__(self):
        return f"{self.username} ({self.role})"
class DoctorProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='doctor_profile')
    specialty = models.CharField(max_length=100, blank=True)
    license_number = models.CharField(max_length=50, blank=True)
    
    def __str__(self):
        return f"Dr. {self.user.get_full_name() or self.user.username}"

class PatientProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='patient_profile')
    date_of_birth = models.DateField(null=True, blank=True)
    address = models.TextField(blank=True)
    emergency_contact = models.CharField(max_length=100, blank=True)
    assigned_doctor = models.ForeignKey(
        DoctorProfile, 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True,
        related_name='patients'
    )
    
    def __str__(self):
        return self.user.get_full_name() or self.user.username
class MedicalReport(models.Model):
    patient = models.ForeignKey(PatientProfile, on_delete=models.CASCADE, related_name='medical_reports')
    file = models.FileField(upload_to='reports/%Y/%m/%d/')  # PDFs will go to media/reports/...
    uploaded_at = models.DateTimeField(auto_now_add=True)
    extracted_text = models.TextField(blank=True)          # To be filled by Agent 1
    processed = models.BooleanField(default=False)         # Flag for AI processing
    
    def __str__(self):
        return f"Report for {self.patient} - {self.uploaded_at.date()}"

class SurveyDefinition(models.Model):
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    questions = models.JSONField()  # List of question objects
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)  # AI or doctor
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.title

class PatientSurvey(models.Model):
    patient = models.ForeignKey(PatientProfile, on_delete=models.CASCADE, related_name='assigned_surveys')
    definition = models.ForeignKey(SurveyDefinition, on_delete=models.CASCADE)
    assigned_date = models.DateField(auto_now_add=True)
    due_date = models.DateField(null=True, blank=True)
    completed = models.BooleanField(default=False)
    scheduled_by = models.CharField(max_length=50, blank=True)  # e.g., 'agent2', 'doctor'

    def __str__(self):
        return f"{self.patient} - {self.definition.title}"

class SurveyResponse(models.Model):
    patient_survey = models.ForeignKey(PatientSurvey, on_delete=models.CASCADE, related_name='responses')
    question_id = models.CharField(max_length=50)  # matches id in definition.questions
    answer = models.JSONField()  # could be string, number, list, etc.
    responded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('patient_survey', 'question_id')  # one answer per question per survey

class DoctorAvailability(models.Model):
    DAY_CHOICES = (
        (0, 'Monday'),
        (1, 'Tuesday'),
        (2, 'Wednesday'),
        (3, 'Thursday'),
        (4, 'Friday'),
        (5, 'Saturday'),
        (6, 'Sunday'),
    )
    doctor = models.ForeignKey(DoctorProfile, on_delete=models.CASCADE, related_name='availabilities')
    day_of_week = models.IntegerField(choices=DAY_CHOICES)
    start_time = models.TimeField()
    end_time = models.TimeField()

    class Meta:
        verbose_name_plural = 'Doctor Availabilities'
        unique_together = ('doctor', 'day_of_week', 'start_time', 'end_time')

    def __str__(self):
        return f"{self.doctor} - {self.get_day_of_week_display()} ({self.start_time} - {self.end_time})"

class Appointment(models.Model):
    STATUS_CHOICES = (
        ('pending', 'Pending'),
        ('accepted', 'Accepted'),
        ('rejected', 'Rejected'),
        ('cancelled', 'Cancelled'),
    )
    patient = models.ForeignKey(PatientProfile, on_delete=models.CASCADE, related_name='appointments')
    doctor = models.ForeignKey(DoctorProfile, on_delete=models.CASCADE, related_name='appointments')
    date = models.DateField()
    time = models.TimeField()
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='pending')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.patient} with {self.doctor} on {self.date} at {self.time}"
