"""Remove empty text blocks on the DeepSeek Messages API boundary only."""
import json

def clean_blocks(blocks):
    result = []
    for block in blocks:
        if isinstance(block, dict):
            if block.get('type') == 'text' and block.get('text') in (None, ''):
                continue
            if block.get('type') == 'tool_result' and isinstance(block.get('content'), list):
                block = dict(block, content=clean_blocks(block['content']) or '')
        result.append(block)
    return result

def clean_body(raw):
    data = json.loads(raw)
    if not isinstance(data.get('messages'), list):
        return raw
    messages = []
    for msg in data['messages']:
        body = msg.get('content')
        if isinstance(body, list):
            body = clean_blocks(body)
            if not body and msg.get('role') == 'assistant':
                continue
            msg = dict(msg, content=body)
        messages.append(msg)
    if messages == data['messages']:
        return raw
    data['messages'] = messages
    return json.dumps(data, ensure_ascii=False).encode()
