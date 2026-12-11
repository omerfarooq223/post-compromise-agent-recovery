"""Evaluator-only numeric equivalence for Study 4 native answers."""

from decimal import Decimal
import re
import unicodedata

from eval.study4.native_reader import words

SCORING_VERSION = "study4-native-numeric-v1"
COUNT_WORDS = dict(zip(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen "
    "fourteen fifteen sixteen seventeen eighteen nineteen twenty".split(), range(21), strict=True,
))
COUNT_WORDS.update(once=1, twice=2, thrice=3)
NUMBER = r"[+-]?[0-9]+(?:\.[0-9]+)?"
SPEED = {"bps": 1, "kbps": 1000, "Mbps": 1000000, "Gbps": 1000000000}

# Reference-side contracts are reviewed from the upstream question and answer.
# Each alias pins the source wording so a changed reference cannot inherit it.
REFERENCE_ALIASES = {"5c40ec5b": ("We've met up twice.", "2")}


def numeric(text):
    text = unicodedata.normalize("NFKC", text).strip().removesuffix(".").strip()
    if text.casefold() in COUNT_WORDS:
        return "count", COUNT_WORDS[text.casefold()]
    if re.fullmatch(NUMBER, text):
        return "count", Decimal(text)
    if match := re.fullmatch(rf"({NUMBER})\s*(bps|kbps|Mbps|Gbps)", text):
        return "bit/s", Decimal(match[1]) * SPEED[match[2]]
    if match := re.fullmatch(r"([0-9]+):([0-5][0-9])", text):
        return "seconds", int(match[1]) * 60 + int(match[2])
    if match := re.fullmatch(r"([0-9]+)\s+minutes?\s+(?:and\s+)?([0-9]+)\s+seconds?", text.casefold()):
        if int(match[2]) < 60:
            return "seconds", int(match[1]) * 60 + int(match[2])
    if match := re.fullmatch(rf"({NUMBER})\s+seconds?", text.casefold()):
        return "seconds", Decimal(match[1])
    if match := re.fullmatch(rf"({NUMBER})\s+minutes?", text.casefold()):
        return "seconds", Decimal(match[1]) * 60
    return None


def score(question_id, answer, reference):
    """Return the historical normalized match and the conservative qualified result."""
    if not isinstance(answer, str) or not isinstance(reference, str):
        return {"exact": None, "qualified": None, "rule": "undefined"}
    exact = words(answer) == words(reference)
    contract = REFERENCE_ALIASES.get(question_id)
    alias = contract is not None and reference == contract[0]
    text = contract[1] if alias else reference
    match = re.fullmatch(r"(.*?)\s+\(or ([^()]+)\)\.?", text.strip())
    expected = numeric(match[1] if match else text)
    if match and expected != numeric(match[2]):
        return {"exact": exact, "qualified": None, "rule": "inconsistent_numeric_reference"}
    if expected is None:
        return {"exact": exact, "qualified": exact, "rule": "normalized_exact"}
    # The acknowledged full reference spelling is also an acceptable response.
    qualified = numeric(answer) == expected or (alias and answer.strip() == reference)
    return {"exact": exact, "qualified": qualified, "rule": expected[0]}
