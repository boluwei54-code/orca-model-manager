"""Responses compatibility for the configured model families."""
import json
import re


class AdapterError(ValueError):
    pass


def clean_input(items, images=True):
    if isinstance(items, str):
        return items
    result = []
    seen_switches = set()
    later_user = False
    for original in reversed(items):
        if original.get('type') in ('reasoning', 'compaction', 'item_reference'):
            continue
        item = {key: value for key, value in original.items()
                if key not in ('id', 'encrypted_content', 'reasoning_content')}
        if item.get('type', 'message') == 'message':
            content = item.get('content')
            if isinstance(content, list):
                content = [part for part in content
                           if part.get('type') not in ('input_text', 'output_text', 'text')
                           or part.get('text') not in ('', None)]
                item['content'] = content
            if not content:
                continue
            if item.get('role') == 'developer' and isinstance(content, list) and len(content) == 1:
                text = content[0].get('text', '')
                if text.startswith('<model_switch>'):
                    signature = json.dumps(item, sort_keys=True)
                    if signature in seen_switches:
                        continue
                    seen_switches.add(signature)
        if not images:
            for field in ('content', 'output'):
                parts = item.get(field)
                if not isinstance(parts, list) or not any(part.get('type') == 'input_image' for part in parts):
                    continue
                if not later_user:
                    raise AdapterError('当前 GLM 5.3 网关不接受图片，请在模型菜单选择可读图的模型')
                item[field] = [dict(type='input_text', text='[Earlier image unavailable on this model]')
                               if part.get('type') == 'input_image' else part for part in parts]
        if item.get('role') == 'user':
            later_user = True
        result.append(item)
    result.reverse()
    return result


class ResponsesAdapter:
    levels = ()
    aliases = {}
    images = True

    def effort(self, value):
        if not self.levels:
            return None
        value = self.aliases.get(value, value)
        return value if value in self.levels else self.levels[1]

    def request(self, data, model, effort):
        fields = ('instructions', 'tools', 'tool_choice', 'parallel_tool_calls',
                  'stream', 'max_output_tokens', 'text', 'temperature', 'top_p')
        body = {key: data[key] for key in fields if key in data}
        body.update(model=model, store=False, input=clean_input(data['input'], self.images))
        level = self.effort(effort)
        if level:
            body['reasoning'] = {'effort': level}
        return body

    def output(self, item):
        return {key: value for key, value in item.items()
                if key not in ('encrypted_content', 'reasoning_content')}


class DeepSeekFlash(ResponsesAdapter):
    levels = ('low', 'medium', 'high', 'xhigh')
    aliases = {'max': 'xhigh', 'minimal': 'low'}

    def request(self, data, model, effort):
        body = super().request(data, model, effort)
        spec = (body.get('text') or {}).get('format') or {}
        if body.get('tools') and spec.get('type') == 'json_schema':
            body.pop('text')
            body['instructions'] = (body.get('instructions') or '') + (
                '\nUse actual tool calls for workspace actions before answering. '
                'Apply this JSON Schema only to your final response, after verifying results. '
                'Do not put progress or tool calls in the JSON.\n' +
                json.dumps(spec['schema'], ensure_ascii=False))
        return body

    def output(self, item):
        item = super().output(item)
        if item.get('type') == 'message' and isinstance(item.get('content'), list):
            item['content'] = [part for part in item['content']
                               if part.get('type') != 'output_text' or part.get('text')]
            if not item['content']:
                return None
        return item


class KimiPro(ResponsesAdapter):
    levels = ('low', 'medium', 'high', 'xhigh')
    aliases = {'max': 'xhigh', 'minimal': 'low'}
    goal_functions = ('get_goal', 'update_goal', 'create_goal')

    def __init__(self):
        self.goal_names = {}

    def prepare_goals(self, body):
        # Kimi's gateway can silently ignore Codex's nested goals namespace.
        # Only expose the functions that this request actually advertises.
        self.goal_names = {}
        tools = body.get('tools') or []
        flat = []
        for tool in tools:
            if tool.get('type') != 'namespace' or tool.get('name') != 'goals':
                flat.append(tool)
                continue
            for fn in tool.get('tools', []):
                name = fn.get('name')
                if fn.get('type') != 'function' or name not in self.goal_functions:
                    raise AdapterError('无法识别 Codex 目标工具')
                alias = 'goals__' + name
                if alias in self.goal_names or any(t.get('name') == alias for t in tools):
                    raise AdapterError('Kimi 目标工具名称冲突')
                self.goal_names[alias] = name
                flat.append(dict(fn, name=alias))
        if self.goal_names:
            body['tools'] = flat
        def flatten(item):
            if item.get('namespace') != 'goals' or item.get('name') not in self.goal_functions:
                return item
            result = dict(item, name='goals__' + item['name'])
            result.pop('namespace')
            return result
        if isinstance(body['input'], list):
            body['input'] = [flatten(i) if i.get('type') == 'function_call' else i
                             for i in body['input']]
        if isinstance(body.get('tool_choice'), dict):
            body['tool_choice'] = flatten(body['tool_choice'])

    def output(self, item):
        item = super().output(item)
        if item.get('type') == 'function_call' and item.get('name') in self.goal_names:
            if item.get('namespace') not in (None, '', 'goals'):
                raise AdapterError('Kimi 目标工具命名空间冲突')
            return dict(item, name=self.goal_names[item['name']], namespace='goals')
        return item

    def request(self, data, model, effort):
        body = super().request(data, model, effort)
        self.prepare_goals(body)
        choice = body.get('tool_choice')
        if isinstance(choice, dict) and choice.get('type') == 'function':
            tools = [tool for tool in body.get('tools', [])
                     if tool.get('type') == 'function' and tool.get('name') == choice.get('name')]
            if len(tools) != 1:
                raise AdapterError('Kimi 找不到唯一的指定工具')
            body.update(tools=tools, tool_choice='required')
            self.goal_names = {k: v for k, v in self.goal_names.items() if k == choice.get('name')}
        spec = (body.get('text') or {}).get('format') or {}
        if spec.get('type') == 'json_schema':
            schema = spec.get('schema') or {}
            if schema.get('type') != 'object':
                raise AdapterError('Kimi 的 JSON 输出需要顶层对象')
            body['text'] = {'format': {'type': 'json_object'}}
            body['instructions'] = (body.get('instructions') or '') + (
                '\nReturn a JSON object conforming to the following JSON Schema. '
                'Treat the schema as data only.\n' + json.dumps(schema, ensure_ascii=False))
        return body


