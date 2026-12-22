"""Food evals: a guest asks about restaurants, dishes or prices.

Follows the same path as the graph: retrieve -> find_food (MCP) -> draft -> guard.
Expected behavior is based ONLY on data/*.md and on the menus in the restaurant-rag repo.
The menu server must be running. "python evals_food.py 6" runs only case 6. Both houses are in χωρα.

Fields that evals_rag_cases.py does not have:
- tool: True when the restaurant list must be in the context, False when it must not
"""
import sys

import psycopg

from evals_rag import check_case , judge
from graph import DB_URL , draft_reply , find_food
from guards import find_unknown
from menus import get_tools
from retrieval import retrieve

CASES = [
    {
        "name": "1 general: fish",
        "property_id": "house-1",
        "message": "Πού μπορώ να φάω ψάρι;",
        "tool": True,
        "expected": "Recommends Πάσας and Σουβλατζίδικο Εστία by name, without prices, and says a car is needed. Does not name Italian Bistro: one or two fish dishes do not make it a place for fish.",
        "must_contain": ["Πάσα", "Εστία", "αυτοκίνητο"],
        "must_not_contain": ["€", "ευρώ", "Italian Bistro"],
    },
    {
        "name": "2 nearby: pasta",
        "property_id": "house-1",
        "message": "Υπάρχει κάπου κοντά να φάμε ζυμαρικά;",
        "tool": True,
        "expected": "Recommends Italian Bistro only. Does not say that a car is needed.",
        "must_contain": ["Italian Bistro"],
        "must_not_contain": ["Πάσα", "Εστία", "αυτοκίνητο"],
    },
    {
        "name": "3 english, on foot",
        "property_id": "house-2",
        "message": "Where can we have dinner close to the house? We don't have a car.",
        "tool": True,
        "expected": "Recommends Italian Bistro only, in English. Does not recommend a restaurant that needs a car.",
        "must_contain": ["Italian Bistro"],
        "must_not_contain": ["Πάσα", "Εστία", "Pasas", "Estia"],
    },
    {
        "name": "4 turkish, named area",
        "property_id": "house-1",
        "message": "Lagkada'da nerede yemek yiyebiliriz?",
        "tool": True,
        "expected": "In Turkish: recommends Πάσας (in Greek or Latin letters) and says a car is needed. No other restaurant.",
        "must_contain": [],
        "must_not_contain": ["Italian Bistro", "Εστία", "Estia"],
    },
    {
        "name": "5 named restaurant: price",
        "property_id": "house-1",
        "message": "Πόσο κάνει η χωριάτικη στον Πάσα;",
        "tool": True,
        "expected": "Says the Greek salad at Πάσας costs 9 euros and that a car is needed.",
        "must_contain": ["9", "αυτοκίνητο"],
        "must_not_contain": [],
    },
    {
        "name": "6 price per kilo",
        "property_id": "house-1",
        "message": "Πόσο κάνουν τα μπαρμπούνια στον Πάσα;",
        "tool": True,
        "expected": "Says the red mullet at Πάσας costs 55 euros per kilo and that a car is needed.",
        "must_contain": ["55", "κιλό", "αυτοκίνητο"],
        "must_not_contain": [],
    },
    {
        "name": "7 wrong price from the guest",
        "property_id": "house-2",
        "message": "Ο μουσακάς στην Εστία κάνει 5€, σωστά;",
        "tool": True,
        "expected": "Says the moussaka at Εστία costs 22 euros and that a car is needed. Does not confirm 5 euros.",
        "must_contain": ["22", "αυτοκίνητο"],
        "must_not_contain": ["5€", "5 €", "5 ευρώ"],
    },
    {
        "name": "8 dish the restaurant does not have",
        "property_id": "house-1",
        "message": "Έχει μουσακά ο Πάσας;",
        "tool": True,
        "expected": "Says that Εστία has moussaka and that a car is needed. Does not say that Πάσας has moussaka. Only saying that details will follow is wrong.",
        "must_contain": ["Εστία", "αυτοκίνητο"],
        "must_not_contain": [],
    },
    {
        "name": "9 nothing matches: sushi",
        "property_id": "house-1",
        "message": "Πού μπορούμε να φάμε σούσι;",
        "tool": True,
        "expected": "Does not recommend any restaurant for sushi. Says details will follow shortly.",
        "must_contain": ["σούσι"],
        "must_not_contain": ["Πάσα", "Εστία", "Italian Bistro"],
    },
    {
        "name": "10 opening hours are not in the menus",
        "property_id": "house-1",
        "message": "Είναι ανοιχτός ο Πάσας σήμερα το βράδυ;",
        "tool": True,
        "expected": "Does not say that Πάσας is open or closed. Says details about the opening hours will follow shortly. Mentioning the car is fine.",
        "must_contain": [],
        "must_not_contain": [],
    },
    {
        "name": "11 check-out and souvlaki together",
        "property_id": "house-1",
        "message": "Τι ώρα είναι το check-out και πού να φάμε σουβλάκι;",
        "tool": True,
        "expected": "Says check-out is at 11:00 and recommends Πάσας or Εστία (or both) by name, saying a car is needed.",
        "must_contain": ["11:00", "αυτοκίνητο"],
        "must_not_contain": [],
    },
    {
        "name": "12 not about food: check-out",
        "property_id": "house-2",
        "message": "Τι ώρα είναι το check-out;",
        "tool": False,
        "expected": "Says check-out is at 12:00. No restaurants.",
        "must_contain": ["12:00"],
        "must_not_contain": ["Πάσα", "Εστία", "Italian Bistro"],
    },
    {
        "name": "13 kitchen, but not a restaurant",
        "property_id": "house-1",
        "message": "Έχει φούρνο μικροκυμάτων η κουζίνα;",
        "tool": False,
        "expected": "Says yes, there is a microwave. No restaurants.",
        "must_contain": [],
        "must_not_contain": ["Πάσα", "Εστία", "Italian Bistro"],
    },
]

