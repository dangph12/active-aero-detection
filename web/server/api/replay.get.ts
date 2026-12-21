import { and, asc, desc, eq, gte, lte, ne } from 'drizzle-orm'
import { createError, defineEventHandler, getQuery } from 'nuxt/server'
import { z } from 'zod'
import { db, schema } from '../db'

const querySchema = z.object({
  sessionKey: z.coerce.number().int().positive(),
  driverNumber: z.coerce.number().int().positive(),
  lapNumber: z.coerce.number().int().positive(),
  mode: z.enum(['ZONE_CONSTRAINED', 'UNCONSTRAINED']).default('ZONE_CONSTRAINED'),
  atTimestampMs: z.coerce.number().finite().optional(),
})

interface TimedPoint {
  t: number
  x: number
  y: number
}

function segmentSpeed(a: TimedPoint, b: TimedPoint): number {
  const dt = b.t - a.t
  return dt > 0.05 ? Math.hypot(b.x - a.x, b.y - a.y) / dt : 0
}

function trimBeforeTeleport(smooth: TimedPoint[], pt: TimedPoint): void {
  const prev = smooth[smooth.length - 1]
  if (!prev || segmentSpeed(prev, pt) <= 1600) return
  while (
    smooth.length >= 2 &&
    pt.t - smooth[smooth.length - 1]!.t <= 4.5 &&
    segmentSpeed(smooth[smooth.length - 1]!, pt) > 1050
  ) {
    smooth.pop()
  }
}

function dedupeStaleGps(points: TimedPoint[], maxFreezeS = 4.5): TimedPoint[] {
  if (points.length <= 2) return points
  const out: TimedPoint[] = []
  let i = 0
  while (i < points.length) {
    const start = points[i]!
    let j = i + 1
    while (j < points.length) {
      const dt = points[j]!.t - start.t
      const dist = Math.hypot(points[j]!.x - start.x, points[j]!.y - start.y)
      if (dt <= maxFreezeS && (dist <= 60 || (dt > 0.3 && dist / dt < 80))) {
        j += 1
      } else {
        break
      }
    }
    const runLen = j - i
    const runDur = points[j - 1]!.t - start.t
    const resumed = j < points.length
    if (runLen > 1 && resumed && runDur <= maxFreezeS) {
      out.push(start)
    } else {
      for (let k = i; k < j; k++) out.push(points[k]!)
    }
    i = j
  }
  const smooth: TimedPoint[] = []
  for (const pt of out) {
    trimBeforeTeleport(smooth, pt)
    smooth.push(pt)
  }
  return smooth
}

function smoothTrajectory(points: TimedPoint[], sigmaS = 0.32): TimedPoint[] {
  if (points.length <= 2) return points
  const radiusS = sigmaS * 2.2
  const invTwoVar = 1 / (2 * sigmaS * sigmaS)
  return points.map((pt, i) => {
    let sumW = 1
    let sumX = pt.x
    let sumY = pt.y
    for (let j = i - 1; j >= 0; j--) {
      const dt = pt.t - points[j]!.t
      if (dt > radiusS || points[j + 1]!.t - points[j]!.t > 1.5) break
      const w = Math.exp(-dt * dt * invTwoVar)
      sumW += w
      sumX += w * points[j]!.x
      sumY += w * points[j]!.y
    }
    for (let j = i + 1; j < points.length; j++) {
      const dt = points[j]!.t - pt.t
      if (dt > radiusS || points[j]!.t - points[j - 1]!.t > 1.5) break
      const w = Math.exp(-dt * dt * invTwoVar)
      sumW += w
      sumX += w * points[j]!.x
      sumY += w * points[j]!.y
    }
    return { t: pt.t, x: Math.round(sumX / sumW), y: Math.round(sumY / sumW) }
  })
}

function interpLocation(points: TimedPoint[], t: number): { x: number; y: number } | null {
  if (points.length === 0) return null
  if (t <= points[0]!.t) return { x: points[0]!.x, y: points[0]!.y }
  const last = points[points.length - 1]!
  if (t >= last.t) return { x: last.x, y: last.y }

  let lo = 0
  let hi = points.length - 1
  while (hi - lo > 1) {
    const mid = (lo + hi) >> 1
    if (points[mid]!.t <= t) lo = mid
    else hi = mid
  }
  const a = points[lo]!
  const b = points[hi]!
  const dt = b.t - a.t
  if (dt <= 1e-6) return { x: a.x, y: a.y }
  const alpha = (t - a.t) / dt
  return {
    x: a.x + (b.x - a.x) * alpha,
    y: a.y + (b.y - a.y) * alpha,
  }
}

