export const LEVELS = ['DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL']
export const COMPONENTS = ['CHECKOUT', 'PAYMENT', 'DATABASE', 'AUTH', 'API', 'QUEUE', 'CACHE']
export const EMPTY = { events: [], incidents: [], audit: [], metrics: null }

export const PRESETS = Object.freeze({
  payment: Object.freeze([
    { timestamp_utc: '2026-12-29T09:05:00Z', severity: 'CRITICAL', component: 'PAYMENT', message: 'Fictional demo: connection refused and dependency timeout' },
    { timestamp_utc: '2026-12-29T09:06:00Z', severity: 'ERROR', component: 'PAYMENT', message: 'Fictional demo: high latency and slow response' },
  ]),
  database: Object.freeze([
    { timestamp_utc: '2026-12-29T09:12:00Z', severity: 'WARNING', component: 'DATABASE', message: 'Fictional demo: high CPU and memory capacity' },
    { timestamp_utc: '2026-12-29T09:14:00Z', severity: 'ERROR', component: 'DATABASE', message: 'Fictional demo: health probe timeout' },
  ]),
})
export function filterIncidents(incidents, {status='all', component='all', severity='all'} = {}) {
  return incidents.filter(i => (status === 'all' || i.review_status === status)
      && (component === 'all' || i.component === component)
      && (severity === 'all' || i.severity === severity))
    .sort((a,b) => Number(b.review_status === 'pending') - Number(a.review_status === 'pending')
      || LEVELS.indexOf(b.severity) - LEVELS.indexOf(a.severity)
      || b.window_start.localeCompare(a.window_start))
}
export function chooseIncident(items, selected) {
  return items.find(x => x.incident_id === selected) ?? items[0] ?? null
}
export function utc(value, date=false) {
  const d = new Date(value)
  if (Number.isNaN(d.getTime())) return '—'
  return date ? d.toISOString().slice(0,16).replace('T',' ') + ' UTC' : d.toISOString().slice(11,16) + ' UTC'
}
export function percent(n) {
  return Number.isFinite(n) ? (n*100).toFixed(1) + '%' : '—'
}
export function formatStatus(s) {
  return {pending:'Pending review', approved:'Approved', rejected:'Rejected'}[s] || 'Unknown'
}
export function timeline(events) {
  return [...events].sort((a,b) => b.timestamp_utc.localeCompare(a.timestamp_utc) || a.event_id.localeCompare(b.event_id))
}
