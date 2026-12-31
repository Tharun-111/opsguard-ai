export class ApiError extends Error {
  constructor(status, message) {
    super(message); this.name = 'ApiError'; this.status = status
  }
}
export function makeApi(fetchImpl = globalThis.fetch) {
  async function request(path, { method='GET', token, body } = {}) {
    const headers = { Accept: 'application/json' }
    if (body !== undefined) headers['Content-Type'] = 'application/json'
    if (token) headers['X-Demo-Session'] = token
    let response
    try {
      response = await fetchImpl(path, { method, headers, cache:'no-store', ...(body !== undefined ? {body:JSON.stringify(body)} : {}) })
    } catch {
      throw new ApiError(0,'Cannot connect to the demo server. Check the connection and try again.')
    }
    if (!response.ok) {
      const msg = {
        401: 'Demo session expired or is no longer available. Start a new session.',
        403: 'Cross-site request denied.',
        409: 'The review or session changed. Refresh the data before trying again.',
        413: 'This payload is too large.',
        422: 'Invalid fictional example.',
        503: 'The demo is at capacity. Please retry later.',
      }[response.status] || 'The server could not complete this request.'
      throw new ApiError(response.status,msg)
    }
    try { return await response.json() }
    catch { throw new ApiError(response.status,'The server returned an unreadable response.') }
  }
  return {
    createSession: () => request('/api/session',{method:'POST'}),
    releaseSession: (token) => request('/api/session',{method:'DELETE',token}),
    snapshot: (token) => request('/api/snapshot',{token}),
    benchmark: () => request('/api/benchmark'),
    ingest: (token,events) => request('/api/events',{method:'POST',token,body:{fictional_demo:true,events}}),
    review: (token,id,decision,evidenceVersion) => request('/api/incidents/'+encodeURIComponent(id)+'/review',{method:'POST',token,body:{decision,evidence_version:evidenceVersion}}),
  }
}