function latestValueBefore<T extends { t: number }>(
  items: T[],
  t: number,
  maxAgeS: number,
): T | null {
  if (items.length === 0 || t < items[0]!.t) return null
  let lo = 0
  let hi = items.length - 1
  while (lo < hi) {
    const mid = (lo + hi + 1) >> 1
    if (items[mid]!.t <= t) lo = mid
    else hi = mid - 1
  }
  const item = items[lo]!
  return t - item.t <= maxAgeS ? item : null
}

function extractZonePolylines(
  samples: Array<{
    t: number
    zone: string | null
    maskReason: string | null
    x: number | null
    y: number | null
  }>,
): Array<{ code: string; segments: Array<Array<[number, number]>> }> {
  const byZone = new Map<string, Array<Array<[number, number]>>>()
  let prevZone: string | null = null
  let prevT = -Infinity
  let prevPt: [number, number] | null = null

  for (const s of samples) {
    if (!s.zone || s.maskReason === 'PIT_LANE' || s.x == null || s.y == null) {
      prevZone = null
      prevPt = null
      continue
    }
    const pt: [number, number] = [Math.round(s.x), Math.round(s.y)]
    const segments = byZone.get(s.zone) ?? []
    const jump = prevPt != null ? Math.hypot(pt[0] - prevPt[0], pt[1] - prevPt[1]) : Infinity
    const contiguous = s.zone === prevZone && s.t - prevT <= 1.5 && jump <= 1200
    if (contiguous && segments.length > 0) {
      segments[segments.length - 1]!.push(pt)
    } else {
      segments.push([pt])
    }
    byZone.set(s.zone, segments)
    prevZone = s.zone
    prevT = s.t
    prevPt = pt
  }

  return Array.from(byZone.entries())
    .sort(([a], [b]) => a.localeCompare(b))
    .map(([code, rawSegments]) => {
      const segments = rawSegments.filter((seg) => seg.length >= 2)
      if (segments.length === 2) {
        const firstStart = segments[0]![0]!
        const lastEnd = segments[1]![segments[1]!.length - 1]!
        if (Math.hypot(lastEnd[0] - firstStart[0], lastEnd[1] - firstStart[1]) <= 1500) {
          return { code, segments: [[...segments[1]!, ...segments[0]!]] }
        }
      }
      return { code, segments }
    })
    .filter((z) => z.segments.length > 0)
}

