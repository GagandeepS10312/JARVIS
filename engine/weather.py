"""
Weather and location without any API key.

  "what's the weather today" / "weather in Delhi" / "will it rain tomorrow"
  "where am I" / "what is my location"

Location comes from your internet connection (city level), not GPS.
"""
import re
import requests

_UA = {"User-Agent": "Jarvis-Desktop-Assistant/1.0"}

WEATHER_RE = re.compile(r"\b(weather|temperature|forecast|humid|humidity|rain|raining|sunny|cold|hot outside|umbrella)\b")
LOCATION_RE = re.compile(r"\b(where am i|my (current )?location|my city|which city am i|current location|locate me)\b")


def get_location():
    """Returns dict(city, region, country, lat, lon) or None."""
    sources = [
        ("https://ipapi.co/json/", lambda d: (d.get("city"), d.get("region"), d.get("country_name"), d.get("latitude"), d.get("longitude"))),
        ("https://ipinfo.io/json", lambda d: (d.get("city"), d.get("region"), d.get("country"),
                                              *(map(float, d["loc"].split(",")) if d.get("loc") else (None, None)))),
        ("http://ip-api.com/json/", lambda d: (d.get("city"), d.get("regionName"), d.get("country"), d.get("lat"), d.get("lon"))),
    ]
    for url, parse in sources:
        try:
            d = requests.get(url, headers=_UA, timeout=4).json()
            city, region, country, lat, lon = parse(d)
            if city:
                return {"city": city, "region": region or "", "country": country or "", "lat": lat, "lon": lon}
        except Exception:
            continue
    return None


def _city_from_query(q):
    m = re.search(r"\b(?:in|at|for|of)\s+([a-z][a-z .'-]{1,40}?)(?:\s+(?:today|tomorrow|now|right now|this week|please))?\s*[?.!]*$", q)
    if m:
        city = m.group(1).strip()
        if city not in ("my area", "my city", "here", "my location", "the city", "today", "tomorrow"):
            return city
    return None


def get_weather(city=None):
    """Returns (summary_text, details_text) or (None, error)."""
    place = city
    loc = None
    if not place:
        loc = get_location()
        if loc:
            place = loc["city"]
    url = f"https://wttr.in/{requests.utils.quote(place) if place else ''}?format=j1"
    try:
        d = requests.get(url, headers=_UA, timeout=8).json()
    except Exception as e:
        return None, f"I couldn't reach the weather service ({e.__class__.__name__}). Check your internet connection."
    try:
        cur = d["current_condition"][0]
        area = d.get("nearest_area", [{}])[0]
        name = place or area.get("areaName", [{}])[0].get("value", "your area")
        if loc and loc.get("region"):
            name = f"{loc['city']}, {loc['region']}"
        desc = cur["weatherDesc"][0]["value"].strip()
        days = d.get("weather", [])
        today = days[0] if days else {}
        rain_today = max((int(h.get("chanceofrain", 0)) for h in today.get("hourly", [])), default=0)
        summary = (f"In {name} it's {cur['temp_C']}°C and {desc.lower()}, feels like {cur['FeelsLikeC']}°C. "
                   f"Today: high {today.get('maxtempC', '?')}°, low {today.get('mintempC', '?')}°, "
                   f"{rain_today}% chance of rain.")
        lines = [f"Weather for {name}",
                 f"Now: {cur['temp_C']}°C, {desc} (feels like {cur['FeelsLikeC']}°C)",
                 f"Humidity: {cur['humidity']}%   Wind: {cur['windspeedKmph']} km/h {cur['winddir16Point']}",
                 ""]
        for label, day in zip(["Today", "Tomorrow", "Day after"], days[:3]):
            rain = max((int(h.get("chanceofrain", 0)) for h in day.get("hourly", [])), default=0)
            mid = day.get("hourly", [{}] * 5)[min(4, len(day.get("hourly", [])) - 1)] if day.get("hourly") else {}
            cond = mid.get("weatherDesc", [{"value": ""}])[0]["value"].strip()
            lines.append(f"{label}: {day.get('mintempC')}° to {day.get('maxtempC')}°C, {cond}, rain chance {rain}%")
        return summary, "\n".join(lines)
    except Exception:
        return None, "The weather service sent an answer I couldn't read. Try again in a minute."


def weatherCommand(query):
    from engine.command import speak, ui_call
    q = query.lower()
    city = _city_from_query(q)
    summary, details = get_weather(city)
    if not summary:
        speak(details)
        return True
    if "tomorrow" in q:
        tomorrow = next((l for l in details.splitlines() if l.startswith("Tomorrow")), "")
        if tomorrow:
            summary = tomorrow.replace("Tomorrow:", "Tomorrow it will be") + "."
    ui_call("receiverText", details)
    speak(summary, chat=False)
    return True


def locationCommand(query=""):
    from engine.command import speak, ui_call
    loc = get_location()
    if not loc:
        speak("I couldn't work out your location. Check your internet connection.")
        return True
    parts = [p for p in (loc["city"], loc["region"], loc["country"]) if p]
    text = "You're in " + ", ".join(parts) + "."
    detail = text + (f"\nCoordinates (approximate): {loc['lat']:.3f}, {loc['lon']:.3f}" if loc.get("lat") else "")
    detail += "\nBased on your internet connection, so it's accurate to the city, not your exact address."
    ui_call("receiverText", detail)
    speak(text, chat=False)
    return True
