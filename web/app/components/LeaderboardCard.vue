<script setup lang="ts">
import { computed } from 'vue'
import type { DriverInfo } from '~/types/replay'

type IntervalTuple = [number, number | null, number | null, number | null, number | null]

const props = defineProps<{
  drivers: DriverInfo[]
  leaderboard: Record<string, IntervalTuple[]>
  currentTime: number
  focusDriverNumber: number
}>()

const emit = defineEmits<{
  selectDriver: [driverNumber: number]
}>()

function latestInterval(rows: IntervalTuple[] | undefined, t: number): IntervalTuple | null {
  if (!rows || rows.length === 0) return null
  if (t < rows[0]![0]) return rows[0]!
  let lo = 0
  let hi = rows.length - 1
  while (lo < hi) {
    const mid = (lo + hi + 1) >> 1
    if (rows[mid]![0] <= t) lo = mid
    else hi = mid - 1
  }
  return rows[lo]!
}

const standings = computed(() => {
  const entries = props.drivers.map((driver) => {
    const row = latestInterval(props.leaderboard[String(driver.driverNumber)], props.currentTime)
    const gapS = row ? row[1] : null
    const gapLaps = row ? row[2] : null
    const intervalS = row ? row[3] : null
    const intervalLaps = row ? row[4] : null
    const hasData = row != null
    const isLeader = hasData && gapLaps == null && (gapS == null || gapS === 0)
    const sortLaps = !hasData ? 9999 : isLeader ? 0 : (gapLaps ?? 0)
    const sortS = !hasData ? 999999 : isLeader ? -1 : (gapS ?? 99999)
    return {
      driver,
      gapS,
      gapLaps,
      intervalS,
      intervalLaps,
      hasData,
      isLeader,
      sortLaps,
      sortS,
    }
  })

  entries.sort((a, b) => {
    if (a.sortLaps !== b.sortLaps) return a.sortLaps - b.sortLaps
    if (a.sortS !== b.sortS) return a.sortS - b.sortS
    return a.driver.driverNumber - b.driver.driverNumber
  })

  return entries.map((item, idx) => ({
    ...item,
    position: idx + 1,
    teamHex: item.driver.teamColour
      ? `#${item.driver.teamColour.replace(/^#/, '')}`
      : 'var(--aero-wing-main)',
  }))
})

function formatGap(item: (typeof standings.value)[number]): string {
  if (!item.hasData) return 'OUT'
  if (item.position === 1 || item.isLeader) return 'LEADER'
  if (item.intervalLaps != null && item.intervalLaps > 0) return `+${item.intervalLaps}L`
  if (item.intervalS != null) return `+${item.intervalS.toFixed(2)}s`
  if (item.gapLaps != null && item.gapLaps > 0) return `+${item.gapLaps}L`
  if (item.gapS != null) return `+${item.gapS.toFixed(2)}s`
  return '—'
}
</script>

<template>
  <div
    class="flex h-full min-h-0 flex-col rounded-xl border border-slate-200 bg-white p-3 transition-colors dark:border-slate-800 dark:bg-slate-950/90"
  >
    <div class="mb-2 flex items-center justify-between text-xs text-slate-600 dark:text-slate-400">
      <span class="font-semibold text-slate-900 dark:text-slate-100">
        Thứ hạng & Interval thời gian thực
      </span>
      <span>Bấm để theo dõi</span>
    </div>

    <div class="min-h-0 flex-1 overflow-y-auto pr-1">
      <button
        v-for="item in standings"
        :key="item.driver.driverNumber"
        type="button"
        class="flex w-full items-center justify-between rounded-md px-2 py-1.5 text-left text-xs transition"
        :class="
          item.driver.driverNumber === focusDriverNumber
            ? 'bg-slate-200/80 font-semibold text-slate-950 dark:bg-slate-800 dark:text-white'
            : 'text-slate-700 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-900'
        "
        @click="emit('selectDriver', item.driver.driverNumber)"
      >
        <div class="flex items-center gap-2">
          <span class="w-5 text-right font-mono text-slate-600 tabular-nums dark:text-slate-400">
            {{ item.position }}
          </span>
          <span class="h-3.5 w-1 rounded-full" :style="{ backgroundColor: item.teamHex }" />
          <span class="w-9 font-mono font-bold text-slate-900 dark:text-slate-100">
            {{ item.driver.nameAcronym ?? `#${item.driver.driverNumber}` }}
          </span>
          <span class="font-mono text-slate-600 tabular-nums dark:text-slate-400">
            #{{ item.driver.driverNumber }}
          </span>
        </div>

        <span
          class="font-mono tabular-nums"
          :class="
            item.position === 1 || item.isLeader
              ? 'font-bold text-slate-900 dark:text-white'
              : item.intervalS != null && item.intervalS <= 1.2
                ? 'font-semibold'
                : 'text-slate-600 dark:text-slate-400'
          "
          :style="
            item.intervalS != null && item.intervalS <= 1.2 && item.position > 1
              ? { color: 'var(--aero-unknown-text)' }
              : undefined
          "
        >
          {{ formatGap(item) }}
        </span>
      </button>
    </div>
  </div>
</template>
