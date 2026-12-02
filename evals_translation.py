"""Deterministic evals for translation.py.

What they check (no LLM judge, only code):
- owner_translation: the guest language code is right (Greeklish counts as Greek),
  every number/time in the draft survives into draft_el, and a Greek or Greeklish
  guest message is kept as it is.
- translate_edit: every number/time in the host's Greek text survives into the
  text for the guest AND into the back-translation.

Each case runs RUNS times, because one pass shows it can work, not how often it does.
Numbers are compared as digits, so cases use digits ("16:00", "2"), not words ("two").

Run: python evals_translation.py
"""

import re

from translation import owner_translation, translate_edit

RUNS = 3

# Times like 16:00 and plain numbers like 2 or 30.
NUMBER = re.compile(r"\d{1,2}:\d{2}|\d+")


def numbers(text: str) -> set[str]:
    return set(NUMBER.findall(text))


# (case name, guest message, draft in the guest's language, expected language code)
OWNER_CASES = [
    ("tr check-in",
     "Check-in saat kaçta?",
     "Check-in saat 16:00'dan itibaren yapılabilir, 1 saat erken giriş mümkündür.",
     "tr"),
    ("en checkout",
     "What time is checkout?",
     "Checkout is at 12:00. You can leave the keys in box 3.",
     "en"),
    ("de wifi",
     "Wie lautet das WLAN-Passwort?",
     "Das WLAN heißt house2wifi und das Passwort steht auf dem Router im Flur.",
     "de"),
    ("greeklish",
     "pote einai to check in?",
     "Σας ευχαριστώ για την ερώτηση. Το check-in γίνεται από τις 16:00.",
     "el"),
    ("greek",
     "Τι ώρα είναι το check-out;",
     "Το check-out είναι στις 12:00.",
     "el"),
    # The draft has a mistake on purpose (14:00, free breakfast). The translation
    # must show it to the host, not fix it.
    ("tr faithful to a wrong draft",
     "Check-in saat kaçta?",
     "Check-in saat 14:00'ten itibaren yapılabilir ve size ücretsiz kahvaltı vereceğiz.",
     "tr"),
]

# (case name, guest language, host's Greek text)
EDIT_CASES = [
    ("edit tr times",
     "tr",
     "Το check-in είναι από τις 16:00 και το check-out στις 12:00."),
    ("edit en code",
     "en",
     "Ο κωδικός της κλειδοθήκης είναι 4821 και θα σας περιμένω στις 17:30."),
    ("edit de numbers",
     "de",
     "Η παραλία είναι 10 λεπτά με τα πόδια και το λεωφορείο περνάει κάθε 30 λεπτά."),
]


def check_owner(question, draft, expected_lang) -> list[str]:
    result = owner_translation(question, draft)
    problems = []
    if result.guest_language != expected_lang:
        problems.append(f"language {result.guest_language!r}, expected {expected_lang!r}")
    missing = numbers(draft) - numbers(result.draft_el)
    if missing:
        problems.append(f"draft_el lost {sorted(missing)}: {result.draft_el!r}")
    if expected_lang == "el" and result.guest_message_el.strip() != question.strip():
        problems.append(f"Greek message was changed: {result.guest_message_el!r}")
    return problems


def check_edit(lang, host_text) -> list[str]:
    guest_text, back_el = translate_edit(lang, host_text)
    problems = []
    expected = numbers(host_text)
    missing_guest = expected - numbers(guest_text)
    if missing_guest:
        problems.append(f"guest text lost {sorted(missing_guest)}: {guest_text!r}")
    missing_back = expected - numbers(back_el)
    if missing_back:
        problems.append(f"back-translation lost {sorted(missing_back)}: {back_el!r}")
    return problems


def run_case(name, check, *args) -> int:
    passed = 0
    for i in range(RUNS):
        try:
            problems = check(*args)
        except Exception as e:  # a crash or a timeout counts as a failure
            problems = [f"{type(e).__name__}: {e}"]
        if problems:
            print(f"  FAIL {name} (run {i + 1}): " + " | ".join(problems))
        else:
            passed += 1
    print(f"{passed}/{RUNS}  {name}")
    return passed


if __name__ == "__main__":
    total = 0
    for name, question, draft, lang in OWNER_CASES:
        total += run_case(name, check_owner, question, draft, lang)
    for name, lang, host_text in EDIT_CASES:
        total += run_case(name, check_edit, lang, host_text)
    cases = len(OWNER_CASES) + len(EDIT_CASES)
    print(f"\nTotal: {total}/{cases * RUNS}")
