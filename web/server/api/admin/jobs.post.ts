import { and, eq, inArray, sql } from 'drizzle-orm'
import { createError, defineEventHandler, readBody } from 'nuxt/server'
import { z } from 'zod'
import { db, schema } from '../../db'
import { requireAdmin, requireSameOrigin } from '../../utils/admin-auth'

const requestSchema = z.discriminatedUnion('jobType', [
  z.object({
    jobType: z.literal('ingest'),
    meetingKey: z.number().int().positive(),
  }),
  z.object({
    jobType: z.literal('detect'),
    meetingKey: z.number().int().positive(),
    sessionKeys: z.array(z.number().int().positive()).min(1).max(30),
  }),
])

export default defineEventHandler(async (event) => {
  const admin = await requireAdmin(event)
  requireSameOrigin(event)

  const parsed = requestSchema.safeParse(await readBody(event))
  if (!parsed.success) {
    throw createError({
      statusCode: 400,
      statusMessage: 'Invalid admin job request',
      data: parsed.error.flatten(),
    })
  }

  const request = parsed.data
  const [meeting] = await db
    .select({ meetingKey: schema.meetings.meetingKey })
    .from(schema.meetings)
    .where(eq(schema.meetings.meetingKey, request.meetingKey))
    .limit(1)

  if (!meeting) {
    throw createError({ statusCode: 404, statusMessage: 'Meeting not found' })
  }

  const sessionKeys = request.jobType === 'detect' ? [...new Set(request.sessionKeys)] : []
  if (request.jobType === 'detect') {
    const selectedSessions = await db
      .select({
        sessionKey: schema.sessions.sessionKey,
        loadedRunId: schema.sessions.loadedRunId,
      })
      .from(schema.sessions)
      .where(
        and(
          eq(schema.sessions.meetingKey, request.meetingKey),
          inArray(schema.sessions.sessionKey, sessionKeys),
        ),
      )

    if (selectedSessions.length !== sessionKeys.length) {
      throw createError({
        statusCode: 400,
        statusMessage: 'One or more sessions do not belong to this meeting',
      })
    }
    if (selectedSessions.some((session) => session.loadedRunId == null)) {
      throw createError({
        statusCode: 409,
        statusMessage: 'Load telemetry for the selected sessions before running detection',
      })
    }
  }

  const job = await db.transaction(async (tx) => {
    await tx.execute(sql`SELECT pg_advisory_xact_lock(9101, ${request.meetingKey})`)
    const [activeJob] = await tx
      .select({ jobId: schema.adminJobs.jobId })
      .from(schema.adminJobs)
      .where(
        and(
          eq(schema.adminJobs.meetingKey, request.meetingKey),
          inArray(schema.adminJobs.status, ['queued', 'running']),
        ),
      )
      .limit(1)

    if (activeJob) {
      throw createError({
        statusCode: 409,
        statusMessage: 'A job is already queued or running for this meeting',
      })
    }

    const [created] = await tx
      .insert(schema.adminJobs)
      .values({
        meetingKey: request.meetingKey,
        jobType: request.jobType,
        status: 'queued',
        sessionKeys,
        requestedByGithubId: admin.githubId,
        progress: 'Queued',
      })
      .returning({
        jobId: schema.adminJobs.jobId,
        jobType: schema.adminJobs.jobType,
        status: schema.adminJobs.status,
      })

    return created
  })

  return job
})
