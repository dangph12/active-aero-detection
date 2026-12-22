<script setup lang="ts">
import type { AdminJob, AdminOverview } from '~/types/admin'

definePageMeta({ middleware: 'admin' })

const { clear } = useUserSession()
const overview = ref<AdminOverview | null>(null)
const jobs = ref<AdminJob[]>([])
const selectedMeetingKey = ref<number | undefined>()
const selectedSessionKeys = ref<number[]>([])
const loading = ref(true)
const submitting = ref<'ingest' | 'detect' | null>(null)
const errorMessage = ref<string | null>(null)
const infoMessage = ref<string | null>(null)
let refreshTimer: ReturnType<typeof setInterval> | null = null

const meetingOptions = computed(() =>
  (overview.value?.meetings ?? []).map((meeting) => ({
    label: `${meeting.meetingName ?? `Meeting ${meeting.meetingKey}`} (${meeting.year ?? '—'})`,
    value: meeting.meetingKey,
  })),
)

const sessions = computed(
  () =>
    overview.value?.sessions.filter((session) => session.meetingKey === selectedMeetingKey.value) ??
    [],
)

const loadedSessions = computed(() => sessions.value.filter((session) => session.telemetryLoaded))
const hasActiveJob = computed(() =>
  jobs.value.some((job) => ['queued', 'running'].includes(job.status)),
)

async function loadJobs() {
  jobs.value = await $fetch<AdminJob[]>('/api/admin/jobs')
}

async function refresh() {
  loading.value = true
  errorMessage.value = null
  try {
    const [nextOverview] = await Promise.all([
      $fetch<AdminOverview>('/api/admin/overview'),
      loadJobs(),
    ])
    overview.value = nextOverview
    if (selectedMeetingKey.value == null && nextOverview.meetings.length > 0) {
      selectedMeetingKey.value = nextOverview.meetings[0]!.meetingKey
    }
  } catch (error: unknown) {
    errorMessage.value = error instanceof Error ? error.message : 'Could not load admin data.'
  } finally {
    loading.value = false
  }
}

async function enqueueJob(jobType: 'ingest' | 'detect') {
  const meetingKey = selectedMeetingKey.value
  if (meetingKey == null || submitting.value != null) return

  submitting.value = jobType
  errorMessage.value = null
  infoMessage.value = null
  try {
    const body =
      jobType === 'ingest'
        ? { jobType, meetingKey }
        : { jobType, meetingKey, sessionKeys: selectedSessionKeys.value }
    const job = await $fetch<{ jobId: number }>('/api/admin/jobs', { method: 'POST', body })
    infoMessage.value = `${jobType === 'ingest' ? 'Telemetry load' : 'Detector'} job #${job.jobId} queued.`
    selectedSessionKeys.value = []
    await refresh()
  } catch (error: unknown) {
    errorMessage.value = error instanceof Error ? error.message : 'Could not queue the admin job.'
  } finally {
    submitting.value = null
  }
}

function formatDate(value: string | null): string {
  return value ? new Date(value).toLocaleString() : '—'
}

async function pollJobs() {
  const wasActive = hasActiveJob.value
  await loadJobs()
  if (wasActive && !hasActiveJob.value) await refresh()
}

async function signOut() {
  await clear()
  await navigateTo('/admin/login')
}

onMounted(async () => {
  await refresh()
  refreshTimer = setInterval(() => {
    if (hasActiveJob.value) {
      void pollJobs().catch(() => {
        errorMessage.value = 'Could not refresh job status.'
      })
    }
  }, 2500)
})

onBeforeUnmount(() => {
  if (refreshTimer != null) clearInterval(refreshTimer)
})

watch(selectedMeetingKey, () => {
  selectedSessionKeys.value = []
})
</script>

