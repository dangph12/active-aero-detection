<script setup lang="ts">
import { computed, ref } from 'vue'
import type { AeroState, DriverInfo } from '~/types/replay'

const props = defineProps<{
  trackPoints: Array<[number, number]>
  zones: Array<{ code: string; segments: Array<Array<[number, number]>> }>
  drivers: DriverInfo[]
  focusDriverNumber: number
  focusPosition: { x: number; y: number } | null
  focusState: AeroState
  trafficPositions: Array<{
    driverNumber: number
    x: number
    y: number
    colour: string
    acronym: string
  }>
  circuitName: string | null
}>()

const emit = defineEmits<{
  selectDriver: [driverNumber: number]
}>()

const principalTransform = computed(() => {
  const pts = props.trackPoints
  if (pts.length < 2) return { mx: 0, my: 0, cos: 1, sin: 0 }
  let mx = 0
  let my = 0
  for (const [x, y] of pts) {
    mx += x
    my += -y
  }
  mx /= pts.length
  my /= pts.length

  let sxx = 0
  let syy = 0
  let sxy = 0
  for (const [x, y] of pts) {
    const dx = x - mx
    const dy = -y - my
    sxx += dx * dx
    syy += dy * dy
    sxy += dx * dy
  }
  const theta = 0.5 * Math.atan2(2 * sxy, sxx - syy)
  return { mx, my, cos: Math.cos(-theta), sin: Math.sin(-theta) }
})

function project(x: number, y: number): [number, number] {
  const { mx, my, cos, sin } = principalTransform.value
  const dx = x - mx
  const dy = -y - my
  return [dx * cos - dy * sin, dx * sin + dy * cos]
}

const bounds = computed(() => {
  if (props.trackPoints.length === 0) {
    return { minX: 0, maxX: 1000, minY: 0, maxY: 1000, padX: 40, padY: 40, span: 1000 }
  }
  let minX = Infinity
  let maxX = -Infinity
  let minY = Infinity
  let maxY = -Infinity
  for (const [rx, ry] of props.trackPoints) {
    const [x, y] = project(rx, ry)
    if (x < minX) minX = x
    if (x > maxX) maxX = x
    if (y < minY) minY = y
    if (y > maxY) maxY = y
  }
  const dx = Math.max(maxX - minX, 1)
  const dy = Math.max(maxY - minY, 1)
  const span = Math.max(dx, dy)
  return { minX, maxX, minY, maxY, padX: dx * 0.08, padY: dy * 0.11, span }
})

const viewBox = computed(() => {
  const { minX, maxX, minY, maxY, padX, padY } = bounds.value
  const w = maxX - minX + padX * 2
  const h = maxY - minY + padY * 2
  return `${minX - padX} ${minY - padY} ${w} ${h}`
})

const strokeScale = computed(() => bounds.value.span / 1000)

const trackPath = computed(() => {
  if (props.trackPoints.length === 0) return ''
  return (
    props.trackPoints
      .map(([rx, ry], i) => {
        const [x, y] = project(rx, ry)
        return `${i === 0 ? 'M' : 'L'}${x} ${y}`
      })
      .join(' ') + ' Z'
  )
})

const zonePaths = computed(() =>
  props.zones
    .filter((z) => z.segments.length > 0)
    .map((z) => {
      const paths = z.segments.map((seg) =>
        seg
          .map(([rx, ry], i) => {
            const [x, y] = project(rx, ry)
            return `${i === 0 ? 'M' : 'L'}${x} ${y}`
          })
          .join(' '),
      )
      const longest = z.segments.reduce((best, cur) => (cur.length > best.length ? cur : best))
      const midRaw = longest[Math.floor(longest.length / 2)]!
      const [labelX, labelY] = project(midRaw[0], midRaw[1])
      return { code: z.code, paths, labelX, labelY }
    }),
)

const projectedTraffic = computed(() =>
  props.trafficPositions.map((car) => {
    const [px, py] = project(car.x, car.y)
    return { ...car, px, py }
  }),
)

const projectedFocus = computed(() => {
  if (!props.focusPosition) return null
  const [px, py] = project(props.focusPosition.x, props.focusPosition.y)
  return { px, py }
})

const hoveredDriverNumber = ref<number | null>(null)

