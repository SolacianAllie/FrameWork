"""FrameWork Keyboard: FrameWork's own keyboard in place of Steam's headset keyboard.

Every keyboard the wearer sees in the headset (Steam's fields, games asking SteamVR for text,
FrameWork's own fields and the Monitors desktop keyboard) is Steam's `valve.steam.gamepadui.keyboard`
page. modules/customization/framework_keyboard.js draws FrameWork's keyboard over that page, in the
chosen layout (keyboard_layouts.json) and the keyboard theme's style and colours, and types through
Steam's own keyboard manager (the object behind every Steam keyboard key), so text goes wherever
Steam's keyboard would have sent it.

Resilience: nothing on disk changes, and the script only takes over once it has found Steam's
keyboard manager by what it does (HandleVirtualKeyDown), never by Steam's scrambled names. When it
can't, or loses it later, it removes itself and Steam's keyboard is back at once. The watcher
(SystemTheme) re-applies it to every new or reloaded keyboard page and re-checks every 30 s, so it
heals itself after Steam updates or restarts; switching it off restores Steam's keyboard exactly.

Modes: 'text' types characters and the keys Steam's text channel carries (Backspace, Enter, Tab, the
arrows, Paste); in Steam's own fields the rest (Delete, Home, End, the page keys, selection, Ctrl
shortcuts) edit the focused field directly, and in a game's or an app's they do nothing; 'desktop'
(FrameWork's own keyboard is open: the Bracer's Keyboard, Type on PC) also sends F-keys, navigation
keys, the numpad and chords, as terminal escape sequences that framework/desktop_keys.py turns back
into key presses.

Target: FrameWork's own keyboard types on the PC or on the Frame. Its Type on key (beside Space)
switches between them; it opens typing on the PC while streaming from one (and always for Type on PC),
otherwise on the Frame, where a keyboard of FrameWork's own types into whatever has focus. A keyboard a
Steam field or a game opened ('text') has the key too, reading Frame: while streaming, it hands typing
to the PC (the page tells the Panel's page over a BroadcastChannel, which asks for Type on PC, and
FrameWork's own keyboard opens in place of that one).
"""
import hashlib
import json
import time
from pathlib import Path

from .cdp import STEAM_PORT, STEAMVR_PORT, pages
from .keyboard_theme import keyboard_pages, keyboard_settings, resolved_colors
from .system_theme import SystemTheme

MODULE = Path(__file__).resolve().parents[1] / 'modules' / 'customization'
SOURCE = MODULE / 'framework_keyboard.js'
LAYOUTS_FILE = MODULE / 'keyboard_layouts.json'
SOURCE_DIGEST = hashlib.sha256(SOURCE.read_bytes() + LAYOUTS_FILE.read_bytes()).hexdigest()[:12]
KEYBOARD_LAYOUTS = json.loads(LAYOUTS_FILE.read_text('utf-8'))
LAYOUT_IDS = tuple(KEYBOARD_LAYOUTS['order'])
DEFAULT_LAYOUT = '75'
MODES = ('text', 'desktop')
TARGETS = ('pc', 'frame')
TARGET_KEY, TARGET_WIDTH = 'Target', 1.25
TARGET_WAIT = 5.0  # a target asked for before the keyboard opens holds this long


def layout_catalog():
    """The layouts as the Customization page draws them."""
    return {key: KEYBOARD_LAYOUTS[key] for key in ('order', 'names', 'labels', 'shifted', 'layouts')}


def with_target_key(layout):
    """`layout` with the Type on key beside Space, which gives up its width."""
    rows = []
    for row in layout['rows']:
        items, out = row if isinstance(row, list) else row.get('keys', []), []
        for item in items:
            key = item if isinstance(item, list) else [item] if isinstance(item, str) else None
            if key and key[0] == 'Space' and (key[1] if len(key) > 1 else 1) > TARGET_WIDTH + 2:
                out += [['Space', key[1] - TARGET_WIDTH, *key[2:]], [TARGET_KEY, TARGET_WIDTH]]
            else:
                out.append(item)
        rows.append(out if isinstance(row, list) else {**row, 'keys': out})
    return {**layout, 'rows': rows}


