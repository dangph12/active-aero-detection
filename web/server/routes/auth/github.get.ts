import { sendRedirect, useRuntimeConfig } from 'nuxt/server'

export default defineOAuthGitHubEventHandler({
  config: { emailRequired: false },
  async onSuccess(event, { user }) {
    const { adminGithubId } = useRuntimeConfig()
    const githubId = String(user.id)

    if (!adminGithubId || githubId !== adminGithubId) {
      await clearUserSession(event)
      return sendRedirect(
        event,
        `/admin/login?error=${adminGithubId ? 'not-authorized' : 'not-configured'}`,
      )
    }

    await setUserSession(event, {
      user: {
        githubId,
        role: 'admin',
      },
    })

    return sendRedirect(event, '/admin')
  },
  onError(event) {
    return sendRedirect(event, '/admin/login?error=oauth')
  },
})
