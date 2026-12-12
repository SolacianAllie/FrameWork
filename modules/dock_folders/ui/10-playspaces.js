  // Playspaces: named rooms and seated setups (framework/playspaces.py). The Frame keeps each room's
  // home and boundary and recognises the room itself; a Room-scale playspace names a room, a Seated one
  // works anywhere. The page lists them with the tools; the Command Bar's Playspace card carries the
  // same tools and the playspaces usable in this room. The saved list comes with the state (so the PC
  // App shows it with the Frame away); the room the Frame is in comes from playspace_status.
  function playspacesEnabled() { return snapshot?.config?.modules?.playspaces?.enabled !== false; }
  function playspaceItems() { return snapshot?.config?.modules?.playspaces?.items || []; }
  function playspacesShown() {
    return visible && !frameOffline && ((page === 'playspaces' && !moduleClosed) || stripCard === 'playspace');
  }
  async function refreshPlayspaces(force = false) {
    if (playspacesLoading || frameOffline || (!force && !playspacesShown())) return;
    playspacesLoading = true;
    const reply = await call('playspace_status');
    playspacesLoading = false;
    // A Frame running an older FrameWork has no Playspaces yet.
    const value = reply.ok ? reply.value : {error:/unknown.*action|invalid action/i.test(reply.error || '') ?
      'Update FrameWork on the Frame to use Playspaces' : reply.error || 'Playspaces unavailable'};
    if (!reply.ok && playspacesStatus && !playspacesStatus.error) return;  // keep the last good answer
    playspacesStatus = value;
    if (replyChanged('playspaces', value)) playspacesRedraw();
  }
  function playspacesRedraw() { if (page === 'playspaces' && !moduleClosed) renderSoon(); else updateStrip(); }
  // Every change answers with the new status, shown at once.
  async function playspaceAction(act, arg = {}, busy = act) {
    playspacesBusy = busy; playspacesRedraw();
    const reply = await call(act, arg, 15000);
    playspacesBusy = '';
    if (!reply.ok) { setError(reply.error || 'Action failed'); return null; }
    error = '';
    playspacesStatus = reply.value; lastReplies.set('playspaces', JSON.stringify(reply.value));
    playspacesRedraw();
    return reply.value;
  }
  function playspaceUsable(item, status) {
    return item.kind === 'seated' || (!!status?.live?.universe && item.universe === status.live.universe);
  }
  function playspaceSummary(status) {
    if (frameOffline) return 'Frame away';
    if (!status) return 'Reading SteamVR’s playspace…';
    if (status.error) return status.error;
    if (!status.live?.awake) return 'Headset asleep';
    if (!status.live?.universe) return 'Looking for the room…';
    const active = playspaceItems().find(item => item.id === status.active);
    const room = playspaceItems().find(item => item.id === status.room);
    if (!active) return room ? room.name : playspacesEnabled() ? 'New room' : 'Room recognised';
    return `${active.name} · ${active.kind === 'seated' ? 'Seated' : 'Room-scale'}` +
      (room && room !== active ? ' · in ' + room.name : '');
  }
  // Recenter, Travel Mode, then SteamVR's own floor-height and boundary steps.
  function playspaceTools(status, withSave) {
    const live = status?.live || {}, travel = status?.travel, offline = frameOffline || !status || !!status.error;
    const tools = node('div', null, 'fw-playspace-tools');
    tools.setAttribute('role', 'group'); tools.setAttribute('aria-label', 'Playspace tools');
    const tool = (kind, label, act, arg, disabled, on) => {
      const btn = iconAction(kind, label, () => playspaceAction(act, arg, kind), 'fw-state' + (on ? ' fw-on' : ''));
      btn.disabled = offline || !!disabled || !!playspacesBusy;
      if (on !== undefined) btn.setAttribute('aria-pressed', String(!!on));
      return btn;
    };
    append(tools,
      tool('recenter', 'Recenter (Home here)', 'playspace_recenter', {}, !live.worn),
      // Each switch restarts the Frame's tracking; the service spaces them out (travel_wait).
      tool('travel', travel ? 'Travel Mode: on' : 'Travel Mode: off', 'playspace_travel', {enabled:!travel},
        typeof travel !== 'boolean' || status?.travel_wait > 0, travel === true),
      tool('floor', 'Floor height (SteamVR)', 'playspace_setup', {step:'floor'}, !live.awake),
      tool('boundary', 'New boundary (SteamVR)', 'playspace_setup', {step:'full'}, !live.awake));
    if (withSave) {
      // A room not saved yet is saved as Room-scale, then a Seated one; its editor opens to name it.
      // Travel Mode tracks in a room of its own, never saved as a room.
      const kind = status?.room || status?.travel ? 'seated' : 'room';
      const save = saveButton(kind === 'room' ? 'Save this room' : 'Save a Seated playspace', async () => {
        const result = await playspaceAction('playspace_save', {kind}, 'save');
        const saved = result && playspaceItems().find(item => item.id === result.active) ||
          result?.settings?.items?.find(item => item.id === result.active);
        if (saved) { playspaceEdit = saved.id; playspaceName = saved.name; playspaceRemoveArmed = ''; render(); }
      }, offline || !live.universe || !!playspacesBusy || playspaceItems().length >= 24);
      tools.appendChild(save);
    }
    return tools;
  }
  // One playspace: tap to use it (again: its Travel Mode back, a Seated one recentered). `compact` (the
  // Command Bar, or the list being put in order) leaves out the editing pencil; `arranging` rows only
  // drag, so a tap never puts one in use.
  function playspaceRow(item, status, compact, arranging = false) {
    const usable = playspaceUsable(item, status), active = status?.active === item.id;
    const row = node('div', null, 'fw-playspace' + (active ? ' fw-on' : '') + (usable ? '' : ' fw-elsewhere'));
    row.dataset.fwPlayspace = item.id;
    const pick = action(null, () => { if (!arranging) playspaceAction('playspace_use', {id:item.id}, item.id); },
      'fw-playspace-pick');
    // Arranging, the row takes the pointer (the button lets it through: fw-arranging in 01-styles.js).
    const unusable = !usable || frameOffline || !status || !!status.error || !status.live?.awake || !!playspacesBusy;
    if (arranging) pick.setAttribute('aria-disabled', 'true'); else pick.disabled = unusable;
    pick.setAttribute('aria-pressed', String(active));
    pick.setAttribute('aria-label', (active ? 'In use: ' : 'Use ') + item.name);
    const detail = [item.kind === 'seated' ? 'Seated' : 'Room-scale', ...(item.travel ? ['Travel Mode'] : []),
      ...(usable ? [] : ['another room']), ...(playspacesBusy === item.id ? ['switching…'] : [])].join(' · ');
    const seated = item.kind === 'seated';
    append(pick, glyph(seated ? 'playspace:seated' : 'playspace:room'),
      append(node('span', null, 'fw-playspace-text'), node('span', item.name, 'fw-playspace-name'),
        node('span', detail, 'fw-playspace-detail')));
    row.appendChild(pick);
    if (!compact) {
      const open = playspaceEdit === item.id;
      const pencil = iconAction('edit', open ? 'Stop editing' : 'Edit ' + item.name, () => {
        playspaceEdit = open ? '' : item.id; playspaceName = item.name; playspaceRemoveArmed = ''; render();
      }, 'fw-state' + (open ? ' fw-on' : ''));
      pencil.setAttribute('aria-pressed', String(open));
      row.appendChild(pencil);
    }
    return row;
  }
  // The open playspace's name, This Room, remove, then its type and Travel Mode.
  function renderPlayspaceEditor(item, status) {
    const name = field('Playspace name', playspaceName, 'playspace-name'); name.maxLength = 30;
    name.setAttribute('aria-label', 'Playspace name');
    const canSave = () => !!playspaceName.trim() && playspaceName.trim() !== item.name;
    const save = saveButton('Save name', () => playspaceAction('playspace_edit', {id:item.id, changes:{name:playspaceName.trim()}}, 'edit'),
      !canSave() || !!playspacesBusy);
    name.addEventListener('input', () => { playspaceName = name.value; save.disabled = !canSave() || !!playspacesBusy; });
    const live = status?.live;
    // This is the room: it names the room the Frame is in now (after a new scan gave it a new id, say).
    const here = iconAction('this_room', 'This is the room I’m in', () => playspaceAction('playspace_room', {id:item.id}, 'room'));
    here.disabled = frameOffline || !live?.universe || item.universe === live.universe || !!playspacesBusy ||
      (item.kind === 'room' && !!status?.room && status.room !== item.id);
    const armed = playspaceRemoveArmed === item.id;
    const remove = trashButton('Remove ' + item.name, async () => {
      if (!armed) { playspaceRemoveArmed = item.id; render(); return; }
      playspaceRemoveArmed = '';
      if (await playspaceAction('playspace_remove', {id:item.id}, 'remove')) { playspaceEdit = ''; render(); }
    }, !!playspacesBusy, armed);
    const box = node('div', null, 'fw-playspace-editor');
    box.appendChild(fieldRow(name, save, here, remove));
    content.appendChild(box);
    setting('Type', segmented('Playspace type', [['room', 'Room-scale'], ['seated', 'Seated']], item.kind,
      kind => playspaceAction('playspace_edit', {id:item.id, changes:{kind}}, 'edit'), !!playspacesBusy ||
        (item.kind === 'seated' && playspaceItems().some(other => other.kind === 'room' && other.universe === item.universe))),
      item.kind === 'seated' ? 'Recenters where you sit when you choose it' : 'Names the room; the Frame keeps its home and boundary');
    switchSetting('Travel Mode', item.travel,
      on => playspaceAction('playspace_edit', {id:item.id, changes:{travel:on}}, 'edit'),
      {hint:'For a moving car, train or plane only. Switching restarts tracking'});
  }
  function renderPlayspaces() {
    const status = playspacesStatus;
    if (!status && !frameOffline) refreshPlayspaces(true);
    const head = node('div', null, 'fw-playspace-status' + (status?.error ? ' fw-error' : ''));
    head.setAttribute('role', 'status');
    append(head, node('span', playspaceSummary(status), 'fw-playspace-summary'));
    content.appendChild(head);
    // A room backup restored from the PC App goes in place while SteamVR is stopped.
    if (status?.restore_pending) content.appendChild(node('p', 'Rooms from a backup come back when SteamVR restarts.', 'fw-muted'));
    // A Travel Mode switch waits its turn after the last one (the service switches it on its own).
    if (status?.travel_pending) content.appendChild(node('p', `Travel Mode switches in ${Math.max(1, status.travel_wait || 0)} s…`, 'fw-muted'));
    else if (status?.travel_wait > 0) content.appendChild(node('p', 'Tracking is restarting after a Travel Mode switch…', 'fw-muted'));
    content.appendChild(playspaceTools(status, true));
    // The room's boundary is off while a Seated playspace is in use (framework/playspaces.py sync_bounds).
    switchSetting('Hide the boundary while seated', snapshot?.config?.modules?.playspaces?.hide_seated_bounds !== false,
      on => playspaceAction('playspace_options', {changes:{hide_seated_bounds:on}}, 'options'),
      {hint:'Turns SteamVR’s Chaperone System off: no walls and no passthrough at the boundary. A Room-scale playspace turns it back on'});
    const items = playspaceItems();
    if (!items.length) { content.appendChild(node('p', 'No playspaces saved yet.', 'fw-muted')); return; }
    // Their order is the Command Bar card's and Next Playspace's. The lock at the title's right puts
    // them in a new one (saved offline too, from the PC App: pc_gui/offline.py).
    const arranging = playspacesUnlocked && items.length > 1;
    const lock = items.length > 1 ? arrangeLock(arranging, 'playspace order', () => {
      playspacesUnlocked = !arranging; playspaceEdit = ''; playspaceRemoveArmed = ''; render();
    }) : '';
    group('Saved Playspaces', list => {
      const rows = items.map(item => {
        const row = content.appendChild(playspaceRow(item, status, arranging, arranging));
        if (!arranging && playspaceEdit === item.id) renderPlayspaceEditor(item, status);
        return row;
      });
      if (arranging) arrangeRows(list, rows, items.map(item => item.id),
        ids => playspaceAction('playspace_reorder', {ids}, 'reorder'), true);
    }, lock);
  }
  // The Command Bar's Playspace card: the tools, then the playspaces usable here.
  function playspacePanel(status) {
    const wrap = node('div', null, 'fw-stream-panel fw-playspace-card');
    wrap.setAttribute('role', 'group'); wrap.setAttribute('aria-label', 'Playspace');
    const head = node('div', null, 'fw-stream-general');
    append(head, node('span', playspaceSummary(status), 'fw-stream-name'));
    wrap.appendChild(head);
    wrap.appendChild(playspaceTools(status, false));
    if (playspacesEnabled()) {
      const usable = playspaceItems().filter(item => playspaceUsable(item, status));
      for (const item of usable) wrap.appendChild(playspaceRow(item, status, true));
    }
    return wrap;
  }
