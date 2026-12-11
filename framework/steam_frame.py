"""Identify the SteamVR frame selected in the Dashboard's tab strip."""
import asyncio
import re

from .cdp import WebSocket, pages


EXPRESSION = r'''(() => {
  const store = window.vrFrameStore, frame = store?.activeFrame;
  if (!frame) return {keys: [], selected: null, tabs: []};
  const brief = tab => tab && typeof tab === 'object' ? {name: String(tab.display_name || '').slice(0, 100),
    overlay: typeof tab.icon?.overlay === 'string' ? tab.icon.overlay.slice(0, 200) : '',
    tabId: tab.tab_id, frameId: tab.associated_frame_id} : null;
  const value = frame.m_tabPropertyListener?.value;
  const tabs = Array.isArray(value?.tabs) ? value.tabs : [];
  return {keys: Object.values(frame.steamUIVROverlayKeysInPages || {}).filter(key => typeof key === 'string').slice(0, 8),
    selected: value?.selected_tab_id ?? frame.tab?.tab_id ?? null,
    tabs: (tabs.length ? tabs : (store.frames || []).map(f=>f.tab)).slice(0, 40).map(brief).filter(Boolean),
    visible:frame.isVisible===true};
})()'''
# Computer Streaming adds the connected PC's tabs to the bar: Desktop, Library and Settings
# (Steam builds before November 2026: Desktop and Steam; Stable SteamVR in December 2026: Steam
# and one Desktop per monitor, Desktop 1, Desktop 2…), numbered as one run of consecutive tab and
# frame IDs apart from the Frame's own tabs (as bar.js tells them apart).
STREAM_TABS = ('Desktop', 'Library', 'Settings', 'Steam')
STREAM_NAME = re.compile(r'(%s)(?: [1-9][0-9]?)?\Z' % '|'.join(STREAM_TABS))
KEY = re.compile(r'[A-Za-z0-9._-]{1,200}\Z')


def valid_keys(value):
    if not isinstance(value, list):
        return []
    return list(dict.fromkeys(key for key in value[:8]
                              if isinstance(key, str) and KEY.fullmatch(key)))


def _whole(value):
    return type(value) is int and 0 <= value < 2 ** 32


def pc_tab_selected(selected, tabs):
    """True when the tab selected in the Dashboard is one of the streaming PC's (Desktop, Library,
    Settings): the panel's docking does not attach properly to any of them."""
    if not isinstance(tabs, list):
        return False
    plain = [tab for tab in tabs if isinstance(tab, dict) and isinstance(tab.get('name'), str) and
             STREAM_NAME.match(tab['name']) and not tab.get('overlay') and _whole(tab.get('tabId')) and
             _whole(tab.get('frameId'))]
    tab = next((tab for tab in plain if tab['tabId'] == selected), None)
    if not tab:
        return False
    run, grown = [tab], True
    while grown:
        grown = False
        for other in plain:
            if other not in run and any(abs(member['tabId'] - other['tabId']) == 1 and
                                        abs(member['frameId'] - other['frameId']) == 1 for member in run):
                run.append(other)
                grown = True
    return any(member['name'] != tab['name'] for member in run)


def active_view(value):
    """The active frame's OpenVR surfaces, and whether it is one of the streaming PC's tabs."""
    if isinstance(value, list):  # an older expression's answer: the keys alone
        return {'keys': valid_keys(value), 'pc_tab': False}
    if not isinstance(value, dict):
        return {'keys': [], 'pc_tab': False}
    result = {'keys': valid_keys(value.get('keys')),
            'pc_tab': pc_tab_selected(value.get('selected'), value.get('tabs'))}
    if 'visible' in value:
        tabs = value.get('tabs') if isinstance(value.get('tabs'), list) else []
        remote = [t['tabId'] for t in tabs if isinstance(t, dict) and pc_tab_selected(t.get('tabId'), tabs)]
        local = next((t['tabId'] for t in tabs if isinstance(t, dict) and t.get('name') in ('Steam', 'Library') and
                    not t.get('overlay') and _whole(t.get('tabId')) and t['tabId'] not in remote), None)
        result.update(stream_session=','.join(map(str, sorted(remote))), headset_tab=local, visible=value['visible'] is True)
    return result


async def read_active_frame():
    """The active frame's possible OpenVR surfaces, in Steam's order, and whether it is one of
    the streaming PC's tabs (see active_view)."""
    shared = next((tab for tab in await pages(8080)
                   if isinstance(tab, dict) and tab.get('title') == 'SharedJSContext'
                   and tab.get('webSocketDebuggerUrl')), None)
    if not shared:
        return active_view(None)
    ws = await WebSocket.connect_discovered(shared['webSocketDebuggerUrl'])
    try:
        await ws.send({'id': 1, 'method': 'Runtime.evaluate',
                       'params': {'expression': EXPRESSION, 'returnByValue': True}})
        while True:
            reply = await asyncio.wait_for(ws.recv(), 2)
            if reply is None:
                return active_view(None)
            if reply.get('id') == 1:
                result = reply.get('result') or {}
                if reply.get('error') or result.get('exceptionDetails'):
                    return active_view(None)
                return active_view((result.get('result') or {}).get('value'))
    finally:
        await ws.close()
