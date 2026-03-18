import logging
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string
from django.utils.html import strip_tags
from django.conf import settings
from django.urls import reverse

logger = logging.getLogger(__name__)

def send_appointment_email_v2(appointment, event_type, extra_context=None):
    """
    Sends appointment notification emails.
    event_type: 'booked_patient', 'booked_doctor', 'status_changed'
    """
    subject_map = {
        'booked_patient': 'Appointment Booking Pending - CareSync AI',
        'booked_doctor': 'New Appointment Request - CareSync AI',
        'status_changed': f'Appointment {appointment.status.capitalize()} - CareSync AI'
    }
    
    template_map = {
        'booked_patient': 'emails/appointment_booked_patient.html',
        'booked_doctor': 'emails/appointment_booked_doctor.html',
        'status_changed': 'emails/appointment_status_changed.html'
    }
    
    subject = subject_map.get(event_type, 'Appointment Update - CareSync AI')
    template_name = template_map.get(event_type)
    
    if not template_name:
        logger.error(f"Invalid event_type: {event_type}")
        return False

    # Build context
    context = {
        'appointment': appointment,
        'patient_name': appointment.patient.user.get_full_name() or appointment.patient.user.username,
        'doctor_name': f"Dr. {appointment.doctor.user.get_full_name() or appointment.doctor.user.username}",
        'primary_color': '#5BC0EB',
        'secondary_color': '#2EE6A6',
        'bg_color': '#FFFFFF',
        'text_color': '#1F2933',
    }
    
    if extra_context:
        context.update(extra_context)

    # Add dashboard links
    # Assuming standard dashboard URLs. If different, we might need to adjust.
    try:
        if event_type == 'booked_doctor':
             context['dashboard_url'] = settings.SITE_URL + reverse('doctor_appointments') if hasattr(settings, 'SITE_URL') else reverse('doctor_appointments')
        else:
             context['dashboard_url'] = settings.SITE_URL + reverse('patient_appointments') if hasattr(settings, 'SITE_URL') else reverse('patient_appointments')
    except:
        context['dashboard_url'] = '#'

    try:
        html_content = render_to_string(template_name, context)
        text_content = strip_tags(html_content)
        
        recipient_list = []
        if event_type == 'booked_doctor':
            recipient_list = [appointment.doctor.user.email]
        else:
            recipient_list = [appointment.patient.user.email]
            
        if not recipient_list or not recipient_list[0]:
            logger.warning(f"No email address for {event_type} on appointment {appointment.id}")
            return False

        email = EmailMultiAlternatives(
            subject,
            text_content,
            settings.DEFAULT_FROM_EMAIL,
            recipient_list
        )
        email.attach_alternative(html_content, "text/html")
        email.send()
        return True
    except Exception as e:
        logger.exception(f"Failed to send email {event_type} for appointment {appointment.id}: {str(e)}")
        return False
