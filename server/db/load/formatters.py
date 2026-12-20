"""Row normalizers and column specs for OpenF1 session tables."""
import math
import re
from datetime import UTC, datetime

LAP_COLUMNS = (
    'session_key', 'driver_number', 'lap_number', 'date_start',
    'lap_duration', 'duration_sector_1', 'duration_sector_2', 'duration_sector_3',
    'i1_speed', 'i2_speed', 'st_speed', 'is_pit_out_lap',
)
WEATHER_COLUMNS = (
    'session_key', 'timestamp', 'air_temperature', 'track_temperature',
    'pressure', 'humidity', 'wind_speed', 'wind_direction', 'rainfall',
)
RACE_CONTROL_COLUMNS = (
    'session_key', 'event_index', 'timestamp', 'category', 'flag', 'scope',
    'sector', 'driver_number', 'lap_number', 'message', 'qualifying_phase',
)
INTERVAL_COLUMNS = (
    'session_key', 'driver_number', 'timestamp',
    'gap_to_leader_s', 'gap_to_leader_laps', 'interval_s', 'interval_laps',
)
STINT_COLUMNS = (
    'session_key', 'driver_number', 'stint_number',
    'lap_start', 'lap_end', 'compound', 'tyre_age_at_start',
)

_LAPPED_RE = re.compile(r'^\+?(\d+)\s+LAPS?$', re.IGNORECASE)


def iso_utc(raw):
    if not raw:
        return None
    return datetime.fromisoformat(raw).astimezone(UTC).isoformat(timespec='microseconds')


def _parse_interval_str(text):
    match = _LAPPED_RE.match(text)
    if match:
        return None, int(match.group(1))
    try:
        parsed = float(text)
    except ValueError:
        return None, None
    return (parsed, None) if math.isfinite(parsed) else (None, None)


def parse_interval_value(value):
    if value is None or isinstance(value, bool):
        return None, None
    if isinstance(value, (int, float)):
        return (float(value), None) if math.isfinite(value) else (None, None)
    if isinstance(value, str):
        return _parse_interval_str(value.strip())
    return None, None


def _straight_coord_row(key, zone, grip, value, coordinates):
    return (
        key, zone, 'normal' if grip == 'normalGrip' else 'low',
        value['trackPosition']['x'], value['trackPosition']['y'],
        coordinates['coordinateUnitsPerMetre'], int(coordinates['estimated']),
    )


def straight_coord_rows(key, coordinates):
    pairs = (
        (zone, grip, value)
        for zone, grips in coordinates['zones'].items()
        for grip, value in grips.items()
    )
    return [_straight_coord_row(key, zone, grip, value, coordinates) for zone, grip, value in pairs if value is not None]


def _lap_row(key, lap):
    return [
        key, lap['driver_number'], lap['lap_number'], iso_utc(lap.get('date_start')),
        lap.get('lap_duration'), lap.get('duration_sector_1'),
        lap.get('duration_sector_2'), lap.get('duration_sector_3'),
        lap.get('i1_speed'), lap.get('i2_speed'), lap.get('st_speed'),
        lap.get('is_pit_out_lap'),
    ]


def format_lap_rows(key, laps, known_drivers):
    rows = []
    seen = set()
    for lap in laps:
        driver = lap.get('driver_number')
        lap_number = lap.get('lap_number')
        if driver in known_drivers and lap_number and (driver, lap_number) not in seen:
            seen.add((driver, lap_number))
            rows.append(_lap_row(key, lap))
    return rows


def _weather_row(key, ts, item):
    return [
        key, ts,
        item.get('air_temperature'), item.get('track_temperature'),
        item.get('pressure'), item.get('humidity'),
        item.get('wind_speed'), item.get('wind_direction'), item.get('rainfall'),
    ]


def format_weather_rows(key, weather):
    rows = []
    seen = set()
    for item in weather:
        ts = iso_utc(item.get('date'))
        if ts is not None and ts not in seen:
            seen.add(ts)
            rows.append(_weather_row(key, ts, item))
    rows.sort(key=lambda r: r[1])
    return rows


def _race_control_payload(ts, item):
    return (
        ts, item.get('category'), item.get('flag'), item.get('scope'),
        item.get('sector'), item.get('driver_number'), item.get('lap_number'),
        item.get('message'), item.get('qualifying_phase'),
    )


def format_race_control_rows(key, race_control):
    entries = []
    seen = set()
    for item in race_control:
        ts = iso_utc(item.get('date'))
        payload = _race_control_payload(ts, item)
        if ts is not None and payload not in seen:
            seen.add(payload)
            entries.append(payload)
    entries.sort(key=lambda r: r[0])
    return [[key, idx, *payload] for idx, payload in enumerate(entries)]


def format_interval_rows(key, intervals, known_drivers):
    rows = []
    seen = set()
    for item in intervals:
        driver = item.get('driver_number')
        ts = iso_utc(item.get('date'))
        if driver in known_drivers and ts is not None and (driver, ts) not in seen:
            seen.add((driver, ts))
            gap_s, gap_laps = parse_interval_value(item.get('gap_to_leader'))
            int_s, int_laps = parse_interval_value(item.get('interval'))
            rows.append([key, driver, ts, gap_s, gap_laps, int_s, int_laps])
    return rows


def _is_valid_stint(driver, stint_number, known_drivers, seen):
    return (
        driver in known_drivers
        and isinstance(stint_number, int)
        and not isinstance(stint_number, bool)
        and stint_number > 0
        and (driver, stint_number) not in seen
    )


def _stint_row(key, item):
    return [
        key, item['driver_number'], item['stint_number'],
        item.get('lap_start'), item.get('lap_end'),
        item.get('compound'), item.get('tyre_age_at_start'),
    ]


def format_stint_rows(key, stints, known_drivers):
    rows = []
    seen = set()
    for item in stints:
        driver = item.get('driver_number')
        stint_number = item.get('stint_number')
        if _is_valid_stint(driver, stint_number, known_drivers, seen):
            seen.add((driver, stint_number))
            rows.append(_stint_row(key, item))
    return rows
