import {atom, read, set, Box, Stack, Row, Text, Badge, Button, Heading, Separator, Input, Switch, Select, plugin} from 'orca'
const detail=atom(false)
const data=atom<any>(null),busy=atom(false),info=atom(''),dirty=atom(false),adding=atom(false)
const id=atom(''),label=atom(''),found=atom<string[]>([]),err=atom(false)
const editing=atom(false),pid=atom(''),name=atom(''),url=atom(''),token=atom(''),model=atom(''),remove=atom('')
function form(p:any){
 set(editing,true);set(pid,p?.pid||'');set(name,p?.name||'');set(url,p?.url||'');set(token,'');set(model,'');set(info,'');set(remove,'')
}
async function call(action:string,extra:any={}){
 if(read(busy))return
 set(busy,true);set(info,'');set(err,false)
 try{
  const r=await plugin.request('models.manage',{action,client:read(data)?.client||'codex',rev:read(data)?.rev||'',...extra})
  if(r.error)throw Error(r.error)
  if(r.client!==read(data)?.client||!r.ready)set(detail,false)
  set(data,r);set(token,'');set(dirty,false);set(remove,'');set(found,[]);if(action==='read'&&extra.pid)set(detail,true)
  if(['upsert','activate','delete','read'].includes(action)){
   set(editing,false);set(token,'');set(adding,false);set(id,'');set(label,'')
   if(action==='upsert'){set(url,'');set(model,'');set(name,'')}
   if(action!=='read')set(info,r.warning||(action==='activate'?'已启用，请新建聊天。':'供应商列表已更新'))
  }
  if(action==='probe')set(info,'测试成功 · '+r.tested+' 已回复“你好”测试消息')
  if(action==='catalog'){set(found,r.available);set(info,'获取到 '+r.available.length+' 个型号')}
  if(action==='save'||action==='toggle')set(info,'已保存，请新建聊天。模型菜单可能有短暂缓存。')
  if(action==='upsert'&&r.available)set(found,r.available)
 }catch(e){set(err,true);set(info,e instanceof Error?e.message:'操作失败')}
 finally{set(busy,false)}
}
export function setup(){void call('read')}
function edit(rows:any[],selected?:string){
 set(data,{...read(data),rows,default:selected||read(data).default});set(dirty,true);set(info,'')
}
function add(){
 const key=read(id).trim()
 if(!key||read(data).rows.some((r:any)=>r.id===key)){set(err,true);set(info('请填写未添加的型号'));return}
 edit([...read(data).rows,{id:key,label:read(label).trim()||key,clients:[read(data).client]}])
 set(adding,false);set(id,'');set(label,'')
}
export default function Panel(){
 const d=read(data),lock=read(busy),changed=read(dirty)
 const clients=['codex','claude']
 const title=(k:string)=>k==='codex'?'Codex':'Claude Code'
 const current=d?.profiles?.find((p:any)=>p.pid===d.active)
 return <Stack gap="md">
  <Row justify="between"><Heading>模型路由</Heading><Button size="sm" variant="ghost" disabled={lock} onPress={()=>call('read')}>{changed?'撤销更改':'刷新'}</Button></Row>
  {read(info)?<Text tone={read(err)?'danger':'success'}>{read(info)}</Text>:null}
  {!d?<Text muted>正在检查本机配置…</Text>:!d.ready?<Stack>
   <Box background="card" padding="md" radius="lg" gap="md" border>
    <Row>{clients.map(k=><Button key={k} disabled={lock} variant={k===d.client?"solid":"ghost"} onPress={()=>call("read",{client:k})}>{title(k)}</Button>)}</Row>
    <Text muted>只接入 {title(d.client)}，自动获取模型。</Text>
    <Input label="API Base URL" value={read(url)} onChange={v=>set(url,v)} placeholder="https://api.example.com/v1"/>
    {read(url).trim().startsWith('http:')?<Text tone="danger">HTTP 会明文传输密钥和对话。</Text>:null}
    <Input type="password" label="API Key" value={read(token)} onChange={v=>set(token,v)} placeholder="请输入 API Key"/>
    <Button variant="ghost" size="sm" onPress={()=>set(adding,!read(adding))}>{read(adding)?'收起设置':'手动指定模型（可选）'}</Button>
    {read(adding)?<Input label="模型 ID" value={read(model)} onChange={v=>set(model,v)} placeholder="跳过 /models 查询"/>:null}
    <Button disabled={lock||!read(url).trim()||!read(token).trim()} onPress={()=>call('upsert',{pid:'',url:read(url),key:read(token),model:read(adding)?read(model):''})}>{lock?'正在连接…':'保存并接入'}</Button>
    <Text muted size="xs">需支持 OpenAI Responses。部分 Claude 请求还需 Messages。选择第三方模型会发送对话历史。</Text>
   </Box>
  </Stack>:<Stack gap="md">
   {read(editing)?<Stack gap="sm">
    <Heading>{read(pid)?'编辑供应商':'新增供应商'}</Heading>
    <Text muted size="xs">仅修改 {title(d.client)} 的配置。</Text>
    <Input label="供应商名称" value={read(name)} onChange={v=>set(name,v)} placeholder="例如 公司网关"/>
    <Input label="API Base URL" value={read(url)} onChange={v=>set(url,v)} placeholder="https://api.example.com/v1"/>
    <Text muted size="xs">根地址自动补 /v1。需支持 OpenAI Responses，Claude 部分请求还需要 Messages。</Text>
    {read(url).trim().startsWith('http:')?<Text tone="danger">HTTP 会明文发送密钥和对话。</Text>:null}
    <Input type="password" label="API Key" value={read(token)} onChange={v=>set(token,v)} placeholder={read(pid)?'留空保留，换地址须重填':'请输入密钥'}/>
    {!read(pid)?<Input label="模型 ID" value={read(model)} onChange={v=>set(model,v)} placeholder="留空自动获取"/>:<Text muted size="xs">启用后可在模型分配中调整型号。</Text>}
    <Row><Button disabled={lock} onPress={()=>call('upsert',{pid:read(pid),name:read(name),url:read(url),key:read(token),model:read(model)})}>保存供应商</Button><Button variant="ghost" disabled={lock} onPress={()=>{set(editing,false);set(token,'');set(info,'')}}>取消</Button></Row>
   </Stack>:<Stack gap="md">
    <Box direction="row" gap="sm">
     {clients.map(k=><Box key={k} grow padding="sm" radius="md" border={k===d.client?'accent':true} background={k===d.client?'accent':'card'} gap="xs">
      <Button variant={k===d.client?'solid':'ghost'} size="sm" disabled={lock||changed} onPress={()=>call('read',{client:k})}>{title(k)}</Button>
      <Text size="xs">{d.states[k]==='on'?'已开启':d.states[k]==='other'?'其他启动器':'官方默认'}</Text>
     </Box>)}
    </Box>
    {read(detail)?<Row justify="between"><Button variant="ghost" size="sm" disabled={lock||changed} onPress={()=>set(detail,false)}>‹ 供应商</Button><Heading>{current.name}</Heading></Row>:<Stack gap="md">
     <Switch label={title(d.client)+' 模型菜单'} checked={d.states[d.client]==='on'} disabled={lock||d.states[d.client]==='other'} onChange={v=>call('toggle',{enabled:v})}/>
     <Row justify="between"><Heading>供应商</Heading><Button disabled={lock} onPress={()=>form(null)}>＋ 新增</Button></Row>
     {d.profiles.map((p:any)=><Box key={p.pid} background="card" border radius="md" padding="md" gap="sm">
      <Row justify="between"><Heading>{p.name}</Heading><Text muted>{p.count} 个模型</Text></Row>
      <Text size="xs">{p.url}</Text>
      <Row><Button size="sm" disabled={lock} onPress={()=>call('read',{pid:p.pid})}>管理模型</Button><Button size="sm" variant="outline" disabled={lock} onPress={()=>call('probe',{pid:p.pid})}>测试连接</Button></Row>
      <Row><Button size="sm" variant="ghost" disabled={lock} onPress={()=>form(p)}>编辑地址和 Key</Button><Button size="sm" variant="ghost" disabled={lock} onPress={()=>read(remove)===p.pid?call('delete',{pid:p.pid}):set(remove,p.pid)}>{read(remove)===p.pid?'确认删除':'删除'}</Button></Row>
     </Box>)}
     <Text muted size="xs">所有已配置模型可在聊天菜单直接选择。跨供应商切换会发送此前的会话上下文，含工具结果。</Text>
    </Stack>}
   {read(detail)?<Stack gap="md">
   <Text muted>只修改 {title(d.client)} 的模型菜单。</Text>
   <Row justify="between"><Heading>模型分配</Heading><Button variant="ghost" size="sm" onPress={()=>set(adding,!read(adding))}>{read(adding)?'收起':'＋ 添加'}</Button></Row>
   {read(adding)?<Stack gap="sm">
    <Button size="sm" variant="outline" disabled={lock||changed} onPress={()=>call('catalog',{pid:d.active})}>获取网关型号</Button>
    {read(found).length?<Select label="网关型号" options={read(found).map(x=>({value:x,label:x}))} value={read(id)} onChange={v=>set(id,v)}/>:null}
    <Input label="模型 ID" value={read(id)} onChange={v=>set(id,v)} placeholder="网关模型 ID"/>
    <Input label="显示名称" value={read(label)} onChange={v=>set(label,v)} placeholder="默认使用模型 ID"/>
    <Button onPress={add} disabled={lock}>添加到列表</Button>
   </Stack>:null}
   {d.rows.map((r:any)=><Stack key={r.id} gap="xs">
    <Row justify="between"><Text>{r.label}</Text>{d.rows.length===1?null:<Button size="sm" variant="ghost" disabled={lock} onPress={()=>edit(d.rows.filter((v:any)=>v.id!==r.id))}>移除</Button>}</Row>
    <Text muted size="xs">{r.id}</Text>
   </Stack>)}
   <Button disabled={lock||!changed} onPress={()=>call('save',{rows:d.rows,pid:d.active,rev:d.rev})}>{changed?'保存模型配置':'配置已同步'}</Button>
   <Text muted size="xs">测试连接会向列表第一项发送“你好”，可能产生费用。</Text>
   </Stack>:null}
   </Stack>}
  </Stack>}
 </Stack>
}
