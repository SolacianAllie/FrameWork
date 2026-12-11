"""Steam's notifications (the list in Steam's Quick Access Notifications tab), read and managed
through Steam's own notification store in its shared JavaScript context."""
import json
import re

from . import steam_modules
from .stream_indicator import _evaluate, _shared

# Steam keeps its server notification store inside its UI (not as a global); it is found once per
# Steam session by what it holds (see steam_modules). Its module also defines window.NotificationStore.
FIND_STORE = steam_modules.guard('notifications') + '''
const store = window.NotificationStore ? fwSteam.notifications : null;
'''
READ_EXPRESSION = '(() => {' + FIND_STORE + r'''
  if (!store) return {available: false};
  const items = store.m_rgNotificationRollups.filter(r => r && r.item && !r.item.hidden).slice(0, 40).map(r => ({
    id: String(r.item.notification_id), type: r.type, timestamp: r.timestamp || r.item.timestamp || 0,
    read: r.item.read === true || !(r.rgunread && r.rgunread.length),
    count: (r.rgunread ? r.rgunread.length : 0) + (r.rgread ? r.rgread.length : 0),
    body: typeof r.item.body_data === 'string' ? r.item.body_data.slice(0, 2000) : ''}));
  return {available: true, loaded: store.m_bLoaded === true, unviewed: window.NotificationStore.m_nUnviewedNotifications || 0,
    items};
})()'''
MARK_READ = 'store.MarkItemRead(%(id)s); window.NotificationStore.MarkNotificationRead(%(id)s);'
ACTIONS = {
    'read': MARK_READ,
    'dismiss': 'store.MarkItemHidden(%(id)s); window.NotificationStore.MarkNotificationRead(%(id)s);',
    'read_all': 'store.MarkAllItemsRead();',
    # What Steam's own Notifications tab does when it is shown: the bell stops calling for attention.
    'viewed': 'window.NotificationStore.Viewed();',
    'view': None,
}
NOTIFICATION_ID = re.compile(r'^\d{1,20}$')
STEAM_ID = re.compile(r'^\d{17}$')
STORE, COMMUNITY = 'https://store.steampowered.com/', 'https://steamcommunity.com/'
# Pages a notification may open: Steam's own sites only.
SAFE_LINK = re.compile(r'^https://(store\.steampowered\.com|steamcommunity\.com|help\.steampowered\.com)/[^\s"\'<>\\]*$')
# One notification, for opening it: its type, its body and the signed-in account.
ITEM_EXPRESSION = r'''
  const rollup = store.m_rgNotificationRollups.find(r => r && r.item && String(r.item.notification_id) === %(id)s);
  if (!rollup) return null;
  return {type: rollup.type, body: typeof rollup.item.body_data === 'string' ? rollup.item.body_data.slice(0, 4000) : '',
    steamid: String(window.App?.m_CurrentUser?.strSteamID || '')};
'''
# Opening a notification is what Steam's own list does on a click: it is marked read and its
# page opens in Steam (a store or community page, or the game's page in the library).
OPEN_EXPRESSION = r'''
  const nav = window.SteamUIStore?.ActiveWindowInstance?.Navigator;
  const target = %(target)s;
  if (target && nav) { if (target.app) nav.App(target.app); else nav.SteamWeb(target.url); }
'''

# Steam's notification types (ESteamNotificationType), as plain titles.
TITLES = {
    2: 'Gift received', 3: 'New comment', 4: 'New inventory item', 5: 'Friend request', 6: 'Steam sale',
    8: 'Wishlist sale', 9: 'Trade offer', 10: 'Announcement', 11: 'Steam Support reply', 12: 'Your turn',
    13: 'Chat message', 14: 'Moderator message', 15: 'Family feature request', 16: 'Family invitation',
    17: 'Family purchase request', 18: 'Family playtime request', 19: 'Family purchase response',
    20: 'Family feature response', 21: 'Family playtime response', 22: 'Requested game added',
    23: 'Sent to phone', 24: 'Clip downloaded', 25: 'Sign-in confirmation', 26: 'Mobile confirmation',
    27: 'Event', 28: 'Playtest invitation', 29: 'Trade reversed',
}
# Kinds for the panel's icons.
KINDS = {2: 'gift', 3: 'comment', 4: 'item', 5: 'friend', 6: 'sale', 8: 'sale', 9: 'trade', 12: 'game',
         13: 'comment', 15: 'family', 16: 'family', 17: 'family', 18: 'family', 19: 'family', 20: 'family',
         21: 'family', 22: 'game', 24: 'clip', 28: 'game', 29: 'trade'}


def _text(value, limit=120):
    return value.strip()[:limit] if isinstance(value, str) and value.strip() else ''


def describe(item):
    """Title and one line of detail for a notification, from its type and body."""
    kind = item['type']
    try:
        body = json.loads(item['body']) if item['body'] else {}
    except ValueError:
        body = {}
    if not isinstance(body, dict):
        body = {}
    title = TITLES.get(kind, 'Steam notification')
    detail = _text(body.get('title')) or _text(body.get('headline'))
    if kind == 8:
        count = body.get('count') if type(body.get('count')) is int else len(body.get('appids') or []) or 1
        detail = f"{count} game{'s' if count != 1 else ''} from your wishlist {'are' if count != 1 else 'is'} on sale"
    elif kind == 5 and not detail:
        detail = 'Someone sent you a friend request'
    elif kind == 2 and not detail:
        detail = 'You received a gift'
    elif kind == 9 and not detail:
        detail = 'You have a new trade offer'
    return title, detail