def takeover_config(customization, theme, enabled=True, mode='text', docked=False, target=None):
    """What framework_keyboard.js applies, or None for Steam's own keyboard. `docked`: the keyboard
    sits on a Bracer, where its own layout (`bracer_layout`, '' for the same one) is used. `target`
    (FrameWork's own keyboard): {'to': 'pc' or 'frame', 'switchable'}, for its Type on key."""
    keyboard = keyboard_settings(customization)
    if not enabled or not keyboard.get('takeover'):
        return None
    layout_id = keyboard.get('layout') if keyboard.get('layout') in LAYOUT_IDS else DEFAULT_LAYOUT
    if docked and keyboard.get('bracer_layout') in LAYOUT_IDS:
        layout_id = keyboard['bracer_layout']
    mode = mode if mode in MODES else 'text'
    layout, labels = KEYBOARD_LAYOUTS['layouts'][layout_id], KEYBOARD_LAYOUTS['labels']
    if target and target.get('to') in TARGETS:
        layout = with_target_key(layout)
        labels = {**labels, TARGET_KEY: 'PC' if target['to'] == 'pc' else 'Frame'}
    config = {'layout_id': layout_id, 'layout': layout, 'labels': labels, 'shifted': KEYBOARD_LAYOUTS['shifted'],
              'mode': mode,
              'look': {'style': keyboard['style'], 'roundness': keyboard['roundness'],
                       'key_opacity': keyboard['key_opacity'], 'background_opacity': keyboard['background_opacity'],
                       'colors': resolved_colors(keyboard, theme)}}
    if target and target.get('to') in TARGETS:
        config['target'] = {'to': target['to'], 'switchable': target.get('switchable') is True}
    config['hash'] = hashlib.sha256((json.dumps(config, sort_keys=True) + SOURCE_DIGEST).encode()).hexdigest()[:16]
    return config


