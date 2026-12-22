import { createError, getRequestHeader, getRequestURL, useRuntimeConfig } from 'nuxt/server'
import type { RequestEvent } from 'nuxt/server'

export async function requireAdmin(event: RequestEvent) {
  const session = await requireUserSession(event, {
    status: 401,
    message: 'Admin authentication required',
  })
  const { adminGithubId } = useRuntimeConfig()

  if (!adminGithubId || session.user.role !== 'admin' || session.user.githubId !== adminGithubId) {
    throw createError({ statusCode: 403, statusMessage: 'Forbidden' })
  }

  return session.user
}

export function requireSameOrigin(event: RequestEvent) {
  const origin = getRequestHeader(event, 'origin')

  if (!origin || origin !== getRequestURL(event).origin) {
    throw createError({ statusCode: 403, statusMessage: 'Cross-origin request rejected' })
  }
}
