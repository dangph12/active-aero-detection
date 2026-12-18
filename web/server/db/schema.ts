import {
  pgTable,
  integer,
  text,
  index,
  foreignKey,
  check,
  doublePrecision,
  primaryKey,
  smallint,
  timestamp,
  real,
  boolean,
} from 'drizzle-orm/pg-core'
import { sql } from 'drizzle-orm'

export const meetings = pgTable('meetings', {
  meetingKey: integer('meeting_key').primaryKey().notNull(),
  circuitKey: integer('circuit_key'),
  circuitName: text('circuit_name'),
  meetingName: text('meeting_name'),
  meetingOfficialName: text('meeting_official_name'),
  year: integer(),
  location: text(),
  countryKey: integer('country_key'),
  countryCode: text('country_code'),
  countryName: text('country_name'),
  dateStart: text('date_start'),
  dateEnd: text('date_end'),
})

export const pipelineRuns = pgTable(
  'pipeline_runs',
  {
    runId: integer('run_id').primaryKey().generatedByDefaultAsIdentity({
      name: 'pipeline_runs_run_id_seq',
      startWith: 1,
      increment: 1,
      minValue: 1,
      maxValue: 2147483647,
      cache: 1,
    }),
    meetingKey: integer('meeting_key').notNull(),
    status: text().notNull(),
    startedAt: text('started_at').notNull(),
    finishedAt: text('finished_at'),
    detail: text(),
    inputCount: integer('input_count').default(0).notNull(),
    outputCount: integer('output_count').default(0).notNull(),
    quarantinedCount: integer('quarantined_count').default(0).notNull(),
    exactDuplicatesCount: integer('exact_duplicates_count').default(0).notNull(),
    outsideRaceDateCount: integer('outside_race_date_count').default(0).notNull(),
    leadingZeroRpmCount: integer('leading_zero_rpm_count').default(0).notNull(),
    zeroCoordinatesCount: integer('zero_coordinates_count').default(0).notNull(),
  },
  (table) => [
    index('runs_meeting').using('btree', table.meetingKey.asc().nullsLast().op('int4_ops')),
    foreignKey({
      columns: [table.meetingKey],
      foreignColumns: [meetings.meetingKey],
      name: 'pipeline_runs_meeting_key_fkey',
    }),
    check(
      'pipeline_runs_status_check',
      sql`status = ANY (ARRAY['running'::text, 'complete'::text, 'failed'::text])`,
    ),
    check('pipeline_runs_input_count_check', sql`input_count >= 0`),
    check('pipeline_runs_output_count_check', sql`output_count >= 0`),
    check('pipeline_runs_quarantined_count_check', sql`quarantined_count >= 0`),
    check('pipeline_runs_exact_duplicates_count_check', sql`exact_duplicates_count >= 0`),
    check('pipeline_runs_outside_race_date_count_check', sql`outside_race_date_count >= 0`),
    check('pipeline_runs_leading_zero_rpm_count_check', sql`leading_zero_rpm_count >= 0`),
    check('pipeline_runs_zero_coordinates_count_check', sql`zero_coordinates_count >= 0`),
  ],
)

export const sessions = pgTable(
  'sessions',
  {
    sessionKey: integer('session_key').primaryKey().notNull(),
    meetingKey: integer('meeting_key').notNull(),
    sessionName: text('session_name'),
    sessionType: text('session_type'),
    dateStart: text('date_start'),
    dateEnd: text('date_end'),
    gmtOffset: text('gmt_offset'),
    loadedRunId: integer('loaded_run_id'),
  },
  (table) => [
    index('sessions_meeting').using('btree', table.meetingKey.asc().nullsLast().op('int4_ops')),
    foreignKey({
      columns: [table.meetingKey],
      foreignColumns: [meetings.meetingKey],
      name: 'sessions_meeting_key_fkey',
    }),
    foreignKey({
      columns: [table.loadedRunId],
      foreignColumns: [pipelineRuns.runId],
      name: 'sessions_loaded_run_id_fkey',
    }),
  ],
)

export const straightConfigurations = pgTable(
  'straight_configurations',
  {
    meetingKey: integer('meeting_key').primaryKey().notNull(),
    circuitLengthM: doublePrecision('circuit_length_m').notNull(),
    source: text().notNull(),
  },
  (table) => [
    foreignKey({
      columns: [table.meetingKey],
      foreignColumns: [meetings.meetingKey],
      name: 'straight_configurations_meeting_key_fkey',
    }),
    check(
      'straight_configurations_circuit_length_m_check',
      sql`circuit_length_m > (0)::double precision`,
    ),
    check('straight_configurations_source_check', sql`length(source) > 0`),
  ],
)

export const circuitPoints = pgTable(
  'circuit_points',
  {
    meetingKey: integer('meeting_key').notNull(),
    pointIndex: integer('point_index').notNull(),
    x: doublePrecision().notNull(),
    y: doublePrecision().notNull(),
  },
  (table) => [
    foreignKey({
      columns: [table.meetingKey],
      foreignColumns: [meetings.meetingKey],
      name: 'circuit_points_meeting_key_fkey',
    }),
    primaryKey({ columns: [table.pointIndex, table.meetingKey], name: 'circuit_points_pkey' }),
    check('circuit_points_point_index_check', sql`point_index >= 0`),
  ],
)

export const circuitCorners = pgTable(
  'circuit_corners',
  {
    meetingKey: integer('meeting_key').notNull(),
    cornerNumber: integer('corner_number').notNull(),
    x: doublePrecision().notNull(),
    y: doublePrecision().notNull(),
  },
  (table) => [
    foreignKey({
      columns: [table.meetingKey],
      foreignColumns: [meetings.meetingKey],
      name: 'circuit_corners_meeting_key_fkey',
    }),
    primaryKey({ columns: [table.meetingKey, table.cornerNumber], name: 'circuit_corners_pkey' }),
  ],
)

