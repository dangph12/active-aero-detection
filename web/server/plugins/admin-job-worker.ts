import { spawn } from 'node:child_process'
import { existsSync } from 'node:fs'
import { resolve } from 'node:path'
import { and, asc, eq } from 'drizzle-orm'
import { defineNitroPlugin, useRuntimeConfig } from 'nitropack/runtime'
import { db, schema } from '../db'

const pollIntervalMs = 1500
const heartbeatIntervalMs = 10_000
const maxOutputLength = 4000

function projectRoot(): string {
  const candidates = [
    process.cwd(),
    resolve(process.cwd(), '..'),
    resolve(process.cwd(), '../..'),
    resolve(process.cwd(), '../../..'),
  ]
  const root = candidates.find((candidate) => existsSync(resolve(candidate, 'server/main.py')))

  if (!root) {
    throw new Error('Could not locate server/main.py from the web server working directory')
  }
  return root
}

function pythonExecutable(root: string): string {
  const config = useRuntimeConfig()
  if (config.adminPythonExecutable) return config.adminPythonExecutable

  const localVenvPython = resolve(root, 'server/.venv/bin/python')
  return existsSync(localVenvPython) ? localVenvPython : 'python3'
}

function safeOutput(value: string): string {
  const databaseUrl = process.env.DATABASE_URL
  let output = databaseUrl ? value.replaceAll(databaseUrl, '[DATABASE_URL]') : value
  output = output.replace(/(postgres(?:ql)?:\/\/[^:\s/@]+):[^@\s]+@/gi, '$1:[REDACTED]@')
  output = output.replace(/\b(password|secret|token)=([^\s&]+)/gi, '$1=[REDACTED]')
  return output.slice(-maxOutputLength)
}

function appendTail(current: string, value: string): string {
  return `${current}${value}`.slice(-maxOutputLength)
}

async function updateProgress(jobId: number, progress: string): Promise<void> {
  await db
    .update(schema.adminJobs)
    .set({ progress: safeOutput(progress), updatedAt: new Date().toISOString() })
    .where(and(eq(schema.adminJobs.jobId, jobId), eq(schema.adminJobs.status, 'running')))
}

async function updateHeartbeat(jobId: number): Promise<void> {
  await db
    .update(schema.adminJobs)
    .set({ updatedAt: new Date().toISOString() })
    .where(and(eq(schema.adminJobs.jobId, jobId), eq(schema.adminJobs.status, 'running')))
}

function runPython(
  args: string[],
  onProgress: (progress: string) => void,
): Promise<{ stdout: string; stderr: string }> {
  const root = projectRoot()
  const child = spawn(pythonExecutable(root), args, {
    cwd: root,
    env: { ...process.env, PYTHONUNBUFFERED: '1' },
    stdio: ['ignore', 'pipe', 'pipe'],
  })

  return new Promise((resolvePromise, rejectPromise) => {
    let stdout = ''
    let stderr = ''
    let partialLine = ''
    let partialErrorLine = ''

    child.stdout.on('data', (chunk: Buffer) => {
      const text = chunk.toString('utf8')
      stdout = appendTail(stdout, text)
      const lines = `${partialLine}${text}`.split(/\r?\n/)
      partialLine = lines.pop() ?? ''
      for (const line of lines) {
        if (line.trim()) onProgress(line)
      }
    })
    child.stderr.on('data', (chunk: Buffer) => {
      const text = chunk.toString('utf8')
      stderr = appendTail(stderr, text)
      const lines = `${partialErrorLine}${text}`.split(/\r?\n/)
      partialErrorLine = lines.pop() ?? ''
      for (const line of lines) {
        if (line.trim()) onProgress(line)
      }
    })
    child.on('error', (error) => rejectPromise(new Error(safeOutput(error.message))))
    child.on('close', (code, signal) => {
      if (partialLine.trim()) onProgress(partialLine)
      if (partialErrorLine.trim()) onProgress(partialErrorLine)
      if (code === 0) {
        resolvePromise({ stdout: safeOutput(stdout), stderr: safeOutput(stderr) })
        return
      }

      const reason =
        stderr || stdout || `Python worker exited with code ${code ?? signal ?? 'unknown'}`
      rejectPromise(new Error(safeOutput(reason)))
    })
  })
}

