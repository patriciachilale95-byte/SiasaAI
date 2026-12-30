import re


ALLOWED_QUESTIONS = {
    "assembly_role": "What is the role of the National Assembly?",
    "president_prime_minister_difference": (
        "What is the difference between a president and a prime minister?"
    ),
    "tanzania_independence_year": "What year did Tanzania gain independence?",
    "first_tanzanian_president": "Who was the first president of Tanzania?",
    "tanzanian_prime_minister": "Who is the prime minister of Tanzania?",
}


def match_allowed_question(question):
    normalized = " ".join(re.findall(r"[a-z]+", question.lower()))
    words = set(normalized.split())

    has_tanzania = bool(words & {"tanzania", "tanzanian"})
    has_prime_minister = "prime" in words and "minister" in words

    if (
        "president" in words
        and has_prime_minister
        and words & {"difference", "different", "compare", "distinguish", "contrast"}
    ):
        return ALLOWED_QUESTIONS["president_prime_minister_difference"]

    if has_tanzania and "first" in words and "president" in words:
        return ALLOWED_QUESTIONS["first_tanzanian_president"]

    if has_tanzania and has_prime_minister and words & {"who", "name", "current"}:
        return ALLOWED_QUESTIONS["tanzanian_prime_minister"]

    if (
        has_tanzania
        and words & {"independence", "independent"}
        and words & {"year", "when", "date", "day"}
    ):
        return ALLOWED_QUESTIONS["tanzania_independence_year"]

    has_national_assembly = (
        "national assembly" in normalized or "bunge" in words
    )
    if has_national_assembly and words & {
        "role", "roles", "function", "functions", "purpose", "purposes",
        "responsibility", "responsibilities", "responsible", "do", "does",
    }:
        return ALLOWED_QUESTIONS["assembly_role"]

    return None


OUT_OF_SCOPE_MESSAGE = (
    "I can only answer questions about these five topics: the role of the "
    "National Assembly; the difference between a president and a prime "
    "minister; Tanzania's independence year; Tanzania's first president; "
    "and Tanzania's current prime minister."
)
