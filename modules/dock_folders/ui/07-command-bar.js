  function chip(kind, label, click, pressed, busyName, title) {
    const btn = action(null, click, 'fw-chip', stripBusy === busyName || pressed === null);
    if (kind) btn.appendChild(glyph(kind));
    btn.appendChild(node('span', label));
    btn.setAttribute('aria-label', title || label); btn.title = title || label;
    if (pressed !== undefined && pressed !== null) btn.setAttribute('aria-pressed', pressed ? 'true' : 'false');
    return btn;
  }
  // An icon-only octagon button; `confirm` makes the first tap arm it and the second act,
  // for changes that cut the PC stream.
  function stripButton(kind, label, on, act, confirm = '', disabled = false, shapes = null, fill = '') {
    const armed = stripArmed === kind;
    const btn = iconAction(kind, armed ? confirm : label, () => {
      if (confirm && !armed) {
        stripArmed = kind; clearTimeout(stripArmTimer);
        stripArmTimer = setTimeout(() => { if (stripArmed === kind) { stripArmed = ''; updateStrip(); } }, 4000);
        updateStrip(); return;
      }
      stripArmed = ''; act();
    }, 'fw-strip-btn' + (on ? ' fw-on' : '') + (armed ? ' fw-armed' : ''));
    if (shapes?.length) btn.replaceChildren(glyph(kind, shapes, fill));
    btn.disabled = disabled || stripBusy === kind || (desktopPreview && frameOffline);
    if (on !== undefined) btn.setAttribute('aria-pressed', on ? 'true' : 'false');
    return btn;
  }
  // The icons of SteamVR's own streaming panel (36 x 36 filled shapes), drawn in theme colours.
  // `arcs`: its three signal arcs, lit by link quality.
  const STEAM_ICONS = {
    adapter: [{d:'M20.6562 8.56543L26.5586 2.5L34.0019 9.94336L28.0019 15.9648L20.6562 8.56543ZM28.6094 6.97071L26.9189 5.28028L23.3213 8.87793L25.0117 10.5684L28.6094 6.97071ZM31.3633 9.72461L29.6738 8.03516L26.0762 11.6328L27.7656 13.3223L31.3633 9.72461Z', evenodd:true},
      {d:'M11.6279 33.5C10.9754 33.5 10.3627 33.2479 9.90624 32.79L3.7119 26.5967C2.76319 25.648 2.76319 24.103 3.7119 23.1543L18.2998 8.56543L27.9375 18.2022L13.3486 32.79C12.8908 33.2477 12.2802 33.4999 11.6279 33.5Z'}],
    wifi: [{d:'M23 7.83887V5.5H27V11.7285L32.1973 16.7832L30.8027 18.2168L28.9971 16.4609L28.9824 32.3721H7L7.01465 16.4482L5.19727 18.2168L3.80273 16.7832L18 2.97754L23 7.83887ZM9.0166 14.8076L9.00195 30.3721H26.9844L26.999 14.8066L18.0078 6.14746L9.0166 14.8076Z'}],
    host: [{d:'M34 6H2V28H10.6L9 34H27L25.4 28H34V6ZM30 24H6V10H30V24Z'}],
    arcs: ['M7.9728 6.62415C7.67855 6.46671 7.3536 6.3861 7.02452 6.38891C6.69545 6.39173 6.37159 6.47788 6.07942 6.64034C5.78725 6.80279 5.53507 7.03694 5.3435 7.32362C5.17589 7.57445 4.85023 7.63252 4.61613 7.45332C4.38202 7.27413 4.32811 6.92553 4.49572 6.67471C4.78308 6.24468 5.16135 5.89347 5.5996 5.64978C6.03786 5.4061 6.52365 5.27686 7.01726 5.27264C7.51088 5.26843 7.9983 5.38934 8.43967 5.6255C8.88104 5.86167 9.26384 6.20637 9.55676 6.63144C9.72762 6.87937 9.67825 7.22885 9.4465 7.41203C9.21475 7.5952 8.88838 7.54271 8.71752 7.29478C8.52224 7.0114 8.26705 6.78159 7.9728 6.62415Z',
      'M7.02829 2.63868C8.0361 2.63542 9.03018 2.86733 9.92956 3.31526C10.8291 3.76327 11.608 4.41478 12.203 5.21644C12.3922 5.47143 12.3362 5.82903 12.0775 6.01567C11.8187 6.20228 11.455 6.14697 11.2657 5.89192C10.7789 5.23607 10.1414 4.70319 9.40553 4.33666C8.66974 3.97021 7.85651 3.78013 7.03202 3.78277C6.20734 3.78548 5.39428 3.98045 4.66065 4.35183C3.92706 4.72321 3.29304 5.26057 2.81039 5.91964C2.62271 6.17592 2.25972 6.23401 1.99971 6.04911C1.73973 5.8642 1.68169 5.50639 1.86937 5.25012C2.45927 4.44465 3.23379 3.78757 4.13037 3.3337C5.02702 2.87981 6.02038 2.642 7.02829 2.63868Z',
      'M6.99919 2.94894e-07C8.34461 -0.000354706 9.67111 0.319813 10.8701 0.933627C12.0692 1.5475 13.1069 2.43805 13.8981 3.53238C14.0711 3.77173 14.0185 4.10725 13.7805 4.28126C13.5425 4.45525 13.209 4.40199 13.0359 4.16274C12.3436 3.20519 11.4356 2.42555 10.3864 1.88841C9.33725 1.35131 8.17627 1.07186 6.99895 1.07223C5.82164 1.07262 4.66076 1.35327 3.61194 1.89104C2.56325 2.42881 1.65554 3.20813 0.963889 4.16597C0.790969 4.40545 0.4577 4.45933 0.219542 4.28545C-0.0184666 4.11158 -0.0710612 3.77623 0.101716 3.53681C0.892281 2.44197 1.92948 1.55052 3.1282 0.935903C4.32688 0.321317 5.65367 0.000419026 6.99919 2.94894e-07Z'],
  };
  // Steam's own drawings. The host computer is filled with the theme's blue-to-accent gradient,
  // like FrameWork's own icons.
  function steamIcon(name, arcs = null) {
    const svg = svgNode('svg', {viewBox:'0 0 36 36', class:'fw-steam-icon', 'aria-hidden':'true'});
    let paint = 'currentColor';
    if (name === 'host') {
      const id = 'fw-glyph-' + ++glyphSequence;
      svg.appendChild(append(svgNode('defs'), append(svgNode('linearGradient', {id,x1:'0%',y1:'0%',x2:'100%',y2:'100%'}),
        svgNode('stop', {offset:'0%','stop-color':'var(--fw-accent-blue)'}), svgNode('stop', {offset:'100%','stop-color':'var(--fw-accent)'}))));
      paint = `url(#${id})`;
    }
    for (const shape of STEAM_ICONS[name]) svg.appendChild(svgNode('path', {d:shape.d, fill:paint,
      ...(shape.evenodd ? {'fill-rule':'evenodd', 'clip-rule':'evenodd'} : {})}));
    if (arcs !== null) STEAM_ICONS.arcs.forEach((d, index) => svg.appendChild(svgNode('path', {d,
      fill:index < arcs ? 'var(--fw-accent-blue)' : 'var(--fw-inactive)', 'fill-opacity':index < arcs ? 1 : 0.35, 'data-fw-arc':index})));
    return svg;
  }
  // SteamVR's streaming icon: blue on one link, purple on Multi-Link, grey when not streaming.
  // It opens FrameWork's own streaming card in the bar (Steam's pop-up cannot be moved).
  // The bar's cards (volume, notifications, PC streaming): one open at a time.
  let stripCard = '';
  function toggleCard(name) { stripCard = stripCard === name ? '' : name; }
  let stopArmed = false, stopTimer = 0;
  const streamExpanded = new Set();
  function streamButton(status) {
    const tray = status.tray || {}, links = status.stream_links || 0;
    // Usable to start a stream too, when Steam knows a PC that can stream VR here.
    const present = !!tray.streaming?.present || !!status.stream?.hosts?.length;
    const fill = !present ? 'var(--fw-inactive)' : links >= 2 ? 'var(--fw-accent)' : 'var(--fw-accent-blue)';
    const label = desktopPreview && frameOffline ? 'PC Streaming' : !present ? 'Not streaming from a PC' :
      `${tray.streaming?.label || 'PC streaming'}${links >= 2 ? ' · Multi-Link' : links === 1 ? ' · single link' : ''}`;
    const btn = stripButton('stream_pc', label, present && (streamLive(status) || stripCard === 'stream'),
      () => { toggleCard('stream'); stopArmed = false; updateStrip(); }, '', !present, tray.streaming?.icon, fill);
    btn.className += links >= 2 ? ' fw-stream-multi' : links === 1 ? ' fw-stream-single' : '';
    if (links > 0) {
      const pips = btn.appendChild(node('span', null, 'fw-stream-pips'));
      for (let i = 0; i < Math.min(links, 2); i++) pips.appendChild(node('span', null, 'fw-stream-pip'));
    }
    btn.setAttribute('aria-expanded', String(stripCard === 'stream' && present));
    return btn;
  }
  function streamLive(status) { return status.stream?.active === true || (status.stream_links || 0) > 0; }
  // Not streaming: each PC Steam can stream VR from, with Start Streaming (SteamVR's home, no game).
  function streamStart(status, wrap) {
    const hosts = status.stream?.hosts || [];
    for (const host of hosts) {
      const row = node('div', null, 'fw-stream-general');
      row.dataset.fwHost = host.id;
      const busy = stripBusy === 'start_streaming';
      append(row, steamIcon('host'), node('span', host.name, 'fw-stream-name'),
        node('span', host.online ? 'Available' : 'Offline', 'fw-stream-state' + (host.online ? ' fw-live' : '')),
        action(busy ? 'Starting…' : 'Start Streaming', () => {
          stripAction('start_streaming', 'strip_action', {name:'start_streaming', host:host.id});
        }, '', busy || !host.online));
      wrap.appendChild(row);
    }
    if (!hosts.length) wrap.appendChild(node('div', 'No PC is ready to stream VR. Pair one in Steam’s Remote Play settings.', 'fw-stream-empty'));
    return wrap;
  }
  // A card per link (tap for quality, loss and ping), then the general state with Stop Streaming.
  function streamPanel(status) {
    const wrap = node('div', null, 'fw-stream-panel');
    wrap.setAttribute('role', 'group'); wrap.setAttribute('aria-label', 'PC Streaming');
    if (!streamLive(status)) return streamStart(status, wrap);
    const links = status.stream?.links || [], active = links.filter(link => link.connected).length;
    for (const link of links) {
      const open = streamExpanded.has(link.name);
      const card = node('div', null, 'fw-stream-link'); card.dataset.fwLink = link.name;
      const head = action(null, () => {
        if (open) streamExpanded.delete(link.name); else streamExpanded.add(link.name);
        updateStrip();
      }, 'fw-stream-head', false, 'tab');
      head.setAttribute('aria-expanded', String(open));
      head.setAttribute('aria-label', `${link.name}: ${link.connected ? 'active' : 'inactive'}`);
      const arcs = !link.connected ? 0 : ({Excellent:3, Good:2, Poor:1})[link.quality] || 0;
      append(head, steamIcon(/wi-?fi/i.test(link.name) ? 'wifi' : 'adapter', arcs), node('span', link.name, 'fw-stream-name'),
        node('span', link.connected ? 'Active' : 'Inactive', 'fw-stream-state' + (link.connected ? ' fw-live' : '')),
        glyph(open ? 'chevron_up' : 'chevron_down'));
      card.appendChild(head);
      if (open) {
        const body = node('div', null, 'fw-stream-body');
        const row = (label, value) => body.appendChild(append(node('div', null, 'fw-diagnostic-row'), node('span', label), node('span', value)));
        row('Quality', link.connected ? link.quality || 'Unavailable' : 'Not in use');
        if (link.connected) {
          row('Packet loss', link.packet_loss_percent == null ? 'Unavailable' : link.packet_loss_percent + '%');
          row('Ping', link.ping_ms == null ? 'Unavailable' : link.ping_ms + ' ms');
        }
        card.appendChild(body);
      }
      wrap.appendChild(card);
    }
    const general = node('div', null, 'fw-stream-general');
    const host = status.stream?.host || '';
    const mode = active >= 2 ? 'Multi-Link Streaming' : active === 1 ? 'Single-link streaming' : links.length ? 'Connecting' : 'Streaming';
    const stop = action(stopArmed ? 'Tap again to stop' : 'Stop Streaming', () => {
      if (!stopArmed) {
        stopArmed = true; clearTimeout(stopTimer);
        stopTimer = setTimeout(() => { stopArmed = false; updateStrip(); }, 4000);
        updateStrip(); return;
      }
      stopArmed = false; if (stripCard === 'stream') stripCard = '';
      stripAction('stop_streaming', 'strip_action', {name:'stop_streaming', confirm:true});
    }, stopArmed ? 'fw-danger' : '', stripBusy === 'stop_streaming');
    append(general, steamIcon('host'), node('span', host ? `${host} · ${mode}` : mode, 'fw-stream-name'), stop);
    wrap.appendChild(general);
    return wrap;
  }
  // Command Bar items can be switched off one by one in Settings.
  function stripItem(name) { return snapshot?.config?.modules?.control_strip?.items?.[name] !== false; }
  // The Command Bar's Display Brightness card. It reads the same allowlisted SteamVR
  // setting as Settings and the Bracer; the value is fetched when its card opens, not
  // on every bar poll.
  let brightnessStatus = null, brightnessLoading = false, brightnessBusy = false;
  async function refreshBrightness() {
    if (brightnessLoading) return;
    brightnessLoading = true;
    if (!brightnessStatus) brightnessStatus = {level:null, locked:true, reason:'Reading SteamVR settings…'};
    updateStrip();
    let reply = await call('settings_status');
    if (!reply.ok && /unknown.*action/i.test(reply.error || '')) reply = await call('tweaks_status');
    brightnessLoading = false;
    brightnessStatus = reply.ok ? displayBrightnessRead(reply.value)
      : {...brightnessStatus, locked:true, reason:reply.error || 'Settings unavailable'};
    updateStrip();
  }
  async function setBrightness(level) {
    if (brightnessBusy || !Number.isFinite(level)) return;
    const previous = brightnessStatus?.level ?? null;
    brightnessBusy = true;
    brightnessStatus = {...(brightnessStatus || {}), level:Math.round(level), locked:false};
    updateStrip();
    const reply = await call('set_vr_setting', {name:'display_brightness', value:Math.round(level) / 100});
    brightnessBusy = false;
    if (!reply.ok) {
      brightnessStatus = {...(brightnessStatus || {}), level:previous, locked:true};
      setError(reply.error || 'Display brightness could not be changed');
      updateStrip();
      return;
    }
    error = '';
    tweaksStatus = reply.value;
    brightnessStatus = displayBrightnessRead(reply.value);
    updateStrip();
    if (generalSettingsShown()) render();
  }
  function brightnessRow() {
    const state = brightnessStatus || {}, loading = brightnessLoading || state.loading === true;
    const level = Number.isFinite(state.level) ? state.level : 100;
    const locked = loading || brightnessBusy || state.locked !== false;
    const row = node('div', null, 'fw-strip-row');
    row.setAttribute('role', 'group'); row.setAttribute('aria-label', 'Display brightness');
    const mark = stripButton('brightness', 'Close display brightness', true, () => {
      stripCard = ''; updateStrip();
    });
    const range = node('input'); range.type = 'range'; range.min = 40; range.max = 125; range.step = 1;
    range.value = level; range.disabled = locked; range.setAttribute('aria-label', 'Display brightness');
    range.title = state.reason || '';
    const value = node('span', loading ? '…' : Number.isFinite(state.level) ? state.level + '%' : '—', 'fw-volume-value');
    if (state.reason) row.title = state.reason;
    range.addEventListener('pointerdown', holdRender);
    range.addEventListener('input', () => {
      const next = Number(range.value);
      value.textContent = next + '%';
      state.level = next;
    });
    range.addEventListener('change', () => {
      releaseRender();
      setBrightness(Number(range.value));
    });
    return append(row, mark, range, value);
  }
  // The Command Bar's cards (the tabs on its top edge) and buttons, each in the user's order
  // (control_strip card_order, button_order), with any the saved order lacks in their default places.
  const STRIP_CARDS = ['clock', 'battery'];
  const STRIP_BUTTONS = ['wifi', 'bluetooth', 'airplane', 'audio', 'brightness', 'room_view', 'playspace', 'streaming', 'record', 'notifications'];
  function stripOrder(kind) {
    const known = kind === 'cards' ? STRIP_CARDS : STRIP_BUTTONS;
    const saved = snapshot?.config?.modules?.control_strip?.[kind === 'cards' ? 'card_order' : 'button_order'];
    const order = (Array.isArray(saved) ? saved : []).filter((id, n, all) => known.includes(id) && all.indexOf(id) === n);
    known.forEach((id, n) => {
      if (order.includes(id)) return;
      const before = known.slice(0, n).filter(other => order.includes(other));
      order.splice(before.length ? order.indexOf(before[before.length - 1]) + 1 : 0, 0, id);
    });
    return order;
  }
  // Wi-Fi arcs lit by signal strength: 0 (dot only) to 3 (all arcs); null lights everything.
  function wifiLevel(dbm) { return dbm == null ? null : dbm >= -55 ? 3 : dbm >= -67 ? 2 : dbm >= -78 ? 1 : 0; }
  function wifiGlyph(level) { return glyph('wifi', {level}); }
  // Marks beside the speaker: 0 at 0%, a dot up to 25%, then one more wave per quarter.
  function volumeLevel(volume) { return volume > 0 ? Math.min(4, Math.ceil(volume / 25)) : 0; }
  function speakerGlyph(audio) { return audio.muted ? glyph('speaker_off') : glyph('speaker', {volume:audio.volume}); }
  let speakerButton = null;
  function micGlyph(mic) { return glyph(mic.muted ? 'microphone_off' : 'microphone'); }
  // A level follows its slider while it moves: one request at a time per control, always the
  // latest value next. Releasing the slider sends the final value and rereads the bar.
  const liveLevels = {};
  async function sendLive(name, value) {
    const live = liveLevels[name] ||= {busy:false, next:null};
    live.next = value;
    if (live.busy) return;
    live.busy = true;
    while (live.next !== null) {
      const next = live.next; live.next = null;
      await call('strip_action', {name, value:next, live:true});
    }
    live.busy = false;
  }
  // One audio row: a mute button with the level's icon, a slider and the percentage.
  // `apply` keeps the bar's known level at the slider's, so a redraw before Steam answers does not
  // jump back to the old level.
  function levelRow({label, level, muted, icon, muteName, levelName, mutedLabel, unmutedLabel, onLive, apply}) {
    const row = node('div', null, 'fw-strip-row');
    row.setAttribute('role', 'group'); row.setAttribute('aria-label', label);
    const mute = stripButton(muteName, muted ? mutedLabel : unmutedLabel, muted,
      () => stripAction(muteName, 'strip_action', {name:muteName, enabled:!muted}));
    mute.replaceChildren(icon(level));
    const range = node('input'); range.type = 'range'; range.min = 0; range.max = 100; range.step = 1;
    range.value = level; range.setAttribute('aria-label', label);
    const value = node('span', level + '%', 'fw-volume-value');
    range.addEventListener('pointerdown', holdRender);
    range.addEventListener('input', () => {
      const next = Number(range.value);
      value.textContent = next + '%';
      mute.replaceChildren(icon(next));
      apply?.(next);
      onLive?.(next);
      sendLive(levelName, next);
    });
    range.addEventListener('change', () => {
      apply?.(Number(range.value));
      releaseRender();
      if (liveLevels[levelName]) liveLevels[levelName].next = null;
      stripAction(levelName, 'strip_action', {name:levelName, value:Number(range.value)});
    });
    return append(row, mute, range, value);
  }
  function volumeRow(audio) {
    return levelRow({label:audio.backend==='steam_vr'?'Headset Volume':'Volume', level:audio.volume, muted:audio.muted, muteName:'mute', levelName:'volume',
      mutedLabel:'Unmute', unmutedLabel:'Mute', icon:level => speakerGlyph({...audio, volume:level}),
      apply:level => { if (stripStatus?.audio) stripStatus.audio.volume = level; },
      onLive:level => {
        if (!speakerButton?.isConnected) return;
        speakerButton.replaceChildren(speakerGlyph({...audio, volume:level}));
        speakerButton.dataset.fwVolumeLevel = audio.muted ? 'muted' : String(volumeLevel(level));
      }});
  }
  function micRow(mic) {
    return levelRow({label:'Microphone', level:mic.volume, muted:mic.muted, muteName:'mic_mute', levelName:'mic_volume',
      mutedLabel:'Unmute microphone', unmutedLabel:'Mute microphone', icon:() => micGlyph(mic),
      apply:level => { if (stripStatus?.microphone) stripStatus.microphone.volume = level; }});
  }
  function mirrorRow(audio){
    return levelRow({label:'Audio Mirror',level:audio.volume,muted:audio.muted,muteName:'mirror_mute',levelName:'mirror_volume',
      mutedLabel:'Unmute audio mirror',unmutedLabel:'Mute audio mirror',icon:level=>speakerGlyph({...audio,volume:level}),
      apply:level=>{if(stripStatus?.audio_mirror)stripStatus.audio_mirror.volume=level;}});
  }
  // Steam's notifications: a bell left of the battery (a badge counts unread ones) that opens
  // FrameWork's notifications card in the bar.
  let notesAll = false, dismissArmed = '', dismissTimer = 0;
  const NOTE_ICONS = {gift:'gift', friend:'friend', family:'family', sale:'sale', comment:'comment', trade:'trade',
    game:'gamepad', clip:'clip', item:'item', steam:'bell'};
  function noteAction(what, id) {
    stripAction('notification', 'strip_action', {name:'notification', do:what, ...(id ? {id} : {})});
  }
  function notesButton(status) {
    const notes = status.notifications || {}, unread = notes.unread || 0;
    const label = desktopPreview && frameOffline ? 'Notifications' : !notes.available ? 'Notifications are unavailable' :
      unread ? `Notifications: ${unread} unread` : 'Notifications';
    const open = stripCard === 'notes';
    const btn = stripButton('bell', label, open, () => {
      toggleCard('notes'); notesAll = false; dismissArmed = '';
      // Opening the list is what Steam counts as seeing it: its own bell stops calling.
      if (stripCard === 'notes' && notes.unviewed > 0) noteAction('viewed'); else updateStrip();
    });
    if (unread) btn.appendChild(node('span', unread > 9 ? '9+' : String(unread), 'fw-note-badge'));
    btn.setAttribute('aria-expanded', String(open));
    return btn;
  }
  function ago(seconds) {
    if (!seconds) return '';
    const age = Math.max(0, Date.now() / 1000 - seconds);
    if (age < 60) return 'now';
    if (age < 3600) return Math.floor(age / 60) + ' min';
    if (age < 86400) return Math.floor(age / 3600) + ' h';
    if (age < 7 * 86400) return Math.floor(age / 86400) + ' d';
    return new Date(seconds * 1000).toLocaleDateString();
  }
  function notesPanel(status) {
    const notes = status.notifications || {};
    const wrap = node('div', null, 'fw-note-panel');
    wrap.setAttribute('role', 'group'); wrap.setAttribute('aria-label', 'Notifications');
    const busy = stripBusy === 'notification';
    const head = append(node('div', null, 'fw-note-head'), glyph('bell'), node('span', 'Notifications', 'fw-note-title'));
    if (notes.unread) head.appendChild(action('Mark All Read', () => noteAction('read_all'), '', busy));
    wrap.appendChild(head);
    if (!notes.available) {
      wrap.appendChild(node('div', "Steam's notifications are not available right now.", 'fw-stream-empty'));
      return wrap;
    }
    const items = notes.items || [];
    for (const item of notesAll ? items : items.slice(0, 5)) {
      const card = node('div', null, 'fw-note' + (item.read ? '' : ' fw-unread'));
      card.dataset.fwNote = item.id;
      const text = append(node('div', null, 'fw-note-text'),
        append(node('div', null, 'fw-note-line'), node('span', item.title + (item.count > 1 ? ` (${item.count})` : ''), 'fw-note-name'),
          node('span', ago(item.timestamp), 'fw-note-time')),
        ...(item.detail ? [node('div', item.detail, 'fw-note-detail')] : []));
      // Every notification has the same two buttons, sized and highlighted like the bar's own:
      // the eye opens it (its page in Steam, marking it read), X dismisses it (two taps).
      const armed = dismissArmed === item.id;
      const view = iconAction('eye', 'View', () => noteAction('view', item.id), 'fw-strip-btn fw-note-act');
      const dismiss = iconAction('close', armed ? 'Tap again to dismiss' : 'Dismiss', () => {
        if (!armed) {
          dismissArmed = item.id; clearTimeout(dismissTimer);
          dismissTimer = setTimeout(() => { dismissArmed = ''; updateStrip(); }, 4000);
          updateStrip(); return;
        }
        dismissArmed = ''; noteAction('dismiss', item.id);
      }, 'fw-strip-btn fw-note-act' + (armed ? ' fw-armed' : ''));
      view.disabled = dismiss.disabled = busy;
      append(card, glyph(NOTE_ICONS[item.kind] || 'bell'), text, view, dismiss);
      wrap.appendChild(card);
    }
    if (items.length > 5) wrap.appendChild(action(notesAll ? 'Show Fewer' : `Show All (${items.length})`,
      () => { notesAll = !notesAll; updateStrip(); }, 'fw-note-more'));
    if (!items.length) wrap.appendChild(node('div', 'No new notifications', 'fw-stream-empty'));
    return wrap;
  }
  // The time in Steam's own clock format (12 or 24 hours, as the bar reports it), kept current
  // by the bar's regular refresh.
  let clockElement = null;
  // Settings' clock sizes: the time's font size and its tab's height (pixels).
  const CLOCK_SIZES = {small:[14, 28], medium:[18, 34], large:[23, 40]};
  // Settings' text sizes: the native panel's magnification (Medium is its default).
  const TEXT_SIZES = {small:0.70, medium:0.81, large:0.96};
  function clockSize() {
    const size = snapshot?.config?.modules?.control_strip?.clock_size;
    return CLOCK_SIZES[size] ? size : 'small';
  }
  // Settings' battery sizes: the tab's scale (its height is 28 pixels at Small, as tall as the
  // clock's tab of the same size at the others).
  const BATTERY_SIZES = {small:1, medium:34 / 28, large:40 / 28};
  function batterySize() {
    const size = snapshot?.config?.modules?.control_strip?.battery_size;
    return BATTERY_SIZES[size] ? size : 'small';
  }
  function clockText() {
    const hour24 = stripStatus?.clock?.hour24;
    const options = {hour:'numeric', minute:'2-digit', ...(typeof hour24 === 'boolean' ? {hour12:!hour24} : {})};
    // On the PC the bar shows the Frame's time, in the Frame's time zone.
    const zone = window.FrameWorkDesktop && typeof stripStatus?.clock?.zone === 'string' ? stripStatus.clock.zone : '';
    if (zone) try { return new Date().toLocaleTimeString([], {...options, timeZone:zone}); } catch (_) { /* unknown zone */ }
    try { return new Date().toLocaleTimeString([], options); } catch (_) { return ''; }
  }
  // The panel's own placement controls: the headset's native panel, or on the PC the same
  // headset settings applied through validated requests (never a PC-only imitation).
  function panelControls(selected=true) {
    const native = window.frameworkPanel;
    if (native) return selected?selectedBracerHost(native):native;
    const saved = snapshot?.panel_state || {};
    const barSetup = desktopPanelSetup === 'bar' && (frameOffline || snapshot?.bar_defaults);
    if (!window.FrameWorkDesktop || (!saved.available && !barSetup)) return null;
    const host={remote:true, attached:!!saved.attached, stripDetached:!!saved.stripDetached,
      stripDock:Number.isInteger(saved.stripDock) ? saved.stripDock : -1, stripSized:!!saved.stripSized,
      zoomLevel:typeof saved.zoom === 'number' ? saved.zoom : 0,
      wristSettings:saved.wrist && typeof saved.wrist === 'object' ? saved.wrist : null,
      secondaryWristSettings:saved.wristSecondary || null,
      wrist:change => request('panel_action', {...change, action:'wrist'}),
      attach:on => request('set_panel_attachment', {attached:!!on}),
      zoomTo:value => request('panel_action', {action:'zoomTo', value}),
      strip:on => request('panel_action', {action:'strip', on:!!on}),
      stripPlace:place => request('panel_action', {action:'stripPlace', place}),
      reset:() => request('panel_action', {action:'reset'})};
    return selected?selectedBracerHost(host):host;
  }
  function selectedBracerHost(host) {
    const base=host.wrist;
    if(bracerSelection==='secondary')return {...host,wristSettings:host.secondaryWristSettings,
      wrist:change=>base({...change,bracer:'secondary'})};
    return host;
  }
  function setBracerSelection(which) {
    if(!['primary','secondary'].includes(which) || which===bracerSelection)return false;
    bracerSelection=which;dropBracerStage();bracerContent=null;bracerLiveKey='';bracerModule='';bracerTarget=null;
    bracerEditButton='';bracerSlotOpen=null;bracerCommandForm=false;bracerPreviewFace=null;wristResetConfirm=false;handleRailOpen=false;
    return true;
  }
  function selectBracer(which,notify=true) {
    if(!setBracerSelection(which))return;
    if(notify)window.frameworkSelectBracer?.(which);
    render();
  }
  function bracersByHand(pair) {
    const first = ['primary', pair?.wristSettings], second = ['secondary', pair?.secondaryWristSettings];
    return first[1]?.hand === 'right' ? {left:second, right:first} : {left:first, right:second};
  }
  function primaryBracerHand(pair) {
    const preferred = dock().primary_bracer || 'left', other = preferred === 'left' ? 'right' : 'left';
    const arms = bracersByHand(pair);
    const enabled = hand => !!arms[hand][1] && arms[hand][1].on !== false;
    return !enabled(preferred) && enabled(other) ? other : preferred;
  }
  function selectInitialBracer(pair) {
    if (!bracerEntry || !pair?.wristSettings) return;
    bracerEntry = false;
    const {left, right} = bracersByHand(pair);
    const enabled = ([, wrist]) => !!wrist && wrist.on !== false;
    const [which] = !enabled(left) && enabled(right) ? right : left;
    setBracerSelection(which);
    if (desktopControls) window.frameworkSelectBracer?.(which);
  }
  // The arm tile opens its editor, the star sets the mirror source, and the switch enables it.
  function bracerArms() {
    const pair=panelControls(false), arms=bracersByHand(pair), primary=primaryBracerHand(pair);
    const tiles=node('div',null,'fw-bracer-arms');tiles.setAttribute('role','group');tiles.setAttribute('aria-label','Enable Bracers');
    for(const [hand,name] of [['left','Left'],['right','Right']]){
      const [which,wrist]=arms[hand];
      const on=!!wrist&&wrist.on!==false,editing=which===bracerSelection;
      const tile=node('div',null,'fw-bracer-arm-tile'+(editing?' fw-selected':'')+(on?'':' fw-off'));
      const pick=action(null,()=>selectBracer(which),'fw-bracer-arm-pick',!wrist);
      append(pick,node('span',name+' Bracer','fw-bracer-arm-name'),
        node('span',!wrist?'Needs the updated Frame runtime':editing?(on?'Editing':'Off · Editing'):on?'On':'Off','fw-bracer-arm-state'));
      pick.setAttribute('aria-pressed',String(editing));pick.setAttribute('aria-label','Edit the '+name+' Bracer');
      const toggle=switchInput(on,'Enable the '+name+' Bracer');toggle.disabled=!wrist||typeof pair?.wrist!=='function';
      toggle.addEventListener('change',()=>{
        toggle.disabled=true;
        pair.wrist({on:toggle.checked,...(which==='secondary'?{bracer:'secondary'}:{})});
        if(toggle.checked&&!editing)selectBracer(which);
      });
      const otherWrist=arms[hand==='left'?'right':'left'][1];
      const star=primaryStar(hand===primary,name+' Bracer','bracer',()=>request('set_primary_bracer',{hand}),
        !wrist||(!on&&!!otherWrist&&otherWrist.on!==false));
      tiles.appendChild(append(tile,pick,star,toggle));
    }
    setting('Enable Bracers',null,'',{stack:true,cls:'fw-bracer-arms-row'}).appendChild(tiles);
  }
  const bracerChooser=bracerArms;
  function tickClock() {
    if (!clockElement?.isConnected) return;
    const text = clockText();
    if (clockElement.textContent !== text) { clockElement.textContent = text; clockElement.parentElement?.setAttribute?.('aria-label', 'Time ' + text); }
  }
  function renderStrip() {
    const preview = desktopPreview && frameOffline;
    const status = stripStatus || {};
    const strip = node('div', null, 'fw-strip');
    strip.dataset.fwComponent = 'framework.control_strip';
    strip.setAttribute('role', 'toolbar'); strip.setAttribute('aria-label', 'Command Bar');
    // The clock's tab on the bar's top-left corner, mirroring the battery's on the right.
    clockElement = null;
    let clockTab = null;
    if (stripItem('clock')) {
      const time = clockText();
      clockElement = node('span', time, 'fw-clock-time');
      const tab = append(node('span', null, 'fw-strip-tab fw-clock-tab'), clockElement);
      tab.setAttribute('role', 'img'); tab.setAttribute('aria-label', 'Time ' + time);
      tab.dataset.fwClockSize = clockSize();
      strip.appendChild(tab); clockTab = tab;
    }
    // The bar leaves room above itself for its tallest tab; the native panel's move grip below it.
    const [clockFont, clockHeight] = CLOCK_SIZES[clockSize()];
    const batteryScale = BATTERY_SIZES[batterySize()];
    const batteryShown = stripItem('battery') && (preview || status.battery?.percent != null);
    const tabHeight = Math.ceil(Math.max(28, clockElement ? clockHeight : 0, batteryShown ? 28 * batteryScale : 0));
    strip.fwVars = {'--fw-clock-font':clockFont + 'px', '--fw-clock-h':clockHeight + 'px', '--fw-tab-h':tabHeight + 'px',
      '--fw-battery-scale':String(batteryScale)};
    for (const [name, value] of Object.entries(strip.fwVars)) strip.style.setProperty(name, value);
    if (window.frameworkPanel) setVar(document.documentElement, '--fw-tab-h', tabHeight + 'px');
    const battery = status.battery || {};
    const batteryChip = batteryShown ? (() => {
      const power = batteryMeter(battery.percent, battery.charging, battery.plugged);
      power.className += ' fw-strip-tab';
      power.dataset.fwBatterySize = batterySize();
      power.title = preview ? 'Frame battery' : `Frame battery ${battery.percent}% · ${battery.state}`; power.setAttribute('aria-label', power.title);
      return power;
    })() : null;
    const audio = stripItem('audio') && status.audio?.available ? status.audio : null;
    const hasAudio=stripItem('audio')&&(preview||audio||status.microphone?.available||status.audio_mirror?.available);
    // The buttons, left to right in the user's order (Settings → Bar → Buttons).
    const radios = status.radios || {}, tray = status.tray || {}, bt = status.bluetooth;
    const airplane = radios.airplane === true;
    const buttons = {
      wifi:() => {
        if (!(preview || 'wifi' in radios)) return null;
        const level = radios.wifi ? wifiLevel(status.wifi_signal) : null;
        const strength = ['weak', 'fair', 'good', 'strong'][level] || '';
        const wifi = stripButton('wifi', preview ? 'Wi-Fi' : !radios.wifi ? 'Wi-Fi off' : strength ?
          `Wi-Fi on · ${strength} signal (${Math.round(status.wifi_signal)} dBm)` : 'Wi-Fi on', radios.wifi,
          () => stripAction('wifi', 'strip_action', {name:'wifi', enabled:!radios.wifi}),
          radios.wifi ? 'Tap again to turn off Wi-Fi. PC streaming over Wi-Fi stops.' : '');
        if (level != null) { wifi.replaceChildren(wifiGlyph(level)); wifi.dataset.fwSignal = String(level); }
        return wifi;
      },
      bluetooth:() => (preview ? devicesEnabled() : bt?.available) ? stripButton('bluetooth',
        preview ? 'Bluetooth' : `Bluetooth ${bt.enabled ? 'on' : 'off'}${bt.connected ? `, ${bt.connected} connected` : ''}`, bt?.enabled,
        () => stripAction('bluetooth', 'set_bluetooth', {enabled:!bt.enabled})) : null,
      airplane:() => (preview || 'airplane' in radios) ? stripButton('airplane',
        preview ? 'Airplane Mode' : airplane ? 'Airplane mode on' : 'Airplane mode off',
        airplane, () => stripAction('airplane', 'strip_action', {name:'airplane', enabled:!airplane}),
        airplane ? '' : 'Tap again to turn on airplane mode. Wi-Fi, Bluetooth and PC streaming stop.') : null,
      audio:() => {
        if (!hasAudio) return null;
        const speaker = stripButton(audio?.muted ? 'speaker_off' : 'speaker',
          preview?'Audio controls':audio?`Volume ${audio.volume}%${audio.muted ? ', muted' : ''}`:'Audio controls', stripCard === 'volume', () => { toggleCard('volume'); updateStrip(); });
        speaker.replaceChildren(speakerGlyph(audio||{volume:0,muted:false}));
        speaker.dataset.fwVolumeLevel = audio?.muted ? 'muted' : String(volumeLevel(audio?.volume||0));
        speakerButton = speaker;
        return speaker;
      },
      brightness:() => {
        const state = brightnessStatus || {};
        const level = Number.isFinite(state.level) ? ' · ' + state.level + '%' : '';
        const btn = stripButton('brightness', 'Display brightness' + level, stripCard === 'brightness', () => {
          toggleCard('brightness');
          if (stripCard === 'brightness') refreshBrightness(); else updateStrip();
        });
        btn.setAttribute('aria-expanded', String(stripCard === 'brightness'));
        return btn;
      },
      room_view:() => (preview || tray.room_view?.present) ? stripButton('room_view',
        preview ? 'Room View' : tray.room_view.active ? 'Room View on' : 'Room View off', tray.room_view?.active,
        () => stripAction('room_view', 'strip_action', {name:'room_view'}), '', false, tray.room_view?.icon) : null,
      playspace:() => (preview || tray.playspace?.present) ? stripButton('playspace', 'Playspace menu', undefined,
        () => stripAction('playspace', 'strip_action', {name:'playspace'}), '', false, tray.playspace?.icon) : null,
      streaming:() => streamButton(status),
      // Capture's record button: lit (a stop square) while recording.
      record:() => {
        if (!recordingEnabled()) return null;
        const recording = !preview && !!captureState().recording;
        const record = stripButton(recording ? 'record_stop' : 'record', preview ? 'Record' : recording ?
          'Stop recording (' + recordingTime() + ')' : 'Record what you see', recording,
          () => stripAction('record', 'capture_toggle', {}));
        if (recording) record.classList.add('fw-recording');
        return record;
      },
      notifications:() => (preview || status.notifications) ? notesButton(status) : null,
    };
    for (const id of stripOrder('buttons')) {
      const made = stripItem(id) && buttons[id]?.();
      if (made) strip.appendChild(made);
    }
    if (!preview && status.pc_stuck) {
      const fix = chip('alert', 'Fix PC Desktop', () => { repairConfirm = false; showTab('manage', 'general'); openPage('manage'); });
      fix.className += ' fw-alert-chip'; strip.appendChild(fix);
    }
    strip.appendChild(node('span', null, 'fw-strip-spacer'));
    const barHost = panelControls();
    if (barHost?.strip && !visorBarView) {
      // Lit while the Bar is docked on the Panel, as the Panel's own dock button is while docked.
      const loose = !!barHost.stripDetached;
      strip.appendChild(stripButton('dock_bar', loose ? 'Return the Command Bar to the panel' : barHost.remote ?
        'Detach the Command Bar in the headset' :
        'Detach the Command Bar: move it by its grip, or drop it above the docked window to dock it there',
        !loose, () => barHost.strip(!loose)));
    }
    if (batteryChip) strip.appendChild(batteryChip);
    // The cards on the bar's top edge, in the user's order: the first at the left corner, the next at
    // the right (one alone keeps its own side: the clock's left, the battery's right).
    const cards = stripOrder('cards').map(id => id === 'clock' ? clockTab : id === 'battery' ? batteryChip : null)
      .filter(Boolean);
    if (cards.length > 1) cards.forEach((card, n) => card.classList.add(n ? 'fw-tab-right' : 'fw-tab-left'));
    if (batteryChip || clockElement) strip.className += ' fw-has-tab';
    if (preview) return strip;
    if (audio && stripCard === 'volume') strip.appendChild(volumeRow(audio));
    if (hasAudio && stripCard === 'volume' && status.audio_mirror?.available) strip.appendChild(mirrorRow(status.audio_mirror));
    if (hasAudio && stripCard === 'volume' && status.microphone?.available) strip.appendChild(micRow(status.microphone));
    if (stripCard === 'brightness' && stripItem('brightness')) strip.appendChild(brightnessRow());
    if (stripCard === 'notes' && stripItem('notifications') && status.notifications) strip.appendChild(notesPanel(status));
    if (stripCard === 'stream' && stripItem('streaming') && (status.tray?.streaming?.present || status.stream?.hosts?.length))
      strip.appendChild(streamPanel(status));
    return strip;
  }
