import type { OrcaWorkerApi } from 'orca/worker'
import { execFile } from 'node:child_process'
import { fileURLToPath } from 'node:url'

export default function activate(orca: OrcaWorkerApi) {
  const file=fileURLToPath(new URL('./manage.py',import.meta.url))
  orca.panels.handle('models.manage',async (query:any) => {
    return await new Promise<any>((resolve)=>{
      const child=execFile('/usr/bin/python3',['-I','-B',file],{timeout:16000,maxBuffer:100000},(err,out)=>{
        try { if(!err) return resolve(JSON.parse(out)) } catch {}
        resolve({error:'执行失败，请检查本机 Python 3 和 Orca 版本'})
      })
      child.stdin?.on('error',()=>{})
      child.stdin?.end(JSON.stringify(query))
    })
  })
}
