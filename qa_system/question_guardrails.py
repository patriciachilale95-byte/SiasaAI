import re


MAX_QUESTION_LENGTH = 2000
POLITICAL_TERMS = {
    "administration",
    "amendment",
    "amendments",
    "assembly",
    "ballot",
    "bill",
    "bills",
    "budget",
    "budgets",
    "bunge",
    "cabinet",
    "campaign",
    "candidate",
    "candidates",
    "chadema",
    "chama",
    "ccm",
    "constitution",
    "constitutional",
    "council",
    "cuf",
    "democracy",
    "democratic",
    "election",
    "elections",
    "executive",
    "government",
    "governance",
    "governor",
    "independence",
    "independent",
    "leader",
    "leaders",
    "leadership",
    "katiba",
    "legislation",
    "legislative",
    "legislator",
    "legislators",
    "mageuzi",
    "mbunge",
    "minister",
    "ministers",
    "ministry",
    "mpinzani",
    "mp",
    "nccr",
    "parliament",
    "parliamentary",
    "parliamentarian",
    "policy",
    "policies",
    "political",
    "politics",
    "president",
    "presidents",
    "rais",
    "referendum",
    "republic",
    "serikali",
    "siasa",
    "tlp",
    "tax",
    "taxation",
    "udp",
    "uchaguzi",
    "upinzani",
    "vote",
    "voter",
    "voters",
    "votes",
    "voting",
    "vyama",
    "waziri",
    "wazalendo",
}
POLITICAL_PHRASES = {
    "act wazalendo",
    "house of representatives",
    "local government",
    "national assembly",
    "prime minister",
    "public policy",
    "political party",
    "political parties",
    "revolutionary council",
}
QUESTION_SPLITTER = re.compile(
    r"[?!.;\n]+|\b(?:also|in addition|as well as|plus|then)\b"
    r"|\band (?:tell me|explain|describe|discuss)\b"
)
POLITE_SEGMENTS = {"hi", "hello", "please", "thanks", "thank you"}


def _is_political_segment(segment):
    normalized = " ".join(re.findall(r"[a-z]+", segment))
    words = set(normalized.split())
    if words & POLITICAL_TERMS:
        return True

    return any(phrase in normalized for phrase in POLITICAL_PHRASES)


def match_tanzanian_political_question(question):
    trimmed_question = question.strip()
    if not trimmed_question or len(trimmed_question) > MAX_QUESTION_LENGTH:
        return None

    segments = [
        segment.strip().lower()
        for segment in QUESTION_SPLITTER.split(trimmed_question.lower())
        if segment.strip() and segment.strip() not in POLITE_SEGMENTS
    ]
    if not segments or not all(_is_political_segment(segment) for segment in segments):
        return None

    return trimmed_question


OUT_OF_SCOPE_MESSAGE = (
    "I can help with Tanzanian politics, including government, the constitution, "
    "elections, political parties, leaders, parliament, public policy, and "
    "political history. I can't answer unrelated questions."
)
