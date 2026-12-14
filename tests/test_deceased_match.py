"""The dead person must still be found on the RTC when their name is written in two scripts ("ರಾಮಪ್ಪ (Ramappa)")."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "engine"))
import agent_match  # noqa: E402

OWNERS = [{"name": "ರಾಮಪ್ಪ (ಮಾದರಿ / DEMO)"}]


def test_name_with_an_english_gloss_still_matches_the_kannada_owner():
    assert agent_match.deceased_row("ರಾಮಪ್ಪ (Ramappa)", OWNERS) is OWNERS[0]


def test_plain_names_still_match_and_a_different_person_does_not():
    assert agent_match.deceased_row("ರಾಮಪ್ಪ", OWNERS) is OWNERS[0]
    assert agent_match.deceased_row("Ramappa", OWNERS) is OWNERS[0]
    assert agent_match.deceased_row("ಸಿದ್ದಮ್ಮ (Siddamma)", OWNERS) is None
    assert agent_match.deceased_row("", OWNERS) is None
