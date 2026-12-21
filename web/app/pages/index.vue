<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import {
  formatLapClock,
  refineReplaySamples,
  type ReplayPayload,
  type ReplaySample,
  type SessionItem,
} from '~/types/replay'

const sessionsData = ref<{ sessions: SessionItem[]; defaultSessionKey: number | null }>({
  sessions: [],
  defaultSessionKey: null,
})

const selectedSessionKey = ref<number | undefined>(undefined)
const selectedDriverNumber = ref<number | undefined>(undefined)
const selectedLapNumber = ref<number>(15)
const showTechnical = ref(false)
const rightTab = ref<'wing' | 'leaderboard'>('wing')

const replay = ref<ReplayPayload | null>(null)
const loading = ref(true)
const errorMessage = ref<string | null>(null)

const isPlaying = ref(false)
const playbackSpeed = ref(1)
const currentTime = ref(0)

let rafId: number | null = null
let lastFrameMs = 0
let skipNextWatch = false
let nextLapCache: ReplayPayload | null = null
let prefetchingLap: number | null = null
let advancingLap = false

const currentSession = computed(
  () => sessionsData.value.sessions.find((s) => s.sessionKey === selectedSessionKey.value) ?? null,
)

const sessionOptions = computed(() =>
  sessionsData.value.sessions.map((s) => ({
    label: `${s.meetingName} — ${s.sessionName} (${s.year})`,
    value: s.sessionKey,
  })),
)

const driverOptions = computed(() =>
  (currentSession.value?.drivers ?? []).map((d) => ({
    label: `#${d.driverNumber} ${d.nameAcronym ?? ''} · ${d.teamName ?? ''}`,
    value: d.driverNumber,
  })),
)

const lapOptions = computed(() => {
  const s = currentSession.value
  if (!s) return []
  const list: Array<{ label: string; value: number }> = []
  for (let lap = s.minLap; lap <= s.maxLap; lap++) {
    list.push({ label: `Vòng ${lap}`, value: lap })
  }
  return list
})

async function fetchReplay(opts?: {
  preserveAbsMs?: number
  keepPlaying?: boolean
  silent?: boolean
}) {
  if (selectedSessionKey.value == null || selectedDriverNumber.value == null) return
  nextLapCache = null
  prefetchingLap = null
  if (!opts?.silent) loading.value = true
  errorMessage.value = null
  if (!opts?.keepPlaying) isPlaying.value = false
  try {
    const data = await $fetch<ReplayPayload>('/api/replay', {
      query: {
        sessionKey: selectedSessionKey.value,
        driverNumber: selectedDriverNumber.value,
        lapNumber: selectedLapNumber.value,
        mode: 'ZONE_CONSTRAINED',
        ...(opts?.preserveAbsMs != null ? { atTimestampMs: Math.round(opts.preserveAbsMs) } : {}),
      },
    })
    replay.value = data
    if (data.lapNumber !== selectedLapNumber.value) {
      skipNextWatch = true
      selectedLapNumber.value = data.lapNumber
    }
    if (opts?.preserveAbsMs != null) {
      const rel = (opts.preserveAbsMs - data.tStartMs) / 1000
      currentTime.value = Math.min(Math.max(rel, 0), data.durationS)
    } else {
      currentTime.value = 0
    }
  } catch (err: unknown) {
    errorMessage.value = err instanceof Error ? err.message : 'Không tải được dữ liệu vòng đua'
  } finally {
    if (!opts?.silent) loading.value = false
  }
}

async function prefetchNextLap() {
  const sess = currentSession.value
  const cur = replay.value
  if (!sess || !cur || selectedSessionKey.value == null || selectedDriverNumber.value == null)
    return
  const nextLap = cur.lapNumber + 1
  if (nextLap > sess.maxLap || prefetchingLap === nextLap || nextLapCache?.lapNumber === nextLap) {
    return
  }
  prefetchingLap = nextLap
  try {
    const data = await $fetch<ReplayPayload>('/api/replay', {
      query: {
        sessionKey: selectedSessionKey.value,
        driverNumber: selectedDriverNumber.value,
        lapNumber: nextLap,
        mode: 'ZONE_CONSTRAINED',
      },
    })
    if (
      data.session.sessionKey === selectedSessionKey.value &&
      data.focusDriver?.driverNumber === selectedDriverNumber.value
    ) {
      nextLapCache = data
    }
  } catch {
    // Ignore background prefetch errors; advance will handle cleanly.
  } finally {
    if (prefetchingLap === nextLap) prefetchingLap = null
  }
}

