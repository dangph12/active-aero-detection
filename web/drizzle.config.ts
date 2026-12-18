import { config } from 'dotenv'
import { defineConfig } from 'drizzle-kit'

config({ path: '.env', override: false })
config({ path: '../server/.env', override: false })

export default defineConfig({
  out: './server/db/migrations',
  schema: './server/db/schema.ts',
  dialect: 'postgresql',
  dbCredentials: {
    url: process.env.DATABASE_URL!,
  },
})
