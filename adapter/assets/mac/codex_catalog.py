"""Build a process-local Codex catalog without changing the account's cache."""
import json
import subprocess
from pathlib import Path

from model_adapters import adapter_for
from registry import actual, efforts, selected_effort


def model_info(alias, label, priority):
    adapter = adapter_for(actual(alias))
    modalities = ['text', 'image'] if adapter.levels and adapter.images else ['text']
    return dict(
        slug=alias, display_name='Codex · '+label, priority=priority,
        description='API · 会发送当前上下文及工具结果',
        visibility='list', supported_in_api=True,
        supported_reasoning_levels=[dict(effort=level, description=level.title()) for level in efforts(alias)],
        default_reasoning_level=selected_effort(alias, None) or 'medium',
        default_reasoning_summary='none', supports_reasoning_effort_updates=True,
        shell_type='unified_exec', support_verbosity=False,
        context_window=131072 if adapter.levels else 272000,
        effective_context_window_percent=95,
        input_modalities=modalities, supports_image_detail_original=False,
        truncation_policy=dict(mode='tokens', limit=10000),
        experimental_supported_tools=[], supports_search_tool=False,
        base_instructions=(
            'You are a coding assistant in Codex. Follow the instructions and permissions '
            'of the current workspace. Use available tools for requested actions, verify '
            'results, and report any blockers. Do not claim unperformed work.'))


def catalog_args(cli, folder, models, custom=False):
    if not models:
        return []
    try:
        command = [cli, 'debug', 'models']
        if not custom:
            command.append('--bundled')
        result = subprocess.run(command, stdin=subprocess.DEVNULL,
                                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                check=True, timeout=8)
        data = json.loads(result.stdout)
        entries = [item for item in data['models'] if item['slug'] not in models]
        if not entries:
            return []
        priority = max(item.get('priority', 0) for item in entries)+1
        entries.extend(model_info(alias, label, priority+index)
                       for index, (alias, label) in enumerate(models.items()))
        path = Path(folder)/'models.json'
        path.write_text(json.dumps({'models': entries}, ensure_ascii=False))
        option = 'model_catalog_json='+json.dumps(str(path))
        probe = subprocess.run([cli, '-c', option, 'debug', 'models'], stdin=subprocess.DEVNULL,
                               stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                               check=True, timeout=8)
        slugs = {item['slug'] for item in json.loads(probe.stdout)['models']}
        if not all(item['slug'] in slugs for item in entries):
            return []
        return ['-c', option]
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
        return []
