/// <reference types="node" />
import '@testing-library/jest-dom/vitest'
import { afterAll, afterEach, beforeAll } from 'vitest'
import { webcrypto } from 'node:crypto'
import { server } from './msw-server'

// jsdom has no SubtleCrypto; PKCE needs SHA-256. Node's WebCrypto is the same API.
if (!globalThis.crypto?.subtle) {
  Object.defineProperty(globalThis, 'crypto', { value: webcrypto, configurable: true })
}

// MSW intercepts fetch at the network boundary — components/lib code
// calls the real api.ts functions, nothing component-level is mocked.
beforeAll(() => server.listen({ onUnhandledFrame: 'error' }))
afterEach(() => server.resetHandlers())
afterAll(() => server.close())
