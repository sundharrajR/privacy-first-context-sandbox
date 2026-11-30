from presidio_analyzer import AnalyzerEngine, PatternRecognizer, Pattern
from presidio_anonymizer import AnonymizerEngine
from presidio_anonymizer.entities import OperatorConfig

analyzer = AnalyzerEngine()
anonymizer = AnonymizerEngine()

# Custom recognizer to catch South Asian / multi-part names preceded by titles or roles
title_name_pattern = Pattern(
    name="titled_or_listed_person_pattern",
    regex=r"(?:(?:Dr\.|Mr\.|Ms\.|Mrs\.|Prof\.)\s+|[A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,2}(?=\s*\())",
    score=0.75,
)
custom_person_recognizer = PatternRecognizer(
    supported_entity="PERSON",
    patterns=[title_name_pattern],
    context=["Officer", "Director", "VP", "Lead", "Manager", "Auditor", "Controller", "Engineer", "email", "phone"],
)
analyzer.registry.add_recognizer(custom_person_recognizer)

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
    results = analyzer.analyze(text=text, entities=TARGET_ENTITIES, language="en")
    anonymized = anonymizer.anonymize(
        text=text,
        analyzer_results=results,
        operators=OPERATORS,
    )

    entity_counts = {}
    for item in results:
        entity_counts[item.entity_type] = entity_counts.get(item.entity_type, 0) + 1

    return {
        "redacted_text": anonymized.text,
        "redacted_count": len(results),
        "entity_breakdown": entity_counts,
    }