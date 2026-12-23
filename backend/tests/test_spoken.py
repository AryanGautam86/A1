import pytest

from app.connectors.photos.wikipedia import Photo
from app.core.context import describe_result
from app.core.spoken import LIMIT, asks_for_more, language_hint, to_say
from app.tools.photo import _spoken

ASK = "what are the timings of the Taj Mahal"


def test_says_the_first_line_without_signs():
    answer = "It opens at sunrise [1]. It is **closed** on Fridays [2].\n- Foreigners pay ₹1,100 [1]."
    assert to_say(answer, ASK) == "It opens at sunrise. It is closed on Fridays."


def test_says_the_first_three_points():
    points = "- One [1]\n- Two.\n- Three\n- Four"
    assert to_say(points, ASK) == "One. Two. Three."
    assert to_say(f"The latest news:\n{points}", ASK) == "The latest news: One. Two. Three."


def test_does_not_stop_inside_a_name_or_number():
    assert to_say("It costs Rs. 50 and Dr. A. rao agrees. Next.", ASK).startswith("It costs Rs. 50 and")


def test_stays_short():
    assert len(to_say("This is a sentence of some length. " * 30, ASK)) <= LIMIT


@pytest.mark.parametrize("answer", ["", "| a | b |\n|---|---|", "Results:", "x" * 900, "यह सुबह खुलता है।"])
def test_leaves_the_rest_to_the_ai(answer):
    assert to_say(answer, ASK) == ""


def test_hindi():
    assert language_hint("ताज महल कब खुलता है") == " Answer in Hindi."
    assert language_hint(ASK) == ""
    assert to_say("यह सुबह खुलता है। शुक्रवार को बंद है।", "ताज महल कब खुलता है").endswith("बंद है।")


def test_a_second_wish_is_not_lost():
    assert asks_for_more("find the latest ISRO news and email it to Priya")
    assert asks_for_more("search the capital of Peru, then remember it")
    assert not asks_for_more("what is the latest news about India and China")
    assert not asks_for_more(ASK)


def photo(summary, about="Tower in Paris, France"):
    return Photo("Eiffel Tower", about, summary, "", 1, 1, "", "", "", None, True)


def test_describes_a_photo():
    where = {"city": "Paris", "state": "Ile-de-France", "country": "France"}
    long = "The Eiffel Tower ( EYE-fəl; French: [tuʁ (x)]) is a lattice tower in Paris, France. It is named."
    assert _spoken(photo(long), where) == (
        "The Eiffel Tower is a lattice tower in Paris, France. It is in Paris, Ile-de-France, France."
    )
    assert _spoken(photo(long), {"city": "Paris"}) == "The Eiffel Tower is a lattice tower in Paris, France."
    assert _spoken(photo(""), {}) == "This is Eiffel Tower: Tower in Paris, France."


def test_empty_optional_fields_are_not_an_edit():
    def told(saved, asked):
        return describe_result({"status": "executed", "input": saved, "result": "ok"}, asked)[0]

    assert told({"to": "a", "cc": "", "all": False}, {"to": "a"}) == "ok"
    for saved in ({"to": "b"}, {"to": "a", "cc": "c"}, {"to": ""}):
        assert told(saved, {"to": "a"}).startswith("The user edited it first")


def test_rag_chats_search_the_named_place_and_cite():
    from app.core.context import rag_note

    assert "web" in rag_note("web") and "source of each fact" in rag_note("web")
    assert "uploaded files" in rag_note("files") and "data_insight" in rag_note("files")
    assert "'report.pdf'" in rag_note("file:report.pdf")
