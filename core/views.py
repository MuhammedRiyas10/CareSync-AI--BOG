from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from .models import User, DoctorProfile, PatientProfile, MedicalReport, PatientSurvey, SurveyResponse, DoctorAvailability, Appointment
from .forms import PatientCreationForm, DoctorAvailabilityForm, AppointmentBookingForm
from .ai_services import analyze_pdf_report, suggest_surveys_for_patient, analyze_patient_progress
from .utils.email_utils import send_appointment_email_v2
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
                # Send notifications
                send_appointment_email_v2(appointment, 'booked_patient')
                send_appointment_email_v2(appointment, 'booked_doctor')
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
        send_appointment_email_v2(appointment, 'status_changed')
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
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from .ai_services import analyze_pdf_report, suggest_surveys_for_patient, analyze_patient_progress

# ------------------- Public Views -------------------

def home(request):
    return render(request, 'core/home.html')

def login_view(request):
    if request.method == 'POST':
        username = request.POST['username']
        password = request.POST['password']
        user = authenticate(request, username=username, password=password)
        if user:
            login(request, user)
            if user.role == 'doctor':
                return redirect('doctor_dashboard')
            else:
                return redirect('patient_dashboard')
        else:
            messages.error(request, 'Invalid credentials')
    return render(request, 'core/login.html')

def logout_view(request):
    logout(request)
    return redirect('home')

def register_view(request):
    if request.method == 'POST':
        username = request.POST['username']
        password = request.POST['password']
        role = request.POST['role']
        if User.objects.filter(username=username).exists():
            messages.error(request, 'Username already taken')
        else:
            user = User.objects.create_user(username=username, password=password, role=role)
            if role == 'doctor':
                DoctorProfile.objects.create(user=user)
            else:
                PatientProfile.objects.create(user=user)
            messages.success(request, 'Account created. Please login.')
            return redirect('login')
    return render(request, 'core/register.html')

# ------------------- Role-Based Dashboards -------------------

@login_required
def dashboard(request):
    if request.user.role == 'doctor':
        return redirect('doctor_dashboard')
    else:
        return redirect('patient_dashboard')

@login_required
def doctor_dashboard(request):
    if request.user.role != 'doctor':
        return redirect('dashboard')
    doctor = request.user.doctor_profile
    assigned_patients = doctor.patients.all()
    unassigned_patients = PatientProfile.objects.filter(assigned_doctor__isnull=True)
    context = {
        'assigned_patients': assigned_patients,
        'unassigned_patients': unassigned_patients,
        'doctor': doctor,
    }
    return render(request, 'core/doctor_dashboard.html', context)

@login_required
def patient_dashboard(request):
    if request.user.role != 'patient':
        return redirect('dashboard')
    patient = request.user.patient_profile
    assigned_surveys = PatientSurvey.objects.filter(patient=patient).order_by('-assigned_date')
    context = {'assigned_surveys': assigned_surveys}
    return render(request, 'core/patient_dashboard.html', context)

# ------------------- Doctor: Patient Management -------------------

@login_required
def create_patient(request):
    if request.user.role != 'doctor':
        return redirect('dashboard')
    if request.method == 'POST':
        form = PatientCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            patient = user.patient_profile
            patient.assigned_doctor = request.user.doctor_profile
            patient.save()
            messages.success(request, f'Patient {user.get_full_name()} created and assigned to you.')
            return redirect('doctor_dashboard')
    else:
        form = PatientCreationForm()
    return render(request, 'core/create_patient.html', {'form': form})

@login_required
def assign_patient(request, patient_id):
    if request.user.role != 'doctor':
        return redirect('dashboard')
    patient = get_object_or_404(PatientProfile, id=patient_id, assigned_doctor__isnull=True)
    patient.assigned_doctor = request.user.doctor_profile
    patient.save()
    messages.success(request, f'Patient {patient.user.get_full_name()} assigned to you.')
    return redirect('doctor_dashboard')

@login_required
def patient_detail(request, patient_id):
    if request.user.role != 'doctor':
        return redirect('dashboard')
    doctor = request.user.doctor_profile
    patient = get_object_or_404(PatientProfile, id=patient_id, assigned_doctor=doctor)
    reports = patient.medical_reports.all().order_by('-uploaded_at')
    ai_analysis = request.session.pop('ai_analysis', None)  # read & clear in one step
    context = {
        'patient': patient,
        'reports': reports,
        'ai_analysis': ai_analysis,
    }
    return render(request, 'core/patient_detail.html', context)