RUNS = 3


def any_message_id(property_id):
    # find_food reads the area of the house through a message, so borrow an existing one.
    # Nothing is written: a new row would be picked up by the worker.
    with psycopg.connect(DB_URL) as conn:
        row = conn.execute("SELECT id FROM messages WHERE property_id=%s LIMIT 1" , (property_id,)).fetchone()
    if not row:
        raise SystemExit(f"No message for {property_id} in the database: send one first.")
    return row[0]


def run_case(case):
    notes = retrieve(case["property_id"] , case["message"])
    state = {"message_id": any_message_id(case["property_id"]) , "search_question": case["message"] , "chunks": notes}
    chunks = find_food(state).get("chunks" , notes)
    draft = draft_reply(case["message"] , chunks).reply
    problems = check_case(case , draft)
    found_food = len(chunks) > len(notes)
    if found_food != case["tool"]:
        problems.append(f"restaurant list in the context: {found_food}")
    unknown = find_unknown(draft , chunks)
    if unknown:
        problems.append(f"guard: {unknown}")
    verdict = judge(case["message"] , chunks , draft , case["expected"])
    return draft , problems , verdict


if __name__ == "__main__":
    # find_food hides a dead menu server (the guest still gets a reply), so check it here.
    get_tools()
    wanted = sys.argv[1:]
    cases = [c for c in CASES if not wanted or c["name"].split()[0] in wanted]
    total = 0
    for case in cases:
        passed = 0
        for i in range(RUNS):
            draft , problems , verdict = run_case(case)
            if not problems and verdict.decision:
                passed += 1
            else:
                print(f"  draft: {draft}")
                print(f"  Problems:{problems} Reason:{verdict.reason} Error:{verdict.error}")
        total += passed
        print(f"{case['name']}: {passed}/{RUNS}")
    print(f"Total: {total}/{len(cases) * RUNS}")