export const straightZones = pgTable(
  'straight_zones',
  {
    meetingKey: integer('meeting_key').notNull(),
    zoneCode: text('zone_code').notNull(),
    cornerNumber: integer('corner_number').notNull(),
    normalGripOffsetM: doublePrecision('normal_grip_offset_m'),
    lowGripOffsetM: doublePrecision('low_grip_offset_m'),
  },
  (table) => [
    foreignKey({
      columns: [table.meetingKey],
      foreignColumns: [straightConfigurations.meetingKey],
      name: 'straight_zones_meeting_key_fkey',
    }),
    primaryKey({ columns: [table.zoneCode, table.meetingKey], name: 'straight_zones_pkey' }),
  ],
)

export const location = pgTable(
  'location',
  {
    sessionKey: integer('session_key').notNull(),
    driverNumber: smallint('driver_number').notNull(),
    timestamp: timestamp({ withTimezone: true, mode: 'string' }).notNull(),
    x: real(),
    y: real(),
    z: real(),
  },
  (table) => [
    foreignKey({
      columns: [table.sessionKey, table.driverNumber],
      foreignColumns: [sessionDrivers.sessionKey, sessionDrivers.driverNumber],
      name: 'location_session_key_driver_number_fkey',
    }),
    primaryKey({
      columns: [table.timestamp, table.sessionKey, table.driverNumber],
      name: 'location_pkey',
    }),
  ],
)

export const straightCoordinates = pgTable(
  'straight_coordinates',
  {
    meetingKey: integer('meeting_key').notNull(),
    zoneCode: text('zone_code').notNull(),
    gripMode: text('grip_mode').notNull(),
    x: doublePrecision().notNull(),
    y: doublePrecision().notNull(),
    coordinateScale: doublePrecision('coordinate_scale').notNull(),
    estimated: integer().notNull(),
  },
  (table) => [
    foreignKey({
      columns: [table.meetingKey, table.zoneCode],
      foreignColumns: [straightZones.meetingKey, straightZones.zoneCode],
      name: 'straight_coordinates_meeting_key_zone_code_fkey',
    }),
    primaryKey({
      columns: [table.zoneCode, table.meetingKey, table.gripMode],
      name: 'straight_coordinates_pkey',
    }),
    check(
      'straight_coordinates_grip_mode_check',
      sql`grip_mode = ANY (ARRAY['normal'::text, 'low'::text])`,
    ),
    check(
      'straight_coordinates_coordinate_scale_check',
      sql`coordinate_scale > (0)::double precision`,
    ),
    check('straight_coordinates_estimated_check', sql`estimated = ANY (ARRAY[0, 1])`),
  ],
)

export const carData = pgTable(
  'car_data',
  {
    sessionKey: integer('session_key').notNull(),
    driverNumber: smallint('driver_number').notNull(),
    timestamp: timestamp({ withTimezone: true, mode: 'string' }).notNull(),
    rpm: real(),
    speed: real(),
    throttle: real(),
    brake: real(),
    nGear: smallint('n_gear'),
  },
  (table) => [
    foreignKey({
      columns: [table.sessionKey, table.driverNumber],
      foreignColumns: [sessionDrivers.sessionKey, sessionDrivers.driverNumber],
      name: 'car_data_session_key_driver_number_fkey',
    }),
    primaryKey({
      columns: [table.timestamp, table.sessionKey, table.driverNumber],
      name: 'car_data_pkey',
    }),
  ],
)

export const sessionDrivers = pgTable(
  'session_drivers',
  {
    sessionKey: integer('session_key').notNull(),
    driverNumber: smallint('driver_number').notNull(),
    fullName: text('full_name'),
    firstName: text('first_name'),
    lastName: text('last_name'),
    nameAcronym: text('name_acronym'),
    teamName: text('team_name'),
    teamColour: text('team_colour'),
    countryCode: text('country_code'),
    headshotUrl: text('headshot_url'),
  },
  (table) => [
    foreignKey({
      columns: [table.sessionKey],
      foreignColumns: [sessions.sessionKey],
      name: 'session_drivers_session_key_fkey',
    }),
    primaryKey({ columns: [table.sessionKey, table.driverNumber], name: 'session_drivers_pkey' }),
  ],
)

export const laps = pgTable(
  'laps',
  {
    sessionKey: integer('session_key').notNull(),
    driverNumber: smallint('driver_number').notNull(),
    lapNumber: smallint('lap_number').notNull(),
    dateStart: timestamp('date_start', { withTimezone: true, mode: 'string' }),
    lapDuration: real('lap_duration'),
    durationSector1: real('duration_sector_1'),
    durationSector2: real('duration_sector_2'),
    durationSector3: real('duration_sector_3'),
    i1Speed: smallint('i1_speed'),
    i2Speed: smallint('i2_speed'),
    stSpeed: smallint('st_speed'),
    isPitOutLap: boolean('is_pit_out_lap'),
  },
  (table) => [
    foreignKey({
      columns: [table.sessionKey, table.driverNumber],
      foreignColumns: [sessionDrivers.sessionKey, sessionDrivers.driverNumber],
      name: 'laps_session_key_driver_number_fkey',
    }),
    primaryKey({
      columns: [table.sessionKey, table.lapNumber, table.driverNumber],
      name: 'laps_pkey',
    }),
    check('laps_lap_number_check', sql`lap_number > 0`),
  ],
)
