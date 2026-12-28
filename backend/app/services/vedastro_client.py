import os
import sys
from contextvars import ContextVar
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from functools import wraps
from math import isfinite
from threading import TIMEOUT_MAX, Lock
from time import monotonic, sleep

os.environ["VEDASTRO_DISABLE_AUTO_UPDATE"] = "1"
import requests
from requests.exceptions import HTTPError, RequestException, Timeout
from vedastro import Ayanamsa, Calculate, GeoLocation, PlanetName, Time  # noqa: F401

from app.config import load_config
from app.schemas import BirthChartRequest


class _KeyHeaderRequests:
    """The SDK sends the key only in the body, which VedAstro ignores."""

    @staticmethod
    def post(url, **kwargs):
        key = Calculate.api_key
        if key and key != "FreeAPIUser":
            kwargs["headers"] = {**kwargs.get("headers", {}), "x-api-key": key}
        return requests.post(url, **kwargs)


sys.modules[Calculate.__module__].requests = _KeyHeaderRequests


class AstrologyUnavailable(Exception):
    pass


class AstrologyTimeout(AstrologyUnavailable):
    pass


class AstrologyRateLimited(AstrologyUnavailable):
    pass


_min_interval = 12.5
_total_timeout = 240.0
_request_timeout = 45.0
_next_call = 0.0
_call_lock = Lock()
_deadline: ContextVar[float | None] = ContextVar("vedastro_deadline", default=None)


def _seconds(name, default, *, allow_zero=False):
    value = float(os.environ.get(name, default))
    if not isfinite(value) or value < 0 or (not allow_zero and value == 0):
        constraint = "nonnegative" if allow_zero else "positive"
        raise ValueError(f"{name} must be finite and {constraint}")
    if value > TIMEOUT_MAX:
        raise ValueError(f"{name} exceeds the supported timeout")
    return value


def initialize_sdk():
    global _min_interval, _total_timeout, _request_timeout
    ayanamsa = Ayanamsa[load_config().ayanamsa]
    min_interval = _seconds("VEDASTRO_MIN_INTERVAL_SECONDS", 12.5, allow_zero=True)
    total_timeout = _seconds("VEDASTRO_TOTAL_TIMEOUT_SECONDS", 240)
    request_timeout = _seconds("VEDASTRO_REQUEST_TIMEOUT_SECONDS", 45)
    with _call_lock:
        _min_interval = min_interval
        _total_timeout = total_timeout
        _request_timeout = request_timeout
        Calculate.SetAPIKey(os.environ.get("VEDASTRO_API_KEY") or "FreeAPIUser")
        Calculate.SetTimeout(request_timeout)
        Calculate.SetAyanamsa(ayanamsa)
    return ayanamsa.name


def birth_moment(birth: BirthChartRequest):
    day = birth.birth_date
    return Time(
        f"{birth.birth_time} {day.day:02d}/{day.month:02d}/{day.year:04d} {birth.timezone_offset}",
        GeoLocation(birth.location_name, birth.longitude, birth.latitude),
    )


def provider_calculation(method):
    """Share one monotonic deadline across all SDK calls in a calculation."""

    @wraps(method)
    def wrapped(*args, **kwargs):
        if _deadline.get() is not None:
            return method(*args, **kwargs)
        deadline = monotonic() + _total_timeout
        token = _deadline.set(deadline)
        try:
            result = method(*args, **kwargs)
            _remaining(deadline)
            return result
        finally:
            _deadline.reset(token)

    return wrapped


def _remaining(deadline):
    remaining = deadline - monotonic()
    if remaining <= 0:
        raise AstrologyTimeout
    return remaining


def _retry_after(value):
    if value:
        value = value.strip()
        try:
            if value.isascii() and value.isdecimal():
                return float(int(value))
            retry_at = parsedate_to_datetime(value)
            if retry_at.tzinfo is None:
                retry_at = retry_at.replace(tzinfo=timezone.utc)
            return max(0.0, (retry_at - datetime.now(timezone.utc)).total_seconds())
        except (ValueError, OverflowError):
            pass
    return 60.0


def sdk_call(method, *args, **kwargs):
    global _next_call
    deadline = _deadline.get()
    if deadline is None:
        deadline = monotonic() + _total_timeout
    if not _call_lock.acquire(timeout=_remaining(deadline)):
        raise AstrologyTimeout
    try:
        wait = _next_call - monotonic()
        if wait >= _remaining(deadline):
            raise AstrologyTimeout
        if wait > 0:
            sleep(wait)

        for attempt in (1, 2):
            # The installed SDK uses a class-wide timeout. Keep its update and the
            # request under the same lock, and restore it for other SDK consumers.
            timeout = Calculate.GetTimeout()
            Calculate.SetTimeout(min(_request_timeout, _remaining(deadline)))
            try:
                _next_call = monotonic() + _min_interval
                result = method(*args, **kwargs)
                break
            except HTTPError as exc:
                response = exc.response
                if response is None or response.status_code != 429:
                    raise AstrologyUnavailable from exc
                retry_after = _retry_after(response.headers.get("Retry-After"))
                _next_call = max(_next_call, monotonic() + retry_after)
                # Retry once, and only if the wait fits inside the deadline.
                wait = _next_call - monotonic()
                if attempt == 2 or wait >= _remaining(deadline):
                    raise AstrologyRateLimited from exc
                sleep(wait)
            except Timeout as exc:
                raise AstrologyTimeout from exc
            except (
                RequestException,
                RuntimeError,
                ValueError,
                TypeError,
                AttributeError,
            ) as exc:
                raise AstrologyUnavailable from exc
            finally:
                Calculate.SetTimeout(timeout)
        _remaining(deadline)
        return result
    finally:
        _call_lock.release()