async function advanceToNextLap(overshootS: number) {
  const sess = currentSession.value
  const cur = replay.value
  if (!sess || !cur || advancingLap) return
  const nextLap = cur.lapNumber + 1
  if (nextLap > sess.maxLap) {
    isPlaying.value = false
    currentTime.value = cur.durationS
    return
  }
  if (nextLapCache && nextLapCache.lapNumber === nextLap) {
    const cached = nextLapCache
    nextLapCache = null
    replay.value = cached
    skipNextWatch = true
    selectedLapNumber.value = nextLap
    currentTime.value = Math.min(Math.max(overshootS, 0), cached.durationS)
    return
  }
  advancingLap = true
  try {
    skipNextWatch = true
    selectedLapNumber.value = nextLap
    await fetchReplay({ keepPlaying: isPlaying.value, silent: true })
    currentTime.value = Math.min(Math.max(overshootS, 0), replay.value?.durationS ?? 0)
  } finally {
    advancingLap = false
  }
}

onMounted(async () => {
  try {
    const data = await $fetch<{ sessions: SessionItem[]; defaultSessionKey: number | null }>(
      '/api/sessions',
    )
    sessionsData.value = data
    if (data.defaultSessionKey != null) {
      selectedSessionKey.value = data.defaultSessionKey
      const sess = data.sessions.find((s) => s.sessionKey === data.defaultSessionKey)
      if (sess) {
        selectedDriverNumber.value = sess.defaultDriverNumber
        selectedLapNumber.value = sess.defaultLapNumber
      }
      await fetchReplay()
    } else {
      loading.value = false
    }
  } catch {
    errorMessage.value = 'Không kết nối được cơ sở dữ liệu PostgreSQL.'
    loading.value = false
  }
})

watch(selectedSessionKey, (newKey, oldKey) => {
  if (newKey == null || newKey === oldKey || oldKey == null) return
  const sess = sessionsData.value.sessions.find((s) => s.sessionKey === newKey)
  if (!sess) return
  if (
    selectedDriverNumber.value !== sess.defaultDriverNumber ||
    selectedLapNumber.value !== sess.defaultLapNumber
  ) {
    skipNextWatch = true
    selectedDriverNumber.value = sess.defaultDriverNumber
    selectedLapNumber.value = sess.defaultLapNumber
  }
  void fetchReplay()
})

watch([selectedDriverNumber, selectedLapNumber], ([newDrv, newLap], [oldDrv, oldLap]) => {
  if (skipNextWatch) {
    skipNextWatch = false
    return
  }
  if (replay.value == null) return
  const onlyLapChanged = newLap !== oldLap && newDrv === oldDrv
  if (onlyLapChanged) {
    void fetchReplay({ keepPlaying: isPlaying.value })
    return
  }
  const absMs = replay.value.tStartMs + currentTime.value * 1000
  void fetchReplay({ preserveAbsMs: absMs, keepPlaying: isPlaying.value, silent: true })
})

function stepFrame(nowMs: number) {
  if (!isPlaying.value) return
  const dt = lastFrameMs ? Math.min((nowMs - lastFrameMs) / 1000, 0.1) : 0
  lastFrameMs = nowMs
  const dur = replay.value?.durationS ?? 0
  if (dur > 0 && !advancingLap) {
    const next = currentTime.value + dt * playbackSpeed.value
    if (dur - next <= 12) {
      void prefetchNextLap()
    }
    if (next >= dur) {
      void advanceToNextLap(next - dur)
    } else {
      currentTime.value = next
    }
  }
  rafId = requestAnimationFrame(stepFrame)
}

function togglePlay() {
  isPlaying.value = !isPlaying.value
  if (isPlaying.value) {
    lastFrameMs = performance.now()
    rafId = requestAnimationFrame(stepFrame)
  } else if (rafId != null) {
    cancelAnimationFrame(rafId)
    rafId = null
  }
}

