import pytest

import opener
import system


@pytest.mark.parametrize("url, youtube", [
    ("https://www.youtube.com/results?search_query=kishore+kumar", True),
    ("https://www.youtube.com/watch?v=8wU7WB_ocSU", True),
    ("https://duckduckgo.com/?q=%5Ctum+hi+ho+youtube", True),  # jumps to the first YouTube result
    ("https://duckduckgo.com/?q=weather", False),
    ("https://www.google.com/search?q=youtube", False),
])
def test_knows_youtube_addresses(url, youtube):
    assert opener.for_youtube(url) is youtube


@pytest.mark.parametrize("title, youtube", [
    ("(1) Luis Fonsi - Despacito ft. Daddy Yankee - YouTube - Personal - Microsoft Edge", True),
    ("(1) YouTube and 2 more pages - Personal - Microsoft Edge", True),
    ("kishore kumar - YouTube - Google Chrome", True),
    ("Play Chess Online - Chess.com and 3 more pages - Personal - Microsoft Edge", False),
    ("YouTube Music - Google Chrome", False),
    ("How to use YouTube Studio - Google Docs", False),
])
def test_knows_a_window_that_shows_youtube(title, youtube):
    assert bool(system._YOUTUBE_TAB.search(title)) is youtube


def test_without_a_youtube_tab_a_new_window_opens(monkeypatch):
    monkeypatch.setattr(system, "_windows", lambda: [(1, "Chess.com - Microsoft Edge")])
    assert system.youtube_tab_go("https://www.youtube.com/watch?v=8wU7WB_ocSU") is False


LINKS = [
    "UR · Cristiano. New content available.",
    "Dil Hi Toh Hai - Full Video | The Sky Is Pink | Priyanka Chopra Jonas, Farhan Akhtar | Arijit Singh 4 minutes, 2 seconds T-Series",
    "WAVY (OFFICIAL VIDEO) KARAN AUJLA | LATEST PUNJABI SONGS 2024 2 minutes, 41 seconds Karan Aujla",
    "Tere Mohalle (Lyrical) | Besharam | Ranbir Kapoor, Pallavi Sharda 4 minutes, 50 seconds T-Series",
    "Jogi - Lyrical | Shaadi Mein Zaroor Aana | Rajkummar Rao, Kriti Kharbanda | Arko, Yasser, Akanksha 4 minutes, 9 seconds Zee Music Company",
]


@pytest.mark.parametrize("what, title", [
    ("Tere Mohalle", "Tere Mohalle (Lyrical) | Besharam | Ranbir Kapoor, Pallavi Sharda"),
    ("tere mohalle song", "Tere Mohalle (Lyrical) | Besharam | Ranbir Kapoor, Pallavi Sharda"),
    ("Wavy Karan Aujla", "WAVY (OFFICIAL VIDEO) KARAN AUJLA | LATEST PUNJABI SONGS 2024"),
    ("Jogi", "Jogi - Lyrical | Shaadi Mein Zaroor Aana | Rajkummar Rao, Kriti Kharbanda | Arko, Yasser, Akanksha"),
])
def test_finds_the_song_on_the_page(what, title):
    assert system.video_title(system.best_video(what, LINKS)) == title


@pytest.mark.parametrize("what", ["Kesariya", "song", "T-Series"])
def test_a_song_not_on_the_page_is_searched_for(what):
    assert system.best_video(what, LINKS) is None


@pytest.mark.parametrize("title", [
    "A1 and 3 more pages - Personal - Microsoft\u200b Edge", "ChatGPT - Google Chrome", "Chess.com - Brave",
])
def test_knows_a_browser_window(title):
    assert system._BROWSER.search(title)


@pytest.mark.parametrize("what, title, same", [
    ("Tum Hi Ho Arijit Singh", "Best of Arijit Singh - Full Album | 50 Super Hit Songs", False),
    ("Tum Hi Ho Arijit Singh", "Tum Hi Ho Song Aashiqui 2 | Music By Mithoon | Arijit Singh", True),
    ("Kesariya", "Kesariya - Brahmāstra | Ranbir Kapoor, Alia Bhatt | Pritam | Arijit Singh", True),
    ("Despacito Luis Fonsi ft. Daddy Yankee", "Luis Fonsi - Despacito ft. Daddy Yankee", True),
])
def test_same_song_needs_most_of_its_words(what, title, same):
    assert system.same_song(what, title) is same
