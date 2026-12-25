from app.visits import came_from, country, facts

WINDOWS_EDGE = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/131.0 Safari/537.36 Edg/131.0")
ANDROID = ("Mozilla/5.0 (Linux; Android 14; SM-S918B) AppleWebKit/537.36 (KHTML, like Gecko) "
           "Chrome/131.0 Mobile Safari/537.36")
IPHONE = ("Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) "
          "Version/17.0 Mobile/15E148 Safari/604.1")
MAC_FIREFOX = "Mozilla/5.0 (Macintosh; Intel Mac OS X 14.0; rv:133.0) Gecko/20100101 Firefox/133.0"
ANDROID_TABLET = "Mozilla/5.0 (Linux; Android 13; SM-X700) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"


def test_devices():
    assert [facts(a, None, None)[k] for a in (WINDOWS_EDGE,) for k in ("device", "os", "browser")] == \
        ["Computer", "Windows", "Edge"]
    assert [facts(ANDROID, None, None)[k] for k in ("device", "os", "browser")] == ["Phone", "Android", "Chrome"]
    assert [facts(IPHONE, None, None)[k] for k in ("device", "os", "browser")] == ["Phone", "iPhone / iPad", "Safari"]
    assert [facts(MAC_FIREFOX, None, None)[k] for k in ("device", "os", "browser")] == ["Computer", "Mac", "Firefox"]
    assert facts(ANDROID_TABLET, None, None)["device"] == "Tablet"
    assert facts("", None, None)["device"] == "Unknown"


def test_country_from_time_zone():
    assert country("Asia/Kolkata") == country("Asia/Calcutta") == "India"
    assert country("Europe/Somewhere") == "Other, Europe"
    assert country(None) == country("Mars/Base") == "Unknown"


def test_came_from_keeps_only_a_plain_name():
    assert came_from("www.Google.com") == "google.com"
    assert came_from("whatsapp") == "whatsapp"
    assert came_from("direct") == came_from(None) == came_from("<script>") == "Direct"
