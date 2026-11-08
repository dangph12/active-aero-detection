"""Manual configuration loading and validation."""
import json
from pathlib import Path
from . import transform

def read_config(config_file, meeting_key):
    config = json.loads(config_file.read_text(encoding="utf-8-sig"))
    return validate_config(config, meeting_key)


def offline_config(path, meeting_key):
    """Read an explicit file or discover one matching config in a directory."""
    path = Path(path)
    if path.is_dir():
        candidates = sorted(path.glob('*.json'))
        matches = []
        for candidate in candidates:
            try:
                value = json.loads(candidate.read_text(encoding='utf-8-sig'))
            except (ValueError, OSError) as exc:
                raise ValueError(f'Cannot read JSON file {candidate}: {exc}') from exc
            if (isinstance(value, dict) and value.get('meeting_key') == meeting_key
                    and {'circuitLengthM', 'source', 'zones'} <= value.keys()):
                matches.append(candidate)
        if len(matches) != 1:
            listed = ', '.join(str(p) for p in (matches or candidates)) or '(no JSON files)'
            raise ValueError(f'Expected one configuration for meeting {meeting_key} in {path}; '
                             f'found {len(matches)} matches. Candidates: {listed}')
        path = matches[0]
    try:
        return read_config(path, meeting_key)
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError(f'Invalid offline configuration {path}: {exc}') from exc

def validate_config(config, meeting_key):
    if config['meeting_key'] != meeting_key:
        raise ValueError('Configuration meeting_key does not match command')
    if transform.coordinate_number(config['circuitLengthM']) <= 0 or not config['source'] or not config['zones']:
        raise ValueError('Circuit length, source and zones are required')
    for zone in config['zones'].values():
        if isinstance(zone['corner'], bool) or not isinstance(zone['corner'], int):
            raise ValueError('Corner must be an integer')
        for grip in ('normalGrip', 'lowGrip'):
            if zone[grip] is not None:
                transform.coordinate_number(zone[grip])
    return config



def database_config(db, meeting_key):
    row = db.execute('SELECT circuit_length_m,source FROM straight_configurations WHERE meeting_key=?',(meeting_key,)).fetchone()
    if row is None:
        raise ValueError(f'No circuit configuration for meeting {meeting_key}')
    zones = db.execute('SELECT zone_code,corner_number,normal_grip_offset_m,low_grip_offset_m FROM straight_zones WHERE meeting_key=?',(meeting_key,)).fetchall()
    return validate_config(dict(meeting_key=meeting_key,circuitLengthM=row[0],source=row[1],zones={z[0]:dict(corner=z[1],normalGrip=z[2],lowGrip=z[3]) for z in zones}),meeting_key)