@login_required
def upload_report(request, patient_id):
    if request.user.role != 'doctor':
        return redirect('dashboard')
    doctor = request.user.doctor_profile
    patient = get_object_or_404(PatientProfile, id=patient_id, assigned_doctor=doctor)
    if request.method == 'POST' and request.FILES.get('report_file'):
        report_file = request.FILES['report_file']
        if not report_file.name.endswith('.pdf'):
            messages.error(request, 'Only PDF files are allowed.')
            return redirect('patient_detail', patient_id=patient.id)
        report = MedicalReport.objects.create(
            patient=patient,
            file=report_file,
        )
        # Trigger Agent 1 (PDF Analyzer)
        analyze_pdf_report(report.id)
        messages.success(request, 'Report uploaded and AI analysis started.')
        return redirect('patient_detail', patient_id=patient.id)
    return render(request, 'core/upload_report.html', {'patient': patient})

# ------------------- Patient: Surveys -------------------

@login_required
def take_survey(request, survey_id):
    if request.user.role != 'patient':
        return redirect('dashboard')
    patient = request.user.patient_profile
    patient_survey = get_object_or_404(PatientSurvey, id=survey_id, patient=patient)
    if patient_survey.completed:
        messages.info(request, 'You have already completed this survey.')
        return redirect('patient_dashboard')
    definition = patient_survey.definition
    # Deep-copy the questions so we can safely enrich them without mutating the DB object
    import copy
    questions = copy.deepcopy(definition.questions)
    # Inject a plain Python list of numeric options for scale questions
    # so the template can do {% for n in q.options %} without any filter tricks.
    for q in questions:
        if q.get('type') == 'scale':
            min_val = int(q.get('min', 1))
            max_val = int(q.get('max', 10))
            q['options'] = list(range(min_val, max_val + 1))
    if request.method == 'POST':
        for question in questions:
            qid = question['id']
            answer = request.POST.get(f'q_{qid}')
            if answer is not None:
                SurveyResponse.objects.update_or_create(
                    patient_survey=patient_survey,
                    question_id=qid,
                    defaults={'answer': answer},
                )
        patient_survey.completed = True
        patient_survey.save()
        messages.success(request, 'Survey submitted successfully.')
        return redirect('patient_dashboard')
    context = {'patient_survey': patient_survey, 'questions': questions}
    return render(request, 'core/take_survey.html', context)

# ------------------- Doctor: View Survey Responses -------------------

@login_required
def patient_survey_responses(request, patient_id):
    if request.user.role != 'doctor':
        return redirect('dashboard')
    doctor = request.user.doctor_profile
    patient = get_object_or_404(PatientProfile, id=patient_id, assigned_doctor=doctor)
    completed_surveys = (
        PatientSurvey.objects
        .filter(patient=patient, completed=True)
        .prefetch_related('responses')
        .order_by('-assigned_date')
    )
    # Pre-join question text with answers so the template stays logic-free
    survey_data = []
    for s in completed_surveys:
        # Build a lookup: question_id -> question_text
        q_map = {q['id']: q.get('question', q['id']) for q in s.definition.questions}
        qa_pairs = [
            {'question': q_map.get(r.question_id, r.question_id), 'answer': r.answer}
            for r in s.responses.all()
        ]
        survey_data.append({'survey': s, 'qa_pairs': qa_pairs})
    context = {'patient': patient, 'survey_data': survey_data}
    return render(request, 'core/patient_survey_responses.html', context)

# ------------------- AI Agent Triggers (Doctor Actions) -------------------

@login_required
def suggest_surveys(request, patient_id):
    if request.user.role != 'doctor':
        return redirect('dashboard')
    doctor = request.user.doctor_profile
    patient = get_object_or_404(PatientProfile, id=patient_id, assigned_doctor=doctor)
    latest_report = patient.medical_reports.filter(processed=True).last()
    if not latest_report:
        messages.error(request, 'No processed medical reports available.')
        return redirect('patient_detail', patient_id=patient.id)
    result = suggest_surveys_for_patient(patient.id, latest_report.extracted_text)
    if result['success']:
        messages.success(request, f"{result['surveys_created']} new surveys created.")
    else:
        messages.error(request, f"AI failed: {result.get('error')}")
    return redirect('patient_detail', patient_id=patient.id)

@login_required
def analyze_patient(request, patient_id):
    if request.user.role != 'doctor':
        return redirect('dashboard')
    doctor = request.user.doctor_profile
    patient = get_object_or_404(PatientProfile, id=patient_id, assigned_doctor=doctor)
    result = analyze_patient_progress(patient.id)
    if result['success']:
        request.session['ai_analysis'] = result['analysis']
        messages.success(request, "AI analysis complete.")
    else:
        messages.error(request, f"AI analysis failed: {result.get('error')}")
    return redirect('patient_detail', patient_id=patient.id)

@login_required
def clear_analysis(request, patient_id):
    if 'ai_analysis' in request.session:
        del request.session['ai_analysis']
    return redirect('patient_detail', patient_id=patient_id)