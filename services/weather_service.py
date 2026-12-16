"""
Bhoomi Kavach - Weather service.
Uses OpenWeatherMap (free tier) when OPENWEATHER_API_KEY is set.
Never fabricates data: if the API is unavailable we return None and the
page shows WEATHER DATA UNAVAILABLE.
"""
import os
from datetime import datetime, timedelta


def get_weather(location):
    """
    Return a weather dict with current conditions and next-24h forecast,
    plus an application warning. Returns None if unavailable.
    """
    from flask import current_app
    api_key = current_app.config.get("OPENWEATHER_API_KEY", "") if current_app else \
        os.environ.get("OPENWEATHER_API_KEY", "")
    if not api_key or not location:
        return None
    try:
        import requests
        resp = requests.get(
            "https://api.openweathermap.org/data/2.5/forecast",
            params={"q": location + ",IN", "appid": api_key, "units": "metric"},
            timeout=15,
        )
        if resp.status_code != 200:
            return None
        data = resp.json()
    except Exception:
        return None

    try:
        now = datetime.utcnow()
        cutoff = now + timedelta(hours=24)
        next_hours = [
            f for f in data["list"]
            if datetime.utcfromtimestamp(f["dt"]) <= cutoff
        ]
        if not next_hours:
            return None

        current = next_hours[0]
        rain_expected = any(f.get("rain") for f in next_hours)
        max_wind = max(f["wind"]["speed"] * 3.6 for f in next_hours)  # m/s -> km/h

        wind_limit = float(os.environ.get("WIND_LIMIT_KMPH", 15))
        warnings = []
        if rain_expected:
            warnings.append("Rain is forecast within the next 24 hours. "
                            "Rain can wash away fertilizer and pesticide before it works.")
        if max_wind > wind_limit:
            warnings.append(
                f"Wind speed may reach {max_wind:.0f} km/h (above the {wind_limit:.0f} km/h "
                "prototype warning threshold). Spray drift is likely.")

        return {
            "location": data["city"]["name"],
            "temperature": round(current["main"]["temp"], 1),
            "humidity": current["main"]["humidity"],
            "wind_speed": round(current["wind"]["speed"] * 3.6, 1),
            "condition": current["weather"][0]["description"].title(),
            "max_wind_24h": round(max_wind, 1),
            "rain_24h": rain_expected,
            "warnings": warnings,       # DO NOT APPLY NOW reasons
            "updated_at": datetime.now().strftime("%d %b %Y, %I:%M %p"),
            "wind_limit": wind_limit,
        }
    except (KeyError, IndexError, ValueError):
        return None
