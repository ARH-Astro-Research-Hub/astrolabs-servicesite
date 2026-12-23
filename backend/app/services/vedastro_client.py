import os

os.environ["VEDASTRO_DISABLE_AUTO_UPDATE"] = "1"
from requests.exceptions import RequestException, Timeout
from vedastro import Ayanamsa, Calculate, GeoLocation, PlanetName, Time  # noqa: F401

from app.config import load_config
from app.schemas import BirthChartRequest


class AstrologyUnavailable(Exception):
    pass


class AstrologyTimeout(AstrologyUnavailable):
    pass


def initialize_sdk():
    ayanamsa = Ayanamsa[load_config().ayanamsa]
    Calculate.SetAPIKey(os.environ.get("VEDASTRO_API_KEY") or "FreeAPIUser")
    Calculate.SetTimeout(45)
    Calculate.SetAyanamsa(ayanamsa)
    return ayanamsa.name


def birth_moment(birth: BirthChartRequest):
    day = birth.birth_date
    return Time(
        f"{birth.birth_time} {day.day:02d}/{day.month:02d}/{day.year:04d} {birth.timezone_offset}",
        GeoLocation(birth.location_name, birth.longitude, birth.latitude),
    )


def sdk_call(method, *args, **kwargs):
    try:
        return method(*args, **kwargs)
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
