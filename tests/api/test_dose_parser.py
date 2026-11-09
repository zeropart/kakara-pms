import pytest

from app.drugs import parse_dosage

CASES = [
    ("20 mg tablet once daily for symptomatic relief.", ("1+0+0", "", "")),
    ("One tablet once a day.", ("1+0+0", "", "")),
    ("500 mg twice daily with meals.", ("1+0+1", "After meal", "")),
    ("1 capsule twice a day before meals for 2 weeks.", ("1+0+1", "Before meal", "14")),
    ("250 mg every 12 hours for 7 days.", ("1+0+1", "", "7")),
    ("Adults: 500 mg three times daily for 5 days.", ("1+1+1", "", "5")),
    ("Usual dose 1 tablet every 8 hours.", ("1+1+1", "", "")),
    ("Adult: 10 ml 8 hourly after meals.", ("1+1+1", "After meal", "")),
    ("2 tablets four times daily.", ("1+1+1+1", "", "")),
    ("One capsule every 6 hours for 10 days.", ("1+1+1+1", "", "10")),
    ("10 mg at bedtime.", ("0+0+1", "At bedtime", "")),
    ("One tablet at night for 1 week.", ("0+0+1", "At bedtime", "7")),
    ("Take as needed for pain.", ("SOS", "", "")),
    ("1-2 tablets when required, maximum 8 daily.", ("SOS", "", "")),
    ("Adult: 1-2 tablets every 4 to 6 hours up to a maximum of 4 gm. Children (6-12 years): 3 to 4 times daily",
     ("SOS", "", "")),
    ("Take on an empty stomach, once daily.", ("1+0+0", "Before meal", "")),
    ("Adults : 1 tablet 2 times daily after food. Children : 5 ml once daily.", ("1+0+1", "After meal", "")),
    ("Child under 10 kg : 5 ml 2 times daily after food. Adults and child over 30 kg : 20 ml 3 times daily after food.",
     ("1+1+1", "After meal", "")),
    ("Children: 5 mg once daily.", ("", "", "")),
    ("The dose must be individualised by the physician.", ("", "", "")),
]


@pytest.mark.parametrize("text,want", CASES)
def test_parse(text, want):
    p = parse_dosage(text)
    assert (p["freq"], p["timing"], p["days"]) == want


def test_twenty_cases():
    assert len(CASES) == 20