const hoveredCar = computed(
  () => projectedTraffic.value.find((c) => c.driverNumber === hoveredDriverNumber.value) ?? null,
)

const focusLabelOnLeft = computed(() => {
  if (!projectedFocus.value) return false
  return projectedFocus.value.px > bounds.value.maxX - 90 * strokeScale.value
})

const hoverTooltipBelow = computed(() => {
  if (!hoveredCar.value) return false
  return hoveredCar.value.py < bounds.value.minY + 65 * strokeScale.value
})

const focusDriver = computed(() =>
  props.drivers.find((d) => d.driverNumber === props.focusDriverNumber),
)

const focusStateHex = computed(() => {
  if (props.focusState === 'X_CONFIRMED') return '#34d399'
  if (props.focusState === 'Z_CONFIRMED') return '#38bdf8'
  return '#fbbf24'
})

const colorMode = useColorMode()
const isDark = computed(() => colorMode.value === 'dark')

const svgPalette = computed(() =>
  isDark.value
    ? {
        asphaltOuter: '#1e293b',
        asphaltInner: '#334155',
        badgeBg: '#020617',
        badgeText: '#fca5a5',
        tooltipBg: '#0f172a',
        tooltipText: '#f8fafc',
        carBorder: '#020617',
        carHoverBorder: '#f8fafc',
        focusLabel: '#f8fafc',
      }
    : {
        asphaltOuter: '#cbd5e1',
        asphaltInner: '#94a3b8',
        badgeBg: '#ffffff',
        badgeText: '#dc2626',
        tooltipBg: '#ffffff',
        tooltipText: '#0f172a',
        carBorder: '#ffffff',
        carHoverBorder: '#0f172a',
        focusLabel: '#0f172a',
      },
)

const focusTeamHex = computed(() => {
  const c = focusDriver.value?.teamColour
  return c ? `#${c.replace(/^#/, '')}` : '#f8fafc'
})
</script>

