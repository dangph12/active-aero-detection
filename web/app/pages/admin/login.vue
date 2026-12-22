<script setup lang="ts">
const route = useRoute()
const error = computed(() => {
  const reason = route.query.error
  if (reason === 'not-authorized')
    return 'This GitHub account is not authorized to administer this app.'
  if (reason === 'not-configured') return 'Admin sign-in is not configured on the server.'
  if (reason === 'oauth') return 'GitHub sign-in failed. Please try again.'
  return null
})
</script>

<template>
  <main class="flex min-h-screen items-center justify-center bg-slate-50 p-6 dark:bg-slate-950">
    <UCard class="w-full max-w-md">
      <div class="space-y-5">
        <div>
          <h1 class="text-xl font-semibold text-slate-900 dark:text-white">Admin sign in</h1>
          <p class="mt-1 text-sm text-slate-500 dark:text-slate-400">
            Sign in with the GitHub account authorized for this app.
          </p>
        </div>

        <UAlert v-if="error" color="error" variant="subtle" :title="error" />

        <a
          href="/auth/github"
          class="flex w-full items-center justify-center rounded-lg bg-slate-900 px-4 py-2.5 text-sm font-semibold text-white hover:bg-slate-700 dark:bg-white dark:text-slate-900 dark:hover:bg-slate-200"
        >
          Continue with GitHub
        </a>
      </div>
    </UCard>
  </main>
</template>
