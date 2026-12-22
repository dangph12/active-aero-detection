// https://nuxt.com/docs/api/configuration/nuxt-config
export default defineNuxtConfig({
  compatibilityDate: '2025-07-15',
  future: {
    compatibilityVersion: 5,
  },
  experimental: {
    typedPages: false,
  },
  devtools: { enabled: true },
  modules: ['@nuxt/ui', 'nuxt-auth-utils'],
  css: ['~/assets/css/main.css'],
  nitro: {
    experimental: {
      websocket: true,
    },
  },
  runtimeConfig: {
    databaseUrl: process.env.DATABASE_URL ?? '',
    adminGithubId: '',
    adminPythonExecutable: '',
    oauth: {
      github: {
        clientId: '',
        clientSecret: '',
      },
    },
  },
})
