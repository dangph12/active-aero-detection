import { asc, eq, inArray, sql } from 'drizzle-orm'
import { createError, defineEventHandler } from 'nuxt/server'
import { db, schema } from '../db'

export default defineEventHandler(async () => {
  try {
    const detectedRows = await db
      .selectDistinct({ sessionKey: schema.aeroDetections.sessionKey })
      .from(schema.aeroDetections)

    const sessionKeys = detectedRows.map((r) => r.sessionKey)
    if (sessionKeys.length === 0) {
      return { sessions: [], defaultSessionKey: null }
    }

    const sessionRows = await db
      .select({
        sessionKey: schema.sessions.sessionKey,
        sessionName: schema.sessions.sessionName,
        meetingKey: schema.meetings.meetingKey,
        meetingName: schema.meetings.meetingName,
        circuitName: schema.meetings.circuitName,
        countryName: schema.meetings.countryName,
        year: schema.meetings.year,
      })
      .from(schema.sessions)
      .innerJoin(schema.meetings, eq(schema.sessions.meetingKey, schema.meetings.meetingKey))
      .where(inArray(schema.sessions.sessionKey, sessionKeys))
      .orderBy(asc(schema.meetings.meetingKey), asc(schema.sessions.sessionKey))

    const driverRows = await db
      .select({
        sessionKey: schema.sessionDrivers.sessionKey,
        driverNumber: schema.sessionDrivers.driverNumber,
        nameAcronym: schema.sessionDrivers.nameAcronym,
        fullName: schema.sessionDrivers.fullName,
        teamName: schema.sessionDrivers.teamName,
        teamColour: schema.sessionDrivers.teamColour,
      })
      .from(schema.sessionDrivers)
      .where(inArray(schema.sessionDrivers.sessionKey, sessionKeys))
      .orderBy(asc(schema.sessionDrivers.driverNumber))

    const lapSummaryRows = await db
      .select({
        sessionKey: schema.aeroDetections.sessionKey,
        minLap: sql<number>`MIN(${schema.aeroDetections.lapNumber})::int`,
        maxLap: sql<number>`MAX(${schema.aeroDetections.lapNumber})::int`,
      })
      .from(schema.aeroDetections)
      .where(inArray(schema.aeroDetections.sessionKey, sessionKeys))
      .groupBy(schema.aeroDetections.sessionKey)

    const driversBySession = new Map<number, typeof driverRows>()
    for (const d of driverRows) {
      const list = driversBySession.get(d.sessionKey) ?? []
      list.push(d)
      driversBySession.set(d.sessionKey, list)
    }

    const lapRangeBySession = new Map<number, { minLap: number; maxLap: number }>()
    for (const row of lapSummaryRows) {
      if (row.minLap != null && row.maxLap != null) {
        lapRangeBySession.set(row.sessionKey, { minLap: row.minLap, maxLap: row.maxLap })
      }
    }

    const sessions = sessionRows.map((s) => {
      const drivers = driversBySession.get(s.sessionKey) ?? []
      const range = lapRangeBySession.get(s.sessionKey) ?? { minLap: 1, maxLap: 1 }
      const defaultLap =
        s.meetingKey === 1293
          ? Math.min(range.maxLap, Math.max(range.minLap, 20))
          : Math.min(range.maxLap, Math.max(range.minLap, 15))
      const preferredDriver =
        drivers.find(
          (d) => d.nameAcronym === 'LEC' || d.nameAcronym === 'NOR' || d.nameAcronym === 'VER',
        ) ?? drivers[0]
      return {
        ...s,
        minLap: range.minLap,
        maxLap: range.maxLap,
        defaultLapNumber: defaultLap,
        defaultDriverNumber: preferredDriver?.driverNumber ?? 1,
        drivers,
      }
    })

    const monza = sessions.find((s) => s.meetingKey === 1293)
    return {
      sessions,
      defaultSessionKey: monza?.sessionKey ?? sessions[0]?.sessionKey ?? null,
    }
  } catch {
    throw createError({
      statusCode: 503,
      statusMessage: 'Service Unavailable',
      data: { error: 'Database unavailable' },
    })
  }
})
