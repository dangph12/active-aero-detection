<template>
  <div class="flex flex-1 flex-col gap-3">
    <div class="grid flex-1 grid-cols-1 gap-3 lg:grid-cols-12">
      <!-- TrackMap skeleton with centered loading status -->
      <div
        class="relative flex min-h-[380px] flex-col rounded-xl border border-slate-200 bg-white p-4 lg:col-span-8 dark:border-slate-800 dark:bg-slate-950/90"
      >
        <div class="mb-3 flex items-center justify-between">
          <USkeleton class="h-4 w-52" />
          <USkeleton class="h-4 w-32" />
        </div>
        <div class="relative flex flex-1 flex-col items-center justify-center gap-3">
          <div
            class="flex h-12 w-12 items-center justify-center rounded-full border-2 border-emerald-500/30 border-t-emerald-400 animate-spin"
          />
          <div class="text-center">
            <p class="text-sm font-semibold text-slate-800 dark:text-slate-100">
              Đang tải dữ liệu Active Aero Replay
            </p>
            <p class="mt-0.5 text-xs text-slate-500 dark:text-slate-400">
              Đang đồng bộ bản đồ đường đua, vùng Straight Zone và telemetry 4 Hz...
            </p>
          </div>
        </div>
      </div>

      <!-- WingStatusCard skeleton -->
      <div
        class="flex flex-col justify-between rounded-xl border border-slate-200 bg-white p-4 lg:col-span-4 dark:border-slate-800 dark:bg-slate-950/90"
      >
        <div class="flex items-start justify-between gap-3">
          <div class="space-y-2">
            <USkeleton class="h-5 w-40" />
            <USkeleton class="h-3.5 w-24" />
          </div>
          <USkeleton class="h-6 w-24 rounded-md" />
        </div>

        <div
          class="my-3 grid grid-cols-12 items-center gap-3 rounded-lg border border-slate-200 bg-slate-50 p-3 dark:border-slate-800/80 dark:bg-slate-900/60"
        >
          <div class="col-span-6 flex flex-col items-center gap-2">
            <USkeleton class="h-14 w-36 rounded-md" />
            <USkeleton class="h-3.5 w-28" />
          </div>
          <div class="col-span-6 flex flex-col items-end gap-2">
            <USkeleton class="h-10 w-24" />
            <USkeleton class="h-4 w-16" />
          </div>
        </div>

        <div class="space-y-2">
          <USkeleton class="h-4 w-full" />
          <USkeleton class="h-4 w-4/5" />
        </div>

        <div class="mt-4 space-y-2.5">
          <USkeleton class="h-2.5 w-full rounded-full" />
          <USkeleton class="h-2.5 w-full rounded-full" />
        </div>

        <div
          class="mt-4 flex items-center justify-between border-t border-slate-200 pt-2.5 dark:border-slate-800"
        >
          <USkeleton class="h-3.5 w-20" />
          <USkeleton class="h-3.5 w-36" />
        </div>
      </div>
    </div>

    <!-- TelemetryTimeline skeleton -->
    <div
      class="rounded-xl border border-slate-200 bg-white px-3 py-2.5 dark:border-slate-800 dark:bg-slate-950/90"
    >
      <div class="mb-2 flex items-center justify-between">
        <USkeleton class="h-4 w-72" />
        <USkeleton class="h-3.5 w-36" />
      </div>
      <USkeleton class="mb-1.5 h-4 w-full rounded" />
      <USkeleton class="h-[126px] w-full rounded-lg" />
    </div>
  </div>
</template>
