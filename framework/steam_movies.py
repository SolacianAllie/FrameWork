"""Read and set Steam's own startup-movie selection in SharedJSContext.

Also lists, downloads and removes the Points Shop startup movies the user owns. Steam's
client has all of that (its customization store and SteamClient.CommunityItems), but the
Frame's dashboard has no screen for it. The store is found by its real method names in
Steam's module registry, and every value it returns is validated here.
"""
import asyncio
import base64
import json
import logging
import re

from . import steam_modules
from .cdp import WebSocket, pages

LOG = logging.getLogger('framework')
MOVIE_URL = re.compile(r'^/uioverrides/movies/[A-Za-z0-9_.%~-]+\.webm$')
OWNED_URL = re.compile(r'^/communityitemscache/startupmovies/[A-Za-z0-9_.-]+\.webm$')
ITEM_ID = re.compile(r'^[1-9][0-9]{0,19}$')
ITEM_ASSET = re.compile(r'^(items/[A-Za-z0-9_./-]+|https://[a-z0-9.-]+\.steamstatic\.com/[A-Za-z0-9_./%-]+)$')
CDN = re.compile(r'^https://[a-z0-9.-]+\.steamstatic\.com/[A-Za-z0-9_./-]*/$')

# Steam's customization store (and its community CDN), found once per Steam session by the store's
# own method names (see steam_modules).
STEAM = ('movies', 'cdn')
STORE_JS = steam_modules.guard(*STEAM) + '''const fwMovieStore = () => {
  if (!fwSteam.movies) throw Error('Steam owned movies unavailable');
  return {store: fwSteam.movies, cdn: fwSteam.cdn || ''};
};
const fwOwnedMovies = async () => {
  const {store, cdn} = fwMovieStore();
  if (!store.m_startupMovies) {
    store.GenerateStartupMovieData();  // what Steam's own settings page does when it opens
    const placeholder = store.m_startupMovies;
    for (let i = 0; i < 40 && store.m_startupMovies === placeholder; i++) await new Promise(r => setTimeout(r, 200));
  }
  return {store, cdn, movies: store.GetStartupMovies().filter(m => m.communityitemid)};
};
const fwOwnedMovie = async id => {
  const {store, movies} = await fwOwnedMovies();
  const movie = movies.find(m => String(m.communityitemid) === id);
  if (!movie) throw Error('You do not own that startup movie');
  return {store, movie};
};'''
SETTING_ID = 16000
SETTING_PATH = 16001
SETTING_SHUFFLE = 16002


def _varint(value):
    if not isinstance(value, int) or not 0 <= value < 2 ** 64:
        raise ValueError('Invalid Steam setting value')
    result = bytearray()
    while value > 127:
        result.append((value & 127) | 128)
        value >>= 7
    result.append(value)
    return bytes(result)


def setting_payload(field, value):
    if field == SETTING_PATH and isinstance(value, str) and len(value) <= 1024:
        data = value.encode('utf-8')
        packet = _varint((field << 3) | 2) + _varint(len(data)) + data
    elif field == SETTING_ID and isinstance(value, str) and value.isdigit():
        number = int(value)
        packet = _varint(field << 3) + _varint(number)
    elif field == SETTING_SHUFFLE and isinstance(value, bool):
        number = int(value)
        packet = _varint(field << 3) + _varint(number)
    else:
        raise ValueError('Invalid Steam setting')
    return base64.b64encode(packet).decode('ascii')


def owned_entries(raw):
    """Validated owned movies from Steam's store: id, title, Steam URL if downloaded, preview URL."""
    if not isinstance(raw, dict) or not isinstance(raw.get('movies'), list):
        raise RuntimeError('Steam returned invalid owned movies')
    cdn = raw.get('cdn') if isinstance(raw.get('cdn'), str) and CDN.fullmatch(raw['cdn']) else ''
    entries = []
    for item in raw['movies'][:200]:
        if not isinstance(item, dict):
            continue
        item_id, title, webm = str(item.get('id', '')), item.get('title'), item.get('webm')
        local, image = item.get('local') or '', item.get('image') or ''
        if (not ITEM_ID.fullmatch(item_id) or not isinstance(title, str) or not isinstance(webm, str) or
                not ITEM_ASSET.fullmatch(webm) or not isinstance(local, str) or
                local and not OWNED_URL.fullmatch(local)):
            continue

        def remote(path):
            return path if path.startswith('https://') else (cdn + 'images/' + path if cdn else '')
        entries.append({'item_id': item_id, 'title': title.strip()[:100] or 'Startup movie',
                        'appid': item.get('appid') if isinstance(item.get('appid'), int) else 0,
                        'local': local, 'preview': remote(webm),
                        'image': remote(image) if isinstance(image, str) and ITEM_ASSET.fullmatch(image) else ''})
    return entries