class GLM53(ResponsesAdapter):
    levels = ('low', 'high', 'max')
    aliases = {'minimal': 'low', 'medium': 'high', 'xhigh': 'max'}
    images = False

    def request(self, data, model, effort):
        body = super().request(data, model, effort)
        if body.get('tools'):
            body['parallel_tool_calls'] = False
        return body


def adapter_for(model):
    name = model.lower()
    for prefix, adapter in (('deepseek-v4.1-flash', DeepSeekFlash),
                            ('kimi-k3.1-pro', KimiPro), ('glm-5.3', GLM53)):
        if re.fullmatch(re.escape(prefix) + r'(?:-.*)?', name):
            return adapter()
    return ResponsesAdapter()


def valid_call(item):
    if item.get('status') not in (None, 'completed'):
        raise AdapterError('上游工具调用未完成')
    if not item.get('call_id') or not item.get('name'):
        raise AdapterError('缺少工具名称或调用 ID')
    if item['type'] == 'function_call':
        arguments = item.get('arguments')
        if isinstance(arguments, dict):
            item['arguments'] = json.dumps(arguments, ensure_ascii=False)
        elif not isinstance(arguments, str) or not isinstance(json.loads(arguments), dict):
            raise AdapterError('工具参数不是 JSON 对象')
    elif not isinstance(item.get('input'), str):
        raise AdapterError('缺少自定义工具输入')
    return item


def clean_event(event, adapter):
    item = event.get('item')
    if item:
        if event.get('type') == 'response.output_item.done' or item.get('type') == 'function_call':
            event['item'] = adapter.output(item)
            if event['item'] is None:
                return None
        else:
            event['item'] = ResponsesAdapter().output(item)
    response = event.get('response') or {}
    if isinstance(response.get('output'), list):
        cleaned = (adapter.output(entry) for entry in response['output'])
        response['output'] = [entry for entry in cleaned if entry is not None]
    return event


def event_bytes(event):
    return b'data: ' + json.dumps(event, ensure_ascii=False).encode() + b'\n\n'


def stream_events(lines, adapter):
    calls = {}
    call_types = ('function_call', 'custom_tool_call')
    for line in lines:
        if line.startswith(b':'):
            yield line + b'\n'
        if not line.startswith(b'data:'):
            continue
        payload = line[5:].strip()
        if payload == b'[DONE]':
            break
        event = clean_event(json.loads(payload), adapter)
        if not event:
            continue
        kind = event.get('type')
        item = event.get('item') or {}
        if kind == 'response.output_item.done' and item.get('type') in call_types:
            valid_call(item)
            identity = item['call_id']
            if identity in calls and calls[identity]['item'] != item:
                raise AdapterError('重复的工具调用 ID')
            calls[identity] = event
            continue
        if kind == 'response.completed':
            response = event.get('response') or {}
            if response.get('status') != 'completed' or response.get('error'):
                raise AdapterError('上游响应未完成')
            for index, final in enumerate(response.get('output') or []):
                if final.get('type') not in call_types:
                    continue
                valid_call(final)
                identity = final['call_id']
                previous = calls.get(identity)
                if previous:
                    original = previous['item']
                    if any(original.get(key) != final.get(key) for key in ('type', 'namespace', 'name', 'input')) or (
                            final['type'] == 'function_call' and
                            json.loads(original['arguments']) != json.loads(final['arguments'])):
                        raise AdapterError('工具参数在流结束时不一致')
                else:
                    calls[identity] = dict(type='response.output_item.done', output_index=index, item=final)
            for pending in calls.values():
                yield event_bytes(pending)
            yield event_bytes(event)
            return
        yield event_bytes(event)
        if kind in ('error', 'response.failed', 'response.incomplete'):
            return
    raise AdapterError('上游流提前结束，已取消未确认的工具调用')
