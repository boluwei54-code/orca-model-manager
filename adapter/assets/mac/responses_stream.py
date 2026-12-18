"""Translate Claude Messages to provider-specific Responses requests and back."""
import json
from model_adapters import AdapterError, adapter_for, stream_events


def image_part(block):
    source=block['source']
    if source['type']=='base64' and source['media_type'] in ('image/jpeg','image/png','image/gif','image/webp'):
        return dict(type='input_image',image_url='data:'+source['media_type']+';base64,'+source['data'])
    if source['type']=='url' and source['url'].startswith('https://'):
        return dict(type='input_image',image_url=source['url'])
    raise AdapterError('不支持该图片格式')


def tool_output(block):
    value=block.get('content','')
    prefix='Error: ' if block.get('is_error') else ''
    if isinstance(value,list) and any(part.get('type')=='image' for part in value):
        parts=[dict(type='input_text',text=prefix)] if prefix else []
        for part in value:
            if part['type']=='image':
                parts.append(image_part(part))
            elif part['type']=='text':
                if part.get('text'):parts.append(dict(type='input_text',text=part['text']))
            else:raise ValueError('unsupported tool result')
        return parts
    return prefix+text(value)
def text(value):
    if isinstance(value,str):return value
    if isinstance(value,list) and all(x.get('type')=='text' for x in value):
        return '\n'.join(x['text'] for x in value)
    raise ValueError('unsupported content')

def convert(p,effort=None):
    if any(p.get(k) for k in ('stop_sequences','mcp_servers','container')):return None
    items=[]
    out=dict(model=p['model'],input=items,stream=True,store=False,max_output_tokens=p['max_tokens'])
    spec=(p.get('output_config') or {}).get('format') or p.get('output_format')
    if spec:
        if spec.get('type')!='json_schema' or not spec.get('schema'):return None
        out['text']=dict(format=dict(type='json_schema',name='claude_output',schema=spec['schema'],strict=True))
    for k in ('temperature','top_p'):
        if k in p:out[k]=p[k]
    if p.get('system'):out['instructions']=text(p['system'])
    for m in p['messages']:
        blocks=m['content']
        if isinstance(blocks,str):blocks=[dict(type='text',text=blocks)]
        current=None
        for b in blocks:
            k=b['type']
            if k in ('text','image'):
                if k=='text' and not b.get('text'):continue
                if current is None:
                    current=dict(role=m['role'],content=[])
                    items.append(current)
                current['content'].append(image_part(b) if k=='image' else dict(
                    type='output_text' if m['role']=='assistant' else 'input_text',text=b['text']))
            elif k=='tool_use':
                current=None
                items.append(dict(type='function_call',call_id=b['id'],name=b['name'],arguments=json.dumps(b['input'],ensure_ascii=False)))
            elif k=='tool_result':
                current=None
                items.append(dict(type='function_call_output',call_id=b['tool_use_id'],output=tool_output(b)))
            elif k not in ('thinking','redacted_thinking'):return None
    for tool in p.get('tools',[]):
        if 'input_schema' not in tool:return None
        out.setdefault('tools',[]).append(dict(type='function',name=tool['name'],description=tool.get('description',''),parameters=tool['input_schema']))
    choice=p.get('tool_choice') or {}
    if choice.get('type')=='tool':out['tool_choice']=dict(type='function',name=choice['name'])
    elif choice.get('type'):out['tool_choice']={'any':'required','auto':'auto','none':'none'}[choice['type']]
    if choice.get('disable_parallel_tool_use'):out['parallel_tool_calls']=False
    body=adapter_for(p['model']).request(out,p['model'],effort)
    return json.dumps(body,ensure_ascii=False).encode()

def stream(res,writer,model,upstream_model=None):
    adapter=adapter_for(upstream_model or model)
    buffered=writer is None
    def emit(event,**fields):
        if buffered:return
        data=json.dumps(dict(type=event,**fields),ensure_ascii=False)
        writer.write(('event: '+event+'\ndata: '+data+'\n\n').encode())
        writer.flush()
    def error():
        if buffered:raise AdapterError('上游回复未完成，已取消工具调用')
        emit('error',error=dict(type='api_error',message='Incomplete Responses stream. No tool call dispatched.'))
    sent='';started=False
    def add(s):
        nonlocal sent
        if not s:return
        if not sent:emit('content_block_start',index=0,content_block=dict(type='text',text=''))
        emit('content_block_delta',index=0,delta=dict(type='text_delta',text=s))
        sent+=s
    calls=[]
    for line in stream_events(res,adapter):
        if not line.startswith(b'data:'):continue
        if line[5:].strip()==b'[DONE]':break
        e=json.loads(line[5:]);kind=e.get('type')
        r=e.get('response') or {}
        if not started:
            emit('message_start',message=dict(type='message',role='assistant',id=r.get('id') or 'msg_local',model=model,content=[],stop_reason=None,stop_sequence=None,usage=dict(input_tokens=0,output_tokens=0)))
            started=True
        if kind=='response.output_text.delta':add(e['delta'])
        if kind=='response.output_item.done' and e['item']['type']=='function_call':
            calls.append(e['item'])
        if kind in ('error','response.failed','response.incomplete'):return error()
        if kind!='response.completed':continue
        if r.get('status')!='completed':return error()
        final=''
        for item in r.get('output') or []:
            if item['type']=='message':
                final+=''.join(c.get('text','') for c in item['content'] if c.get('type')=='output_text')
        if final.startswith(sent):add(final[len(sent):])
        elif final:return error()
        if not sent and not calls:return error()
        usage=r.get('usage') or {}
        counts={key:usage.get(key,0) for key in ('input_tokens','output_tokens')}
        stop='tool_use' if calls else 'end_turn'
        if buffered:
            content=[dict(type='text',text=sent)] if sent else []
            content.extend(dict(type='tool_use',id=call['call_id'],name=call['name'],input=json.loads(call['arguments'])) for call in calls)
            return dict(type='message',role='assistant',id=r.get('id') or 'msg_local',model=model,
                        content=content,stop_reason=stop,stop_sequence=None,usage=counts)
        if sent:emit('content_block_stop',index=0)
        for i,call in enumerate(calls,int(bool(sent))):
            emit('content_block_start',index=i,content_block=dict(type='tool_use',id=call['call_id'],name=call['name'],input={}))
            emit('content_block_delta',index=i,delta=dict(type='input_json_delta',partial_json=call['arguments']))
            emit('content_block_stop',index=i)
        emit('message_delta',delta=dict(stop_reason=stop,stop_sequence=None),usage=counts)
        emit('message_stop')
        return
    error()
