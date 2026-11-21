from presidio_analyzer import AnalyzerEngine
from presidio_anonymizer import AnonymizerEngine
from presidio_anonymizer.entities import OperatorConfig

# Initialize Presidio engines once at startup (loads en_core_web_lg locally)
analyzer = AnalyzerEngine()
anonymizer = AnonymizerEngine()

TARGET_ENTITIES = [
    "PERSON",
    "EMAIL_ADDRESS",
    "PHONE_NUMBER",
    "CREDIT_CARD",
    "US_SSN",
    "IP_ADDRESS",
]

OPERATORS = {
    "PERSON": OperatorConfig("replace", {"new_value": "[REDACTED_PERSON]"}),
    "EMAIL_ADDRESS": OperatorConfig("replace", {"new_value": "[REDACTED_EMAIL]"}),
    "PHONE_NUMBER": OperatorConfig("replace", {"new_value": "[REDACTED_PHONE]"}),
    "CREDIT_CARD": OperatorConfig("replace", {"new_value": "[REDACTED_CARD]"}),
    "US_SSN": OperatorConfig("replace", {"new_value": "[REDACTED_ID]"}),
    "IP_ADDRESS": OperatorConfig("replace", {"new_value": "[REDACTED_IP]"}),
}


def scrub_pii(text: str) -> dict:
    """Detects and masks PII locally before embedding or LLM exposure."""
    results = analyzer.analyze(
        text=text,
        entities=TARGET_ENTITIES,
        language="en",
    )

    anonymized = anonymizer.anonymize(
        text=text,
        analyzer_results=results,
        operators=OPERATORS,
    )

    counts = {}
    for res in results:
        counts[res.entity_type] = counts.get(res.entity_type, 0) + 1

    return {
        "redacted_text": anonymized.text,
        "redacted_count": len(results),
        "entity_breakdown": counts,
    }