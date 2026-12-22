import { asc, desc, eq, inArray, sql } from 'drizzle-orm'
import { defineEventHandler } from 'nuxt/server'
import { db, schema } from '../../db'
import { requireAdmin } from '../../utils/admin-auth'

export default defineEventHandler(async (event) => {
  await requireAdmin(event)

  const [meetings, sessionRows, pipelineRuns] = await Promise.all([
    db
      .select({
        meetingKey: schema.meetings.meetingKey,
        meetingName: schema.meetings.meetingName,
        year: schema.meetings.year,
        countryName: schema.meetings.countryName,
      })
      .from(schema.meetings)
      .orderBy(desc(schema.meetings.year), asc(schema.meetings.meetingKey)),
    db
      .select({
        sessionKey: schema.sessions.sessionKey,
        meetingKey: schema.sessions.meetingKey,
        meetingName: schema.meetings.meetingName,
        year: schema.meetings.year,
        sessionName: schema.sessions.sessionName,
        loadedRunId: schema.sessions.loadedRunId,
      })
      .from(schema.sessions)
      .innerJoin(schema.meetings, eq(schema.sessions.meetingKey, schema.meetings.meetingKey))
      .orderBy(desc(schema.meetings.year), asc(schema.meetings.meetingKey), asc(schema.sessions.sessionKey)),
    db
      .select({
        runId: schema.pipelineRuns.runId,
        meetingKey: schema.pipelineRuns.meetingKey,
        meetingName: schema.meetings.meetingName,
        status: schema.pipelineRuns.status,
        startedAt: schema.pipelineRuns.startedAt,
        finishedAt: schema.pipelineRuns.finishedAt,
        inputCount: schema.pipelineRuns.inputCount,
        outputCount: schema.pipelineRuns.outputCount,
        quarantinedCount: schema.pipelineRuns.quarantinedCount,
      })
      .from(schema.pipelineRuns)
      .innerJoin(schema.meetings, eq(schema.pipelineRuns.meetingKey, schema.meetings.meetingKey))
      .orderBy(desc(schema.pipelineRuns.startedAt))
      .limit(20),
  ])

  const sessionKeys = sessionRows.map((row) => row.sessionKey)
  const [driverCounts, detectionCounts] = sessionKeys.length
    ? await Promise.all([
        db
          .select({
            sessionKey: schema.sessionDrivers.sessionKey,
            count: sql<number>`count(*)::int`,
          })
          .from(schema.sessionDrivers)
          .where(inArray(schema.sessionDrivers.sessionKey, sessionKeys))
          .groupBy(schema.sessionDrivers.sessionKey),
        db
          .select({
            sessionKey: schema.aeroDetections.sessionKey,
            mode: schema.aeroDetections.mode,
            count: sql<number>`count(*)::int`,
          })
          .from(schema.aeroDetections)
          .where(inArray(schema.aeroDetections.sessionKey, sessionKeys))
          .groupBy(schema.aeroDetections.sessionKey, schema.aeroDetections.mode),
      ])
    : [[], []]

  const driversBySession = new Map(driverCounts.map((row) => [row.sessionKey, row.count]))
  const detectionsBySession = new Map<number, Record<string, number>>()
  for (const row of detectionCounts) {
    const counts = detectionsBySession.get(row.sessionKey) ?? {}
    counts[row.mode] = row.count
    detectionsBySession.set(row.sessionKey, counts)
  }

  return {
    meetings,
    sessions: sessionRows.map((row) => ({
      ...row,
      telemetryLoaded: row.loadedRunId != null,
      driverCount: driversBySession.get(row.sessionKey) ?? 0,
      detectionCounts: detectionsBySession.get(row.sessionKey) ?? {},
    })),
    pipelineRuns,
  }
})
