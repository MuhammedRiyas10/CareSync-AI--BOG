import os
import re
import json
from decouple import config
from langchain_groq import ChatGroq
from langchain_core.prompts import PromptTemplate
from langchain_core.output_parsers import StrOutputParser
from pypdf import PdfReader
from .models import MedicalReport, PatientProfile, SurveyDefinition, PatientSurvey

# ------------------- Lazy LLM Factory -------------------
# We initialize the LLM lazily (not at import time) so that Django
# can start up even if GROQ_API_KEY is temporarily missing or wrong.

_llm = None

def get_llm():
    """Return a cached ChatGroq instance, initializing on first call."""
    global _llm
    if _llm is None:
        _llm = ChatGroq(
            temperature=0,
            groq_api_key=config('GROQ_API_KEY'),
            model_name="llama-3.3-70b-versatile",
        )
    return _llm


def _clean_json(text):
    """
    Strip markdown code fences that LLMs often wrap JSON in, e.g.:
        ```json
        [...]
        ```
    Returns the raw JSON string so json.loads() can parse it reliably.
    """
    # Remove ```json ... ``` or ``` ... ``` wrappers
    text = text.strip()
    text = re.sub(r'^```(?:json)?\s*', '', text)
    text = re.sub(r'\s*```$', '', text)
    return text.strip()


# ------------------- Agent 1: PDF Analyzer -------------------

def analyze_pdf_report(report_id):
    """
    Extract text from a PDF and use the LLM to verify it is medical-related.
    Updates MedicalReport.extracted_text and sets processed=True on success.
    """
    try:
        report = MedicalReport.objects.get(id=report_id)
        pdf_path = report.file.path

        # Extract text from every page; guard against pages that return None
        reader = PdfReader(pdf_path)
        text = ""
        for page in reader.pages:
            extracted = page.extract_text()
            text += (extracted or "")  # safely skip None pages (image-only PDFs)

        if not text.strip():
            text = "[No extractable text found — the PDF may be image-only or scanned.]"

        # --- LCEL chain (replaces deprecated LLMChain / chain.run) ---
        prompt = PromptTemplate(
            input_variables=["text"],
            template=(
                "You are a medical document analyzer. The following text is extracted "
                "from a PDF uploaded by a doctor.\n"
                "Determine if this document is related to healthcare/medical topics. "
                "If yes, provide a brief summary. If not, just say 'Not medical'.\n\n"
                "Text: {text}\n\n"
                "Response (start with 'Medical: Yes/No' then summary if medical):"
            ),
        )
        chain = prompt | get_llm() | StrOutputParser()
        result = chain.invoke({"text": text[:3000]})  # limit to ~3000 chars

        # Persist results
        report.extracted_text = f"[AI Analysis]\n{result}\n\nFull Text:\n{text[:5000]}"
        report.processed = True
        report.save()

        return {"success": True, "analysis": result}

    except Exception as e:
        return {"success": False, "error": str(e)}


# ------------------- Agent 2: Survey Suggestion -------------------

