import { relations } from 'drizzle-orm/relations'
import {
  meetings,
  pipelineRuns,
  sessions,
  straightConfigurations,
  powerUnitConfigurations,
  powerUnitWindows,
  circuitPoints,
  circuitCorners,
  straightZones,
  sessionDrivers,
  location,
  straightCoordinates,
  carData,
  laps,
  weather,
  raceControl,
  intervals,
  stints,
} from './schema'

export const pipelineRunsRelations = relations(pipelineRuns, ({ one, many }) => ({
  meeting: one(meetings, {
    fields: [pipelineRuns.meetingKey],
    references: [meetings.meetingKey],
  }),
  sessions: many(sessions),
}))

export const meetingsRelations = relations(meetings, ({ many }) => ({
  pipelineRuns: many(pipelineRuns),
  sessions: many(sessions),
  straightConfigurations: many(straightConfigurations),
  powerUnitConfigurations: many(powerUnitConfigurations),
  circuitPoints: many(circuitPoints),
  circuitCorners: many(circuitCorners),
}))

export const sessionsRelations = relations(sessions, ({ one, many }) => ({
  meeting: one(meetings, {
    fields: [sessions.meetingKey],
    references: [meetings.meetingKey],
  }),
  pipelineRun: one(pipelineRuns, {
    fields: [sessions.loadedRunId],
    references: [pipelineRuns.runId],
  }),
  sessionDrivers: many(sessionDrivers),
  weather: many(weather),
  raceControl: many(raceControl),
}))

export const straightConfigurationsRelations = relations(
  straightConfigurations,
  ({ one, many }) => ({
    meeting: one(meetings, {
      fields: [straightConfigurations.meetingKey],
      references: [meetings.meetingKey],
    }),
    straightZones: many(straightZones),
  }),
)

export const circuitPointsRelations = relations(circuitPoints, ({ one }) => ({
  meeting: one(meetings, {
    fields: [circuitPoints.meetingKey],
    references: [meetings.meetingKey],
  }),
}))

export const circuitCornersRelations = relations(circuitCorners, ({ one }) => ({
  meeting: one(meetings, {
    fields: [circuitCorners.meetingKey],
    references: [meetings.meetingKey],
  }),
}))

export const straightZonesRelations = relations(straightZones, ({ one, many }) => ({
  straightConfiguration: one(straightConfigurations, {
    fields: [straightZones.meetingKey],
    references: [straightConfigurations.meetingKey],
  }),
  straightCoordinates: many(straightCoordinates),
}))

export const locationRelations = relations(location, ({ one }) => ({
  sessionDriver: one(sessionDrivers, {
    fields: [location.sessionKey],
    references: [sessionDrivers.sessionKey],
  }),
}))

export const sessionDriversRelations = relations(sessionDrivers, ({ one, many }) => ({
  locations: many(location),
  carData: many(carData),
  session: one(sessions, {
    fields: [sessionDrivers.sessionKey],
    references: [sessions.sessionKey],
  }),
  laps: many(laps),
  intervals: many(intervals),
  stints: many(stints),
}))

export const straightCoordinatesRelations = relations(straightCoordinates, ({ one }) => ({
  straightZone: one(straightZones, {
    fields: [straightCoordinates.meetingKey],
    references: [straightZones.meetingKey],
  }),
}))

export const carDataRelations = relations(carData, ({ one }) => ({
  sessionDriver: one(sessionDrivers, {
    fields: [carData.sessionKey],
    references: [sessionDrivers.sessionKey],
  }),
}))

export const lapsRelations = relations(laps, ({ one }) => ({
  sessionDriver: one(sessionDrivers, {
    fields: [laps.sessionKey],
    references: [sessionDrivers.sessionKey],
  }),
}))

export const weatherRelations = relations(weather, ({ one }) => ({
  session: one(sessions, {
    fields: [weather.sessionKey],
    references: [sessions.sessionKey],
  }),
}))

export const raceControlRelations = relations(raceControl, ({ one }) => ({
  session: one(sessions, {
    fields: [raceControl.sessionKey],
    references: [sessions.sessionKey],
  }),
}))

export const intervalsRelations = relations(intervals, ({ one }) => ({
  sessionDriver: one(sessionDrivers, {
    fields: [intervals.sessionKey],
    references: [sessionDrivers.sessionKey],
  }),
}))

export const stintsRelations = relations(stints, ({ one }) => ({
  sessionDriver: one(sessionDrivers, {
    fields: [stints.sessionKey],
    references: [sessionDrivers.sessionKey],
  }),
}))

export const powerUnitConfigurationsRelations = relations(
  powerUnitConfigurations,
  ({ one, many }) => ({
    meeting: one(meetings, {
      fields: [powerUnitConfigurations.meetingKey],
      references: [meetings.meetingKey],
    }),
    powerUnitWindows: many(powerUnitWindows),
  }),
)

export const powerUnitWindowsRelations = relations(powerUnitWindows, ({ one }) => ({
  powerUnitConfiguration: one(powerUnitConfigurations, {
    fields: [powerUnitWindows.meetingKey],
    references: [powerUnitConfigurations.meetingKey],
  }),
}))
