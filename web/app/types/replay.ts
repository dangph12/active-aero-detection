export type AeroState = 'X_CONFIRMED' | 'Z_CONFIRMED' | 'UNKNOWN'
export type DetectionMode = 'ZONE_CONSTRAINED' | 'UNCONSTRAINED'

export interface DriverInfo {
  driverNumber: number
  nameAcronym: string | null
  fullName: string | null
  teamName: string | null
  teamColour: string | null
}

export interface SessionItem {
  sessionKey: number
  sessionName: string | null
  meetingKey: number
  meetingName: string | null
  circuitName: string | null
  countryName: string | null
  year: number | null
  minLap: number
  maxLap: number
  defaultLapNumber: number
  defaultDriverNumber: number
  drivers: DriverInfo[]
}

export interface ReplaySample {
  t: number
  x: number | null
  y: number | null
  speed: number | null
  throttle: number | null
  brake: number | null
  nGear: number | null
  sLap: number | null
  zone: string | null
  state: AeroState
  maskReason: string | null
  flag: string
  residual: number | null
  zScore: number | null
  cusum: number
  intervalS: number | null
  refined?: 'backshift' | 'hold' | null
}

export interface ReplayPayload {
  session: {
    sessionKey: number
    sessionName: string | null
    meetingKey: number
    meetingName: string | null
    circuitName: string | null
    year: number | null
  }
  mode: DetectionMode
  lapNumber: number
  tStartMs: number
  tEndMs: number
  durationS: number
  focusDriver: DriverInfo | null
  drivers: DriverInfo[]
  summary: {
    totalSamples: number
    xPct: number
    zPct: number
    unknownPct: number
  }
  track: {
    totalLengthM: number | null
    points: Array<[number, number]>
    zones: Array<{ code: string; segments: Array<Array<[number, number]>> }>
  }
  samples: ReplaySample[]
  traffic: Record<string, Array<[number, number, number]>>
  leaderboard: Record<
    string,
    Array<[number, number | null, number | null, number | null, number | null]>
  >
}

const MASK_LABELS: Record<string, string> = {
  SC_VSC: 'xe an toàn (SC/VSC)',
  BRAKE: 'đang phanh',
  PARTIAL_THROTTLE: 'chưa đạp lút ga',
  GEAR_SHIFT: 'vừa chuyển số (±0.5s)',
  HIGH_CURVATURE: 'đang ôm cua (lực ngang lớn)',
  LOW_SPEED: 'tốc độ thấp (< 240 km/h)',
  MISSING_SIGNAL: 'thiếu dữ liệu telemetry',
}

const FLAG_LABELS: Record<string, string> = {
  CLOSE_TOW: 'núp gió gần xe trước (≤ 1.2s)',
  SUPERCLIP_GUARD: 'cắt điện / sạc pin ERS ở tốc độ cao',
  OUTSIDE_FIA_ZONE: 'ngoài Straight Zone',
  FALLBACK_BASELINE: 'dùng mô hình chuẩn chung',
}

export function describeAeroState(sample: ReplaySample | null): {
  title: string
  description: string
  colorVar: string
  textColorVar: string
} {
  if (!sample) {
    return {
      title: 'Đang tải dữ liệu...',
      description: 'Chọn chặng đua và bấm Bắt đầu để xem trực quan Active Aero.',
      colorVar: 'var(--aero-wing-main)',
      textColorVar: 'var(--aero-wing-main)',
    }
  }
  if (sample.state === 'X_CONFIRMED') {
    const zoneTxt = sample.zone ? ` trong Straight Zone ${sample.zone}` : ' (ngoài Straight Zone)'
    return {
      title: 'Cánh mở — Tăng tốc đoạn thẳng',
      description: `Cánh gió mở phẳng giảm lực cản, xe vọt tốc độ rõ rệt${zoneTxt}.`,
      colorVar: 'var(--aero-x)',
      textColorVar: 'var(--aero-x-text)',
    }
  }
  if (sample.state === 'Z_CONFIRMED') {
    return {
      title: 'Cánh đóng — Bám cua',
      description: sample.zone
        ? `Xe đang ở Straight Zone ${sample.zone} nhưng gia tốc khớp trạng thái cánh đóng (hoặc đang tiết kiệm/sạc điện ERS).`
        : 'Cánh gió đóng để tạo lực ép giữ xe bám mặt đường.',
      colorVar: 'var(--aero-z)',
      textColorVar: 'var(--aero-z-text)',
    }
  }
  const maskText = sample.maskReason ? (MASK_LABELS[sample.maskReason] ?? sample.maskReason) : null
  const flagText = sample.flag !== 'NONE' ? (FLAG_LABELS[sample.flag] ?? sample.flag) : null
  const reason = [maskText, flagText].filter(Boolean).join(' · ')
  return {
    title: 'Chưa đủ cơ sở kết luận',
    description: reason
      ? `Tạm giữ trạng thái không chắc chắn vì: ${reason}.`
      : 'Tín hiệu gia tốc đang chuyển tiếp.',
    colorVar: 'var(--aero-unknown)',
    textColorVar: 'var(--aero-unknown-text)',
  }
}

