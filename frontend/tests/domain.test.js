import test from 'node:test'
import assert from 'node:assert/strict'
import {filterIncidents,chooseIncident,percent,timeline,utc,PRESETS} from '../src/domain.js'
const g=(id,status,severity,component='PAYMENT',start='2026-12-29T09:00:00Z')=>({incident_id:id,review_status:status,severity,component,window_start:start})
test('pending work is first, then severity, latest window',()=>{
 const arr=[g('a','approved','CRITICAL'),g('b','pending','WARNING'),g('c','pending','ERROR'),g('d','pending','ERROR','PAYMENT','2026-12-29T09:10:00Z')]
 assert.deepEqual(filterIncidents(arr).map(x=>x.incident_id),['d','c','b','a'])
 assert.equal(arr[0].incident_id,'a')
})
test('combine review, component and severity filters',()=>{
 const arr=[g('a','approved','ERROR'),g('b','pending','ERROR'),g('c','pending','CRITICAL'),g('d','pending','ERROR','AUTH')]
 assert.deepEqual(filterIncidents(arr,{status:'pending',component:'PAYMENT',severity:'ERROR'}).map(x=>x.incident_id),['b'])
})
test('selected incident falls back safely when filtered or removed',()=>{
 const items=[g('a','pending','ERROR'),g('b','pending','WARNING')]
 assert.equal(chooseIncident(items,'b').incident_id,'b')
 assert.equal(chooseIncident(items,'missing').incident_id,'a')
 assert.equal(chooseIncident([],'b'),null)
})
test('UTC timestamp and percent report values faithfully',()=>{
 assert.equal(utc('2026-12-29T09:04:00+00:00',true),'2026-12-29 09:04 UTC')
 assert.equal(utc('2026-12-29T14:34:00+05:30'),'09:04 UTC')
 assert.equal(utc('bad'),'—')
 assert.equal(percent(9/14),'64.3%')
 assert.equal(percent(null),'—')
})
test('timeline ordering and presets reproducible',()=>{
 const a={event_id:'a',timestamp_utc:'2026-12-29T09:00:00Z'},b={event_id:'b',timestamp_utc:'2026-12-29T09:01:00Z'}
 assert.deepEqual(timeline([a,b]),[b,a])
 assert.equal(PRESETS.payment[0].message.startsWith('Fictional demo:'),true)
 assert.equal(PRESETS.database.length,2)
})
