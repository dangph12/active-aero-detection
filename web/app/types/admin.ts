export interface AdminMeeting {
  meetingKey: number
  meetingName: string | null
  year: number | null
  countryName: string | null
}

export interface AdminSession {
  sessionKey: number
  meetingKey: number
  meetingName: string | null
  year: number | null
  sessionName: string | null
  loadedRunId: number | null
  telemetryLoaded: boolean
  driverCount: number
  detectionCounts: Record<string, number>
}

export interface AdminPipelineRun {
  runId: number
  meetingKey: number
  meetingName: string | null
  status: string
  startedAt: string
  finishedAt: string | null
  inputCount: number
  outputCount: number
  quarantinedCount: number
}

export interface AdminOverview {
  meetings: AdminMeeting[]
  sessions: AdminSession[]
  pipelineRuns: AdminPipelineRun[]
}

export interface AdminJob {
  jobId: number
  meetingKey: number
  jobType: 'ingest' | 'detect'
  status: 'queued' | 'running' | 'complete' | 'failed'
  sessionKeys: number[]
  progress: string | null
  result: { output?: string } | null
  error: string | null
  createdAt: string
  startedAt: string | null
  finishedAt: string | null
  updatedAt: string
}
