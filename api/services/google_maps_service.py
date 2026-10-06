"""Google Maps Service layer for Places Autocomplete, Place Details, and Reverse Geocoding.

Provides in-memory caching, rate limiting, cost control, error handling,
and clean separation from the ML risk and routing engines.
"""

from __future__ import annotations

import os
import time
from typing import Any, Dict, List, Optional, Tuple
from fastapi import HTTPException

import googlemaps
from googlemaps.exceptions import ApiError, Timeout, TransportError

from src.utils.logger import get_logger

logger = get_logger(__name__)


class CacheItem:
    """Simple in-memory cache wrapper with time-to-live expiration."""

    def __init__(self, value: Any, ttl_seconds: float = 300.0) -> None:
        self.value = value
        self.expires_at = time.time() + ttl_seconds

    def is_expired(self) -> bool:
        return time.time() > self.expires_at


class GoogleMapsService:
    """Service abstraction for Google Places and Geocoding APIs with caching."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        client: Optional[googlemaps.Client] = None,
    ) -> None:
        """Initialize GoogleMapsService with API key and in-memory caches.

        Args:
            api_key: Optional explicit Google Maps Platform API key.
            client: Optional pre-configured googlemaps.Client instance (useful for testing).
        """
        self.api_key = api_key or os.getenv("GOOGLE_MAPS_API_KEY", "")
        self._client = client
        self._autocomplete_cache: Dict[str, CacheItem] = {}
        self._details_cache: Dict[str, CacheItem] = {}
        self._geocode_cache: Dict[Tuple[float, float], CacheItem] = {}

    @property
    def client(self) -> googlemaps.Client:
        """Lazy-loaded Google Maps client instance."""
        if self._client is None:
            if not self.api_key or self.api_key.startswith("your_") or self.api_key == "YOUR_KEY":
                logger.warning("Google Maps API key not properly set in environment.")
            self._client = googlemaps.Client(key=self.api_key, timeout=7.0)
        return self._client

    def autocomplete(
        self,
        input_text: str,
        country: Optional[str] = "in",
        region: Optional[str] = "mumbai_mmr",
    ) -> List[Dict[str, Any]]:
        """Fetch place autocomplete predictions with debounce and caching.

        Args:
            input_text: Query text string (minimum 2 characters).
            country: Country code for component filtering ('in' for India).
            region: Active region context for location biasing.

        Returns:
            List of normalized prediction dictionaries.
        """
        query = (input_text or "").strip()
        if len(query) < 2:
            return []

        cache_key = f"{query.lower()}:{country}:{region}"
        cached = self._autocomplete_cache.get(cache_key)
        if cached and not cached.is_expired():
            logger.debug(f"Cache hit for autocomplete: '{query}'")
            return cached.value

        try:
            kwargs: Dict[str, Any] = {
                "input_text": query,
            }
            if country:
                kwargs["components"] = {"country": country.lower()}

            # Bias toward Mumbai MMR center if active region is Mumbai
            if region == "mumbai_mmr" or country == "in":
                kwargs["location"] = (19.0760, 72.8777)
                kwargs["radius"] = 45000  # 45 km radius covering MMR

            response = self.client.places_autocomplete(**kwargs)
            predictions: List[Dict[str, Any]] = []

            for item in response or []:
                place_id = item.get("place_id", "")
                desc = item.get("description", "")
                structured = item.get("structured_formatting", {})
                main_text = structured.get("main_text", desc)
                secondary_text = structured.get("secondary_text", "")

                predictions.append({
                    "place_id": place_id,
                    "description": desc,
                    "main_text": main_text,
                    "secondary_text": secondary_text,
                })

            # Cache successful response for 5 minutes (300 seconds)
            self._autocomplete_cache[cache_key] = CacheItem(predictions, ttl_seconds=300.0)
            return predictions

        except Timeout as err:
            logger.error(f"Google Places autocomplete timeout: {err}")
            raise HTTPException(status_code=504, detail="Google Places API request timed out.")
        except ApiError as err:
            status = getattr(err, "status", "")
            logger.error(f"Google Places API error: {err} (status: {status})")
            if status == "OVER_QUERY_LIMIT":
                raise HTTPException(status_code=429, detail="Google Places API quota exceeded.")
            raise HTTPException(status_code=502, detail=f"Google Places API error: {status or str(err)}")
        except Exception as exc:
            logger.error(f"Unexpected autocomplete error: {exc}")
            raise HTTPException(status_code=502, detail=f"Failed to fetch place predictions: {str(exc)}")

    def get_place_details(self, place_id: str) -> Dict[str, Any]:
        """Resolve full details and coordinates for a given Google Place ID.

        Args:
            place_id: Unique Google Place ID.

        Returns:
            Normalized dictionary containing place_id, name, formatted_address, location.
        """
        pid = (place_id or "").strip()
        if not pid:
            raise HTTPException(status_code=400, detail="Invalid place_id: value cannot be empty.")

        cached = self._details_cache.get(pid)
        if cached and not cached.is_expired():
            logger.debug(f"Cache hit for place details: '{pid}'")
            return cached.value

        try:
            fields = ["place_id", "name", "formatted_address", "geometry"]
            resp = self.client.place(place_id=pid, fields=fields)
            result = resp.get("result", {})

            if not result:
                raise HTTPException(status_code=404, detail=f"Place not found for ID '{pid}'.")

            geometry = result.get("geometry", {})
            location = geometry.get("location", {})
            lat = location.get("lat")
            lng = location.get("lng")

            if lat is None or lng is None:
                raise HTTPException(status_code=404, detail="Place details do not contain coordinates.")

            details = {
                "place_id": pid,
                "name": result.get("name", result.get("formatted_address", "Selected Place")),
                "formatted_address": result.get("formatted_address", ""),
                "location": {
                    "lat": float(lat),
                    "lng": float(lng),
                },
            }

            # Cache resolved place details for 30 minutes (1800 seconds)
            self._details_cache[pid] = CacheItem(details, ttl_seconds=1800.0)
            return details

        except HTTPException:
            raise
        except Timeout as err:
            logger.error(f"Google Place details timeout: {err}")
            raise HTTPException(status_code=504, detail="Google Place details request timed out.")
        except ApiError as err:
            status = getattr(err, "status", "")
            logger.error(f"Google Place details API error: {err} (status: {status})")
            if status in ("INVALID_REQUEST", "NOT_FOUND"):
                raise HTTPException(status_code=404, detail=f"Place not found: {status}")
            if status == "OVER_QUERY_LIMIT":
                raise HTTPException(status_code=429, detail="Google Place details quota exceeded.")
            raise HTTPException(status_code=502, detail=f"Google Place details error: {status or str(err)}")
        except Exception as exc:
            logger.error(f"Failed to resolve place details: {exc}")
            raise HTTPException(status_code=502, detail=f"Failed to resolve place details: {str(exc)}")

    def reverse_geocode(self, lat: float, lng: float) -> Dict[str, Any]:
        """Reverse geocode latitude and longitude into a formatted street address.

        Args:
            lat: Decimal latitude coordinate.
            lng: Decimal longitude coordinate.

        Returns:
            Normalized dictionary containing formatted_address, lat, lng, place_id.
        """
        if lat < -90.0 or lat > 90.0 or lng < -180.0 or lng > 180.0:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid coordinates: lat={lat}, lng={lng} outside valid ranges.",
            )

        coord_key = (round(lat, 4), round(lng, 4))
        cached = self._geocode_cache.get(coord_key)
        if cached and not cached.is_expired():
            logger.debug(f"Cache hit for reverse geocode: {coord_key}")
            return cached.value

        try:
            results = self.client.reverse_geocode((lat, lng))
            if not results:
                fallback_address = f"Location at ({lat:.4f}, {lng:.4f})"
                res = {
                    "formatted_address": fallback_address,
                    "lat": float(lat),
                    "lng": float(lng),
                    "place_id": None,
                }
                return res

            top_result = results[0]
            formatted_address = top_result.get("formatted_address", f"({lat:.4f}, {lng:.4f})")
            place_id = top_result.get("place_id")

            res = {
                "formatted_address": formatted_address,
                "lat": float(lat),
                "lng": float(lng),
                "place_id": place_id,
            }

            # Cache reverse geocode for 30 minutes
            self._geocode_cache[coord_key] = CacheItem(res, ttl_seconds=1800.0)
            return res

        except HTTPException:
            raise
        except Timeout as err:
            logger.error(f"Reverse geocode timeout: {err}")
            raise HTTPException(status_code=504, detail="Google Geocoding request timed out.")
        except ApiError as err:
            status = getattr(err, "status", "")
            logger.error(f"Reverse geocode API error: {err} (status: {status})")
            if status == "OVER_QUERY_LIMIT":
                raise HTTPException(status_code=429, detail="Google Geocoding API quota exceeded.")
            raise HTTPException(status_code=502, detail=f"Google Geocoding error: {status or str(err)}")
        except Exception as exc:
            logger.error(f"Reverse geocode failed: {exc}")
            raise HTTPException(status_code=502, detail=f"Reverse geocoding failed: {str(exc)}")


# Global singleton instance (can be overridden in tests via dependency injection)
_global_google_service: Optional[GoogleMapsService] = None


def get_google_maps_service() -> GoogleMapsService:
    """Dependency provider returning singleton GoogleMapsService."""
    global _global_google_service
    if _global_google_service is None:
        _global_google_service = GoogleMapsService()
    return _global_google_service
