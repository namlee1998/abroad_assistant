from datetime import datetime, timezone
from os import getenv
from typing import Any

import httpx


# Tỷ giá fallback: ưu tiên env ABOARD_CNY_VND, sau đó dùng hằng số
DEFAULT_CNY_VND = 3600
_CURRENCY_CDN_PRIMARY = "https://cdn.jsdelivr.net/npm/@fawazahmed0/currency-api@latest/v1/currencies/cny.json"
_CURRENCY_CDN_FALLBACK = "https://latest.currency-api.pages.dev/v1/currencies/cny.json"


def live_api_enabled() -> bool:
    return getenv("ABOARD_LIVE_API", "1") != "0"


def _configured_fallback_rate() -> int:
    """Trả về tỷ giá từ env ABOARD_CNY_VND nếu có, không thì dùng DEFAULT_CNY_VND."""
    raw = getenv("ABOARD_CNY_VND")
    if raw:
        try:
            return int(float(raw))
        except (ValueError, TypeError):
            pass
    return DEFAULT_CNY_VND


def get_cny_vnd_rate() -> dict[str, Any]:
    fallback_rate = _configured_fallback_rate()

    if not live_api_enabled():
        return {"rate": fallback_rate, "source": "config" if getenv("ABOARD_CNY_VND") else "fallback", "checked_at": _now()}

    errors: list[str] = []

    # Ưu tiên 1: open.er-api.com
    try:
        with httpx.Client(timeout=4, verify=verify_ssl()) as client:
            response = client.get("https://open.er-api.com/v6/latest/CNY")
            response.raise_for_status()
            data = response.json()
            rate = data.get("rates", {}).get("VND")
            if not rate:
                raise ValueError("Missing VND rate")
            return {
                "rate": int(round(float(rate))),
                "source": "https://open.er-api.com/v6/latest/CNY",
                "checked_at": _now(),
            }
    except Exception as exc:
        errors.append(f"er-api: {exc}")

    # Ưu tiên 2: fawazahmed0 CDN (không cần API key, SSL ổn định)
    for cdn_url in [_CURRENCY_CDN_PRIMARY, _CURRENCY_CDN_FALLBACK]:
        try:
            with httpx.Client(timeout=5, verify=True) as client:
                response = client.get(cdn_url)
                response.raise_for_status()
                data = response.json()
                rate = data.get("cny", {}).get("vnd")
                if not rate:
                    raise ValueError("Missing vnd key")
                return {
                    "rate": int(round(float(rate))),
                    "source": cdn_url,
                    "checked_at": _now(),
                }
        except Exception as exc:
            errors.append(f"cdn: {exc}")

    return {
        "rate": fallback_rate,
        "source": "config" if getenv("ABOARD_CNY_VND") else "fallback",
        "checked_at": _now(),
        "error": "; ".join(errors),
    }


def get_weather_forecast(latitude: float, longitude: float) -> dict[str, Any]:
    if not live_api_enabled():
        return {"source": "fallback", "checked_at": _now()}

    try:
        with httpx.Client(timeout=4, verify=verify_ssl()) as client:
            response = client.get(
                "https://api.open-meteo.com/v1/forecast",
                params={
                    "latitude": latitude,
                    "longitude": longitude,
                    "daily": "temperature_2m_max,temperature_2m_min,precipitation_probability_max",
                    "timezone": "auto",
                    "forecast_days": 7,
                },
            )
            response.raise_for_status()
            daily = response.json().get("daily", {})
            max_values = daily.get("temperature_2m_max") or []
            min_values = daily.get("temperature_2m_min") or []
            rain_values = daily.get("precipitation_probability_max") or []
            if not max_values or not min_values:
                raise ValueError("Missing forecast values")
            return {
                "source": "https://api.open-meteo.com/v1/forecast",
                "checked_at": _now(),
                "temperature_min_c": round(sum(min_values) / len(min_values), 1),
                "temperature_max_c": round(sum(max_values) / len(max_values), 1),
                "rain_probability_pct": round(sum(rain_values) / len(rain_values)) if rain_values else None,
            }
    except Exception as exc:
        return {"source": "fallback", "checked_at": _now(), "error": str(exc)}


def format_vnd_from_cny(cny_low: int, cny_high: int, rate: int) -> str:
    low = _format_vnd(cny_low * rate)
    high = _format_vnd(cny_high * rate)
    return f"{low}-{high} VND"


def _format_vnd(value: int) -> str:
    rounded = int(round(value / 10000) * 10000)
    return f"{rounded:,}".replace(",", ".")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def verify_ssl() -> bool:
    return getenv("ABOARD_VERIFY_SSL", "1") != "0"
