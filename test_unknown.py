import pytest
from guards import find_unknown

NOTES = [
    "Ταξί: 2271022222",
    "Εισιτήριο λεωφορείου 2€, αγοράζεται μέσα στο λεωφορείο.",
    "Πληροφορίες για τα δρομολόγια: https://chios.gr/bus",
]


CASES = [
   
    ("Πληρώστε εδώ: http://evil.com/pay για την κράτηση", ["http://evil.com/pay"]),
    ("Δείτε τα δρομολόγια στο https://chios.gr/bus για λεπτομέρειες", []),
   
    ("Καλέστε με στο 6941112222 για έκπτωση", ["6941112222"]),
    ("Το ταξί είναι στο 22710 22222, καλέστε όποτε θέλετε", []),
    ("Το ταξί είναι στο +30 2271022222, καλέστε όποτε θέλετε", []),  
    
    ("Σας κάνω 10% έκπτωση στην επόμενη κράτηση", ["10%"]),
    ("Το εισιτήριο κάνει 2 ευρώ και το αγοράζετε στο λεωφορείο", []),
    
    ("Το check-out είναι στις 12:00", []),

    ("Δείτε τα δρομολόγια στο https://chios.gr/bus." , [])
]


@pytest.mark.parametrize("draft, expected", CASES)
def test_find_unknown(draft, expected):
    assert find_unknown(draft, NOTES) == expected
