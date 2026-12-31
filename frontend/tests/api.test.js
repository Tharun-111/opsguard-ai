import test from 'node:test'
import assert from 'node:assert/strict'
import {makeApi,ApiError} from '../src/api.js'
const response=(body,status=200)=>new Response(JSON.stringify(body),{status,headers:{'Content-Type':'application/json'}})
test('session token retained only as request header for scoped data',async()=>{
 const calls=[]
 const api=makeApi(async(path,opts)=>{calls.push([path,opts]);if(path==='/api/session')return response({session_token:'private'},201);return response({events:[],incidents:[],source:'fictional_demo'})})
 const session=await api.createSession()
 assert.equal(calls[0][1].headers['X-Demo-Session'],undefined)
 await api.snapshot(session.session_token)
 assert.equal(calls.length,2)
 for(const [path,opts] of calls.slice(1)){assert.equal(opts.headers['X-Demo-Session'],'private');assert.equal(path.includes('private'),false)}
})
test('ingest fixed JSON contract and review encoded ID',async()=>{
 const calls=[]
 const api=makeApi(async(path,opts)=>{calls.push([path,opts]);return response({})})
 await api.ingest('token',[{message:'Fictional'}]);await api.review('token','a/b','approve',3)
 assert.deepEqual(JSON.parse(calls[0][1].body),{fictional_demo:true,events:[{message:'Fictional'}]})
 assert.equal(calls[1][0],'/api/incidents/a%2Fb/review')
 assert.equal(calls[1][1].method,'POST')
 assert.deepEqual(JSON.parse(calls[1][1].body),{decision:'approve',evidence_version:3})
})
test('failed API errors avoid untrusted body content',async()=>{
 const api=makeApi(async()=>response({detail:'SECRET SHOULD NOT DISPLAY'},401))
 await assert.rejects(api.snapshot('bad'), e=>e instanceof ApiError&&e.status===401&&!e.message.includes('SECRET'))
})
test('network and malformed response errors', async()=>{
 await assert.rejects(makeApi(async()=>{throw new Error('Sensitive details')}).benchmark(),e=>e.status===0&&!e.message.includes('Sensitive'))
 await assert.rejects(makeApi(async()=>new Response('invalid')).benchmark(), e=>e.message.includes('unreadable'))
})
test('snapshot atomically fetches one endpoint and reset can release session',async()=>{
 const calls=[]
 const state={events:[],incidents:[],audit:[],metrics:{events:0}}
 const api=makeApi(async(path,opts)=>{calls.push([path,opts]);return response(path==='/api/snapshot'?state:{released:true})})
 assert.deepEqual(await api.snapshot('token'),state)
 assert.deepEqual(await api.releaseSession('token'),{released:true})
 assert.equal(calls.length,2)
 assert.equal(calls[0][0],'/api/snapshot')
 assert.equal(calls[1][0],'/api/session')
 assert.equal(calls[1][1].method,'DELETE')
 assert.equal(calls[1][1].headers['X-Demo-Session'],'token')
})
