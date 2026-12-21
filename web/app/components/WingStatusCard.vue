<script setup lang="ts">
import { computed } from 'vue'
import { describeAeroState, type DriverInfo, type ReplaySample } from '~/types/replay'

const props = defineProps<{
  sample: ReplaySample | null
  speedInterp: number | null
  driver: DriverInfo | null
  showTechnical: boolean
  summary: { xPct: number; zPct: number; unknownPct: number } | null
}>()

const stateInfo = computed(() => describeAeroState(props.sample))

const stateBadgeStyle = computed(() => {
  if (props.sample?.state === 'X_CONFIRMED') {
    return {
      color: 'var(--aero-x-text)',
      backgroundColor: 'var(--aero-x-band)',
      borderColor: 'var(--aero-x)',
    }
  }
  if (props.sample?.state === 'Z_CONFIRMED') {
    return {
      color: 'var(--aero-z-text)',
      backgroundColor: 'var(--aero-z-band)',
      borderColor: 'var(--aero-z)',
    }
  }
  return {
    color: 'var(--aero-unknown-text)',
    backgroundColor: 'var(--aero-unknown-band)',
    borderColor: 'var(--aero-unknown)',
  }
})

const flapAngle = computed(() => {
  if (props.sample?.state === 'X_CONFIRMED') return 0
  if (props.sample?.state === 'Z_CONFIRMED') return -26
  return -13
})

const displaySpeed = computed(() => {
  const v = props.speedInterp ?? props.sample?.speed
  return v != null ? Math.round(v) : '---'
})

const throttlePct = computed(() => Math.min(100, Math.max(0, props.sample?.throttle ?? 0)))
const brakePct = computed(() => {
  const b = props.sample?.brake ?? 0
  return b > 1 ? Math.min(100, b) : b * 100
})

const teamHex = computed(() => {
  const c = props.driver?.teamColour
  return c ? `#${c.replace(/^#/, '')}` : '#94a3b8'
})
</script>

