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

const sensorDropout = computed(() => {
  const t = props.sample?.throttle
  const b = props.sample?.brake
  return (t != null && t > 100) || (b != null && b > 100)
})

const throttleValid = computed(() => {
  const v = props.sample?.throttle
  return v != null && v >= 0 && v <= 100
})

const brakeValid = computed(() => {
  const b = props.sample?.brake
  return b != null && b >= 0 && b <= 100
})

const throttlePct = computed(() => (throttleValid.value ? props.sample!.throttle! : 0))
const brakePct = computed(() => {
  if (!brakeValid.value) return 0
  const b = props.sample!.brake!
  return b > 1 ? b : b * 100
})

const teamHex = computed(() => {
  const c = props.driver?.teamColour
  return c ? `#${c.replace(/^#/, '')}` : 'var(--aero-wing-main)'
})
</script>

<template>
  <div
    class="flex h-full min-h-0 flex-col justify-between overflow-y-auto rounded-xl border border-slate-200 bg-white p-3.5 transition-colors dark:border-slate-800 dark:bg-slate-950/90"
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

    <!-- Hero Active Aero Wing visual + secondary live speed strip -->
    <div class="my-2 flex flex-col gap-2 border-y border-slate-200 py-2 dark:border-slate-800/80">
      <div class="flex flex-col items-center justify-center">
        <svg viewBox="0 0 260 108" class="h-28 w-full max-w-[320px]">
          <!-- Dynamic airflow streamlines -->
          <path
            d="M 10 24 Q 115 24 250 22"
            :stroke="stateInfo.colorVar"
            stroke-opacity="0.5"
            stroke-width="2.5"
            stroke-dasharray="9 6"
            fill="none"
          />
          <path
            d="M 10 52 Q 115 52 250 50"
            :stroke="stateInfo.colorVar"
            stroke-opacity="0.35"
            stroke-width="2.2"
            stroke-dasharray="9 6"
            fill="none"
          />
          <path
            d="M 10 82 Q 115 84 250 78"
            :stroke="stateInfo.colorVar"
            stroke-opacity="0.22"
            stroke-width="2"
            stroke-dasharray="7 6"
            fill="none"
          />
          <!-- Rear wing endplate / mounting pillar silhouette -->
          <path
            d="M 188 30 L 200 30 L 194 94 L 182 94 Z"
            fill="var(--aero-wing-main)"
            fill-opacity="0.35"
          />
          <!-- Main wing lower airfoil (solid bold cross-section) -->
          <path
            d="M 52 72 Q 118 82 192 66 Q 196 72 190 78 Q 116 94 50 80 Q 46 76 52 72 Z"
            fill="var(--aero-wing-main)"
          />
          <!-- Active upper flap (bold solid airfoil that pivots open/closed) -->
          <g
            :transform="`rotate(${flapAngle} 188 44)`"
            class="transition-transform duration-150 ease-out"
          >
            <path
              d="M 80 38 Q 134 42 190 36 Q 196 42 188 49 Q 132 54 78 47 Q 73 42 80 38 Z"
              :fill="stateInfo.colorVar"
            />
            <circle
              cx="188"
              cy="43"
              r="4.5"
              fill="var(--aero-surface-svg)"
              :stroke="stateInfo.colorVar"
              stroke-width="2.5"
            />
          </g>
        </svg>
        <span
          class="mt-0.5 text-center text-sm font-bold tracking-tight"
          :style="{ color: stateInfo.textColorVar }"
        >
          {{ stateInfo.title }}
        </span>
      </div>

      <!-- Quiet secondary telemetry strip (speed / gear / distance) -->
      <div class="flex items-baseline justify-between px-1">
        <div class="flex items-baseline gap-1.5">
          <span
            class="font-mono text-2xl font-bold tracking-tight text-slate-900 tabular-nums dark:text-slate-100"
          >
            {{ displaySpeed }}
          </span>
          <span class="text-xs font-medium text-slate-600 dark:text-slate-400">km/h</span>
        </div>
        <div
          class="flex items-center gap-2 text-xs text-slate-600 tabular-nums dark:text-slate-400"
        >
          <span
            class="rounded bg-slate-200 px-1.5 py-0.5 font-mono font-semibold text-slate-800 dark:bg-slate-800 dark:text-slate-200"
          >
            G{{ sample?.nGear ?? '-' }}
          </span>
          <span v-if="sample?.sLap != null">{{ Math.round(sample.sLap) }} m</span>
        </div>
      </div>
    </div>

    <!-- Plain Vietnamese explanation -->
    <p class="min-h-10 text-sm leading-snug text-slate-700 dark:text-slate-300">
      {{ stateInfo.description }}
    </p>

    <!-- Throttle / Brake bars (replaced in-place on dropout so card height never shifts) -->
    <div class="mt-2.5 flex min-h-10 flex-col justify-center space-y-1.5">
      <div
        v-if="sensorDropout"
        class="flex h-10 items-center justify-center rounded border px-2.5 text-xs font-medium"
        style="
          color: var(--aero-unknown-text);
          background-color: var(--aero-unknown-band);
          border-color: var(--aero-unknown);
        "
      >
        <span>Mất tín hiệu cảm biến bàn đạp từ xe</span>
      </div>
      <template v-else>
        <div class="flex items-center gap-2 text-xs">
          <span class="w-12 text-slate-500 dark:text-slate-400">Ga</span>
          <div class="h-2 flex-1 overflow-hidden rounded-full bg-slate-200 dark:bg-slate-800">
            <div
              class="h-full transition-all duration-75"
              :style="{ width: `${throttlePct}%`, backgroundColor: 'var(--aero-throttle)' }"
            />
          </div>
          <span class="w-9 text-right font-mono text-slate-700 tabular-nums dark:text-slate-300">
            {{ throttleValid ? `${Math.round(throttlePct)}%` : '—' }}
          </span>
        </div>
        <div class="flex items-center gap-2 text-xs">
          <span class="w-12 text-slate-500 dark:text-slate-400">Phanh</span>
          <div class="h-2 flex-1 overflow-hidden rounded-full bg-slate-200 dark:bg-slate-800">
            <div
              class="h-full transition-all duration-75"
              :style="{ width: `${brakePct}%`, backgroundColor: 'var(--aero-brake)' }"
            />
          </div>
          <span class="w-9 text-right font-mono text-slate-700 tabular-nums dark:text-slate-300">
            {{ brakeValid ? `${Math.round(brakePct)}%` : '—' }}
          </span>
        </div>
      </template>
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
