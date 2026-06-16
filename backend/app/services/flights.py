"""Optional live flight search adapter backed by the open-source fast-flights package."""
from __future__ import annotations

from dataclasses import asdict, is_dataclass
from datetime import date
from os import getenv
from re import fullmatch
from typing import Any

from app.core.env import env_bool


def search_flights(
    from_airport: str,
    to_airport: str,
    departure_date: date,
    adults: int = 1,
) -> dict[str, Any]:
    origin = _airport_code(from_airport)
    destination = _airport_code(to_airport)
    google_flights_url = (
        "https://www.google.com/travel/flights?"
        f"q=Flights%20from%20{origin}%20to%20{destination}%20on%20{departure_date.isoformat()}"
    )
    base = {
        "from_airport": origin,
        "to_airport": destination,
        "departure_date": departure_date.isoformat(),
        "provider": "fast-flights (AWeirdDev/flights)",
        "search_url": google_flights_url,
    }

    if not env_bool("ABOARD_LIVE_FLIGHTS", False):
        return {
            **base,
            "status": "disabled",
            "flights": [],
            "message": "Live flight search is disabled. Set ABOARD_LIVE_FLIGHTS=1 to enable fast-flights.",
        }

    try:
        from fast_flights import FlightData, Passengers, get_flights

        result = get_flights(
            flight_data=[
                FlightData(
                    date=departure_date.isoformat(),
                    from_airport=origin,
                    to_airport=destination,
                )
            ],
            trip="one-way",
            seat="economy",
            passengers=Passengers(adults=adults),
            fetch_mode=getenv("ABOARD_FLIGHTS_FETCH_MODE", "common"),
        )
        flights = [_serialize_flight(item) for item in result.flights[:10]]
        return {
            **base,
            "status": "ok",
            "flights": flights,
            "message": f"Found {len(flights)} live flight options.",
        }
    except Exception as exc:
        return {
            **base,
            "status": "unavailable",
            "flights": [],
            "message": f"Live flight search is temporarily unavailable: {type(exc).__name__}",
        }


def _airport_code(value: str) -> str:
    code = value.strip().upper()
    if not fullmatch(r"[A-Z]{3}", code):
        raise ValueError("Airport code must contain exactly three letters")
    return code


def _serialize_flight(item: Any) -> dict[str, Any]:
    if is_dataclass(item):
        raw = asdict(item)
    elif hasattr(item, "model_dump"):
        raw = item.model_dump()
    elif hasattr(item, "__dict__"):
        raw = vars(item)
    else:
        return {"summary": str(item)}

    allowed = ("name", "price", "departure", "arrival", "duration", "stops", "airline", "is_best")
    return {key: raw[key] for key in allowed if key in raw and raw[key] is not None}