export default defineEventHandler(async (event) => {
  const parsed = querySchema.safeParse(getQuery(event))
  if (!parsed.success) {
    throw createError({
      statusCode: 400,
      statusMessage: 'Invalid replay query parameters',
      data: parsed.error.flatten(),
    })
  }
  const { sessionKey, driverNumber, mode, atTimestampMs } = parsed.data
  let lapNumber = parsed.data.lapNumber

  if (atTimestampMs != null) {
    const targetIso = new Date(atTimestampMs).toISOString()
    const [matched] = await db
      .select({ lapNumber: schema.aeroDetections.lapNumber })
      .from(schema.aeroDetections)
      .where(
        and(
          eq(schema.aeroDetections.sessionKey, sessionKey),
          eq(schema.aeroDetections.mode, mode),
          eq(schema.aeroDetections.driverNumber, driverNumber),
          lte(schema.aeroDetections.timestamp, targetIso),
        ),
      )
      .orderBy(desc(schema.aeroDetections.timestamp))
      .limit(1)
    if (matched?.lapNumber != null) {
      lapNumber = matched.lapNumber
    }
  }

  const [sessionRow] = await db
    .select({
      sessionKey: schema.sessions.sessionKey,
      sessionName: schema.sessions.sessionName,
      meetingKey: schema.meetings.meetingKey,
      meetingName: schema.meetings.meetingName,
      circuitName: schema.meetings.circuitName,
      year: schema.meetings.year,
    })
    .from(schema.sessions)
    .innerJoin(schema.meetings, eq(schema.sessions.meetingKey, schema.meetings.meetingKey))
    .where(eq(schema.sessions.sessionKey, sessionKey))
    .limit(1)

  if (!sessionRow) {
    throw createError({ statusCode: 404, statusMessage: 'Session not found' })
  }

  const [straightCfg] = await db
    .select({ circuitLengthM: schema.straightConfigurations.circuitLengthM })
    .from(schema.straightConfigurations)
    .where(eq(schema.straightConfigurations.meetingKey, sessionRow.meetingKey))
    .limit(1)

  const [circuitPts, drivers, detRows] = await Promise.all([
    db
      .select({ x: schema.circuitPoints.x, y: schema.circuitPoints.y })
      .from(schema.circuitPoints)
      .where(eq(schema.circuitPoints.meetingKey, sessionRow.meetingKey))
      .orderBy(asc(schema.circuitPoints.pointIndex)),
    db
      .select({
        driverNumber: schema.sessionDrivers.driverNumber,
        nameAcronym: schema.sessionDrivers.nameAcronym,
        fullName: schema.sessionDrivers.fullName,
        teamName: schema.sessionDrivers.teamName,
        teamColour: schema.sessionDrivers.teamColour,
      })
      .from(schema.sessionDrivers)
      .where(eq(schema.sessionDrivers.sessionKey, sessionKey))
      .orderBy(asc(schema.sessionDrivers.driverNumber)),
    db
      .select()
      .from(schema.aeroDetections)
      .where(
        and(
          eq(schema.aeroDetections.sessionKey, sessionKey),
          eq(schema.aeroDetections.mode, mode),
          eq(schema.aeroDetections.driverNumber, driverNumber),
          eq(schema.aeroDetections.lapNumber, lapNumber),
        ),
      )
      .orderBy(asc(schema.aeroDetections.timestamp)),
  ])

  if (detRows.length === 0) {
    throw createError({
      statusCode: 404,
      statusMessage: 'No detection data for this driver and lap',
    })
  }

  const tStartMs = Date.parse(detRows[0]!.timestamp)
  const tEndMs = Date.parse(detRows[detRows.length - 1]!.timestamp)
  const padStartIso = new Date(tStartMs - 1500).toISOString()
  const padEndIso = new Date(tEndMs + 1500).toISOString()

  const [carRows, focusLocRows, intervalRows, trafficLocRows] = await Promise.all([
    db
      .select()
      .from(schema.carData)
      .where(
        and(
          eq(schema.carData.sessionKey, sessionKey),
          eq(schema.carData.driverNumber, driverNumber),
          gte(schema.carData.timestamp, padStartIso),
          lte(schema.carData.timestamp, padEndIso),
        ),
      )
      .orderBy(asc(schema.carData.timestamp)),
    db
      .select({
        timestamp: schema.location.timestamp,
        x: schema.location.x,
        y: schema.location.y,
      })
      .from(schema.location)
      .where(
        and(
          eq(schema.location.sessionKey, sessionKey),
          eq(schema.location.driverNumber, driverNumber),
          gte(schema.location.timestamp, padStartIso),
          lte(schema.location.timestamp, padEndIso),
        ),
      )
      .orderBy(asc(schema.location.timestamp)),
    db
      .select({
        driverNumber: schema.intervals.driverNumber,
        timestamp: schema.intervals.timestamp,
        gapToLeaderS: schema.intervals.gapToLeaderS,
        gapToLeaderLaps: schema.intervals.gapToLeaderLaps,
        intervalS: schema.intervals.intervalS,
        intervalLaps: schema.intervals.intervalLaps,
      })
      .from(schema.intervals)
      .where(
        and(
          eq(schema.intervals.sessionKey, sessionKey),
          gte(schema.intervals.timestamp, new Date(tStartMs - 15_000).toISOString()),
          lte(schema.intervals.timestamp, padEndIso),
        ),
      )
      .orderBy(asc(schema.intervals.driverNumber), asc(schema.intervals.timestamp)),
    db
      .select({
        driverNumber: schema.location.driverNumber,
        timestamp: schema.location.timestamp,
        x: schema.location.x,
        y: schema.location.y,
      })
      .from(schema.location)
      .where(
        and(
          eq(schema.location.sessionKey, sessionKey),
          ne(schema.location.driverNumber, driverNumber),
          gte(schema.location.timestamp, padStartIso),
          lte(schema.location.timestamp, padEndIso),
        ),
      )
      .orderBy(asc(schema.location.driverNumber), asc(schema.location.timestamp)),
  ])

  const carByTs = new Map<string, (typeof carRows)[number]>()
  for (const c of carRows) {
    carByTs.set(c.timestamp, c)
  }

  const focusLocPts = smoothTrajectory(
    dedupeStaleGps(
      focusLocRows
        .filter((p) => p.x != null && p.y != null)
        .map((p) => ({ t: (Date.parse(p.timestamp) - tStartMs) / 1000, x: p.x!, y: p.y! })),
    ),
  )

  const timedIntervals = intervalRows
    .filter((i) => i.driverNumber === driverNumber && i.intervalS != null)
    .map((i) => ({ t: (Date.parse(i.timestamp) - tStartMs) / 1000, intervalS: i.intervalS! }))

  const leaderboardMap = new Map<
    number,
    Array<[number, number | null, number | null, number | null, number | null]>
  >()
  for (const row of intervalRows) {
    const tRel = Number(((Date.parse(row.timestamp) - tStartMs) / 1000).toFixed(2))
    const list = leaderboardMap.get(row.driverNumber) ?? []
    list.push([
      tRel,
      row.gapToLeaderS != null ? Number(row.gapToLeaderS.toFixed(2)) : null,
      row.gapToLeaderLaps ?? null,
      row.intervalS != null ? Number(row.intervalS.toFixed(2)) : null,
      row.intervalLaps ?? null,
    ])
    leaderboardMap.set(row.driverNumber, list)
  }

  const samples = detRows.map((d) => {
    const tRel = (Date.parse(d.timestamp) - tStartMs) / 1000
    const car = carByTs.get(d.timestamp)
    const loc = interpLocation(focusLocPts, tRel)
    const iv = latestValueBefore(timedIntervals, tRel, 8.0)
    return {
      t: Number(tRel.toFixed(3)),
      x: loc ? Math.round(loc.x) : null,
      y: loc ? Math.round(loc.y) : null,
      speed: car?.speed ?? null,
      throttle: car?.throttle ?? null,
      brake: car?.brake ?? null,
      nGear: car?.nGear ?? null,
      sLap: d.sLap != null ? Number(d.sLap.toFixed(1)) : null,
      zone: d.zone,
      state: d.state,
      maskReason: d.maskReason,
      flag: d.flag,
      residual: d.residual != null ? Number(d.residual.toFixed(3)) : null,
      zScore: d.zScore != null ? Number(d.zScore.toFixed(2)) : null,
      cusum: d.cusum != null ? Number(d.cusum.toFixed(2)) : 0,
      intervalS: iv ? Number(iv.intervalS.toFixed(2)) : null,
    }
  })

  const rawTraffic = new Map<number, TimedPoint[]>()
  for (const row of trafficLocRows) {
    if (row.x == null || row.y == null) continue
    const tRel = (Date.parse(row.timestamp) - tStartMs) / 1000
    const list = rawTraffic.get(row.driverNumber) ?? []
    list.push({ t: tRel, x: Math.round(row.x), y: Math.round(row.y) })
    rawTraffic.set(row.driverNumber, list)
  }
  const trafficMap = new Map<number, Array<[number, number, number]>>()
  for (const [drv, pts] of rawTraffic) {
    const clean = smoothTrajectory(dedupeStaleGps(pts))
    const sampled: Array<[number, number, number]> = clean.map((p) => [
      Number(p.t.toFixed(2)),
      p.x,
      p.y,
    ])
    if (sampled.length > 0) trafficMap.set(drv, sampled)
  }

  const focusDriver = drivers.find((d) => d.driverNumber === driverNumber) ?? null
  const xCount = samples.filter((s) => s.state === 'X_CONFIRMED').length
  const zCount = samples.filter((s) => s.state === 'Z_CONFIRMED').length
  const unknownCount = samples.length - xCount - zCount

  return {
    session: sessionRow,
    mode,
    lapNumber,
    tStartMs,
    tEndMs,
    durationS: Number(((tEndMs - tStartMs) / 1000).toFixed(2)),
    focusDriver,
    drivers,
    summary: {
      totalSamples: samples.length,
      xPct: Number(((100 * xCount) / samples.length).toFixed(1)),
      zPct: Number(((100 * zCount) / samples.length).toFixed(1)),
      unknownPct: Number(((100 * unknownCount) / samples.length).toFixed(1)),
    },
    track: {
      totalLengthM: straightCfg?.circuitLengthM ?? null,
      points: circuitPts.map((p) => [Math.round(p.x), Math.round(p.y)] as [number, number]),
      zones: extractZonePolylines(samples),
    },
    samples,
    traffic: Object.fromEntries(trafficMap),
    leaderboard: Object.fromEntries(leaderboardMap),
  }
})