function argsForJob(job: typeof schema.adminJobs.$inferSelect): string[] {
  if (job.jobType === 'ingest') {
    return ['server/main.py', '--meeting-key', String(job.meetingKey)]
  }
  return ['-m', 'server.detector.persist', '--session-keys', ...job.sessionKeys.map(String)]
}

async function claimNextJob() {
  return db.transaction(async (tx) => {
    const [queued] = await tx
      .select()
      .from(schema.adminJobs)
      .where(eq(schema.adminJobs.status, 'queued'))
      .orderBy(asc(schema.adminJobs.createdAt))
      .limit(1)
      .for('update', { skipLocked: true })

    if (!queued) return null

    const [claimed] = await tx
      .update(schema.adminJobs)
      .set({
        status: 'running',
        progress: queued.jobType === 'ingest' ? 'Loading meeting telemetry' : 'Running detector',
        startedAt: new Date().toISOString(),
        updatedAt: new Date().toISOString(),
      })
      .where(eq(schema.adminJobs.jobId, queued.jobId))
      .returning()

    return claimed ?? null
  })
}

async function executeJob(job: typeof schema.adminJobs.$inferSelect): Promise<void> {
  const heartbeat = setInterval(() => {
    void updateHeartbeat(job.jobId).catch((error: unknown) => {
      console.error(
        'Admin job heartbeat failed',
        error instanceof Error ? safeOutput(error.message) : 'UnknownError',
      )
    })
  }, heartbeatIntervalMs)
  let lastProgressUpdate = 0
  const onProgress = (progress: string) => {
    const now = Date.now()
    if (now - lastProgressUpdate < 2000) return
    lastProgressUpdate = now
    void updateProgress(job.jobId, progress).catch((error: unknown) => {
      console.error(
        'Admin job progress update failed',
        error instanceof Error ? safeOutput(error.message) : 'UnknownError',
      )
    })
  }

  try {
    const output = await runPython(argsForJob(job), onProgress)
    await db
      .update(schema.adminJobs)
      .set({
        status: 'complete',
        progress: 'Completed',
        result: { output: output.stdout },
        error: null,
        finishedAt: new Date().toISOString(),
        updatedAt: new Date().toISOString(),
      })
      .where(eq(schema.adminJobs.jobId, job.jobId))
  } catch (error) {
    const message = error instanceof Error ? error.message : 'Unknown worker error'
    await db
      .update(schema.adminJobs)
      .set({
        status: 'failed',
        progress: 'Failed',
        error: safeOutput(message),
        finishedAt: new Date().toISOString(),
        updatedAt: new Date().toISOString(),
      })
      .where(eq(schema.adminJobs.jobId, job.jobId))
  } finally {
    clearInterval(heartbeat)
  }
}

export default defineNitroPlugin((nitroApp) => {
  let busy = false
  let lastWorkerErrorAt = 0

  const poll = async () => {
    if (busy) return
    busy = true
    try {
      const job = await claimNextJob()
      if (job) await executeJob(job)
    } catch (error) {
      const now = Date.now()
      if (now - lastWorkerErrorAt > 60_000) {
        console.error(
          'Admin job worker could not claim a job',
          error instanceof Error ? safeOutput(error.message) : 'UnknownError',
        )
        lastWorkerErrorAt = now
      }
    } finally {
      busy = false
    }
  }

  const timer = setInterval(() => {
    void poll()
  }, pollIntervalMs)
  nitroApp.hooks.hook('close', () => clearInterval(timer))
})
