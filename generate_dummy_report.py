from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter
from reportlab.lib.units import inch
from datetime import datetime

# Create a PDF
c = canvas.Canvas("dummy_medical_report.pdf", pagesize=letter)
width, height = letter

# Title
c.setFont("Helvetica-Bold", 16)
c.drawString(1*inch, height-1*inch, "Medical Report")

# Hospital/Clinic info
c.setFont("Helvetica", 10)
c.drawString(1*inch, height-1.5*inch, "City General Hospital")
c.drawString(1*inch, height-1.7*inch, "123 Healthcare Ave, Medical City")
c.drawString(1*inch, height-1.9*inch, "Phone: (555) 123-4567")

# Line separator
c.line(1*inch, height-2.1*inch, width-1*inch, height-2.1*inch)

# Patient Information
c.setFont("Helvetica-Bold", 12)
c.drawString(1*inch, height-2.5*inch, "Patient Information")
c.setFont("Helvetica", 11)
c.drawString(1*inch, height-2.8*inch, "Name: John Doe")
c.drawString(1*inch, height-3.0*inch, "DOB: 1985-07-15 (Age: 40)")
c.drawString(1*inch, height-3.2*inch, "MRN: 987654321")
c.drawString(1*inch, height-3.4*inch, "Date of Visit: 2025-03-07")

# Report Details
c.setFont("Helvetica-Bold", 12)
c.drawString(1*inch, height-3.8*inch, "Clinical Summary")
c.setFont("Helvetica", 11)
c.drawString(1*inch, height-4.1*inch, "Chief Complaint: Persistent cough and fever for 5 days.")
c.drawString(1*inch, height-4.3*inch, "History: Patient reports mild shortness of breath, no chest pain.")
c.drawString(1*inch, height-4.5*inch, "Past Medical History: Hypertension (managed), No known allergies.")

# Vital Signs
c.setFont("Helvetica-Bold", 12)
c.drawString(1*inch, height-4.9*inch, "Vital Signs")
c.setFont("Helvetica", 11)
c.drawString(1*inch, height-5.2*inch, "BP: 128/82 mmHg")
c.drawString(1*inch, height-5.4*inch, "HR: 88 bpm")
c.drawString(1*inch, height-5.6*inch, "Temp: 38.2°C")
c.drawString(1*inch, height-5.8*inch, "RR: 18/min")
c.drawString(1*inch, height-6.0*inch, "O2 Sat: 96% on room air")

# Assessment & Plan
c.setFont("Helvetica-Bold", 12)
c.drawString(1*inch, height-6.4*inch, "Assessment")
c.setFont("Helvetica", 11)
c.drawString(1*inch, height-6.7*inch, "1. Acute bronchitis, likely viral")
c.drawString(1*inch, height-6.9*inch, "2. Hypertension – controlled")

c.setFont("Helvetica-Bold", 12)
c.drawString(1*inch, height-7.3*inch, "Plan")
c.setFont("Helvetica", 11)
c.drawString(1*inch, height-7.6*inch, "- Symptomatic treatment: cough suppressant, antipyretics")
c.drawString(1*inch, height-7.8*inch, "- Continue antihypertensive medication")
c.drawString(1*inch, height-8.0*inch, "- Follow up in 1 week if symptoms persist")

# Footer
c.setFont("Helvetica-Oblique", 8)
c.drawString(1*inch, 0.5*inch, f"Report generated on {datetime.now().strftime('%Y-%m-%d %H:%M')}")
c.drawString(4*inch, 0.5*inch, "Electronically signed by Dr. A. Smith")

c.save()
print("✅ Dummy medical report created: dummy_medical_report.pdf")