def parse(raw):
    """Validate Steam's snapshot before it reaches the panel."""
    if not isinstance(raw, dict) or raw.get('available') is not True:
        return {'available': False, 'unread': 0, 'unviewed': 0, 'items': []}
    items = []
    for entry in raw.get('items') if isinstance(raw.get('items'), list) else []:
        if not isinstance(entry, dict) or not isinstance(entry.get('id'), str) or \
                not NOTIFICATION_ID.fullmatch(entry['id']) or type(entry.get('type')) is not int:
            continue
        item = {'id': entry['id'], 'type': entry['type'], 'body': entry.get('body') if isinstance(entry.get('body'), str) else ''}
        title, detail = describe(item)
        timestamp = entry.get('timestamp')
        items.append({'id': item['id'], 'kind': KINDS.get(item['type'], 'steam'), 'title': title, 'detail': detail,
                      'timestamp': timestamp if type(timestamp) is int and timestamp > 0 else 0,
                      'read': entry.get('read') is True,
                      'count': entry['count'] if type(entry.get('count')) is int and entry['count'] > 1 else 1})
    items.sort(key=lambda item: item['timestamp'], reverse=True)
    unviewed = raw.get('unviewed')
    return {'available': True, 'unread': sum(1 for item in items if not item['read']),
            'unviewed': unviewed if type(unviewed) is int and unviewed >= 0 else 0, 'items': items}


def _app_ids(value):
    return [str(app) for app in value if type(app) is int and 0 < app < 10 ** 10] if isinstance(value, list) else []


def target(kind, body, steamid):
    """The page Steam's own list opens for a notification: {'url': ...}, {'app': appid} or None
    (then opening it only marks it read)."""
    try:
        data = json.loads(body) if isinstance(body, str) and body else {}
    except ValueError:
        data = {}
    if not isinstance(data, dict):
        data = {}
    me = steamid if isinstance(steamid, str) and STEAM_ID.fullmatch(steamid) else ''
    profile = f'{COMMUNITY}profiles/{me}/' if me else f'{COMMUNITY}my/'
    appid = data.get('appid') if type(data.get('appid')) is int and 0 < data['appid'] < 10 ** 10 else None
    url = None
    if kind == 8:
        apps = _app_ids(data.get('appids'))
        wishlist = f'{STORE}wishlist/profiles/{me}/' if me else f'{STORE}wishlist/'
        if len(apps) > 1:
            url = f"{wishlist}?wng={','.join(apps)}#sort=discount"
        elif appid or apps:
            url = f'{STORE}app/{appid or apps[0]}/'
        else:
            url = wishlist + '#sort=discount'
    elif kind == 5:
        url = profile + 'friends/pending'
    elif kind == 9:
        url = profile + 'tradeoffers'
    elif kind == 29:
        url = COMMUNITY + 'my/tradehistory'
    elif kind == 12:
        url = COMMUNITY + 'my/gamenotifications/'
    elif kind == 2:
        url = STORE + 'gifts/'
    elif kind in (22, 28) and appid:
        return {'app': appid}
    if url is None:
        for key in ('url', 'link'):
            link = data.get(key)
            if isinstance(link, str) and SAFE_LINK.fullmatch(link.strip()):
                url = link.strip()
                break
    if url is None and kind == 3:
        url = profile + 'commentnotifications'
    return {'url': url} if url and SAFE_LINK.fullmatch(url) else None


async def _run(tab, expression):
    return await steam_modules.run(lambda e: _evaluate(tab, e), expression, names=('notifications',))


async def read():
    tab = await _shared()
    return parse(await _run(tab, READ_EXPRESSION)) if tab else parse(None)


async def act(name, notification_id=None):
    """Open one notification, mark it read, dismiss it, mark all read, or mark the list viewed."""
    if name not in ACTIONS:
        raise ValueError('Invalid notification action')
    if name in ('read', 'dismiss', 'view'):
        if not isinstance(notification_id, str) or not NOTIFICATION_ID.fullmatch(notification_id):
            raise ValueError('Choose a notification')
    tab = await _shared()
    if not tab:
        raise ValueError('Steam is not reachable')
    quoted = json.dumps(notification_id)
    body = ACTIONS[name] % {'id': quoted} if ACTIONS[name] else ''
    if name == 'view':
        item = await _run(tab, '(() => {' + FIND_STORE + 'if (!store) return false; ' +
                               ITEM_EXPRESSION % {'id': quoted} + '})()')
        if item is None:
            raise ValueError('That notification is no longer there')
        if not isinstance(item, dict) or type(item.get('type')) is not int:
            raise ValueError("Steam's notifications are not available right now")
        body = MARK_READ % {'id': quoted} + OPEN_EXPRESSION % {
            'target': json.dumps(target(item['type'], item.get('body'), item.get('steamid')))}
    expression = '(() => {' + FIND_STORE + 'if (!store) return false; ' + body + ' return true; })()'
    if await _run(tab, expression) is not True:
        raise ValueError("Steam's notifications are not available right now")
