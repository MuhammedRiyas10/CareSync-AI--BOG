import sys

views_path = r'c:\Healthcare\core\views.py'
new_views = """
from .models import User, DoctorProfile, PatientProfile, MedicalReport, PatientSurvey, SurveyResponse, DoctorAvailability, Appointment
from .forms import PatientCreationForm, DoctorAvailabilityForm, AppointmentBookingForm
from django.http import JsonResponse
from django.core.mail import send_mail
from django.template.loader import render_to_string
from django.conf import settings
from datetime import datetime, timedelta

# ------------------- Appointment Scheduling -------------------

@login_required
def manage_availability(request):
    if request.user.role != 'doctor':
        return redirect('dashboard')
    doctor = request.user.doctor_profile
    availabilities = doctor.availabilities.all().order_by('day_of_week', 'start_time')
    
    if request.method == 'POST':
        form = DoctorAvailabilityForm(request.POST)
        if form.is_valid():
            availability = form.save(commit=False)
            availability.doctor = doctor
            # Simple overlap check for the same doctor and day
            overlaps = DoctorAvailability.objects.filter(
                doctor=doctor,
                day_of_week=availability.day_of_week,
                start_time__lt=availability.end_time,
                end_time__gt=availability.start_time
            ).exists()
            
            if overlaps:
                messages.error(request, "This time slot overlaps with an existing one.")
            else:
                availability.save()
                messages.success(request, "Availability added.")
                return redirect('manage_availability')
    else:
        form = DoctorAvailabilityForm()
    
    return render(request, 'core/doctor_availability.html', {
        'form': form,
        'availabilities': availabilities
    })

@login_required
def delete_availability(request, availability_id):
    if request.user.role != 'doctor':
        return redirect('dashboard')
    availability = get_object_or_404(DoctorAvailability, id=availability_id, doctor=request.user.doctor_profile)
    availability.delete()
    messages.success(request, "Availability removed.")
    return redirect('manage_availability')

@login_required
def book_appointment(request):
    if request.user.role != 'patient':
        return redirect('dashboard')
    patient = request.user.patient_profile
    doctor = patient.assigned_doctor
    
    if not doctor:
        messages.error(request, "You don't have an assigned doctor yet.")
        return redirect('patient_dashboard')
        
    if request.method == 'POST':
        form = AppointmentBookingForm(request.POST)
        if form.is_valid():
            appointment = form.save(commit=False)
            appointment.patient = patient
            appointment.doctor = doctor
            
            # Final validation: check if already booked or doesn't match availability
            already_booked = Appointment.objects.filter(
                doctor=doctor, 
                date=appointment.date, 
                time=appointment.time,
                status__in=['pending', 'accepted']
            ).exists()
            
            if already_booked:
                messages.error(request, "This slot is no longer available.")
            else:
                appointment.save()
                # Send email
                send_appointment_email(appointment, 'new')
                messages.success(request, "Appointment booked successfully.")
                return redirect('patient_appointments')
    else:
        form = AppointmentBookingForm()
        
    return render(request, 'core/patient_book_appointment.html', {
        'form': form,
        'doctor': doctor
    })

@login_required
def patient_appointments(request):
    if request.user.role != 'patient':
        return redirect('dashboard')
    appointments = request.user.patient_profile.appointments.all().order_by('-date', '-time')
    return render(request, 'core/patient_appointments.html', {'appointments': appointments})

@login_required
def doctor_appointments(request):
    if request.user.role != 'doctor':
        return redirect('dashboard')
    appointments = request.user.doctor_profile.appointments.all().order_by('-date', '-time')
    return render(request, 'core/doctor_appointments.html', {'appointments': appointments})

@login_required
def update_appointment_status(request, appointment_id, status):
    if request.user.role != 'doctor':
        return redirect('dashboard')
    appointment = get_object_or_404(Appointment, id=appointment_id, doctor=request.user.doctor_profile)
    if status in ['accepted', 'rejected']:
        appointment.status = status
        appointment.save()
        send_appointment_email(appointment, status)
        messages.success(request, f"Appointment {status}.")
    return redirect('doctor_appointments')

def get_available_slots(request):
    date_str = request.GET.get('date')
    doctor_id = request.GET.get('doctor_id')
    
    if not date_str or not doctor_id:
        return JsonResponse({'slots': []})
        
    try:
        booking_date = datetime.strptime(date_str, '%Y-%m-%d').date()
        day_of_week = booking_date.weekday()
        doctor = DoctorProfile.objects.get(id=doctor_id)
        
        # Get doctor's availability for that day
        availabilities = DoctorAvailability.objects.filter(doctor=doctor, day_of_week=day_of_week)
        
        # Get existing bookings for that date
        booked_slots = Appointment.objects.filter(
            doctor=doctor, 
            date=booking_date, 
            status__in=['pending', 'accepted']
        ).values_list('time', flat=True)
        
        available_slots = []
        for avail in availabilities:
            start_dt = datetime.combine(booking_date, avail.start_time)
            end_dt = datetime.combine(booking_date, avail.end_time)
            
            # Assume 30-min slots
            current_dt = start_dt
            while current_dt + timedelta(minutes=30) <= end_dt:
                slot_time = current_dt.time()
                if slot_time not in booked_slots:
                    available_slots.append(slot_time.strftime('%H:%M'))
                current_dt += timedelta(minutes=30)
                
        return JsonResponse({'slots': sorted(list(set(available_slots)))})
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=400)

def send_appointment_email(appointment, template_type):
    subject = f"Appointment Update: {template_type.capitalize()}"
    context = {
        'appointment': appointment,
        'type': template_type,
        'primary_color': '#5BC0EB',
        'secondary_color': '#2EE6A6',
        'bg_color': '#1F2933',
        'text_color': '#FFFFFF'
    }
    html_content = render_to_string('core/emails/appointment_notification.html', context)
    
    recipient = appointment.doctor.user.email if template_type == 'new' else appointment.patient.user.email
    if recipient:
        send_mail(
            subject,
            f"Update on your appointment for {appointment.date} at {appointment.time}",
            settings.DEFAULT_FROM_EMAIL,
            [recipient],
            html_message=html_content,
            fail_silently=True
        )
"""

try:
    with open(views_path, 'r', encoding='utf-8') as f:
        lines = f.readlines()
    
    # Remove old imports
    lines = [l for l in lines if not l.startswith('from .models import') and not l.startswith('from .forms import')]
    
    # Prepend new views and imports (simplest to just prepend all and clean up if needed, 
    # but here I'll try to keep it organized)
    
    combined = new_views + "".join(lines)
    
    with open(views_path, 'w', encoding='utf-8') as f:
        f.write(combined)
    print("Views updated successfully")
except Exception as e:
    print(f"Error: {e}")
    sys.exit(1)
