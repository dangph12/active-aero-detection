"""Manual configuration loading and validation."""
import json
from typing import cast

from . import transform


def read_config(config_file, meeting_key) -> transform.StraightModeConfig:
    config = json.loads(config_file.read_text(encoding="utf-8-sig"))
    return validate_config(config, meeting_key)


def validate_config(config, meeting_key) -> transform.StraightModeConfig:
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
    return cast(transform.StraightModeConfig, config)


def database_config(db, meeting_key) -> transform.StraightModeConfig:
    row = db.execute(
        'SELECT circuit_length_m,source FROM straight_configurations WHERE meeting_key=%s',
        (meeting_key,),
    ).fetchone()
    if row is None:
        raise ValueError(f'No circuit configuration for meeting {meeting_key}')
    zones = db.execute(
        'SELECT zone_code,corner_number,normal_grip_offset_m,low_grip_offset_m FROM straight_zones WHERE meeting_key=%s',
        (meeting_key,),
    ).fetchall()
    return validate_config(
        dict(
            meeting_key=meeting_key,
            circuitLengthM=row[0],
            source=row[1],
            zones={z[0]: dict(corner=z[1], normalGrip=z[2], lowGrip=z[3]) for z in zones},
        ),
        meeting_key,
    )