<template>
  <div
    class="relative flex h-full flex-col rounded-xl border border-slate-200 bg-white p-3 transition-colors dark:border-slate-800 dark:bg-slate-950/90"
  >
    <div
      class="mb-2 flex flex-wrap items-center justify-between gap-2 text-xs text-slate-500 dark:text-slate-400"
    >
      <div class="flex items-center gap-2">
        <span class="font-medium text-slate-900 dark:text-slate-200">{{
          circuitName ?? 'Bản đồ đường đua'
        }}</span>
        <span class="text-slate-400 dark:text-slate-500">· Bấm vào xe để đổi góc nhìn</span>
      </div>
      <div class="flex items-center gap-3">
        <span class="inline-flex items-center gap-1.5">
          <span class="h-1.5 w-5 rounded-full bg-red-500 shadow-[0_0_8px_rgba(239,68,68,0.8)]" />
          Straight Zone (A1–A{{ zones.length || 4 }})
        </span>
      </div>
    </div>

    <div class="relative flex min-h-[380px] flex-1 items-center justify-center">
      <svg
        v-if="trackPoints.length > 0"
        :viewBox="viewBox"
        class="h-[52vh] min-h-[380px] w-full select-none"
        preserveAspectRatio="xMidYMid meet"
      >
        <!-- Outer asphalt border -->
        <path
          :d="trackPath"
          fill="none"
          :stroke="svgPalette.asphaltOuter"
          :stroke-width="15 * strokeScale"
          stroke-linejoin="round"
          stroke-linecap="round"
        />
        <!-- Center asphalt -->
        <path
          :d="trackPath"
          fill="none"
          :stroke="svgPalette.asphaltInner"
          :stroke-width="8 * strokeScale"
          stroke-linejoin="round"
          stroke-linecap="round"
        />

        <!-- FIA Straight Mode zones (FIA red centerline + soft glow) -->
        <g v-for="z in zonePaths" :key="z.code">
          <path
            v-for="(d, idx) in z.paths"
            :key="`${z.code}-glow-${idx}`"
            :d="d"
            fill="none"
            stroke="#ef4444"
            stroke-opacity="0.22"
            :stroke-width="14 * strokeScale"
            stroke-linecap="round"
            stroke-linejoin="round"
          />
          <path
            v-for="(d, idx) in z.paths"
            :key="`${z.code}-line-${idx}`"
            :d="d"
            fill="none"
            stroke="#ef4444"
            stroke-opacity="0.92"
            :stroke-width="4.2 * strokeScale"
            stroke-linecap="round"
            stroke-linejoin="round"
          />
          <g class="pointer-events-none">
            <rect
              :x="z.labelX - 24 * strokeScale"
              :y="z.labelY - 46 * strokeScale"
              :width="48 * strokeScale"
              :height="26 * strokeScale"
              :rx="6 * strokeScale"
              :fill="svgPalette.badgeBg"
              fill-opacity="0.92"
              stroke="#ef4444"
              stroke-opacity="0.65"
              :stroke-width="1.8 * strokeScale"
            />
            <text
              :x="z.labelX"
              :y="z.labelY - 27 * strokeScale"
              text-anchor="middle"
              :fill="svgPalette.badgeText"
              :font-size="18 * strokeScale"
              font-weight="700"
            >
              {{ z.code }}
            </text>
          </g>
        </g>

        <!-- Other cars on track -->
        <g
          v-for="car in projectedTraffic"
          :key="car.driverNumber"
          class="cursor-pointer"
          @mouseenter="hoveredDriverNumber = car.driverNumber"
          @mouseleave="hoveredDriverNumber = null"
          @click="emit('selectDriver', car.driverNumber)"
        >
          <circle :cx="car.px" :cy="car.py" :r="18 * strokeScale" fill="transparent" />
          <circle
            :cx="car.px"
            :cy="car.py"
            :r="(hoveredDriverNumber === car.driverNumber ? 12 : 8.5) * strokeScale"
            :fill="car.colour"
            :stroke="
              hoveredDriverNumber === car.driverNumber
                ? svgPalette.carHoverBorder
                : svgPalette.carBorder
            "
            :stroke-width="2 * strokeScale"
            fill-opacity="0.92"
          />
        </g>

        <!-- Hover tooltip for traffic car (#num + 3-letter acronym) -->
        <g v-if="hoveredCar" class="pointer-events-none">
          <rect
            :x="hoveredCar.px - 58 * strokeScale"
            :y="
              hoverTooltipBelow
                ? hoveredCar.py + 18 * strokeScale
                : hoveredCar.py - 56 * strokeScale
            "
            :width="116 * strokeScale"
            :height="34 * strokeScale"
            :rx="8 * strokeScale"
            :fill="svgPalette.tooltipBg"
            fill-opacity="0.95"
            :stroke="hoveredCar.colour"
            :stroke-width="2.5 * strokeScale"
          />
          <text
            :x="hoveredCar.px"
            :y="
              hoverTooltipBelow
                ? hoveredCar.py + 42 * strokeScale
                : hoveredCar.py - 32 * strokeScale
            "
            text-anchor="middle"
            :fill="svgPalette.tooltipText"
            :font-size="22 * strokeScale"
            font-weight="700"
          >
            #{{ hoveredCar.driverNumber }} {{ hoveredCar.acronym }}
          </text>
        </g>

        <!-- Focus car -->
        <g v-if="projectedFocus">
          <circle
            :cx="projectedFocus.px"
            :cy="projectedFocus.py"
            :r="24 * strokeScale"
            :fill="focusStateHex"
            fill-opacity="0.24"
          />
          <circle
            :cx="projectedFocus.px"
            :cy="projectedFocus.py"
            :r="14 * strokeScale"
            :fill="focusTeamHex"
            :stroke="focusStateHex"
            :stroke-width="4.2 * strokeScale"
          />
          <text
            :x="
              focusLabelOnLeft
                ? projectedFocus.px - 22 * strokeScale
                : projectedFocus.px + 22 * strokeScale
            "
            :y="projectedFocus.py + 8 * strokeScale"
            :text-anchor="focusLabelOnLeft ? 'end' : 'start'"
            :fill="svgPalette.focusLabel"
            :font-size="24 * strokeScale"
            font-weight="700"
            class="pointer-events-none"
          >
            {{ focusDriver?.nameAcronym ?? `#${focusDriverNumber}` }}
          </text>
        </g>
      </svg>
    </div>
  </div>
</template>
