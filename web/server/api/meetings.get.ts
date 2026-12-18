import { asc } from 'drizzle-orm'
import { createError, defineEventHandler } from 'nuxt/server'
import { db, schema } from '../db'

export default defineEventHandler(async () => {
  try {
    return await db.select().from(schema.meetings).orderBy(asc(schema.meetings.meetingKey))
  } catch {
    throw createError({
      statusCode: 503,
      statusMessage: 'Service Unavailable',
      data: { error: 'Database unavailable' },
    })
  }
})
