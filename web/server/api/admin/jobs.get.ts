import { desc } from 'drizzle-orm'
import { defineEventHandler } from 'nuxt/server'
import { db, schema } from '../../db'
import { requireAdmin } from '../../utils/admin-auth'

export default defineEventHandler(async (event) => {
  await requireAdmin(event)

  return db
    .select({
      jobId: schema.adminJobs.jobId,
      meetingKey: schema.adminJobs.meetingKey,
      jobType: schema.adminJobs.jobType,
      status: schema.adminJobs.status,
      sessionKeys: schema.adminJobs.sessionKeys,
      progress: schema.adminJobs.progress,
      result: schema.adminJobs.result,
      error: schema.adminJobs.error,
      createdAt: schema.adminJobs.createdAt,
      startedAt: schema.adminJobs.startedAt,
      finishedAt: schema.adminJobs.finishedAt,
      updatedAt: schema.adminJobs.updatedAt,
    })
    .from(schema.adminJobs)
    .orderBy(desc(schema.adminJobs.createdAt))
    .limit(25)
})