<template>
  <div
    class="flex h-full flex-col justify-between rounded-xl border border-slate-200 bg-white p-4 transition-colors dark:border-slate-800 dark:bg-slate-950/90"
  >
    <!-- Driver header + state badge -->
    <div class="flex items-start justify-between gap-3">
      <div class="flex items-center gap-2.5">
        <span class="h-8 w-1.5 rounded-full" :style="{ backgroundColor: teamHex }" />
        <div>
          <div class="flex items-center gap-2">
            <span class="text-base font-bold text-slate-900 dark:text-slate-100">
              {{ driver?.fullName ?? `#${driver?.driverNumber ?? ''}` }}
            </span>
            <span
              v-if="sample?.zone"
              class="inline-flex items-center rounded border px-1.5 py-0.5 text-xs font-semibold"
              style="
                color: var(--aero-zone-text);
                background-color: var(--aero-zone-glow);
                border-color: var(--aero-zone);
              "
            >
              Straight Zone {{ sample.zone }}
            </span>
          </div>
          <p class="text-xs text-slate-500 dark:text-slate-400">{{ driver?.teamName ?? '' }}</p>
        </div>
      </div>

      <span
        class="inline-flex items-center rounded-md border px-2.5 py-1 font-mono text-xs font-semibold"
        :style="stateBadgeStyle"
      >
        {{ sample?.state ?? 'LOADING' }}
      </span>
    </div>

    <!-- Wing diagram + live speed (flat hairline divider, no nested card) -->
    <div
      class="my-3 grid grid-cols-12 items-center gap-3 border-y border-slate-200 py-3 dark:border-slate-800/80"
    >
      <div class="col-span-6 flex flex-col items-center">
        <svg viewBox="0 0 180 78" class="h-16 w-full max-w-[180px]">
          <!-- Airflow lines -->
          <path
            d="M 10 22 H 168"
            :stroke="stateInfo.colorVar"
            stroke-opacity="0.4"
            stroke-width="2"
            stroke-dasharray="6 5"
          />
          <path
            d="M 10 46 H 168"
            :stroke="stateInfo.colorVar"
            stroke-opacity="0.28"
            stroke-width="2"
            stroke-dasharray="6 5"
          />
          <!-- Main wing plane -->
          <path
            d="M 42 52 Q 82 56 126 48"
            fill="none"
            stroke="var(--aero-wing-main)"
            stroke-width="6"
            stroke-linecap="round"
          />
          <!-- Active upper flap -->
          <g
            :transform="`rotate(${flapAngle} 126 30)`"
            class="transition-transform duration-150 ease-out"
          >
            <path
              d="M 60 30 Q 94 32 126 30"
              fill="none"
              :stroke="stateInfo.colorVar"
              stroke-width="7"
              stroke-linecap="round"
            />
          </g>
        </svg>
        <span
          class="mt-1 text-center text-xs font-semibold"
          :style="{ color: stateInfo.textColorVar }"
        >
          {{ stateInfo.title }}
        </span>
      </div>

      <div class="col-span-6 flex flex-col items-end justify-center">
        <div class="flex items-baseline gap-1.5">
          <span
            class="font-mono text-4xl font-bold tracking-tight text-slate-900 tabular-nums dark:text-slate-50"
          >
            {{ displaySpeed }}
          </span>
          <span class="text-xs font-medium text-slate-500 dark:text-slate-400">km/h</span>
        </div>
        <div
          class="mt-1.5 flex items-center gap-2 text-xs text-slate-500 tabular-nums dark:text-slate-400"
        >
          <span
            class="rounded bg-slate-200 px-1.5 py-0.5 font-mono text-slate-800 dark:bg-slate-800 dark:text-slate-200"
          >
            G{{ sample?.nGear ?? '-' }}
          </span>
          <span v-if="sample?.sLap != null">{{ Math.round(sample.sLap) }} m</span>
        </div>
      </div>
    </div>

    <!-- Plain Vietnamese explanation -->
    <p class="min-h-[2.5rem] text-sm leading-snug text-slate-700 dark:text-slate-300">
      {{ stateInfo.description }}
    </p>

    <!-- Throttle / Brake bars -->
    <div class="mt-3 space-y-2">
      <div class="flex items-center gap-2 text-xs">
        <span class="w-12 text-slate-500 dark:text-slate-400">Ga</span>
        <div class="h-2 flex-1 overflow-hidden rounded-full bg-slate-200 dark:bg-slate-800">
          <div
            class="h-full bg-emerald-500 transition-all duration-75 dark:bg-emerald-400"
            :style="{ width: `${throttlePct}%` }"
          />
        </div>
        <span class="w-9 text-right font-mono text-slate-700 tabular-nums dark:text-slate-300">
          {{ Math.round(throttlePct) }}%
        </span>
      </div>
      <div class="flex items-center gap-2 text-xs">
        <span class="w-12 text-slate-500 dark:text-slate-400">Phanh</span>
        <div class="h-2 flex-1 overflow-hidden rounded-full bg-slate-200 dark:bg-slate-800">
          <div
            class="h-full bg-rose-500 transition-all duration-75 dark:bg-rose-400"
            :style="{ width: `${brakePct}%` }"
          />
        </div>
        <span class="w-9 text-right font-mono text-slate-700 tabular-nums dark:text-slate-300">
          {{ Math.round(brakePct) }}%
        </span>
      </div>
    </div>

    <!-- Technical diagnostics (optional toggle, flat divider) -->
    <div
      v-if="showTechnical && sample"
      class="mt-3 grid grid-cols-3 gap-2 border-t border-slate-200 pt-2.5 text-xs tabular-nums dark:border-slate-800"
    >
      <div>
        <div class="text-slate-500">Residual r(t)</div>
        <div class="font-mono text-slate-800 dark:text-slate-200">
          {{ sample.residual != null ? `${sample.residual.toFixed(2)} m/s²` : '—' }}
        </div>
      </div>
      <div>
        <div class="text-slate-500">z-score / CUSUM</div>
        <div class="font-mono text-slate-800 dark:text-slate-200">
          {{ sample.zScore != null ? sample.zScore.toFixed(2) : '—' }} /
          {{ sample.cusum.toFixed(1) }}
        </div>
      </div>
      <div>
        <div class="text-slate-500">Khoảng cách xe trước</div>
        <div class="font-mono text-slate-800 dark:text-slate-200">
          {{ sample.intervalS != null ? `${sample.intervalS.toFixed(2)} s` : 'Thoáng' }}
        </div>
      </div>
    </div>

    <!-- Lap summary footer -->
    <div
      v-if="summary"
      class="mt-3 flex items-center justify-between border-t border-slate-200 pt-2 text-xs text-slate-500 tabular-nums dark:border-slate-800/80 dark:text-slate-400"
    >
      <span>Tỉ lệ cả vòng:</span>
      <div class="flex items-center gap-3 font-medium">
        <span style="color: var(--aero-x-text)">X {{ summary.xPct }}%</span>
        <span style="color: var(--aero-z-text)">Z {{ summary.zPct }}%</span>
        <span style="color: var(--aero-unknown-text)">? {{ summary.unknownPct }}%</span>
      </div>
    </div>
  </div>
</template>
