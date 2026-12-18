import type { OrcaWorkerApi } from 'orca/worker'
import { execFile } from 'node:child_process'
import { fileURLToPath } from 'node:url'
import { homedir } from 'node:os'
import { randomBytes } from 'node:crypto'
import { createServer, type Server } from 'node:net'
import { mkdirSync, rmSync, chmodSync } from 'node:fs'

const file=fileURLToPath(new URL('./manage.py',import.meta.url))
const dir=homedir()+'/.orca/model-manager'
const addr=dir+'/worker.sock'
const nonce=randomBytes(32).toString('hex')
let server:Server|undefined
function run(query:any){
 return new Promise<any>((resolve)=>{
  const child=execFile('/usr/bin/python3',['-I','-B',file],{timeout:30000,maxBuffer:200000},(err,out)=>{
   try{if(!err)return resolve(JSON.parse(out))}catch{}
   resolve({error:'请检查 Python 3、Orca 和网络连接'})
  })
  child.stdin?.on('error',()=>{})
  child.stdin?.end(JSON.stringify({...query,nonce}))
 })
}
export default async function activate(orca:OrcaWorkerApi){
 // Offline validation must never claim a running installation's socket.
 if(!file.includes('/plugins/') && !file.includes('/plugin-dev/')){
  orca.panels.handle('models.manage',async()=>({ready:false}))
  return
 }
 mkdirSync(dir,{recursive:true,mode:0o700})
 chmodSync(dir,0o700)
 rmSync(addr,{force:true})
 server=createServer(s=>{
  s.setTimeout(4000,()=>s.destroy())
  s.on('error',()=>{})
  let buf='',done=false
  s.on('data',async chunk=>{
   if(done)return
   buf+=chunk.toString()
   if(buf.length>12000)return s.destroy()
   if(!buf.includes('\n'))return
   done=true
   try{
    const {id,op,key,auth}=JSON.parse(buf)
    if(op==='ping')return s.end('ok')
    if(!/^[a-f0-9]{64}$/.test(id))return s.destroy()
    const slot='api-'+id
    if(op==='read')return s.end(await orca.secrets.get(slot)||'')
    if(auth!==nonce)return s.destroy()
    if(op==='import')await orca.secrets.set(slot,key)
    else if(op==='delete')await orca.secrets.delete(slot)
    else return s.destroy()
    s.end('ok')
   }catch{s.destroy()}
  })
 })
 await new Promise<void>((ok,fail)=>server!.once('error',fail).listen(addr,ok))
 chmodSync(addr,0o600)
 async function restore(attempt=0){
  const result=await run({action:'start'})
  if(!result.error||!server?.listening)return
  if(attempt<5)setTimeout(()=>{if(server?.listening)void restore(attempt+1)},500*2**attempt)
  else orca.log('Model Manager could not restore launch settings. Check Orca runtime.')
 }
 await restore()
 orca.panels.handle('models.manage',async(q:any)=>run(q))
}
export async function deactivate(){
 if(!server)return
 server.close()
 await run({action:'stop'})
}
