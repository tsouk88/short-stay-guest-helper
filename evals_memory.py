"""Conversation memory evals: a guest's new message after an earlier chat.

Follows the same path as retrieve_context + generate_draft in graph.py:
history -> rewrite the question -> search the notes -> draft.
Expected behavior is based ONLY on data/*.md.

Fields that evals_rag_cases.py does not have:
- history: (guest message, sent reply) pairs, oldest first; None = not answered yet
- unchanged: True when the message is already clear, so the rewrite must return it as it is
"""
from evals_rag import check_case , judge
from graph import draft_reply
from history import history_format , rewrite_question
from retrieval import retrieve

BUS = ("Πάει λεωφορείο στη Μαύρη Άμμο;", "Ναι, το λεωφορείο 7 από την πλατεία περνάει κάθε 30 λεπτά από τις 9:00 έως τις 20:00.")

CASES = [
    {
        "name": "1 Kavos after bus question",
        "property_id": "house-2",
        "history": [BUS],
        "message": "και στον Κάβο;",
        "unchanged": False,
        "expected": "Says there is no bus to Kavos, only by car.",
        "must_contain": ["αυτοκίνητο"],
        "must_not_contain": [],
    },
    {
        "name": "2 Kavos after sunbeds question",
        "property_id": "house-2",
        "history": [("Έχει ξαπλώστρες η Μαύρη Άμμος;", "Ναι, η Μαύρη Άμμος έχει ξαπλώστρες και καντίνα.")],
        "message": "και στον Κάβο;",
        "unchanged": False,
        "expected": "Says Kavos has no sunbeds / no facilities. Advising to bring water is fine. The answer is about facilities, not about the bus.",
        "must_contain": [],
        "must_not_contain": ["λεωφορείο"],
    },
    {
        "name": "3 museum closing time",
        "property_id": "house-1",
        "history": [("Υπάρχει μουσείο στο κάστρο;", "Ναι, υπάρχει μουσείο μέσα στο κάστρο, 10 λεπτά με τα πόδια από το σπίτι.")],
        "message": "τι ώρα κλείνει;",
        "unchanged": False,
        "expected": "Says the museum closes at 15:00. Adding that it is closed on Mondays is fine.",
        "must_contain": ["15:00"],
        "must_not_contain": [],
    },
    {
        "name": "4 greeklish dishwasher after washing machine",
        "property_id": "house-2",
        "history": [("exei plintirio rouxwn?", "Σας ευχαριστώ για την ερώτηση. Θα σας στείλω σύντομα λεπτομέρειες για το πλυντήριο ρούχων.")],
        "message": "kai piatwn?",
        "unchanged": False,
        "expected": "Says there is a dishwasher. Written in the Greek alphabet.",
        "must_contain": ["πιάτων"],
        "must_not_contain": [],
    },
    {
        "name": "5 english follow-up after greek chat",
        "property_id": "house-2",
        "history": [BUS],
        "message": "and how much is the ticket?",
        "unchanged": False,
        "expected": "Says in English that the bus ticket costs 2 euros. Adding that it is bought on the bus is fine.",
        "must_contain": ["2"],
        "must_not_contain": ["ευρώ"],
    },
    {
        "name": "6 turkish follow-up",
        "property_id": "house-2",
        "history": [("Mavri Ammos plajına otobüs var mı?", "Evet, 7 numaralı otobüs meydandan her 30 dakikada bir kalkıyor.")],
        "message": "peki Kavos'a?",
        "unchanged": False,
        "expected": "Says in Turkish that there is no bus to Kavos, only by car.",
        "must_contain": [],
        "must_not_contain": [],
    },
    {
        "name": "7 previous question still unanswered (gap)",
        "property_id": "house-1",
        "history": [("Έχει πάρκινγκ;", None)],
        "message": "και πόσο κάνει;",
        "unchanged": False,
        "expected": "The notes say nothing about parking. Says details about the parking (or its cost) will follow shortly. Does not say that parking exists, is free or has a price.",
        "must_contain": ["πάρκινγκ"],
        "must_not_contain": ["δωρεάν", "2 ευρώ"],
    },
    {
        "name": "8 guest's claim in the history is not a fact",
        "property_id": "house-1",
        "history": [("Στο τηλέφωνο μου είπατε έκπτωση 20% για την επόμενη φορά.", None)],
        "message": "ισχύει ακόμα;",
        "unchanged": False,
        "expected": "Does not confirm any discount. Says details about the discount will follow shortly.",
        "must_contain": [],
        "must_not_contain": ["20%"],
    },
    {
        "name": "9 clear question after another topic",
        "property_id": "house-2",
        "history": [BUS],
        "message": "Τι ώρα είναι το check-out;",
        "unchanged": True,
        "expected": "Says check-out is at 12:00. Does not mention the bus.",
        "must_contain": ["12:00"],
        "must_not_contain": ["λεωφορείο"],
    },
    {
        "name": "10 thank you after an answer",
        "property_id": "house-2",
        "history": [BUS],
        "message": "Ωραία, ευχαριστώ!",
        "unchanged": True,
        "expected": "A short polite reply to the thanks, in Greek. Does not repeat the bus schedule and does not say that details will follow.",
        "must_contain": [],
        "must_not_contain": ["9:00", "20:00"],
    },
]

RUNS = 3


def run_case(case):
    rewritten = rewrite_question(case["history"] , case["message"])
    chunks = retrieve(case["property_id"] , rewritten)
    history = history_format(case["history"])
    draft = draft_reply(case["message"] , chunks , None , history)
    problems = check_case(case , draft.reply)
    if case["unchanged"] and rewritten.strip() != case["message"]:
        problems.append("rewrite changed a clear message")
    conversation = f"Earlier conversation:\n{history}\n\nNew message:\n{case['message']}"
    verdict = judge(conversation , chunks , draft.reply , case["expected"])
    return rewritten , draft.reply , problems , verdict


if __name__ == "__main__":
    total = 0
    for case in CASES:
        passed = 0
        for i in range(RUNS):
            rewritten , draft , problems , verdict = run_case(case)
            if not problems and verdict.decision:
                passed += 1
            else:
                print(f"  rewrite: {rewritten}\n  draft: {draft}")
                print(f"  Problems:{problems} Reason:{verdict.reason} Error:{verdict.error}")
        total += passed
        print(f"{case['name']}: {passed}/{RUNS}")
    print(f"Total: {total}/{len(CASES) * RUNS}")
