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
  if(r.client!==read(data)?.client||action==="activate")set(detail,false)
  set(data,r);set(token,'');set(dirty,false);set(remove,'');set(found,[])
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
 edit([...read(data).rows,{id:key,label:read(label).trim()||key,clients:['codex','claude']}])
 set(adding,false);set(id,'');set(label,'')
}
export default function Panel(){
 const d=read(data),lock=read(busy),changed=read(dirty)
 const clients=['codex','claude']
 const title=(k:string)=>k==='codex'?'Codex':'Claude Code'
 const current=d?.profiles?.find((p:any)=>p.pid===d.active)
 const other=d?.client==='codex'?'claude':'codex'
 return <Stack gap="md">
  <Row justify="between"><Heading>模型路由</Heading><Button size="sm" variant="ghost" disabled={lock} onPress={()=>call('read')}>{changed?'撤销更改':'刷新'}</Button></Row>
  {read(info)?<Text tone={read(err)?'danger':'success'}>{read(info)}</Text>:null}
  {!d?<Text muted>正在检查本机配置…</Text>:!d.ready?<Stack>
   <Box background="card" padding="md" radius="lg" gap="md" border>
    <Heading>连接第一个供应商</Heading>
    <Text muted>自动获取模型，接入已安装的 Codex 和 Claude Code。</Text>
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
    <Heading>{read(pid)?'编辑共享供应商':'新增供应商'}</Heading>
    <Text muted size="xs">地址和密钥由使用该供应商的客户端共享。</Text>
    <Input label="供应商名称" value={read(name)} onChange={v=>set(name,v)} placeholder="例如 公司网关"/>
    <Input label="API Base URL" value={read(url)} onChange={v=>set(url,v)} placeholder="https://api.example.com/v1"/>
    <Text muted size="xs">根地址自动补 /v1。需支持 OpenAI Responses，Claude 部分请求还需要 Messages。</Text>
    {read(url).trim().startsWith('http:')?<Text tone="danger">HTTP 会明文发送密钥和对话。</Text>:null}
    <Input type="password" label="API Key" value={read(token)} onChange={v=>set(token,v)} placeholder={read(pid)?'留空保留，换地址须重填':'请输入密钥'}/>
    {!read(pid)?<Input label="默认模型 ID" value={read(model)} onChange={v=>set(model,v)} placeholder="留空自动获取"/>:<Text muted size="xs">启用后可在模型分配中调整型号。</Text>}
    <Row><Button disabled={lock} onPress={()=>call('upsert',{pid:read(pid),name:read(name),url:read(url),key:read(token),model:read(model)})}>保存供应商</Button><Button variant="ghost" disabled={lock} onPress={()=>{set(editing,false);set(token,'');set(info,'')}}>取消</Button></Row>
   </Stack>:<Stack gap="md">
    <Box direction="row" gap="sm">
     {clients.map(k=><Box key={k} grow padding="sm" radius="md" border={k===d.client?'accent':true} background={k===d.client?'accent':'card'} gap="xs">
      <Button variant={k===d.client?'solid':'ghost'} size="sm" disabled={lock||changed} onPress={()=>call('read',{client:k})}>{title(k)}</Button>
      <Text size="xs">{d.states[k]==='on'?d.profiles.find((p:any)=>p.pid===d.selected[k])?.name:d.states[k]==='other'?'其他启动器':'官方默认'}</Text>
     </Box>)}
    </Box>
    {read(detail)?<Row justify="between"><Button variant="ghost" size="sm" disabled={lock||changed} onPress={()=>set(detail,false)}>‹ 供应商</Button><Heading>{current.name}</Heading></Row>:<Stack gap="md">
     <Box background="card" border radius="lg" padding="md" gap="sm">
      <Row justify="between"><Heading>{current.name}</Heading><Switch label={title(d.client)} checked={d.states[d.client]==='on'} disabled={lock||d.states[d.client]==='other'} onChange={v=>call('toggle',{enabled:v})}/></Row>
      <Separator/>
      <Row justify="between"><Text muted size="xs">API Base URL</Text><Button variant="ghost" size="sm" disabled={lock} onPress={()=>form(current)}>修改地址</Button></Row>
      <Text>{current.url}</Text>
      <Input type="password" label="API Key" disabled={lock} value={read(token)} onChange={v=>set(token,v)} placeholder={d.missing?'在这里粘贴 API Key':'••••••••••••  已保存，输入新 Key 可替换'}/>
      <Row justify="between"><Text muted size="xs">{d.missing?'尚未配置密钥':'已配置密钥'}</Text><Button size="sm" disabled={lock||!read(token).trim()} onPress={()=>call('upsert',{pid:current.pid,name:current.name,url:current.url,key:read(token)})}>{d.missing?'保存 Key':'更新 Key'}</Button></Row>
      {read(token)?<Text muted size="xs">保存后，使用该供应商的客户端将共用新密钥。</Text>:null}
      <Separator/>
      <Row><Badge tone="accent">默认</Badge><Text>{current.model}</Text></Row>
      <Separator/>
      <Row><Button size="sm" disabled={lock} onPress={()=>set(detail,true)}>管理模型</Button><Button variant="outline" size="sm" disabled={lock} tooltip='发送“你好”，可能产生 API 费用' onPress={()=>call('probe',{pid:d.active})}>测试连接</Button>
      </Row>
      {!d.missing&&d.states[d.client]!=='on'?<Text muted size="xs">{d.states[d.client]==='other'?'已有其他启动器，请先在 Orca 设置中移除旧入口。':'入口关闭，打开开关后新建聊天。'}</Text>:null}
      {current.url.startsWith('http:')?<Text tone="danger" size="xs">HTTP 会明文发送密钥和对话。</Text>:null}
     </Box>
     <Row justify="between"><Heading>其他供应商</Heading><Button size="sm" variant="outline" disabled={lock} onPress={()=>form(null)}>＋ 新增</Button></Row>
     {d.profiles.length===1?<Box background="muted" radius="md" padding="md" gap="xs"><Text>为 {title(d.client)} 添加第二个供应商</Text><Text muted size="xs">填写 URL、Key 和模型 ID，保存后可单独启用。</Text></Box>:null}
     {d.profiles.filter((p:any)=>p.pid!==d.active).map((p:any)=><Box key={p.pid} background="card" border radius="md" padding="sm" gap="xs">
      <Row justify="between"><Heading>{p.name}</Heading><Button size="sm" disabled={lock} onPress={()=>call('activate',{pid:p.pid})}>选用</Button></Row>
      <Text muted size="xs">{p.url}</Text>
      {d.selected[other]===p.pid?<Badge tone="accent">{title(other)} 已选</Badge>:null}
      {p.pid!=='builtin'?<Row><Button size="sm" variant="outline" disabled={lock} tooltip='发送“你好”，可能产生 API 费用' onPress={()=>call('probe',{pid:p.pid})}>测试连接</Button><Button size="sm" variant="ghost" disabled={lock} onPress={()=>form(p)}>编辑</Button>
      {d.selected[other]!==p.pid?<Button size="sm" variant="ghost" disabled={lock} onPress={()=>read(remove)===p.pid?call('delete',{pid:p.pid}):set(remove,p.pid)}>{read(remove)===p.pid?'确认删除密钥':'删除'}</Button>:null}</Row>:null}
     </Box>)}
     <Text muted size="xs">只切换 {title(d.client)}，新聊天生效。使用第三方模型会发送历史对话文字。</Text>
    </Stack>}
   {read(detail)?<Stack gap="md">
   <Text muted size="xs">同一供应商共享模型和默认型号。可按客户端设置可见性。</Text>
   <Row justify="between"><Heading>模型分配</Heading><Button variant="ghost" size="sm" onPress={()=>set(adding,!read(adding))}>{read(adding)?'收起':'＋ 添加'}</Button></Row>
   {read(adding)?<Stack gap="sm">
    <Button size="sm" variant="outline" disabled={lock||changed} onPress={()=>call('catalog',{pid:d.active})}>获取网关型号</Button>
    {read(found).length?<Select label="网关型号" options={read(found).map(x=>({value:x,label:x}))} value={read(id)} onChange={v=>set(id,v)}/>:null}
    <Input label="模型 ID" value={read(id)} onChange={v=>set(id,v)} placeholder="网关模型 ID"/>
    <Input label="显示名称" value={read(label)} onChange={v=>set(label,v)} placeholder="默认使用模型 ID"/>
    <Button onPress={add} disabled={lock}>添加到列表</Button>
   </Stack>:null}
   {d.rows.map((r:any)=><Stack key={r.id} gap="xs">
    <Row justify="between"><Text>{r.label}</Text>{d.default===r.id?<Badge tone="accent">默认</Badge>:<Button size="sm" variant="ghost" disabled={lock} onPress={()=>edit(d.rows.filter((v:any)=>v.id!==r.id))}>移除</Button>}</Row>
    <Text muted size="xs">{r.id}</Text>
    <Row>{clients.map(k=><Switch key={k} label={k==='codex'?'Codex':'Claude'} disabled={lock||r.id===d.default} checked={r.clients.includes(k)} onChange={v=>edit(d.rows.map((x:any)=>x.id!==r.id?x:{...x,clients:v?[...x.clients,k]:x.clients.filter((y:string)=>y!==k)}))}/>)}</Row>
   </Stack>)}
   <Select label="默认型号" disabled={lock} options={d.rows.filter((r:any)=>r.clients.length===2).map((r:any)=>({value:r.id,label:r.label}))} value={d.default} onChange={v=>edit(d.rows,v)}/>
   <Button disabled={lock||!changed} onPress={()=>call('save',{rows:d.rows,default:d.default,rev:d.rev})}>{changed?'保存模型配置':'配置已同步'}</Button>
   <Text muted size="xs">默认型号须在两端启用。切换到第三方会发送历史对话文字。{d.gateway.startsWith('http:')?'当前 HTTP 网关使用明文传输。':''}</Text>
   </Stack>:null}
   </Stack>}
  </Stack>}
 </Stack>
}
