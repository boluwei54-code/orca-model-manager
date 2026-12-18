"""DeepSeek Responses SSE to Claude Messages. Commit tool calls only on completion."""
import json
def text(value):
    if isinstance(value,str):return value
    if isinstance(value,list) and all(x.get('type')=='text' for x in value):
        return '\n'.join(x['text'] for x in value)
    raise ValueError('unsupported content')

def convert(p,effort=None):
    if any(p.get(k) for k in ('stop_sequences','output_format','mcp_servers','container')) or p.get('output_config',{}).get('format'):return None
    items=[]
    out=dict(model=p['model'],input=items,stream=True,store=False,max_output_tokens=p['max_tokens'])
    if effort:out['reasoning']={'effort':effort}
    for k in ('temperature','top_p'):
        if k in p:out[k]=p[k]
    if p.get('system'):out['instructions']=text(p['system'])
    for m in p['messages']:
        blocks=m['content']
        if isinstance(blocks,str):blocks=[dict(type='text',text=blocks)]
        for b in blocks:
            k=b['type']
            if k=='text':
                if b['text']:items.append(dict(role=m['role'],content=b['text']))
            elif k=='tool_use':
                items.append(dict(type='function_call',call_id=b['id'],name=b['name'],arguments=json.dumps(b['input'],ensure_ascii=False)))
            elif k=='tool_result':
                value=text(b.get('content',''))
                items.append(dict(type='function_call_output',call_id=b['tool_use_id'],output=('Error: ' if b.get('is_error') else '')+value))
            elif k not in ('thinking','redacted_thinking'):return None
    for tool in p.get('tools',[]):
        if 'input_schema' not in tool:return None
        out.setdefault('tools',[]).append(dict(type='function',name=tool['name'],description=tool.get('description',''),parameters=tool['input_schema']))
    choice=p.get('tool_choice') or {}
    if choice.get('type')=='tool':out['tool_choice']=dict(type='function',name=choice['name'])
    elif choice.get('type'):out['tool_choice']={'any':'required','auto':'auto','none':'none'}[choice['type']]
    if choice.get('disable_parallel_tool_use'):out['parallel_tool_calls']=False
    return json.dumps(out,ensure_ascii=False).encode()

def stream(res,writer,model):
    def emit(event,**fields):
        data=json.dumps(dict(type=event,**fields),ensure_ascii=False)
        writer.write(('event: '+event+'\ndata: '+data+'\n\n').encode())
        writer.flush()
    def error():
        emit('error',error=dict(type='api_error',message='Incomplete Responses stream. No tool call dispatched.'))
    sent='';started=False
    def add(s):
        nonlocal sent
        if not s:return
        if not sent:emit('content_block_start',index=0,content_block=dict(type='text',text=''))
        emit('content_block_delta',index=0,delta=dict(type='text_delta',text=s))
        sent+=s
    for line in res:
        if not line.startswith(b'data:'):continue
        if line[5:].strip()==b'[DONE]':break
        e=json.loads(line[5:]);kind=e.get('type')
        r=e.get('response') or {}
        if not started:
            emit('message_start',message=dict(type='message',role='assistant',id=r.get('id') or 'msg_local',model=model,content=[],stop_reason=None,stop_sequence=None,usage=dict(input_tokens=0,output_tokens=0)))
            started=True
        if kind=='response.output_text.delta':add(e['delta'])
        if kind in ('error','response.failed','response.incomplete'):return error()
        if kind!='response.completed':continue
        if r.get('status')!='completed':return error()
        calls=[];final=''
        for item in r['output']:
            if item['type']=='message':
                final+=''.join(c.get('text','') for c in item['content'] if c.get('type')=='output_text')
            elif item['type']=='function_call':
                if not item.get('call_id') or not item.get('name') or not isinstance(json.loads(item['arguments']),dict):return error()
                calls.append(item)
        if final.startswith(sent):add(final[len(sent):])
        elif final:return error()
        if not sent and not calls:return error()
        if sent:emit('content_block_stop',index=0)
        for i,call in enumerate(calls,int(bool(sent))):
            emit('content_block_start',index=i,content_block=dict(type='tool_use',id=call['call_id'],name=call['name'],input={}))
            emit('content_block_delta',index=i,delta=dict(type='input_json_delta',partial_json=call['arguments']))
            emit('content_block_stop',index=i)
        usage=r.get('usage') or {}
        emit('message_delta',delta=dict(stop_reason='tool_use' if calls else 'end_turn',stop_sequence=None),usage={k:usage.get(k,0) for k in ('input_tokens','output_tokens')})
        emit('message_stop')
        return
    error()
