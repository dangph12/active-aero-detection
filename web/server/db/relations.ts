import { relations } from 'drizzle-orm/relations'
import {
  meetings,
  pipelineRuns,
  sessions,
  straightConfigurations,
  circuitPoints,
  circuitCorners,
  straightZones,
  sessionDrivers,
  location,
  straightCoordinates,
  carData,
  laps,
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
