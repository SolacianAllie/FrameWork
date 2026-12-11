"""Versioned built-in module registry; external code execution is deliberately disabled."""
import json
import re
from pathlib import Path

ID = re.compile(r'^[a-z0-9_-]{1,40}$')
PERMISSIONS = {
    'steam.dashboard.read_taskbar',
    'steam.dashboard.temporary_ui',
    'steam.dashboard.proxy_activation',
    'framework.layout.read_write',
    'framework.cooling.read_sensors',
    'framework.cooling.configure_profiles',
    'framework.diagnostics.read_system',
    'framework.tweaks.pc_companion',
    'framework.devices.bluetooth',
    'framework.control_strip.quick_controls',
    'framework.customization.theme',
    'framework.customization.local_movies',
    'framework.controls.aux_button',
    'framework.capture.record',
    'framework.controls.gestures',
    'framework.screens.pc_companion',
    'framework.playspaces.configure',
}


# The built-in modules (folders under modules/), each with a manifest: an explicit allowlist, so no
# untrusted plugin runs in a Steam UI context. Also the ids set_module_enabled takes (rpc/panel.py).
BUILT_IN = ('dock_folders', 'cooling', 'diagnostics', 'tweaks', 'devices', 'control_strip', 'customization',
            'controls', 'screens', 'capture', 'playspaces')


class ModuleRegistry:
    def __init__(self, base):
        self.base = Path(base)
        self.modules = {}
        for mod_id in BUILT_IN:
            directory = self.base / mod_id
            data = json.loads((directory / 'manifest.json').read_text('utf-8'))
            if (data.get('api_version') != 1 or data.get('id') != mod_id
                or not ID.fullmatch(mod_id) or data.get('built_in') is not True):
                raise ValueError('Incompatible or invalid module manifest')
            perms = data.get('permissions')
            if not isinstance(perms, list) or not set(perms).issubset(PERMISSIONS):
                raise ValueError('Disallowed module permissions')
            contexts = data.get('contexts')
            expected_contexts = {'main', 'bar'} if mod_id == 'dock_folders' else set()
            if not isinstance(contexts, dict) or set(contexts) != expected_contexts:
                raise ValueError('Invalid module contexts')
            source = {}
            for context, filename in contexts.items():
                if filename not in ('main_ui.js', 'bar.js'):
                    raise ValueError('Unsafe UI source path')
                source[context] = (directory / filename).read_text('utf-8')
            self.modules[mod_id] = {'manifest': data, 'source': source}

    def list(self, config=None):
        return [{'id': mod_id, 'name': entry['manifest']['name'],
                 'icon': entry['manifest'].get('icon'),
                 'version': entry['manifest']['version'],
                 'enabled': bool((config or {}).get(mod_id, {}).get('enabled', mod_id != 'controls'))}
                for mod_id, entry in self.modules.items()]

    def context(self, mod_id, ctx):
        return self.modules[mod_id]['source'][ctx]