class SteamMovieSettings:
    def __init__(self):
        self.ws = None
        self.ident = 0

    async def __aenter__(self):
        tabs = [tab for tab in await pages() if tab.get('title') == 'SharedJSContext' and
                str(tab.get('url', '')).startswith('https://steamloopback.host/routes/')]
        if len(tabs) != 1:
            raise RuntimeError('Steam account settings are unavailable')
        self.ws = await WebSocket.connect_discovered(tabs[0]['webSocketDebuggerUrl'])
        return self

    async def __aexit__(self, *_):
        if self.ws:
            await self.ws.close()

    async def evaluate(self, expression, timeout=6):
        self.ident += 1
        ident = self.ident
        await self.ws.send({'id': ident, 'method': 'Runtime.evaluate', 'params': {
            'expression': expression, 'returnByValue': True, 'awaitPromise': True}})
        while True:
            reply = await asyncio.wait_for(self.ws.recv(), timeout=timeout)
            if reply is None:
                raise RuntimeError('Steam settings connection closed')
            if reply.get('id') != ident:
                continue
            result = reply.get('result') or {}
            if reply.get('error') or result.get('exceptionDetails'):
                raise RuntimeError('Steam rejected the startup movie request')
            return (result.get('result') or {}).get('value')

    async def evaluate_store(self, expression, timeout=6):
        """Evaluates a script that uses STORE_JS, locating Steam's stores first if needed."""
        return await steam_modules.run(lambda e: self.evaluate(e, timeout=timeout), expression, names=STEAM)

    async def read(self):
        value = await self.evaluate('''(async()=>{
          const settings=window.settingsStore?.clientSettings;
          const movies=window.SteamClient?.Customization;
          if(!settings||!movies?.GetLocalStartupMovies) throw Error('Steam movie settings unavailable');
          const local=await movies.GetLocalStartupMovies();
          const downloaded=movies.GetDownloadedStartupMovies?await Promise.race([
            movies.GetDownloadedStartupMovies('startupmovies'),new Promise(r=>setTimeout(()=>r([]),3000))]):[];
          const urls=list=>(Array.isArray(list)?list:[]).map(item=>item?.strMovieURL).filter(x=>typeof x==='string');
          return {path:settings.startup_movie_local_path||'',
            id:String(settings.startup_movie_id||'0'),
            shuffle:settings.startup_movie_shuffle===true,
            local:urls(local),downloaded:urls(downloaded)};
        })()''')
        if not isinstance(value, dict) or not isinstance(value.get('path'), str) or \
                not isinstance(value.get('id'), str) or not isinstance(value.get('shuffle'), bool) or \
                not isinstance(value.get('local'), list) or not isinstance(value.get('downloaded'), list):
            raise RuntimeError('Steam returned invalid movie settings')
        if value['id'] in ('', '0'):
            value['id'] = '0'
        return value

    async def owned(self):
        """The Points Shop startup movies this account owns, as Steam's own settings list them."""
        raw = await self.evaluate_store('(async()=>{' + STORE_JS + '''
          const {cdn, movies} = await fwOwnedMovies();
          return {cdn, movies: movies.map(m => ({id:String(m.communityitemid), title:m.item_title,
            appid:m.appid, webm:m.movie_webm, image:m.image_small || m.image_large,
            local:m.movie_webm_local_path || ''}))};
        })()''', timeout=15)
        return owned_entries(raw)

    async def download(self, item_id):
        """Download an owned movie through Steam into its own cache; returns its Steam URL."""
        if not isinstance(item_id, str) or not ITEM_ID.fullmatch(item_id):
            raise ValueError('Unknown startup movie')
        local = await self.evaluate_store('(async()=>{' + STORE_JS + '''
          const {store, movie} = await fwOwnedMovie(%s);
          if (!await store.DownloadMovie(movie)) throw Error('download failed');
          return store.GetStartupMovies().find(m => String(m.communityitemid) === %s)?.movie_webm_local_path || '';
        })()''' % (json.dumps(item_id), json.dumps(item_id)), timeout=180)
        if not isinstance(local, str) or not OWNED_URL.fullmatch(local):
            raise RuntimeError('Steam could not download that startup movie')
        return local

    async def remove_download(self, item_id):
        """Delete Steam's downloaded copy; switches Steam to its default first if it is selected."""
        if not isinstance(item_id, str) or not ITEM_ID.fullmatch(item_id):
            raise ValueError('Unknown startup movie')
        if (await self.read())['id'] == item_id:
            await self.select('')
        removed = await self.evaluate_store('(async()=>{' + STORE_JS + '''
          const {store, movie} = await fwOwnedMovie(%s);
          return await store.RemoveMovieFromDisk(movie);
        })()''' % json.dumps(item_id), timeout=15)
        if removed is not True:
            raise RuntimeError('Steam could not remove that download')

    async def write(self, field, value):
        coded = setting_payload(field, value)
        if await self.evaluate('SteamClient.Settings.SetSetting(' + json.dumps(coded) + ')') is not True:
            raise RuntimeError('Steam did not accept the startup movie setting')

    async def select(self, url, item_id='0'):
        """Select Steam default (''), a discovered custom movie, or a downloaded owned movie
        (its Steam URL plus its community item id, exactly as Steam's own settings do)."""
        if not isinstance(item_id, str) or item_id != '0' and not ITEM_ID.fullmatch(item_id):
            raise ValueError('Unknown startup movie')
        if url and not (MOVIE_URL.fullmatch(url) if item_id == '0' else OWNED_URL.fullmatch(url)):
            raise ValueError('Unknown startup movie')
        if item_id != '0' and not url:
            raise ValueError('Download this startup movie first')
        before = await self.read()
        if item_id == '0' and url and url not in before['local']:
            raise ValueError('Steam has not discovered this custom movie yet')
        if item_id != '0' and url not in before['downloaded']:
            raise ValueError('Steam has not downloaded this startup movie yet')
        try:
            await self.write(SETTING_SHUFFLE, False)
            await self.write(SETTING_ID, item_id)
            await self.write(SETTING_PATH, url)
            after = await self.read()
            if after['path'] != url or after['id'] != item_id or after['shuffle']:
                raise RuntimeError('Steam did not retain the selected startup movie')
            return after
        except Exception:
            # Restore every field even if one restore fails, and keep the original error.
            for field, value in ((SETTING_ID, before['id']), (SETTING_PATH, before['path']),
                                 (SETTING_SHUFFLE, before['shuffle'])):
                try:
                    await self.write(field, value)
                except Exception as exc:  # noqa: BLE001 - best-effort rollback
                    LOG.warning('Could not restore Steam startup setting %s: %s', field, exc)
            raise
