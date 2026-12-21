<script setup lang="ts">
import { computed, ref } from 'vue'
import type { AeroState, ReplaySample } from '~/types/replay'

const props = defineProps<{
  samples: ReplaySample[]
  durationS: number
  currentTime: number
  showTechnical: boolean
}>()

const emit = defineEmits<{
  seek: [timeS: number]
}>()

const chartRef = ref<HTMLDivElement | null>(null)
const W = 1000
const H = 136
const PAD_T = 6
const PAD_B = 6
const INNER_H = H - PAD_T - PAD_B
const MAX_SPEED = 365

function ratioOf(t: number): number {
  const dur = Math.max(props.durationS, 1)
  return Math.min(Math.max(t, 0), dur) / dur
}

function xOf(t: number): number {
  return ratioOf(t) * W
}

function yOfSpeed(v: number): number {
  const clamped = Math.min(Math.max(v, 0), MAX_SPEED)
  return PAD_T + INNER_H - (clamped / MAX_SPEED) * INNER_H
}

function yOfResidual(r: number): number {
  const clamped = Math.min(Math.max(r, -2.5), 2.5)
  return PAD_T + INNER_H / 2 - (clamped / 2.5) * (INNER_H * 0.42)
}

const stateBands = computed(() => {
  const bands: Array<{ x1: number; x2: number; state: AeroState }> = []
  const list = props.samples
  if (list.length === 0) return bands
  let start = list[0]!
  let prev = list[0]!
  for (let i = 1; i < list.length; i++) {
    const cur = list[i]!
    if (cur.state !== start.state) {
      bands.push({ x1: xOf(start.t), x2: xOf(cur.t), state: start.state })
      start = cur
    }
    prev = cur
  }
  bands.push({ x1: xOf(start.t), x2: xOf(prev.t), state: start.state })
  return bands
})

const zoneStrips = computed(() => {
  const bands: Array<{ leftPct: number; widthPct: number; code: string }> = []
  const list = props.samples
  let startT: number | null = null
  let code: string | null = null
  for (const s of list) {
    if (s.zone !== code) {
      if (code && startT != null) {
        const l = ratioOf(startT) * 100
        const r = ratioOf(s.t) * 100
        bands.push({ leftPct: l, widthPct: Math.max(0.5, r - l), code })
      }
      code = s.zone
      startT = s.zone ? s.t : null
    }
  }
  const last = list[list.length - 1]
  if (code && startT != null && last) {
    const l = ratioOf(startT) * 100
    const r = ratioOf(last.t) * 100
    bands.push({ leftPct: l, widthPct: Math.max(0.5, r - l), code })
  }
  return bands
})

const speedPath = computed(() => {
  const pts = props.samples.filter((s) => s.speed != null)
  if (pts.length < 2) return ''
  return pts
    .map((s, i) => `${i === 0 ? 'M' : 'L'}${xOf(s.t).toFixed(1)} ${yOfSpeed(s.speed!).toFixed(1)}`)
    .join(' ')
})

const residualPath = computed(() => {
  if (!props.showTechnical) return ''
  let d = ''
  let open = false
  for (const s of props.samples) {
    if (s.residual == null) {
      open = false
      continue
    }
    d += `${open ? 'L' : 'M'}${xOf(s.t).toFixed(1)} ${yOfResidual(s.residual).toFixed(1)} `
    open = true
  }
  return d
})

const playheadPct = computed(() => ratioOf(props.currentTime) * 100)

function bandFill(state: AeroState): string {
  if (state === 'X_CONFIRMED') return 'var(--aero-x-band)'
  if (state === 'Z_CONFIRMED') return 'var(--aero-z-band)'
  return 'var(--aero-unknown-band)'
}

function handlePointer(event: MouseEvent) {
  const el = chartRef.value
  if (!el) return
  const rect = el.getBoundingClientRect()
  const ratio = Math.min(1, Math.max(0, (event.clientX - rect.left) / rect.width))
  emit('seek', ratio * props.durationS)
}
</script>