export function formatLapClock(seconds: number): string {
  const safe = Math.max(0, seconds)
  const mins = Math.floor(safe / 60)
  const rem = safe - mins * 60
  return `${mins}:${rem.toFixed(1).padStart(4, '0')}`
}

function isBraking(sample: ReplaySample): boolean {
  return (sample.brake ?? 0) > 0
}

function isZoneCloseTrigger(sample: ReplaySample): boolean {
  if (isBraking(sample)) return true
  if (sample.throttle != null && sample.throttle < 85) return true
  return sample.maskReason === 'HIGH_CURVATURE' || sample.maskReason === 'SC_VSC'
}

function canBackshiftInto(sample: ReplaySample): boolean {
  if (isBraking(sample)) return false
  if (sample.throttle != null && sample.throttle < 90) return false
  return sample.maskReason !== 'HIGH_CURVATURE' && sample.maskReason !== 'SC_VSC'
}

function refineZonePassage(
  out: ReplaySample[],
  start: number,
  end: number,
  backshiftS: number,
): void {
  let firstX = -1
  for (let k = start; k < end && firstX === -1; k++) {
    if (out[k]!.state === 'X_CONFIRMED') firstX = k
  }
  if (firstX === -1) return

  const firstT = out[firstX]!.t
  let backIdx = firstX - 1
  while (
    backIdx >= start &&
    firstT - out[backIdx]!.t <= backshiftS &&
    canBackshiftInto(out[backIdx]!)
  ) {
    if (out[backIdx]!.state !== 'X_CONFIRMED') {
      out[backIdx]!.state = 'X_CONFIRMED'
      out[backIdx]!.refined = 'backshift'
    }
    backIdx -= 1
  }

  let fwdIdx = firstX + 1
  while (fwdIdx < end && !isZoneCloseTrigger(out[fwdIdx]!)) {
    if (out[fwdIdx]!.state !== 'X_CONFIRMED') {
      out[fwdIdx]!.state = 'X_CONFIRMED'
      out[fwdIdx]!.refined = 'hold'
    }
    fwdIdx += 1
  }
}

/**
 * Offline (non-causal) replay refinement for FIA Straight Mode passages:
 * 1. Back-shift onset up to `backshiftS` (default 2.0s) within the same zone while full-throttle & not cornering/braking.
 * 2. Hold X_CONFIRMED forward through speed plateaus/ERS clipping until braking, throttle lift, cornering, or zone exit.
 */
export function refineReplaySamples(samples: ReplaySample[], backshiftS = 2.0): ReplaySample[] {
  const out = samples.map((s) => ({ ...s, refined: null as ReplaySample['refined'] }))
  let i = 0
  while (i < out.length) {
    const zone = out[i]!.zone
    if (!zone) {
      i += 1
      continue
    }
    let j = i + 1
    while (j < out.length && out[j]!.zone === zone && out[j]!.t - out[j - 1]!.t <= 1.5) {
      j += 1
    }
    refineZonePassage(out, i, j, backshiftS)
    i = j
  }
  return out
}