class FrameworkKeyboard(SystemTheme):
    """Keeps FrameWork's keyboard on Steam's keyboard page (or Steam's own), and remembers whether
    it took: `status()['active']` is False when it couldn't find Steam's keyboard manager."""
    PORTS = (STEAM_PORT,)
    NAME = 'FrameWork keyboard'

    def __init__(self, source=SOURCE, list_pages=pages, on_corner=None, pc_streaming=lambda: False, on_target=None,
                 clock=time.monotonic):
        super().__init__(source, list_pages)
        self.results = {}   # (port, page id) -> what the script said there
        self.touched = set()
        self.on_corner = on_corner
        self.corner = None
        self.settings = None
        self.mode = 'text'
        self.docked = False
        # Where FrameWork's own keyboard types ('pc' or 'frame'), while it is open ('desktop').
        self.pc_streaming, self.on_target = pc_streaming, on_target
        self.target, self.next_target, self.switchable = 'frame', None, False
        self.clock, self.next_until = clock, 0.0

    def targets(self, tabs, port):
        return keyboard_pages(tabs, port)

    def configure(self, customization, theme, enabled=True):
        self.settings = (customization, theme, enabled)
        if self.mode != 'desktop':
            self.switchable = self.pc_streaming() is True
        # A Steam field's keyboard types on the Frame; its key hands typing to the PC while streaming.
        to = self.target if self.mode == 'desktop' else 'frame'
        target = {'to': to, 'switchable': self.switchable}
        self.want(takeover_config(customization, theme, enabled, self.mode, self.docked, target))

    def _changed(self):
        if self.settings:
            self.configure(*self.settings)
        if self.on_target:
            self.on_target(self.target if self.mode == 'desktop' else None)

    @property
    def typing_on_pc(self):
        return self.mode == 'desktop' and self.target == 'pc'

    def set_mode(self, mode):
        """'desktop' while FrameWork's own keyboard is open, otherwise 'text'. Opening, it types on the
        PC when asked to (want_target) or while streaming from one, otherwise on the Frame."""
        mode = mode if mode in MODES else 'text'
        if mode != self.mode:
            self.mode = mode
            if mode == 'desktop':
                self.switchable = self.pc_streaming() is True
                asked = self.next_target if self.clock() < self.next_until else None
                self.target = asked or ('pc' if self.switchable else 'frame')
            self.next_target = None
            self._changed()

    def want_target(self, target):
        """Type on `target`: now if the keyboard is open, otherwise once it opens."""
        if target not in TARGETS:
            raise ValueError('Invalid keyboard target')
        if self.mode != 'desktop':
            self.next_target, self.next_until = target, self.clock() + TARGET_WAIT
        elif target != self.target:
            self.target = target
            self._changed()

    def switch_target(self):
        """The keyboard's Type on key: the other one (the PC only while streaming from it)."""
        if self.mode != 'desktop':
            return None
        self.switchable = self.pc_streaming() is True
        target = 'frame' if self.target == 'pc' else 'pc' if self.switchable else 'frame'
        if target != self.target:
            self.target = target
            self._changed()
        return self.target

    def set_docked(self, docked):
        """True while SteamVR's keyboard is docked on a Bracer."""
        docked = docked is True
        if docked != self.docked:
            self.docked = docked
            if self.settings:
                self.configure(*self.settings)

    async def evaluate(self, tab, port, config):
        result = await super().evaluate(tab, port, config)
        key = (port, tab.get('id') or tab['webSocketDebuggerUrl'])
        self.touched.add(key)
        self.results[key] = result if isinstance(result, dict) else {}
        if config is not None and not self.results[key].get('active'):
            # Not taken over (Steam's keyboard is still there): try again on the next check.
            raise RuntimeError(self.results[key].get('error') or 'not attached')
        return result

    async def sync(self, now, force=False):
        if self.switchable != (self.pc_streaming() is True):
            # Streaming started or stopped: the Type on key is usable or not (it stays on the PC, whose
            # keys then go nowhere, rather than typing PC keystrokes into the Frame unasked).
            self.switchable = not self.switchable
            if self.settings:
                self.configure(*self.settings)
        self.touched = set()
        await super().sync(now, force)
        # Forget pages that are gone (a Steam restart makes new ones).
        for key in set(self.results) - self.touched - set(self.applied):
            del self.results[key]

        corner = next((result['corner'] for result in self.results.values()
                       if self.wanted and result.get('active') and result.get('corner')), None)
        if self.corner != corner:
            self.corner = corner
            if self.on_corner:
                await self.on_corner({'type': 'keyboard_corner', 'corner': corner})

    def status(self):
        wanted = self.wanted is not None
        results = list(self.results.values())
        active = wanted and any(result.get('active') for result in results)
        error = '' if active or not wanted else next((result.get('error') for result in results if result.get('error')), '')
        return {'wanted': wanted, 'active': active, 'error': error or ('' if active or not wanted else 'waiting'),
                'mode': self.mode, 'docked': self.docked, 'target': self.target if self.mode == 'desktop' else None}


class KeyboardHandle(SystemTheme):
    """Scale only the keyboard's move handle in SteamVR's dashboard scene."""
    NAME = 'Steam keyboard handle'
    PORTS = (STEAMVR_PORT,)

    def __init__(self):
        super().__init__(MODULE / 'keyboard_handle.js')
        self.base_width = None
        self.enabled = False

    def configure(self, enabled, base_width):
        self.base_width = base_width
        self.enabled = enabled
        self.want({'hash': str(base_width), 'baseWidth': base_width} if enabled and base_width else None)

    def targets(self, tabs, port):
        return [tab for tab in tabs if tab.get('title') == 'systemui' and tab.get('webSocketDebuggerUrl')
                and str(tab.get('url', '')).partition('#')[0].partition('?')[0] == 'http://127.0.0.1:27062/dashboard/systemui.html']
