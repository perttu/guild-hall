/**
 * Supabase Stub
 *
 * Temporary stub to maintain type compatibility while Supabase is being phased out.
 * This allows the codebase to compile while hooks are migrated to backend API calls.
 *
 * DO NOT USE THIS IN NEW CODE - Use @/services/api-client instead.
 */

// Mock user type that matches what old code expects
type MockUser = {
  id: string
  email: string
  [key: string]: any
}

// Create a chainable query builder interface
function createQueryBuilder() {
  const builder = {
    select: function(this: any, _columns?: string) {
      console.warn('⚠️ DEPRECATED: Supabase query accessed. This needs migration to backend API.')
      return this
    },
    insert: function(this: any, _data: any) {
      return this
    },
    update: function(this: any, _data: any) {
      return this
    },
    delete: function(this: any) {
      return this
    },
    eq: function(this: any, _column: string, _value: any) {
      return this
    },
    neq: function(this: any, _column: string, _value: any) {
      return this
    },
    in: function(this: any, _column: string, _values: any[]) {
      return this
    },
    order: function(this: any, _column: string, _options?: any) {
      return this
    },
    limit: function(this: any, _count: number) {
      return this
    },
    single: function(this: any) {
      return Promise.resolve({ data: null, error: null })
    },
    then: function(resolve: (value: { data: any[]; error: null }) => void) {
      return Promise.resolve({ data: [], error: null }).then(resolve)
    },
  }

  // Make it thenable (awaitable)
  return builder
}

// Stub createClient function that returns a mock client
export function createClient() {
  return {
    from: (_table: string) => createQueryBuilder(),
    rpc: (_fn: string, _params?: any) => Promise.resolve({ data: null, error: null }),
    auth: {
      getUser: () => Promise.resolve({ data: { user: null as MockUser | null }, error: null }),
      getSession: () => Promise.resolve({ data: { session: null }, error: null }),
      signInWithOAuth: (_options: any) => Promise.resolve({ data: null, error: null }),
      resetPasswordForEmail: (_email: string, _options?: any) => Promise.resolve({ data: null, error: null }),
      updateUser: (_attributes: any) => Promise.resolve({ data: null, error: null as { message: string } | null }),
      verifyOtp: (_params: any) => Promise.resolve({ error: null }),
      exchangeCodeForSession: (_code: string) => Promise.resolve({ error: null }),
      resend: (_params: any) => Promise.resolve({ error: null }),
    },
    storage: {
      from: (_bucket: string) => ({
        upload: (_path: string, _file: any, _options?: any) => Promise.resolve({ data: null, error: new Error('Storage not implemented') }),
        download: (_path: string) => Promise.resolve({ data: null, error: new Error('Storage not implemented') }),
        getPublicUrl: (_path: string) => ({ data: { publicUrl: '' } }),
        list: (_path?: string, _options?: any) => Promise.resolve({ data: [] as { name: string }[], error: new Error('Storage not implemented') }),
        remove: (_paths: string[]) => Promise.resolve({ data: null, error: new Error('Storage not implemented') }),
      }),
    },
    channel: (_name: string) => ({
      on: function(this: any) { return this },
      subscribe: () => ({ unsubscribe: () => {} }),
    }),
    removeChannel: (_channel: any) => Promise.resolve({ error: null }),
  }
}

// Export under different names for compatibility
export const createServiceClient = createClient