<template>
  <div
    class="shrink-0 rounded-xl border border-slate-200 bg-white px-3 py-2 transition-colors dark:border-slate-800 dark:bg-slate-950/90"
  >
    <div
      class="mb-1.5 flex flex-wrap items-center justify-between gap-2 text-xs text-slate-500 dark:text-slate-400"
    >
      <div class="flex items-center gap-3">
        <span class="font-medium text-slate-900 dark:text-slate-200"
          >Timeline tốc độ & trạng thái Active Aero</span
        >
        <span class="inline-flex items-center gap-1">
          <span class="h-2.5 w-2.5 rounded-sm" style="background-color: var(--aero-x)" /> Cánh mở
          (X)
        </span>
        <span class="inline-flex items-center gap-1">
          <span class="h-2.5 w-2.5 rounded-sm" style="background-color: var(--aero-z)" /> Cánh đóng
          (Z)
        </span>
        <span class="inline-flex items-center gap-1">
          <span class="h-2.5 w-2.5 rounded-sm" style="background-color: var(--aero-unknown)" />
          Chưa rõ (?)
        </span>
        <span
          v-if="showTechnical"
          class="inline-flex items-center gap-1"
          style="color: var(--aero-residual)"
        >
          <span class="h-0.5 w-3" style="background-color: var(--aero-residual)" /> Residual r(t)
        </span>
      </div>
      <span class="text-slate-600 dark:text-slate-400">Bấm lên biểu đồ để tua nhanh</span>
    </div>

    <div class="flex items-stretch gap-2">
      <!-- Crisp HTML Y-axis labels (never stretched, >= 11px) -->
      <div
        class="relative w-7 shrink-0 pt-5 text-right font-mono text-[11px] text-slate-600 tabular-nums select-none dark:text-slate-400"
      >
        <span
          v-for="v in [300, 200, 100]"
          :key="`yl-${v}`"
          class="absolute right-0 -translate-y-1/2"
          :style="{ top: `calc(20px + ${(yOfSpeed(v) / H) * 100}% * (1 - 20 / 150))` }"
        >
          {{ v }}
        </span>
      </div>

      <!-- Interactive plot area -->
      <div ref="chartRef" class="relative flex-1 cursor-pointer select-none" @click="handlePointer">
        <!-- Crisp HTML Straight Zone strips (>= 11px, high contrast) -->
        <div class="relative mb-1 h-[18px] w-full">
          <div
            v-for="(z, idx) in zoneStrips"
            :key="`zb-${idx}`"
            class="absolute top-0 flex h-[18px] items-center justify-center overflow-hidden rounded border px-1 text-[11px] font-bold"
            :style="{
              left: `${z.leftPct}%`,
              width: `${z.widthPct}%`,
              color: 'var(--aero-zone-text)',
              backgroundColor: 'var(--aero-zone-glow)',
              borderColor: 'var(--aero-zone)',
            }"
          >
            {{ z.code }}
          </div>
        </div>

        <!-- Pure geometry SVG (curves + bands + grid) -->
        <div class="relative h-[104px] w-full">
          <svg :viewBox="`0 0 ${W} ${H}`" class="h-full w-full" preserveAspectRatio="none">
            <!-- State background bands -->
            <rect
              v-for="(b, idx) in stateBands"
              :key="`sb-${idx}`"
              :x="b.x1"
              :y="PAD_T"
              :width="Math.max(1, b.x2 - b.x1)"
              :height="INNER_H"
              :fill="bandFill(b.state)"
            />

            <!-- Horizontal grid lines -->
            <line
              v-for="v in [100, 200, 300]"
              :key="`g-${v}`"
              :x1="0"
              :x2="W"
              :y1="yOfSpeed(v)"
              :y2="yOfSpeed(v)"
              stroke="var(--aero-grid)"
              stroke-dasharray="4 4"
            />

            <!-- Optional residual curve -->
            <path
              v-if="showTechnical && residualPath"
              :d="residualPath"
              fill="none"
              stroke="var(--aero-residual)"
              stroke-width="1.5"
              stroke-opacity="0.9"
              vector-effect="non-scaling-stroke"
            />

            <!-- Speed curve -->
            <path
              v-if="speedPath"
              :d="speedPath"
              fill="none"
              stroke="var(--aero-speed-line)"
              stroke-width="2"
              stroke-linejoin="round"
              vector-effect="non-scaling-stroke"
            />
          </svg>

          <!-- Crisp HTML playhead cursor -->
          <div
            class="pointer-events-none absolute top-0 bottom-0 w-0.5 -translate-x-1/2"
            :style="{ left: `${playheadPct}%`, backgroundColor: 'var(--aero-playhead)' }"
          >
            <span
              class="absolute -top-1 left-1/2 h-2 w-2 -translate-x-1/2 rounded-full"
              style="background-color: var(--aero-playhead)"
            />
          </div>
        </div>
      </div>
    </div>
  </div>
</template>