onBeforeUnmount(() => {
  if (rafId != null) cancelAnimationFrame(rafId)
})

function handleSeek(timeS: number) {
  currentTime.value = timeS
}

function handleSelectDriver(driverNumber: number) {
  if (driverNumber === selectedDriverNumber.value) return
  selectedDriverNumber.value = driverNumber
}

function findBracket(
  samples: ReplaySample[],
  t: number,
): [ReplaySample, ReplaySample, number] | null {
  if (samples.length === 0) return null
  if (t <= samples[0]!.t) return [samples[0]!, samples[0]!, 0]
  const last = samples[samples.length - 1]!
  if (t >= last.t) return [last, last, 0]
  let lo = 0
  let hi = samples.length - 1
  while (hi - lo > 1) {
    const mid = (lo + hi) >> 1
    if (samples[mid]!.t <= t) lo = mid
    else hi = mid
  }
  const a = samples[lo]!
  const b = samples[hi]!
  const dt = b.t - a.t
  const alpha = dt > 1e-6 ? (t - a.t) / dt : 0
  return [a, b, alpha]
}

const displaySamples = computed<ReplaySample[]>(() => {
  const raw = replay.value?.samples ?? []
  return refineReplaySamples(raw, 2.0)
})

const displaySummary = computed(() => {
  const list = displaySamples.value
  if (list.length === 0) return replay.value?.summary ?? null
  const xCount = list.filter((s) => s.state === 'X_CONFIRMED').length
  const zCount = list.filter((s) => s.state === 'Z_CONFIRMED').length
  const unkCount = list.length - xCount - zCount
  return {
    xPct: Number(((100 * xCount) / list.length).toFixed(1)),
    zPct: Number(((100 * zCount) / list.length).toFixed(1)),
    unknownPct: Number(((100 * unkCount) / list.length).toFixed(1)),
  }
})

const currentBracket = computed(() =>
  displaySamples.value.length > 0 ? findBracket(displaySamples.value, currentTime.value) : null,
)

const currentSample = computed(() => currentBracket.value?.[0] ?? null)

const speedInterp = computed(() => {
  const b = currentBracket.value
  if (!b || b[0].speed == null) return null
  if (b[1].speed == null) return b[0].speed
  return b[0].speed + (b[1].speed - b[0].speed) * b[2]
})

const focusPosition = computed(() => {
  const b = currentBracket.value
  if (!b || b[0].x == null || b[0].y == null) return null
  if (b[1].x == null || b[1].y == null) return { x: b[0].x, y: b[0].y }
  return {
    x: b[0].x + (b[1].x - b[0].x) * b[2],
    y: b[0].y + (b[1].y - b[0].y) * b[2],
  }
})

function catmullRom(p0: number, p1: number, p2: number, p3: number, u: number): number {
  const u2 = u * u
  const u3 = u2 * u
  return (
    0.5 *
    (2 * p1 +
      (-p0 + p2) * u +
      (2 * p0 - 5 * p1 + 4 * p2 - p3) * u2 +
      (-p0 + 3 * p1 - 3 * p2 + p3) * u3)
  )
}

const trafficPositions = computed(() => {
  const data = replay.value
  if (!data) return []
  const t = currentTime.value
  const driverMap = new Map(data.drivers.map((d) => [d.driverNumber, d]))
  const out: Array<{
    driverNumber: number
    x: number
    y: number
    colour: string
    acronym: string
  }> = []
  for (const [numStr, pts] of Object.entries(data.traffic)) {
    if (pts.length === 0) continue
    const num = Number(numStr)
    if (t < pts[0]![0] - 0.6 || t > pts[pts.length - 1]![0] + 0.6) continue
    let lo = 0
    let hi = pts.length - 1
    while (hi - lo > 1) {
      const mid = (lo + hi) >> 1
      if (pts[mid]![0] <= t) lo = mid
      else hi = mid
    }
    const p1 = pts[lo]!
    const p2 = pts[hi]!
    const dt = p2[0] - p1[0]
    const alpha = dt > 1e-6 ? Math.min(1, Math.max(0, (t - p1[0]) / dt)) : 0
    const useSpline = lo > 0 && hi + 1 < pts.length && dt <= 1.2
    const x = useSpline
      ? catmullRom(pts[lo - 1]![1], p1[1], p2[1], pts[hi + 1]![1], alpha)
      : p1[1] + (p2[1] - p1[1]) * alpha
    const y = useSpline
      ? catmullRom(pts[lo - 1]![2], p1[2], p2[2], pts[hi + 1]![2], alpha)
      : p1[2] + (p2[2] - p1[2]) * alpha
    const info = driverMap.get(num)
    out.push({
      driverNumber: num,
      x,
      y,
      colour: info?.teamColour ? `#${info.teamColour.replace(/^#/, '')}` : '#94a3b8',
      acronym: info?.nameAcronym ?? `#${num}`,
    })
  }
  return out
})
</script>

