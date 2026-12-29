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


def test_page_controls_without_youtube_say_so():
    assert system.page("scroll_down") == "No YouTube page is open in a browser."
    with pytest.raises(ValueError):
        system.page("delete_everything")


@pytest.mark.parametrize("name, skip", [("Skip", True), ("Skip Ad", True), ("Skip Ads", True), ("Skip navigation", False), ("Skip to next", False)])
def test_knows_the_skip_ad_button(name, skip):
    assert bool(system._SKIP.match(name)) is skip


SIDEBAR = [
    "Best of Kishore Kumar | Evergreen Hindi Songs | Old Is Gold 1 hour, 39 minutes, 57 seconds Phir Se Yaden",
    "80s Love Songs Playlist 💗 | Soft Rock Ballads & Classic Love Songs 2 hours, 23 minutes, 59 seconds popsie",
    "Classic Love Songs 🌞 I Want To Know What Love Is, Forever 55 minutes, 16 seconds Nostelle",
    "90s Romantic Hits ❤️ | Evergreen Bollywood Love Songs Jukebox 1 hour, 5 minutes OLD SONGS",
]


@pytest.mark.parametrize("what, loose, starts", [
    ("80s love song", False, "80s Love Songs Playlist"),
    ("90s romantic hit song", False, "90s Romantic Hits"),
    ("a plain 90s romantic hit song", True, "90s Romantic Hits"),
    ("kishore kumar songs", False, "Best of Kishore Kumar"),
])
def test_finds_the_song_the_user_sees_on_the_page(what, loose, starts):
    assert system.best_video(what, SIDEBAR, loose).startswith(starts)


def test_a_song_not_on_the_page_is_not_clicked_even_loosely():
    assert system.best_video("Tum Hi Ho", SIDEBAR, loose=True) is None


@pytest.mark.parametrize("name, youtube", [
    ("(1) YouTube - Memory usage - 120 MB", True),
    ("(1) Tere Mohalle (Lyrical) | Besharam - YouTube - Memory usage - 514 MB", True),
    ("YouTube", True),
    ("A1 - Microphone recording - Memory usage - 73.9 MB", False),
    ("How to use YouTube Studio - Google Docs", False),
])
def test_knows_a_youtube_tab(name, youtube):
    assert system.is_youtube_tab(name) is youtube


def test_joined_words_are_split():
    assert system.best_video("#KishoreKumar", SIDEBAR, loose=True).startswith("Best of Kishore Kumar")


@pytest.mark.parametrize("name", ["- YouTube - Memory usage - 200 MB", "- YouTube - Personal - Microsoft\u200b Edge"])
def test_a_shorts_page_is_youtube(name):
    assert system.is_youtube_tab(name)


@pytest.mark.parametrize("position, length, before, ended", [
    (14.6, 15.0, 14.0, True),   # at its end
    (0.3, 15.0, 14.2, True),    # started again: Shorts play in a loop
    (7.0, 15.0, 6.0, False),    # in the middle
    (0.5, 15.0, 3.0, False),    # the user went back to the start
    (5.0, 0.0, 4.0, False),     # length not known
])
def test_knows_when_a_short_has_ended(position, length, before, ended):
    assert system.short_ended(position, length, before) is ended


@pytest.mark.parametrize("name, forward, match", [
    ("Next video", True, True), ("Previous video", False, True), ("Next", True, False), ("Next Move", True, False),
])
def test_knows_the_shorts_buttons(name, forward, match):
    wanted = system._NEXT_SHORT if forward else system._PREVIOUS_SHORT
    assert bool(wanted.match(name)) is match


class Rect:
    def __init__(self, left, top, right, bottom):
        self.left, self.top, self.right, self.bottom = left, top, right, bottom

    def width(self):
        return self.right - self.left

    def height(self):
        return self.bottom - self.top


class Thing:
    def __init__(self, *rect):
        self.BoundingRectangle = Rect(*rect)


@pytest.mark.parametrize("target, on_youtube, safe", [
    ((100, 300, 300, 360), True, True),     # a video inside the page
    ((100, 0, 300, 20), True, False),       # above the page: the tab bar
    ((100, 300, 300, 360), False, False),   # the point belongs to another window
    ((0, 0, 0, 0), True, False),            # not on the screen
])
def test_clicks_only_on_the_youtube_page(monkeypatch, target, on_youtube, safe):
    monkeypatch.setattr(system, "_on_youtube", lambda x, y: on_youtube)
    page = Thing(0, 120, 1900, 1080)
    assert (system.safe_to_click(Thing(*target), page) is not None) is safe


@pytest.mark.parametrize("address, kind", [
    ("https://www.youtube.com/shorts/KMPXiamNm54", "short"),
    ("https://www.youtube.com/watch?v=LJAtQ6FxhDU", "video"),
    ("https://www.youtube.com/watch?v=ebZj_nrmH-c&list=RDebZj_nrmH", "video"),
    ("https://www.youtube.com/@ChrisEvans", ""),
    ("https://www.googleadservices.com/pagead/aclk?sa=L", ""),
])
def test_knows_shorts_and_videos_by_address(address, kind):
    assert system.video_kind(address) == kind


def test_a_mix_is_found_by_the_song_it_starts_with(monkeypatch):
    titles = {"aaaaaaaaaaa": "Panwadi | Sunny Sanskari Ki Tulsi Kumari | Varun, Janhvi", "bbbbbbbbbbb": "For A Reason (Lyrics Video)"}
    monkeypatch.setattr(system, "_title_of", lambda video: titles.get(video, ""))
    starts = system.first_songs({
        "Mix – Music of India": "https://www.youtube.com/watch?v=aaaaaaaaaaa&list=RDaaaaaaaaaaa",
        "Mix – Karan Aujla - For A Reason (Lyrics Video)": "https://www.youtube.com/watch?v=bbbbbbbbbbb&list=RDbbbbbbbbbbb",
    })
    assert starts[system.best_video("Panwadi song", list(starts))] == "Mix – Music of India"


def test_scrolling_asks_the_page_itself():
    import system

    class Scroll:
        VerticallyScrollable = True
        calls = []

        def Scroll(self, h, v, waitTime=0):
            self.calls.append(v)

        def SetScrollPercent(self, h, v, waitTime=0):
            self.calls.append(("to", v))

    class Page:
        scroll = Scroll()

        def GetScrollPattern(self):
            return self.scroll

    page = Page()
    assert system._scroll(page, "scroll_down", 2) == "Scrolled down."
    assert system._scroll(page, "bottom") == "At the bottom of the page."
    assert len(Scroll.calls) == 3 and Scroll.calls[-1] == ("to", 100)


def test_a_page_that_cannot_scroll_falls_back_to_keys():
    import system

    class Page:
        def GetScrollPattern(self):
            raise RuntimeError

    assert system._scroll(Page(), "scroll_up") == ""


def test_hindi_spellings_are_the_same_song():
    import system

    assert system.same_song("Saadi Gali Aaja", "Saadi Galli Aajaa - Nautanki Saala | Ayushmann Khurrana")
    assert system.same_song("teri meri kahani", "Teree Meri Kahaani")
    assert not system.same_song("Saadi Gali Aaja", "Kali Kali Zulfon Ke")
