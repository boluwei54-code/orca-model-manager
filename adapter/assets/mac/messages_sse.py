"""Translate complete Anthropic Messages responses for the local Claude client."""
import json

def encode_message(msg):
    stop=msg.get('stop_reason')
    blocks=msg['content']
    if not stop or not isinstance(blocks,list) or not isinstance(msg.get('usage'),dict):
        raise ValueError('missing finish metadata')
    if stop=='tool_use' and not any(b.get('type') in ('tool_use','server_tool_use') for b in blocks):
        raise ValueError('missing tool block')
    parts=[]
    def emit(event,**fields):
        body=json.dumps(dict(type=event,**fields),ensure_ascii=False,allow_nan=False)
        parts.append('event: '+event+'\ndata: '+body+'\n\n')
    emit('message_start',message=dict(msg,content=[],stop_reason=None,stop_sequence=None,usage=dict(msg['usage'],output_tokens=0)))
    for i,b in enumerate(blocks):
        block=dict(b)
        kind=b['type']
        deltas=[]
        if kind in ('text','thinking'):
            value=block.pop(kind)
            if not isinstance(value,str):raise ValueError('invalid text')
            block[kind]=''
            deltas.append({'type':kind+'_delta',kind:value})
            if kind=='thinking' and block.get('signature'):
                deltas.append(dict(type='signature_delta',signature=block.pop('signature')))
        elif kind in ('tool_use','server_tool_use'):
            if not b.get('name') or not b.get('id') or not isinstance(b.get('input'),dict):
                raise ValueError('invalid tool call')
            block['input']={}
            deltas.append(dict(type='input_json_delta',partial_json=json.dumps(b['input'],ensure_ascii=False,allow_nan=False)))
        emit('content_block_start',index=i,content_block=block)
        for delta in deltas:emit('content_block_delta',index=i,delta=delta)
        emit('content_block_stop',index=i)
    emit('message_delta',delta=dict(stop_reason=stop,stop_sequence=msg.get('stop_sequence')),usage=msg['usage'])
    emit('message_stop')
    return ''.join(parts).encode()
