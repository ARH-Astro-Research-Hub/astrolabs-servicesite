from app.services.birthchart.cache import get_cached_chart


def get_ashtakavarga(session, birth, ayanamsa):
    return get_cached_chart(session, birth, ayanamsa, ashtakavarga_only=True)


def get_planet_ashtakavarga(session, birth, ayanamsa, planet):
    key, data = get_ashtakavarga(session, birth, ayanamsa)
    return key, data.bav[planet]
