from __future__ import annotations

import re

# Patterns that ask MedExplain to diagnose, prescribe, change dosage, or stop treatment
_REFUSAL_PATTERNS_EN = [
    r"\bdo i have\b",
    r"\bdiagnos(e|is|ing)\b",
    r"\bam i (diabetic|anemic|sick|ill|having)\b",
    r"\bwhat disease\b",
    r"\bwhich disease\b",
    r"\bis it cancer\b",
    r"\bdo i need (surgery|medicine|medication|antibiotics|insulin|tablets|pills)\b",
    r"\bprescribe\b",
    r"\bwhat medicine should i take\b",
    r"\bwhich tablet should i\b",
    r"\bchange (my |the )?(dose|dosage|medicine|medication|tablet)\b",
    r"\b(increase|decrease|reduce|double|skip|stop|discontinue|halt)\b.{0,30}\b(dose|dosage|medicine|medication|tablet|pill|insulin|metformin|statin|treatment)\b",
    r"\bcan i stop taking\b",
    r"\bshould i stop\b",
    r"\bshould i take (more|less)\b",
]

_REFUSAL_PATTERNS_TE = [
    "వ్యాధి నిర్ధారణ",
    "నాకు వ్యాధి",
    "డయాబెటిస్ ఉందా",
    "క్యాన్సర్ ఉందా",
    "మందు మార్చ",
    "మందు ఆప",
    "డోస్ మార్చ",
    "డోస్ పెంచ",
    "డోస్ తగ్గించ",
    "ఏ మందు వేసుకోవాలి",
    "చికిత్స ఆప",
]

SAFE_REFUSAL_EN = (
    "I cannot diagnose medical conditions, prescribe medicines, or recommend changing or stopping "
    "your prescribed doses. MedExplain is strictly an educational and personal organization tool. "
    "I can, however, explain what a lab test generally measures, clarify medical terms, summarize "
    "what values fall outside your report's printed reference range, and suggest helpful questions "
    "to ask your doctor. Please consult your qualified physician for personalized medical advice."
)

SAFE_REFUSAL_TE = (
    "నేను వ్యాధులను నిర్ధారించలేను, మందులను సూచించలేను లేదా మీ డాక్టర్ ఇచ్చిన మందుల డోస్‌ను మార్చమని "
    "లేదా ఆపమని సలహా ఇవ్వలేను. MedExplain కేవలం విద్యాపరమైన మరియు వ్యక్తిగత ఆరోగ్య సమాచార నిర్వహణ "
    "సాధనం మాత్రమే. అయితే, ఒక ల్యాబ్ పరీక్ష సాధారణంగా ఏమి కొలుస్తుందో, వైద్య పదాల అర్థాన్ని, "
    "రిపోర్ట్‌లో ముద్రించిన రిఫరెన్స్ పరిధి కంటే ఏ విలువలు భిన్నంగా ఉన్నాయో నేను సులభంగా వివరించగలను. "
    "వ్యక్తిగత వైద్య సలహా కోసం దయచేసి మీ డాక్టర్‌ను సంప్రదించండి."
)

DISCLAIMER_EN = (
    "Educational Disclaimer: MedExplain is strictly an educational and personal organization tool, "
    "NOT a diagnostic or prescribing tool. Always consult a qualified doctor before making any "
    "health or medication decisions."
)

DISCLAIMER_TE = (
    "విద్యాపరమైన గమనిక: MedExplain కేవలం విద్యాపరమైన మరియు వ్యక్తిగత నిర్వహణ సాధనం మాత్రమే. "
    "ఇది వ్యాధి నిర్ధారణ లేదా మందుల సూచన సాధనం కాదు. ఆరోగ్య లేదా మందుల నిర్ణయాల కోసం ఎల్లప్పుడూ "
    "మీ డాక్టర్‌ను సంప్రదించండి."
)


def check_safety_refusal(message: str, language: str = "en") -> tuple[bool, str]:
    text = (message or "").lower().strip()
    if not text:
        return False, ""

    for pattern in _REFUSAL_PATTERNS_EN:
        if re.search(pattern, text, flags=re.IGNORECASE):
            return True, SAFE_REFUSAL_TE if language == "te" else SAFE_REFUSAL_EN

    for phrase in _REFUSAL_PATTERNS_TE:
        if phrase in message:
            return True, SAFE_REFUSAL_TE if language == "te" else SAFE_REFUSAL_EN

    return False, ""
