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
  jsonb,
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

export const adminJobs = pgTable(
  'admin_jobs',
  {
    jobId: integer('job_id').primaryKey().generatedByDefaultAsIdentity({
      name: 'admin_jobs_job_id_seq',
      startWith: 1,
      increment: 1,
      minValue: 1,
      maxValue: 2147483647,
      cache: 1,
    }),
    meetingKey: integer('meeting_key').notNull(),
    jobType: text('job_type').$type<'ingest' | 'detect'>().notNull(),
    status: text().$type<'queued' | 'running' | 'complete' | 'failed'>().notNull(),
    sessionKeys: integer('session_keys')
      .array()
      .notNull()
      .default(sql`ARRAY[]::integer[]`),
    requestedByGithubId: text('requested_by_github_id').notNull(),
    progress: text(),
    result: jsonb('result').$type<Record<string, unknown> | null>(),
    error: text(),
    createdAt: timestamp('created_at', { withTimezone: true, mode: 'string' })
      .defaultNow()
      .notNull(),
    startedAt: timestamp('started_at', { withTimezone: true, mode: 'string' }),
    finishedAt: timestamp('finished_at', { withTimezone: true, mode: 'string' }),
    updatedAt: timestamp('updated_at', { withTimezone: true, mode: 'string' })
      .defaultNow()
      .notNull(),
  },
  (table) => [
    index('admin_jobs_status_created').using(
      'btree',
      table.status.asc().nullsLast(),
      table.createdAt.asc().nullsLast(),
    ),
    index('admin_jobs_meeting_created').using(
      'btree',
      table.meetingKey.asc().nullsLast().op('int4_ops'),
      table.createdAt.desc().nullsFirst(),
    ),
    foreignKey({
      columns: [table.meetingKey],
      foreignColumns: [meetings.meetingKey],
      name: 'admin_jobs_meeting_key_fkey',
    }),
    check('admin_jobs_job_type_check', sql`job_type = ANY (ARRAY['ingest'::text, 'detect'::text])`),
    check(
      'admin_jobs_status_check',
      sql`status = ANY (ARRAY['queued'::text, 'running'::text, 'complete'::text, 'failed'::text])`,
    ),
    check(
      'admin_jobs_target_check',
      sql`(job_type = 'ingest' AND cardinality(session_keys) = 0) OR (job_type = 'detect' AND cardinality(session_keys) > 0)`,
    ),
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

export const powerUnitConfigurations = pgTable(
  'power_unit_configurations',
  {
    meetingKey: integer('meeting_key').primaryKey().notNull(),
    maxRechargeRaceMj: real('max_recharge_race_mj'),
    maxRechargeOvertakeMj: real('max_recharge_overtake_mj'),
    maxRechargeQualiMj: real('max_recharge_quali_mj'),
    maxRechargePracticeMj: real('max_recharge_practice_mj'),
    powerLimitedDistanceM: doublePrecision('power_limited_distance_m'),
    maxPowerReductionKwS: real('max_power_reduction_kw_s'),
    overtakeDetectionGapS: real('overtake_detection_gap_s'),
    overtakeDetectionM: doublePrecision('overtake_detection_m'),
    overtakeActivationM: doublePrecision('overtake_activation_m'),
    source: text().notNull(),
  },
  (table) => [
    foreignKey({
      columns: [table.meetingKey],
      foreignColumns: [meetings.meetingKey],
      name: 'power_unit_configurations_meeting_key_fkey',
    }),
    check('power_unit_configurations_source_check', sql`length(source) > 0`),
  ],
)

export const powerUnitWindows = pgTable(
  'power_unit_windows',
  {
    meetingKey: integer('meeting_key').notNull(),
    ruleCode: text('rule_code').notNull(),
    windowIndex: smallint('window_index').notNull(),
    sectorLabel: text('sector_label'),
    startM: doublePrecision('start_m').notNull(),
    endM: doublePrecision('end_m').notNull(),
    valueLimit: real('value_limit'),
    qualifyingOnly: boolean('qualifying_only').default(false).notNull(),
  },
  (table) => [
    foreignKey({
      columns: [table.meetingKey],
      foreignColumns: [powerUnitConfigurations.meetingKey],
      name: 'power_unit_windows_meeting_key_fkey',
    }),
    primaryKey({
      columns: [table.meetingKey, table.ruleCode, table.windowIndex],
      name: 'power_unit_windows_pkey',
    }),
    check('power_unit_windows_rule_code_check', sql`length(rule_code) > 0`),
    check('power_unit_windows_window_index_check', sql`window_index >= 0`),
    check('power_unit_windows_start_m_check', sql`start_m >= (0)::double precision`),
    check('power_unit_windows_end_m_check', sql`end_m > start_m`),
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

export const weather = pgTable(
  'weather',
  {
    sessionKey: integer('session_key').notNull(),
    timestamp: timestamp({ withTimezone: true, mode: 'string' }).notNull(),
    airTemperature: real('air_temperature'),
    trackTemperature: real('track_temperature'),
    pressure: real(),
    humidity: real(),
    windSpeed: real('wind_speed'),
    windDirection: smallint('wind_direction'),
    rainfall: smallint(),
  },
  (table) => [
    foreignKey({
      columns: [table.sessionKey],
      foreignColumns: [sessions.sessionKey],
      name: 'weather_session_key_fkey',
    }),
    primaryKey({
      columns: [table.sessionKey, table.timestamp],
      name: 'weather_pkey',
    }),
  ],
)

export const raceControl = pgTable(
  'race_control',
  {
    sessionKey: integer('session_key').notNull(),
    eventIndex: integer('event_index').notNull(),
    timestamp: timestamp({ withTimezone: true, mode: 'string' }).notNull(),
    category: text(),
    flag: text(),
    scope: text(),
    sector: smallint(),
    driverNumber: smallint('driver_number'),
    lapNumber: smallint('lap_number'),
    message: text(),
    qualifyingPhase: smallint('qualifying_phase'),
  },
  (table) => [
    index('race_control_session_time').using(
      'btree',
      table.sessionKey.asc().nullsLast().op('int4_ops'),
      table.timestamp.asc().nullsLast(),
    ),
    foreignKey({
      columns: [table.sessionKey],
      foreignColumns: [sessions.sessionKey],
      name: 'race_control_session_key_fkey',
    }),
    primaryKey({
      columns: [table.sessionKey, table.eventIndex],
      name: 'race_control_pkey',
    }),
    check('race_control_event_index_check', sql`event_index >= 0`),
  ],
)

export const intervals = pgTable(
  'intervals',
  {
    sessionKey: integer('session_key').notNull(),
    driverNumber: smallint('driver_number').notNull(),
    timestamp: timestamp({ withTimezone: true, mode: 'string' }).notNull(),
    gapToLeaderS: real('gap_to_leader_s'),
    gapToLeaderLaps: smallint('gap_to_leader_laps'),
    intervalS: real('interval_s'),
    intervalLaps: smallint('interval_laps'),
  },
  (table) => [
    foreignKey({
      columns: [table.sessionKey, table.driverNumber],
      foreignColumns: [sessionDrivers.sessionKey, sessionDrivers.driverNumber],
      name: 'intervals_session_key_driver_number_fkey',
    }),
    primaryKey({
      columns: [table.sessionKey, table.driverNumber, table.timestamp],
      name: 'intervals_pkey',
    }),
  ],
)

export const stints = pgTable(
  'stints',
  {
    sessionKey: integer('session_key').notNull(),
    driverNumber: smallint('driver_number').notNull(),
    stintNumber: smallint('stint_number').notNull(),
    lapStart: smallint('lap_start'),
    lapEnd: smallint('lap_end'),
    compound: text(),
    tyreAgeAtStart: smallint('tyre_age_at_start'),
  },
  (table) => [
    foreignKey({
      columns: [table.sessionKey, table.driverNumber],
      foreignColumns: [sessionDrivers.sessionKey, sessionDrivers.driverNumber],
      name: 'stints_session_key_driver_number_fkey',
    }),
    primaryKey({
      columns: [table.sessionKey, table.driverNumber, table.stintNumber],
      name: 'stints_pkey',
    }),
    check('stints_stint_number_check', sql`stint_number > 0`),
  ],
)

export const aeroDetections = pgTable(
  'aero_detections',
  {
    sessionKey: integer('session_key').notNull(),
    mode: text().notNull(),
    driverNumber: smallint('driver_number').notNull(),
    timestamp: timestamp({ withTimezone: true, mode: 'string' }).notNull(),
    lapNumber: smallint('lap_number'),
    sLap: real('s_lap'),
    zone: text(),
    state: text().notNull(),
    maskReason: text('mask_reason'),
    flag: text().notNull(),
    residual: real(),
    zScore: real('z_score'),
    cusum: real(),
  },
  (table) => [
    index('aero_detections_session_mode_lap').using(
      'btree',
      table.sessionKey.asc().nullsLast().op('int4_ops'),
      table.mode.asc().nullsLast(),
      table.driverNumber.asc().nullsLast(),
      table.lapNumber.asc().nullsLast(),
      table.timestamp.asc().nullsLast(),
    ),
    foreignKey({
      columns: [table.sessionKey, table.driverNumber],
      foreignColumns: [sessionDrivers.sessionKey, sessionDrivers.driverNumber],
      name: 'aero_detections_session_key_driver_number_fkey',
    }),
    primaryKey({
      columns: [table.sessionKey, table.mode, table.driverNumber, table.timestamp],
      name: 'aero_detections_pkey',
    }),
    check(
      'aero_detections_mode_check',
      sql`mode = ANY (ARRAY['UNCONSTRAINED'::text, 'ZONE_CONSTRAINED'::text])`,
    ),
    check(
      'aero_detections_state_check',
      sql`state = ANY (ARRAY['Z_CONFIRMED'::text, 'X_CONFIRMED'::text, 'UNKNOWN'::text])`,
    ),
  ],
)
