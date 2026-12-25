"""Turns a sign-up or login into coarse facts for the admin dashboard.

Only the kind of device, the system, the browser, a country guessed from the browser's time zone
and the website that sent the person. No IP address and no exact place is kept.
"""

import re

# The browser's time zone tells the country well enough, without asking any outside service.
COUNTRIES = {
    "Asia/Kolkata": "India", "Asia/Calcutta": "India", "Asia/Kathmandu": "Nepal", "Asia/Dhaka": "Bangladesh",
    "Asia/Karachi": "Pakistan", "Asia/Colombo": "Sri Lanka", "Asia/Thimphu": "Bhutan", "Indian/Maldives": "Maldives",
    "Asia/Dubai": "United Arab Emirates", "Asia/Riyadh": "Saudi Arabia", "Asia/Qatar": "Qatar",
    "Asia/Kuwait": "Kuwait", "Asia/Muscat": "Oman", "Asia/Bahrain": "Bahrain", "Asia/Singapore": "Singapore",
    "Asia/Kuala_Lumpur": "Malaysia", "Asia/Bangkok": "Thailand", "Asia/Jakarta": "Indonesia",
    "Asia/Manila": "Philippines", "Asia/Ho_Chi_Minh": "Vietnam", "Asia/Shanghai": "China",
    "Asia/Hong_Kong": "Hong Kong", "Asia/Tokyo": "Japan", "Asia/Seoul": "South Korea", "Asia/Taipei": "Taiwan",
    "Asia/Kabul": "Afghanistan", "Asia/Tehran": "Iran", "Asia/Jerusalem": "Israel", "Europe/Istanbul": "Turkey",
    "Europe/London": "United Kingdom", "Europe/Dublin": "Ireland", "Europe/Paris": "France",
    "Europe/Berlin": "Germany", "Europe/Madrid": "Spain", "Europe/Rome": "Italy", "Europe/Amsterdam": "Netherlands",
    "Europe/Brussels": "Belgium", "Europe/Zurich": "Switzerland", "Europe/Vienna": "Austria",
    "Europe/Stockholm": "Sweden", "Europe/Oslo": "Norway", "Europe/Copenhagen": "Denmark",
    "Europe/Helsinki": "Finland", "Europe/Warsaw": "Poland", "Europe/Prague": "Czechia", "Europe/Lisbon": "Portugal",
    "Europe/Athens": "Greece", "Europe/Moscow": "Russia", "Europe/Kiev": "Ukraine", "Europe/Kyiv": "Ukraine",
    "America/New_York": "United States", "America/Chicago": "United States", "America/Denver": "United States",
    "America/Phoenix": "United States", "America/Los_Angeles": "United States", "America/Anchorage": "United States",
    "Pacific/Honolulu": "United States", "America/Detroit": "United States", "America/Toronto": "Canada",
    "America/Vancouver": "Canada", "America/Edmonton": "Canada", "America/Winnipeg": "Canada",
    "America/Halifax": "Canada", "America/Mexico_City": "Mexico", "America/Sao_Paulo": "Brazil",
    "America/Argentina/Buenos_Aires": "Argentina", "America/Bogota": "Colombia", "America/Lima": "Peru",
    "America/Santiago": "Chile", "Africa/Lagos": "Nigeria", "Africa/Nairobi": "Kenya", "Africa/Cairo": "Egypt",
    "Africa/Johannesburg": "South Africa", "Africa/Casablanca": "Morocco", "Africa/Accra": "Ghana",
    "Australia/Sydney": "Australia", "Australia/Melbourne": "Australia", "Australia/Brisbane": "Australia",
    "Australia/Perth": "Australia", "Australia/Adelaide": "Australia", "Pacific/Auckland": "New Zealand",
}
REGIONS = {"Asia": "Asia", "Europe": "Europe", "America": "Americas", "Africa": "Africa",
           "Australia": "Oceania", "Pacific": "Oceania", "Indian": "Asia", "Atlantic": "Europe"}


def country(time_zone: str | None) -> str:
    if not time_zone:
        return "Unknown"
    if time_zone in COUNTRIES:
        return COUNTRIES[time_zone]
    region = REGIONS.get(time_zone.split("/")[0])
    return f"Other, {region}" if region else "Unknown"


def device(agent: str) -> tuple[str, str, str]:
    """(kind of device, system, browser) from the browser's User-Agent."""
    if re.search(r"iPad|Tablet|Android(?!.*Mobile)", agent):
        kind = "Tablet"
    elif re.search(r"Mobi|iPhone|iPod|Android", agent):
        kind = "Phone"
    elif not agent:
        kind = "Unknown"
    else:
        kind = "Computer"
    system = next((name for pattern, name in (
        (r"Windows", "Windows"), (r"Android", "Android"), (r"iPhone|iPad|iPod", "iPhone / iPad"),
        (r"CrOS", "ChromeOS"), (r"Macintosh|Mac OS X", "Mac"), (r"Linux", "Linux"),
    ) if re.search(pattern, agent)), "Other")
    browser = next((name for pattern, name in (
        (r"Edg/|EdgA/|EdgiOS/", "Edge"), (r"OPR/|Opera", "Opera"), (r"SamsungBrowser", "Samsung Internet"),
        (r"Firefox/|FxiOS/", "Firefox"), (r"Chrome/|CriOS/", "Chrome"), (r"Safari/", "Safari"),
    ) if re.search(pattern, agent)), "Other")
    return kind, system, browser


def came_from(text: str | None) -> str:
    """'google', 'whatsapp.com', 'direct': already cut down by the page, checked again here."""
    text = (text or "").strip().lower().removeprefix("www.")[:60]
    if text == "direct" or not re.fullmatch(r"[a-z0-9][a-z0-9._-]{0,59}", text):
        return "Direct"
    return text


def facts(agent: str, time_zone: str | None, source: str | None) -> dict:
    kind, system, browser = device(agent[:500])
    return {"device": kind, "os": system, "browser": browser,
            "country": country(time_zone), "came_from": came_from(source)}
