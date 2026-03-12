from django.urls import path
from . import views

urlpatterns = [
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('register/', views.register_view, name='register'),
    path('dashboard/', views.dashboard, name='dashboard'),
    path('', views.home, name='home'),  # simple home page
    path('doctor/dashboard/', views.doctor_dashboard, name='doctor_dashboard'),
    path('patient/dashboard/', views.patient_dashboard, name='patient_dashboard'),
    path('doctor/patients/create/', views.create_patient, name='create_patient'),
    path('doctor/patients/<int:patient_id>/assign/', views.assign_patient, name='assign_patient'),
    path('doctor/patients/<int:patient_id>/', views.patient_detail, name='patient_detail'),
    path('doctor/patients/<int:patient_id>/upload-report/', views.upload_report, name='upload_report'),
    # path('patient/surveys/', views.patient_surveys, name='patient_surveys'),
    path('patient/surveys/<int:survey_id>/take/', views.take_survey, name='take_survey'),
    path('doctor/patients/<int:patient_id>/suggest-surveys/', views.suggest_surveys, name='suggest_surveys'),
    path('doctor/patients/<int:patient_id>/surveys/', views.patient_survey_responses, name='patient_survey_responses'),
    path('doctor/patients/<int:patient_id>/analyze/', views.analyze_patient, name='analyze_patient'),
    path('doctor/patients/<int:patient_id>/clear-analysis/', views.clear_analysis, name='clear_analysis'),
]