<template>
  <main class="min-h-screen bg-slate-50 p-6 text-slate-900 dark:bg-slate-950 dark:text-slate-100">
    <div class="mx-auto max-w-6xl space-y-6">
      <header class="flex items-center justify-between">
        <div>
          <h1 class="text-2xl font-bold">Admin dashboard</h1>
          <p class="text-sm text-slate-500 dark:text-slate-400">
            Manage telemetry ingestion and Active Aero detection jobs.
          </p>
        </div>
        <div class="flex gap-2">
          <UButton color="neutral" variant="outline" :loading="loading" @click="refresh">
            Refresh
          </UButton>
          <UButton color="neutral" variant="outline" @click="signOut">Sign out</UButton>
        </div>
      </header>

      <UAlert v-if="errorMessage" color="error" variant="subtle" :title="errorMessage" />
      <UAlert v-if="infoMessage" color="success" variant="subtle" :title="infoMessage" />

      <div v-if="loading && !overview" class="py-12 text-center text-slate-500">
        Loading admin data...
      </div>
      <template v-else-if="overview">
        <UCard>
          <div class="flex flex-wrap items-end justify-between gap-4">
            <div class="min-w-64 flex-1">
              <label for="meeting-select" class="mb-1 block text-sm font-medium">Meeting</label>
              <USelect
                id="meeting-select"
                v-model="selectedMeetingKey"
                :items="meetingOptions"
                value-key="value"
                placeholder="Select a meeting"
                class="w-full"
              />
            </div>
            <div class="flex flex-wrap gap-2">
              <UButton
                :disabled="selectedMeetingKey == null || hasActiveJob"
                :loading="submitting === 'ingest'"
                @click="enqueueJob('ingest')"
              >
                Load telemetry
              </UButton>
              <UButton
                color="neutral"
                variant="outline"
                :disabled="selectedSessionKeys.length === 0 || hasActiveJob"
                :loading="submitting === 'detect'"
                @click="enqueueJob('detect')"
              >
                Run detector ({{ selectedSessionKeys.length }})
              </UButton>
            </div>
          </div>
          <p class="mt-3 text-xs text-slate-500 dark:text-slate-400">
            These are separate jobs. Load telemetry first, then select loaded sessions to run
            detection.
          </p>
        </UCard>

        <UCard>
          <template #header>
            <h2 class="font-semibold">Sessions</h2>
          </template>
          <div v-if="sessions.length === 0" class="text-sm text-slate-500">
            No sessions are loaded for this meeting yet.
          </div>
          <div v-else class="divide-y divide-slate-200 dark:divide-slate-800">
            <label
              v-for="session in sessions"
              :key="session.sessionKey"
              class="flex items-center justify-between gap-4 py-3"
            >
              <span class="flex min-w-0 items-center gap-3">
                <input
                  v-model="selectedSessionKeys"
                  type="checkbox"
                  :value="session.sessionKey"
                  :disabled="!session.telemetryLoaded || hasActiveJob"
                  class="size-4 accent-green-600"
                />
                <span>
                  <span class="block font-medium">
                    {{ session.sessionName ?? `Session ${session.sessionKey}` }}
                    <span class="text-slate-500">#{{ session.sessionKey }}</span>
                  </span>
                  <span class="block text-xs text-slate-500">
                    {{ session.driverCount }} drivers · telemetry
                    {{ session.telemetryLoaded ? 'loaded' : 'not loaded' }}
                  </span>
                </span>
              </span>
              <span class="shrink-0 text-right text-xs text-slate-500">
                {{
                  Object.entries(session.detectionCounts)
                    .map(([mode, count]) => `${mode}: ${count}`)
                    .join(' · ') || 'No detections'
                }}
              </span>
            </label>
          </div>
          <p
            v-if="loadedSessions.length === 0 && sessions.length > 0"
            class="mt-3 text-xs text-amber-700"
          >
            Run telemetry ingestion before selecting sessions for detection.
          </p>
        </UCard>

        <UCard>
          <template #header>
            <h2 class="font-semibold">Admin jobs</h2>
          </template>
          <div v-if="jobs.length === 0" class="text-sm text-slate-500">No admin jobs yet.</div>
          <div v-else class="space-y-3">
            <article
              v-for="job in jobs"
              :key="job.jobId"
              class="rounded-lg border border-slate-200 p-3 dark:border-slate-800"
            >
              <div class="flex flex-wrap items-center justify-between gap-2">
                <div class="font-medium">
                  #{{ job.jobId }} · {{ job.jobType === 'ingest' ? 'Telemetry load' : 'Detector' }}
                </div>
                <UBadge
                  :color="
                    job.status === 'failed'
                      ? 'error'
                      : job.status === 'complete'
                        ? 'success'
                        : 'info'
                  "
                  variant="subtle"
                >
                  {{ job.status }}
                </UBadge>
              </div>
              <p class="mt-1 text-sm text-slate-500">
                {{
                  overview.meetings.find((meeting) => meeting.meetingKey === job.meetingKey)
                    ?.meetingName
                }}
                <span v-if="job.sessionKeys.length"
                  >· sessions {{ job.sessionKeys.join(', ') }}</span
                >
                · {{ job.progress ?? 'Waiting' }}
              </p>
              <p class="mt-1 text-xs text-slate-400">Created {{ formatDate(job.createdAt) }}</p>
              <UAlert
                v-if="job.error"
                class="mt-2"
                color="error"
                variant="subtle"
                :title="job.error"
              />
              <details v-if="job.result?.output" class="mt-2">
                <summary class="cursor-pointer text-xs text-slate-500">View output</summary>
                <pre
                  class="mt-2 max-h-48 overflow-auto whitespace-pre-wrap rounded bg-slate-100 p-2 text-xs dark:bg-slate-900"
                  >{{ job.result.output }}</pre>
              </details>
            </article>
          </div>
        </UCard>

        <UCard>
          <template #header>
            <h2 class="font-semibold">Recent ETL runs</h2>
          </template>
          <div v-if="overview.pipelineRuns.length === 0" class="text-sm text-slate-500">
            No ETL runs recorded.
          </div>
          <div v-else class="overflow-x-auto">
            <table class="w-full text-left text-sm">
              <thead class="text-xs text-slate-500">
                <tr>
                  <th class="py-2 pr-4">Meeting</th>
                  <th class="py-2 pr-4">Status</th>
                  <th class="py-2 pr-4">Started</th>
                  <th class="py-2 pr-4">Input</th>
                  <th class="py-2 pr-4">Output</th>
                  <th class="py-2">Quarantined</th>
                </tr>
              </thead>
              <tbody class="divide-y divide-slate-200 dark:divide-slate-800">
                <tr v-for="run in overview.pipelineRuns" :key="run.runId">
                  <td class="py-2 pr-4">{{ run.meetingName }} #{{ run.meetingKey }}</td>
                  <td class="py-2 pr-4">{{ run.status }}</td>
                  <td class="py-2 pr-4">{{ formatDate(run.startedAt) }}</td>
                  <td class="py-2 pr-4">{{ run.inputCount }}</td>
                  <td class="py-2 pr-4">{{ run.outputCount }}</td>
                  <td class="py-2">{{ run.quarantinedCount }}</td>
                </tr>
              </tbody>
            </table>
          </div>
        </UCard>
      </template>
    </div>
  </main>
</template>