def suggest_surveys_for_patient(patient_id, medical_text):
    """
    Based on a patient's medical report text, ask the LLM to suggest 1-3
    surveys, then create SurveyDefinition + PatientSurvey records for each.
    """
    try:
        patient = PatientProfile.objects.get(id=patient_id)

        prompt = PromptTemplate(
            input_variables=["patient_info", "medical_text"],
            template=(
                "You are an AI medical assistant. Based on the patient's medical "
                "information below, suggest 1-3 survey questionnaires that would help "
                "monitor the patient's condition effectively. For each survey provide:\n"
                "- A title\n"
                "- A brief description\n"
                "- A list of 3-5 questions (each with question text and answer type: "
                "'scale' for 1-10 or 'text' for free text).\n\n"
                "Patient info: {patient_info}\n"
                "Medical report text: {medical_text}\n\n"
                "IMPORTANT: Return ONLY valid JSON (no markdown fences, no extra text):\n"
                "[\n"
                "    {{\n"
                "        \"title\": \"Survey Title\",\n"
                "        \"description\": \"Description\",\n"
                "        \"questions\": [\n"
                "            {{\"id\": \"q1\", \"question\": \"Question text?\", "
                "\"type\": \"scale\", \"min\": 1, \"max\": 10}},\n"
                "            {{\"id\": \"q2\", \"question\": \"Describe your symptoms.\", "
                "\"type\": \"text\"}}\n"
                "        ]\n"
                "    }}\n"
                "]"
            ),
        )

        chain = prompt | get_llm() | StrOutputParser()
        patient_info = (
            f"DOB: {patient.date_of_birth}, "
            f"Emergency Contact: {patient.emergency_contact}"
        )
        raw_result = chain.invoke({
            "patient_info": patient_info,
            "medical_text": medical_text[:2000],
        })

        # Clean potential markdown fences before parsing
        cleaned = _clean_json(raw_result)
        surveys_data = json.loads(cleaned)

        created_surveys = []
        for survey_data in surveys_data:
            definition = SurveyDefinition.objects.create(
                title=survey_data["title"],
                description=survey_data["description"],
                questions=survey_data["questions"],
                created_by=None,
            )
            patient_survey = PatientSurvey.objects.create(
                patient=patient,
                definition=definition,
                due_date=None,
                scheduled_by="agent2",
            )
            created_surveys.append(patient_survey)

        return {"success": True, "surveys_created": len(created_surveys)}

    except json.JSONDecodeError as e:
        return {"success": False, "error": f"JSON parse error: {e}. Raw response: {raw_result[:300]}"}
    except Exception as e:
        return {"success": False, "error": str(e)}


# ------------------- Agent 3: Treatment & Monitoring -------------------

def analyze_patient_progress(patient_id):
    """
    Aggregate recent medical reports and completed survey responses for a
    patient, then ask the LLM for a clinical analysis and recommendations.
    """
    try:
        patient = PatientProfile.objects.get(id=patient_id)

        reports = MedicalReport.objects.filter(
            patient=patient, processed=True
        ).order_by("-uploaded_at")[:3]

        surveys = PatientSurvey.objects.filter(
            patient=patient, completed=True
        ).prefetch_related("responses").order_by("-assigned_date")[:5]

        # Build a structured context string
        context = f"Patient: {patient.user.get_full_name() or patient.user.username}\n"
        context += "\nRecent Medical Reports:\n"
        if reports:
            for r in reports:
                context += f"- {r.uploaded_at.date()}: {r.extracted_text[:200]}...\n"
        else:
            context += "- No processed reports available.\n"

        context += "\nRecent Survey Responses:\n"
        if surveys:
            for s in surveys:
                context += f"Survey: {s.definition.title} ({s.assigned_date})\n"
                for resp in s.responses.all():
                    # Try to find the question text from the definition
                    question_text = resp.question_id
                    for q in s.definition.questions:
                        if q.get("id") == resp.question_id:
                            question_text = q.get("question", resp.question_id)
                            break
                    context += f"  Q: {question_text}  A: {resp.answer}\n"
        else:
            context += "- No completed surveys available.\n"

        prompt = PromptTemplate(
            input_variables=["context"],
            template=(
                "You are an AI clinical assistant. Based on the following patient data, "
                "provide a concise analysis including:\n"
                "1. Current status (improving/stable/worsening)\n"
                "2. Any concerns or anomalies\n"
                "3. Suggested treatment adjustments (if any)\n"
                "4. Lifestyle recommendations (diet, exercise, etc.)\n"
                "5. Any additional monitoring needed\n\n"
                "Patient data:\n{context}\n\n"
                "Format as clear sections with bullet points."
            ),
        )

        chain = prompt | get_llm() | StrOutputParser()
        analysis = chain.invoke({"context": context})

        return {"success": True, "analysis": analysis}

    except Exception as e:
        return {"success": False, "error": str(e)}