<template>
  <div
    class="flex min-h-screen flex-col bg-slate-50 text-slate-900 transition-colors lg:h-screen lg:overflow-hidden dark:bg-slate-950 dark:text-slate-100"
  >
    <!-- Top control bar -->
    <header
      class="shrink-0 border-b border-slate-200 bg-white/95 px-5 py-2.5 transition-colors dark:border-slate-800 dark:bg-slate-950/95"
    >
      <div class="mx-auto flex max-w-360 flex-wrap items-center justify-between gap-3.5">
        <div class="flex items-center gap-3">
          <UButton
            :color="isPlaying ? 'neutral' : 'primary'"
            :icon="isPlaying ? 'i-lucide-pause' : 'i-lucide-play'"
            size="lg"
            class="min-w-34 justify-center font-semibold"
            :class="
              !isPlaying
                ? '!bg-emerald-700 !text-white hover:!bg-emerald-800 dark:!bg-emerald-400 dark:!text-slate-950 dark:hover:!bg-emerald-300'
                : ''
            "
            :disabled="!replay || loading"
            @click="togglePlay"
          >
            {{ isPlaying ? 'Tạm dừng' : 'Bắt đầu' }}
          </UButton>

          <div
            class="flex items-center rounded-lg border border-slate-200 bg-slate-100 p-1 text-sm dark:border-slate-800 dark:bg-slate-900"
          >
            <button
              v-for="spd in [0.5, 1, 2]"
              :key="spd"
              type="button"
              class="rounded-md px-3 py-1 font-mono transition"
              :class="
                playbackSpeed === spd
                  ? 'bg-white font-semibold text-slate-900 shadow-xs dark:bg-slate-700 dark:text-white'
                  : 'text-slate-700 hover:text-slate-950 dark:text-slate-300 dark:hover:text-white'
              "
              @click="playbackSpeed = spd"
            >
              {{ spd }}×
            </button>
          </div>

          <span
            class="font-mono text-sm font-medium text-slate-700 tabular-nums dark:text-slate-200"
          >
            {{ formatLapClock(currentTime) }} / {{ formatLapClock(replay?.durationS ?? 0) }}
          </span>
        </div>

        <!-- Session / Driver / Lap selectors + theme switch -->
        <div class="flex flex-wrap items-center gap-2.5">
          <template v-if="sessionOptions.length > 0">
            <USelect
              v-model="selectedSessionKey"
              :items="sessionOptions"
              value-key="value"
              size="md"
              class="w-68"
            />
            <USelect
              v-if="driverOptions.length > 0"
              v-model="selectedDriverNumber"
              :items="driverOptions"
              value-key="value"
              size="md"
              class="w-52"
            />
            <USelect
              v-if="lapOptions.length > 0"
              v-model="selectedLapNumber"
              :items="lapOptions"
              value-key="value"
              size="md"
              class="w-32"
            />
          </template>
          <template v-else-if="loading">
            <USkeleton class="h-9 w-68 rounded-md" />
            <USkeleton class="h-9 w-52 rounded-md" />
            <USkeleton class="h-9 w-32 rounded-md" />
          </template>

          <USwitch v-model="showTechnical" label="Chi tiết kỹ thuật" size="md" />
          <UColorModeButton size="md" variant="outline" color="neutral" />
        </div>
      </div>

      <!-- Scrubber bar -->
      <div class="mx-auto mt-2 max-w-360">
        <USlider
          v-if="replay"
          v-model="currentTime"
          :min="0"
          :max="replay.durationS"
          :step="0.05"
          size="md"
        />
        <USkeleton v-else class="h-2.5 w-full rounded-full" />
      </div>
    </header>

    <!-- Main 1-screen replay workspace -->
    <main class="relative mx-auto flex min-h-0 w-full max-w-360 flex-1 flex-col gap-2.5 p-2.5">
      <UAlert v-if="errorMessage" color="error" variant="subtle" :title="errorMessage" />

      <ReplayLoadingScreen v-if="loading && !replay" />

      <template v-else-if="replay">
        <div
          v-if="loading"
          class="pointer-events-none absolute inset-x-0 top-5 z-20 flex justify-center"
        >
          <div
            class="inline-flex items-center gap-2 rounded-full border border-slate-200 bg-white/95 px-3.5 py-1.5 text-xs font-medium text-slate-700 shadow-md backdrop-blur dark:border-slate-700 dark:bg-slate-900/95 dark:text-slate-200"
          >
            <span
              class="h-3.5 w-3.5 rounded-full border-2 border-emerald-500/30 border-t-emerald-400 animate-spin"
            />
            Đang tải dữ liệu vòng đua...
          </div>
        </div>
        <div class="grid min-h-0 flex-1 grid-cols-1 gap-2.5 lg:grid-cols-12">
          <div class="min-h-0 lg:col-span-8">
            <TrackMap
              :track-points="replay.track.points"
              :zones="replay.track.zones"
              :drivers="replay.drivers"
              :focus-driver-number="selectedDriverNumber ?? 0"
              :focus-position="focusPosition"
              :focus-state="currentSample?.state ?? 'UNKNOWN'"
              :traffic-positions="trafficPositions"
              :circuit-name="
                replay.session.circuitName
                  ? `${replay.session.meetingName} — ${replay.session.circuitName}`
                  : replay.session.meetingName
              "
              @select-driver="handleSelectDriver"
            />
          </div>

          <div class="flex min-h-0 flex-col gap-2 lg:col-span-4">
            <div
              class="grid grid-cols-2 rounded-lg border border-slate-200 bg-slate-100 p-1 text-xs font-medium dark:border-slate-800 dark:bg-slate-900"
            >
              <button
                type="button"
                class="rounded-md px-2.5 py-1.5 transition"
                :class="
                  rightTab === 'wing'
                    ? 'bg-white font-semibold text-slate-900 shadow-xs dark:bg-slate-800 dark:text-white'
                    : 'text-slate-700 hover:text-slate-950 dark:text-slate-300 dark:hover:text-white'
                "
                @click="rightTab = 'wing'"
              >
                Trạng thái cánh
              </button>
              <button
                type="button"
                class="rounded-md px-2.5 py-1.5 transition"
                :class="
                  rightTab === 'leaderboard'
                    ? 'bg-white font-semibold text-slate-900 shadow-xs dark:bg-slate-800 dark:text-white'
                    : 'text-slate-700 hover:text-slate-950 dark:text-slate-300 dark:hover:text-white'
                "
                @click="rightTab = 'leaderboard'"
              >
                Bảng xếp hạng
              </button>
            </div>

            <div class="min-h-0 flex-1">
              <WingStatusCard
                v-if="rightTab === 'wing'"
                :sample="currentSample"
                :speed-interp="speedInterp"
                :driver="replay.focusDriver"
                :show-technical="showTechnical"
                :summary="displaySummary"
              />
              <LeaderboardCard
                v-else
                :drivers="replay.drivers"
                :leaderboard="replay.leaderboard"
                :current-time="currentTime"
                :focus-driver-number="selectedDriverNumber ?? 0"
                @select-driver="handleSelectDriver"
              />
            </div>
          </div>
        </div>

        <TelemetryTimeline
          :samples="displaySamples"
          :duration-s="replay.durationS"
          :current-time="currentTime"
          :show-technical="showTechnical"
          @seek="handleSeek"
        />
      </template>
    </main>
  </div>
</template>
