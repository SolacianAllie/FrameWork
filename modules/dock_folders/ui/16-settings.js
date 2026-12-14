  // A list of on/off settings in two columns (modules, Command Bar items).
  function switchGrid(items) {
    const grid = node('div', null, 'fw-set-grid'), outer = content;
    content = grid;
    try { for (const [label, checked, apply, options] of items) switchSetting(label, checked, apply, options); }
    finally { content = outer; }
    return content.appendChild(grid);
  }
  // A switchGrid whose rows can be put in order: unlocked, a row drags to a new place (or Alt+arrow
  // keys move it on), and `save` is given the ids in their new order. items: [id, label, checked, apply, options].
  function arrangeGrid(items, unlocked, save) {
    const grid = switchGrid(items.map(([, label, checked, apply, options]) => [label, checked, apply, options]));
    if (!unlocked) return grid;
    const rows = [...grid.children], ids = items.map(item => item[0]);
    grid.classList.add('fw-arranging');
    const clear = () => rows.forEach(row => row.classList.remove('fw-arrange-before', 'fw-arrange-after', 'fw-arrange-dragging'));
    const move = (id, to) => {
      const next = ids.filter(other => other !== id);
      next.splice(Math.max(0, Math.min(next.length, to)), 0, id);
      if (next.join() !== ids.join()) save(next);
    };
    rows.forEach((row, index) => {
      const id = ids[index];
      row.dataset.fwArrange = id; row.tabIndex = 0; row.title = 'Drag to reorder (or Alt+arrow keys)';
      row.addEventListener('keydown', event => {
        const step = {ArrowUp:-1, ArrowLeft:-1, ArrowDown:1, ArrowRight:1}[event.key];
        if (!event.altKey || !step) return;
        event.preventDefault(); move(id, index + step);
      });
      row.addEventListener('pointerdown', event => {
        if (event.button !== 0 || event.target?.closest?.('input')) return;
        arrangeDrag = {id, row, pointer:event.pointerId, x:event.clientX, y:event.clientY, moved:false, to:null};
        row.setPointerCapture?.(event.pointerId);
      });
      row.addEventListener('pointermove', event => {
        const drag = arrangeDrag;
        if (!drag || drag.row !== row || event.pointerId !== drag.pointer) return;
        if (!drag.moved) {
          if (Math.hypot(event.clientX - drag.x, event.clientY - drag.y) < 6) return;
          drag.moved = true; holdRender();
        }
        clear(); row.classList.add('fw-arrange-dragging');
        // Before the row under the pointer, or after it past its middle.
        const target = rows.find(other => {
          const r = other.getBoundingClientRect?.();
          return r && event.clientX >= r.left && event.clientX < r.right && event.clientY >= r.top && event.clientY < r.bottom;
        });
        drag.to = null;
        if (!target || target === row) return;
        const r = target.getBoundingClientRect(), after = event.clientX >= r.left + r.width / 2;
        target.classList.add(after ? 'fw-arrange-after' : 'fw-arrange-before');
        const at = rows.indexOf(target) + (after ? 1 : 0);
        drag.to = at > index ? at - 1 : at;
      });
      const end = (event, cancel) => {
        const drag = arrangeDrag;
        if (!drag || drag.row !== row || (event.pointerId != null && event.pointerId !== drag.pointer)) return;
        arrangeDrag = null; row.releasePointerCapture?.(drag.pointer); clear();
        if (!drag.moved) return;
        arrangeClickBlock = Date.now() + 400;   // the drag's release is not a tap on the switch
        releaseRender();
        if (!cancel && drag.to != null) move(id, drag.to);
      };
      row.addEventListener('pointerup', event => end(event, false));
      row.addEventListener('pointercancel', event => end(event, true));
      row.addEventListener('click', event => {
        if (Date.now() < arrangeClickBlock) { event.preventDefault(); event.stopPropagation?.(); }
      }, true);
    });
    return grid;
  }
  // An order saved from a list that shows only some of `full` (Record without Capture): the hidden
  // ones keep their places.
  function withHidden(shown, full) {
    const out = [...shown];
    full.forEach((id, n) => { if (!out.includes(id)) out.splice(Math.min(n, out.length), 0, id); });
    return out;
  }
  function arrangeLock(unlocked, label, toggle) {
    const lock = iconAction(unlocked ? 'unlock' : 'lock', (unlocked ? 'Lock ' : 'Unlock ') + label, toggle,
      'fw-state' + (unlocked ? '' : ' fw-on'));
    lock.setAttribute('aria-pressed', String(!unlocked));
    return lock;
  }
  // The paired PC's monitor capture service, asked through the Frame (Monitors' setup in the headset).
  let monitorService = null, monitorServiceBusy = false;
  async function refreshMonitorService() {
    if (monitorServiceBusy) return;
    monitorServiceBusy = true;
    const reply = await call('screens_service_status');
    monitorServiceBusy = false;
    monitorService = reply.ok ? reply.value : {error:reply.error || 'PC unavailable'};
    if (visible && (page === 'screens' || page === 'manage')) render();
  }
  async function setMonitorService(enabled) {
    if (monitorServiceBusy) return;
    monitorServiceBusy = true; render();
    const reply = await call('screens_service_enabled', {enabled});
    monitorServiceBusy = false;
    if (reply.ok) { monitorService = reply.value; error = ''; render(); }
    else setError(reply.error || 'PC monitor service could not be changed');
  }
  // Space between the active window and a panel or Command Bar docked beside or above it (cm).
  function gapSetting(key, label) {
    const value = typeof dock()[key] === 'number' ? dock()[key] : 3;
    const set = next => request('set_panel_gaps', {[key]:Math.round(Math.max(0, Math.min(15, next)) * 10) / 10});
    setting(label, stepControl(label, value.toFixed(1) + ' cm', () => set(value - 0.5), () => set(value + 0.5),
      {lessLabel:'smaller', moreLabel:'larger', canLess:value > 0, canMore:value < 15}));
  }
  // The Command Bar: its own feature (Settings → Command Bar in the headset; Systems → Bar on the
  // PC): on or off at the top, then as the Bracers' are, three tabs. Buttons: what it shows. Fit:
  // its sizes and where it docks. Behavior: how it shares the bar with Steam.
  function renderBarSettings(panelHost) {
    leadGroup('Command Bar', () => {
      switchSetting('Command Bar', stripEnabled(), enabled => request('set_module_enabled', {module_id:'control_strip', enabled}),
        {aria:'Enable Command Bar module', hint:'Status and quick controls above the panel.'});
    });
    if (!stripEnabled()) return;
    const section = subnav('bar', 'Command Bar sections', [['buttons', 'Buttons'], ['fit', 'Fit'], ['behavior', 'Behavior']]);
    if (section === 'behavior') {
      group('Steam’s Own Bar', () => switchSetting('Hide Migrated System Tools', snapshot.config.modules.control_strip?.hide_tray !== false,
        enabled => request('set_strip_hide_tray', {enabled}), {hint:"Hides Steam's own taskbar icons for the items the bar shows."}));
      return;
    }
    if (section === 'fit') {
      group('Sizes', () => {
        setting('Clock Size', sizeControl('clock', clockSize(), size => request('set_clock_size', {size}), 'fwClockSize'),
          '', {group:'Clock Size'});
        setting('Battery Size', sizeControl('battery', batterySize(), size => request('set_battery_size', {size}), 'fwBatterySize'),
          '', {group:'Battery Size'});
      });
      if (panelHost) renderBarDocking(panelHost);
      return;
    }
    // Cards ride on the bar's top edge; buttons sit along it. Each list in the bar's order, and with
    // the lock open, put in a new one.
    const lock = arrangeLock(barItemsUnlocked, 'Command Bar order', () => { barItemsUnlocked = !barItemsUnlocked; render(); });
    group('Command Bar Items', () => {
      const items = ids => ids.map(id => {
        const [label, icon] = STRIP_ITEM_NAMES[id];
        return [id, label, stripItem(id), enabled => request('set_strip_item', {item:id, enabled}),
          {aria:`Show ${label} on the Command Bar`, data:{fwStripItem:id}, icon}];
      });
      block(node('div', 'Cards', 'fw-subhead'));
      arrangeGrid(items(stripOrder('cards')), barItemsUnlocked, order => request('set_strip_order', {kind:'cards', order}));
      block(node('div', 'Buttons', 'fw-subhead'));
      const buttons = stripOrder('buttons').filter(id => id !== 'record' || recordingEnabled());
      arrangeGrid(items(buttons), barItemsUnlocked,
        order => request('set_strip_order', {kind:'buttons', order:withHidden(order, stripOrder('buttons'))}));
    }, lock);
  }
  // The Command Bar's items: their names and icons (as the bar draws them).
  const STRIP_ITEM_NAMES = {clock:['Clock', 'clock'], battery:['Battery', 'battery_card'], wifi:['Wi-Fi', 'wifi'],
    bluetooth:['Bluetooth', 'bluetooth'], airplane:['Airplane Mode', 'airplane'], audio:['Audio', 'speaker'],
    brightness:['Display Brightness', 'brightness'], room_view:['Room View', 'room_view'],
    playspace:['Playspace', 'playspace'], streaming:['PC Streaming', 'stream_pc'],
    record:['Record', 'record'], notifications:['Notifications', 'bell']};
  function renderBarDocking(native) {
    group('Docking', () => {
      gapSetting('bar_gap', 'Command Bar Gap');
      // A Command Bar docked above the window can span the window's whole width (room for more controls).
      const across = native.stripDock === 3;
      // A width dragged at the bar's right end is neither: Panel brings back the panel's width.
      const width = across ? 'window' : !native.stripSized ? 'panel' : '';
      setting('Command Bar Width', segmented('Command Bar Width', [
        ['panel', 'Panel', 'Command Bar as wide as the panel'],
        ['window', 'Window', 'Command Bar across the top of the window']], width,
        next => native.stripPlace?.(next === 'window' ? 3 : 1)), 'Window spans the top of the window while docked.');
      // The Command Bar's own button returns it too; this one is here in case the bar is out of reach.
      if (native.stripDetached && native.strip) actions(node('span', null, 'fw-spacer'),
        action('Reset Bar Position', () => native.strip(false)));
    });
  }
  // The Visor: FrameWork modules held in view (framework/visor.py). Its button chord turns
  // interaction on and off so a game keeps the controllers the rest of the time.
  const VISOR_PLACES = [['top-left','↖','Top left'],['top','↑','Top'],['top-right','↗','Top right'],
    ['left','←','Left'],null,['right','→','Right'],['bottom-left','↙','Bottom left'],['bottom','↓','Bottom'],
    ['bottom-right','↘','Bottom right']];
  // The Command Bar and the Panel mount in slots (top or bottom, left or right); the clock and
  // battery cards, shown while the Command Bar is not, go at any of eight places.
  const VISOR_ITEMS = [
    ['bar','Command Bar','The clock, battery and quick actions; grows away from its slot.',
      [['top','Top','Command Bar at the top of the view'],['bottom','Bottom','Command Bar at the bottom of the view']]],
    ['panel','Panel','The FrameWork button, which opens the Visor’s own Panel.',
      [['left','Left','Panel at the left of the view'],['right','Right','Panel at the right of the view']]],
    ['clock','Clock','The time, while the Command Bar is off the Visor.'],
    ['battery','Battery','The headset’s charge, while the Command Bar is off the Visor.'],
    ['diagnostics','Diagnostics','Frame rate and CPU and GPU frame times, as SteamVR’s graph shows them.'],
    ['system','System','The Frame’s CPU and GPU load, temperatures and memory.'],
    ['controllers','Controllers','Each controller’s battery.'],
    ['network','Network','Wi-Fi signal, band and speed, and PC streaming.'],
    ['notifications','Notifications','Steam’s latest notification, for 10 seconds when it arrives.'],
    ['recording','Recording','A red dot and the time while Capture records.']];
  const VISOR_SHOW = {always:'Always', armed:'Interacting', look:'Look'};
  // A module's row while it is on: where it is and when it shows.
  function visorSummary(current, slots) {
    const place = current.place === 'free' ? 'Free' : slots ? slots.find(s => s[0] === current.place)?.[1] :
      VISOR_PLACES.find(p => p?.[0] === current.place)?.[2];
    return [place, VISOR_SHOW[current.show || 'always'], (current.opacity ?? 100) < 100 ? current.opacity + '%' : '']
      .filter(Boolean).join(' · ');
  }
  // The eye tracking's state for Look modules (the native panel's report).
  let visorGazeElement = null;   // the Look line, kept current in place (liveLines)
  const VISOR_GAZE = {
    off:'Set a module’s Visible to Look to show it when you look into its zone.',
    waiting:'Waiting for eye tracking: it starts once the headset is on (Settings → General → Eye Tracking).',
    tracking:'Eye tracking is working.',
    unavailable:'Eye tracking is not available from SteamVR. Update SteamVR, then FrameWork.'};
  const VISOR_BUTTON_NAMES = {grip:'Grip', trigger:'Trigger', thumbstick:'Stick Click', bumper:'Bumper', a:'A', b:'B',
    x:'X', y:'Y', menu:'Menu', view:'View', dpad_up:'D-pad Up', dpad_down:'D-pad Down', dpad_left:'D-pad Left',
    dpad_right:'D-pad Right'};
  function visorButtonName(id) {
    const [hand, name] = id.split('.');
    const label = name === 'thumbstick' ? (hand === 'left' ? 'L3' : 'R3') : VISOR_BUTTON_NAMES[name] || name;
    return (hand === 'left' ? 'Left ' : 'Right ') + label;
  }
  function setVisor(changes) { return request('set_visor', {changes}); }
  // A module's place: a slot, or Free (kept where it is now, then moved by dragging).
  function setVisorPlace(item, place) {
    return setVisor({items:{[item]:place === 'free' ? {place, at:visorCurrentAt(snapshot.visor, item)} : {place}}});
  }
  function visorPlaces(item, current, disabled = false) {
    const grid = node('div', null, 'fw-visor-places');
    grid.setAttribute('role', 'group'); grid.setAttribute('aria-label', 'Visor place for ' + item);
    // The middle of the grid: Free.
    for (const place of VISOR_PLACES.map(p => p || ['free', '✥', 'Free: where you put it'])) {
      const [value, arrow, label] = place, chosen = value === current.place;
      const btn = action(arrow, () => { if (!chosen) setVisorPlace(item, value); }, chosen ? 'fw-on' : '', disabled);
      btn.setAttribute('aria-label', label); btn.setAttribute('aria-pressed', String(chosen));
      grid.appendChild(btn);
    }
    return grid;
  }
  let bindingChord = false;
  async function bindVisorChord() {
    if (bindingChord) return;
    bindingChord = true; render();
    const result = await call('visor_bind_chord', {}, 20000);
    bindingChord = false;
    if (!visible || page !== 'manage' || stopped ||
        (desktopControls ? desktopPanelSetup : pageTabs.manage === 'systems' && pageTabs.systems) !== 'visor') return;
    if (!result.ok) { setError(/unknown action/i.test(result.error || '') ?
      'Update FrameWork on the Frame to bind a controller chord.' : result.error || 'Could not read the controllers'); return; }
    await setVisor({chord:{buttons:result.value}});
  }
  function renderVisorSettings() {
    const visor = snapshot?.visor;
    if (!visor) { statusBanner('off', 'Visor unavailable', 'Update FrameWork on the Frame to use the Visor.'); return; }
    const off = !visor.enabled, chord = visor.chord || {buttons:[], hold_ms:2000};
    // On or off at the top; then, as the Bracers' are, three tabs. Modules: what it shows and
    // where. Fit: how far out and how wide. Behavior: the chord that turns interaction on, and Look.
    leadGroup('Visor', () => {
      switchSetting('Visor', visor.enabled, enabled => setVisor({enabled}), {aria:'Visor',
        hint:'FrameWork held in view. Hold the button chord (under Behavior) to use it.'});
      if (!off && visor.armed) block(node('p', 'Interaction is on now.', 'fw-muted'));
    });
    if (off) return;   // its settings show once it is on
    const section = subnav('visor', 'Visor sections', [['modules', 'Modules'], ['fit', 'Fit'], ['behavior', 'Behavior']]);
    if (section === 'fit') {
      group('Placement', () => {
        setting('Distance', slideControl('Visor distance', 0.5, 2, 0.1, visor.distance, value => value.toFixed(1) + ' m',
          distance => setVisor({distance}), off));
      });
    }
    if (section === 'fit') group('Visor Edges', () => {
      const edges = visor.edges || {side:30, top:20, bottom:20};
      const degrees = value => value + '°';
      setting('Sides', slideControl('Visor side edges', 10, 60, 1, edges.side ?? 30, degrees,
        side => setVisor({edges:{side}}), off));
      setting('Top', slideControl('Visor top edge', 5, 50, 1, edges.top ?? 20, degrees,
        top => setVisor({edges:{top}}), off));
      setting('Bottom', slideControl('Visor bottom edge', 5, 50, 1, edges.bottom ?? 20, degrees,
        bottom => setVisor({edges:{bottom}}), off));
    }, 'Degrees from the middle of view');
    if (section === 'fit') return;
    const looks = VISOR_ITEMS.some(([item]) => visor.items?.[item]?.on !== false && visor.items?.[item]?.show === 'look');
    if (section === 'behavior') group('Look', () => {
      const look = visor.look || {dwell_ms:300, linger_ms:1500};
      // Kept up to date in place as the eyes move (liveLines): the gaze is not a reason to redraw.
      visorGazeElement = node('p', VISOR_GAZE[looks ? (visor.gaze || 'waiting') : 'off'], visor.gaze === 'unavailable' && looks ? 'fw-error' : 'fw-muted');
      visorGazeElement.dataset.fwLooks = String(looks);
      block(visorGazeElement);
      // Calibration: targets in the headset to look at in turn; the fit corrects every look after.
      const progress = visor.calibration, fitted = !!look.calibration, running = progress?.state === 'running';
      const calibrate = action(running ? 'Cancel' : fitted ? 'Calibrate Again' : 'Calibrate',
        () => request('visor_calibrate', {on:!running}), running ? '' : 'fw-on', off && !running);
      calibrate.setAttribute('aria-label', running ? 'Cancel the eye tracking calibration' : 'Calibrate eye tracking');
      // The quick check: five targets, for how the headset sits now (kept on top of the calibration).
      const check = running ? null : action('Quick Check', () => request('visor_calibrate', {on:true, quick:true}), '', off);
      if (check) check.setAttribute('aria-label', 'Quick check of the eye tracking');
      // Reset forgets the calibration: a second, red press confirms it (as other resets do).
      const reset = fitted && !running ? action(visorResetConfirm ? 'Confirm Reset' : 'Reset', () => {
        if (!visorResetConfirm) { visorResetConfirm = true; render(); return; }
        visorResetConfirm = false; setVisor({look:{calibration:null}});
      }, visorResetConfirm ? 'fw-danger' : '', off) : null;
      if (reset) reset.setAttribute('aria-label', visorResetConfirm ? 'Confirm: reset the eye tracking calibration' : 'Reset the eye tracking calibration');
      const cancelReset = reset && visorResetConfirm ? action('Cancel', () => { visorResetConfirm = false; render(); }) : null;
      const quick = progress?.check === true, of = progress?.of ?? (quick ? 5 : 25);
      const drift = look.calibration?.drift;
      // Its state beside the title; what happened, under it, only when there is something to say.
      const state = running ? `${Math.min((progress.step ?? 0) + 1, of)} of ${of}` : progress?.state === 'failed' ? 'Failed' :
        fitted ? 'Calibrated' : 'Not calibrated';
      const detail = running ? 'Look at each target until it moves.' :
        progress?.state === 'failed' ? (quick ? 'Quick check failed: ' : 'Calibration failed: ') + (progress.reason || 'try again') + '.' :
        progress?.state === 'done' && quick && fitted ? `Checked: looks were off by ${progress.before}° on average, now ${progress.after}°.` :
        progress?.state === 'done' && fitted ? `${progress.curved ? 'Fitted to every target: l' : 'L'}ooks were off by ` +
          `${progress.before}° on average, now ${progress.after}° (on targets left out of the fit).` :
        fitted && drift ? `Checked: turned ${drift.roll}°, moved ${drift.x}° and ${drift.y}°.` : '';
      const calibration = setting('Calibration', line(calibrate, ...[check, reset, cancelReset].filter(Boolean)), detail, {stack:true});
      const stateMark = node('span', state, 'fw-set-state' + (fitted && !running && progress?.state !== 'failed' ? ' fw-good' :
        progress?.state === 'failed' ? ' fw-bad' : ''));
      stateMark.setAttribute('role', 'status');
      calibration.children[0].children[0].appendChild(stateMark);   // (the row's text, then its label)
      if (!running) {
        calibration.children[0].appendChild(node('span', 'Calibrate: 25 targets, about 45 s.', 'fw-set-hint'));
        calibration.children[0].appendChild(node('span', 'Quick Check: 5 targets, after putting the headset on.', 'fw-set-hint'));
      }
      // The gaze ring: where the Visor sees you look, and how much a look forgives.
      setting('Gaze Ring', slideControl('Gaze ring size', 0, 15, 1, look.ring ?? 3, value => value === 0 ? 'Point' : value + '°',
        ring => setVisor({look:{ring}}), off),
        'A larger ring shows Look modules more easily.');
      setting('Show Ring', segmented('Show the gaze ring', [['moving','Moving','While Move Modules is on'],['always','Always'],
        ['never','Never']], look.ring_show || 'moving', ring_show => setVisor({look:{ring_show}}), off),
        'Always: shows where you look, to check the tracking.');
      setting('Look For', slideControl('Look time', 0, 2, 0.1, (look.dwell_ms ?? 300) / 1000,
        value => value === 0 ? 'Instant' : value.toFixed(1) + ' s', value => setVisor({look:{dwell_ms:Math.round(value * 10) * 100}}), off),
        'How long a look takes to show a module.');
      setting('Stays For', slideControl('Stay time after looking away', 0, 10, 0.5, (look.linger_ms ?? 1500) / 1000,
        value => value.toFixed(1) + ' s', value => setVisor({look:{linger_ms:Math.round(value * 10) * 100}}), off),
        'How long it stays after you look away.');
    });
    if (section === 'behavior') group('Button Chord', () => {
      setting('Buttons', action(bindingChord ? 'Listening…' : 'Bind', bindVisorChord, '', off || frameOffline || bindingChord),
        bindingChord ? 'Press the controller buttons together, then release them.' :
        (chord.buttons || []).map(visorButtonName).join(' + '));
      setting('Hold For', slideControl('Chord hold time', 0, 5, 0.1, (chord.hold_ms ?? 2000) / 1000,
        value => value === 0 ? 'Instant' : value.toFixed(1) + ' s', value => setVisor({chord:{hold_ms:Math.round(value * 10) * 100}}), off),
        'Instant: on as soon as every button is down.');
      setting('Turn Off After', slideControl('Turn interaction off after', 0, 120, 5, visor.idle_seconds ?? 20,
        value => value === 0 ? 'Never' : value + ' s', idle_seconds => setVisor({idle_seconds}), off),
        'Unused this long, the controllers go back to the game.');
    }, 'Turns interaction on and off');
    if (section === 'behavior') return;
    // Every module as one row (its switch, and what it shows when on); its options open under it
    // with the chevron left of its name (as the Dashboard's cards fold). They start folded, and stay
    // as they were left (on this device); switching a module on opens it.
    group('Modules', () => {
      // Moving modules: the lock (in the PC app, the one in the VR Preview's header).
      if (!desktopControls) setting('Move Modules', editLock(visor.unlocked === true, 'Visor modules',
        () => request('visor_unlock', {on:visor.unlocked !== true}), off), 'Unlock to show every module: point at one, hold the trigger and move it.');
      for (const [item, label, hint, slots] of VISOR_ITEMS) {
        // (An older FrameWork on the Frame has no such card.)
        if (VISOR_CARDS.includes(item) && !visor.items?.[item]) continue;
        const current = visor.items?.[item] || {}, on = current.on !== false, open = on && expandedCards.has('visor:' + item);
        const toggle = switchInput(on, 'Show ' + label + ' on the Visor');
        toggle.disabled = off;
        toggle.addEventListener('change', () => {
          toggle.disabled = true;
          if (toggle.checked) setExpanded('visor:' + item, true);
          setVisor({items:{[item]:{on:toggle.checked}}});
        });
        const row = setting(label, toggle, on ? visorSummary(current, slots) : hint, {cls:'fw-visor-module'});
        row.dataset.fwVisorModule = item;
        if (on) {
          settingDisclosure(row, label + ' options', open, () => { setExpanded('visor:' + item, !open); render(); });
        } else row.insertBefore(node('span', null, 'fw-fold fw-fold-none'), row.children[0]);
        if (open) {
          const sub = node('div', null, 'fw-subsettings'), outer = content;
          content.appendChild(sub); content = sub;
          try { visorModuleOptions(item, label, current, slots, off); } finally { content = outer; }
        }
      }
    });
  }
  // A module's options: where it is, when it shows, its look zone (on Look), the Panel's own, opacity.
  function visorModuleOptions(item, label, current, slots, off) {
    if (item !== 'bar' && item !== 'panel') block(node('p', VISOR_ITEMS.find(i => i[0] === item)[2], 'fw-muted'));
    const freeHint = current.place === 'free' ? `Free, at ${visorDegrees(current.at?.x)}°, ${visorDegrees(current.at?.y)}°. ` +
      (desktopControls ? 'Drag it on the map.' : 'Move it with Move Modules.') : '';
    if (slots) setting('Slot', segmented(label + ' slot', [...slots, ['free', 'Free', label + ' where you put it']], current.place,
      place => setVisorPlace(item, place), off), freeHint);
    else setting('Place', visorPlaces(item, current, off), freeHint || 'The middle is Free.');
    setting('Visible', segmented(label + ' visible', [['always','Always'],['armed','Interacting'],
      ['look','Look','Shown when you look toward it']], current.show || 'always', show => setVisor({items:{[item]:{show}}}), off),
      'Look: when you look toward it, and while interacting.');
    if (current.show === 'look') {
      // The same reach on every side (an older, uneven zone reads as its widest side).
      const reach = Math.max(...Object.values({left:6, right:6, up:6, down:6, ...(current.zone || {})}));
      setting('Look Zone', slideControl(label + ' look zone', 0, VISOR_ZONE_LIMIT, 1, reach,
        value => value + '°', value => setVisor({items:{[item]:{zone:{left:value, right:value, up:value, down:value}}}}), off),
        'How far round it a look counts, on every side.' + (desktopControls ? ' Drag its edge on the map.' : ''));
    }
    if (item === 'panel') {
      // Where the open Panel stands: beside its button, or where it was moved on its own.
      const openAt = current.open_at;
      const beside = action('Beside the Button', () => setVisor({items:{panel:{open_at:null}}}), '', off || !openAt);
      beside.setAttribute('aria-label', 'Open the Visor\'s Panel beside its button again');
      setting('Panel Place', beside, openAt ? `Moved: opens at ${visorDegrees(openAt.x)}°, ${visorDegrees(openAt.y)}°.` :
        'Beside its button. Drag the open Panel’s grip to move it.');
      // Which way the Visor's Panel opens from its button (or from where it was moved): across and up or down.
      const expand = {x:'auto', y:'auto', ...(current.expand || {})};
      setting('Opens Across', segmented('Panel opens across', [['auto','Auto','Toward the middle of the view'],
        ['left','Left'],['right','Right']], expand.x, x => setVisor({items:{panel:{expand:{x}}}}), off),
        'Auto: toward the middle of the view.');
      setting('Opens Up or Down', segmented('Panel opens up or down', [['auto','Auto','Up below the middle of the view, else down'],
        ['down','Down'],['up','Up']], expand.y, y => setVisor({items:{panel:{expand:{y}}}}), off),
        'Auto: up when the button is low in view.');
    }
    setting('Opacity', slideControl(label + ' opacity', 20, 100, 5, current.opacity ?? 100, value => value + '%',
      opacity => setVisor({items:{[item]:{opacity}}}), off));
  }
  // Frame Controls → Visor, its VR Preview: a map of the wearer's view as the headset draws it,
  // on the Visor's plane a metre out (flat, so the edges' frame is the rectangle the headset shows,
  // and straight lines stay straight). Everything is placed as native/overlay/visor.hpp places it,
  // at a metre (the Visor scales with its distance, so the picture is the same at any): slots with
  // outer edges on the edges, rows growing inward, free modules at their `at`, each surface turned
  // to face the eye. The Look modules' zones are drawn as the headset tests them. Dragging a
  // module places it freely; dragging a zone's side sets how far it reaches.
  // (As native/overlay/visor.hpp sizes them: metres at a metre.)
  const VISOR_SIZES = {panel:[0.07, 0.07], clock:[0.12, 0.048], battery:[0.10, 0.048], bar:[0.30, 0.05],
    diagnostics:[0.22, 0.13], system:[0.17, 0.075], controllers:[0.15, 0.048], network:[0.17, 0.06], notifications:[0.24, 0.06],
    recording:[0.12, 0.048]};
  const VISOR_CARDS = ['diagnostics', 'system', 'controllers', 'network', 'notifications', 'recording'];
  const VISOR_SHOW_NAMES = {always:'Always', armed:'Interacting', look:'Look'};
  const VISOR_UNIT = 100;                        // map units for a metre on the plane
  const VISOR_MARGIN = 0.14;                     // the map shows this much (metres on the plane) round the edges
  const VISOR_ZONE_LIMIT = 30;
  let visorDrag = null;                          // a module, or a zone's side, being dragged on the map
  // The PC's monitors docked on the Visor, shown (and placed) on the map: read every few seconds
  // while it shows.
  let visorScreens = null, visorScreensAt = 0, visorScreensLoading = false;
  const visorMonitors = status => (status?.settings?.screens || []).filter(s => s.mount === 'visor' && s.mount_at && -s.mount_at.z > 0.05);
  async function refreshVisorScreens() {
    if (visorScreensLoading || typeof screensEnabled !== 'function' || !screensEnabled()) return;
    visorScreensLoading = true;
    const reply = await call('screens_status');
    visorScreensLoading = false; visorScreensAt = Date.now();
    if (!reply.ok) return;
    const before = JSON.stringify(visorMonitors(visorScreens));
    visorScreens = reply.value;
    if (JSON.stringify(visorMonitors(visorScreens)) !== before && visible && page === 'visor' && !visorDrag) render();
  }
  // A free module's place as shown: to a tenth of a degree.
  const visorDegrees = value => Math.round((Number(value) || 0) * 10) / 10 || 0;
  const visorDeg = radians => radians * 180 / Math.PI, visorTan = degrees => Math.tan(degrees * Math.PI / 180);
  // How far from the middle a surface `size` across stands for its outer edge to be on the edge
  // at `edgeTan` (it faces the eye): as the headset works it out.
  function visorInside(edgeTan, size) {
    const edge = Math.atan(edgeTan);
    let centre = edge;
    for (let i = 0; i < 4; ++i) centre = edge - Math.atan(size / 2 * Math.cos(centre));
    return Math.max(0, Math.tan(centre));
  }
  // The corners, seen from the eye on the plane, of a surface w x h centred at (x, y) on it and
  // turned to face the eye.
  function visorCorners(x, y, w, h) {
    const len = Math.hypot(x, y, 1), z = [-x / len, -y / len, 1 / len];
    const across = Math.hypot(z[2], z[0]), ax = [z[2] / across, 0, -z[0] / across];
    const ay = [z[1] * ax[2] - z[2] * ax[1], z[2] * ax[0] - z[0] * ax[2], z[0] * ax[1] - z[1] * ax[0]];
    return [[-0.5, -0.5], [0.5, -0.5], [0.5, 0.5], [-0.5, 0.5]].map(([i, j]) => {
      const p = [x + ax[0] * w * i + ay[0] * h * j, y + ax[1] * w * i + ay[1] * h * j, -1 + ax[2] * w * i + ay[2] * h * j];
      return [p[0] / -p[2], p[1] / -p[2]];
    });
  }
  // What the eye sees of a surface at (x, y): its extent on the plane [left, right, bottom, top].
  function visorSeen(x, y, w, h) {
    const c = visorCorners(x, y, w, h), xs = c.map(p => p[0]), ys = c.map(p => p[1]);
    return [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)];
  }
  // Moved until what the eye sees of it is inside the edges, on the one it is held by (`sx`: -1
  // left, 1 right; `sy`: -1 bottom, 1 top): the headset's fit().
  function visorOnEdge(lo, hi, s, low, high) {
    return s > 0 ? high - hi : s < 0 ? -low - lo : hi > high ? high - hi : lo < -low ? -low - lo : 0;
  }
  function visorFit(x, y, w, h, sx, sy, tans) {
    for (let k = 0; k < 6; ++k) {
      const [x0, x1, y0, y1] = visorSeen(x, y, w, h);
      const dx = visorOnEdge(x0, x1, sx, tans.side, tans.side), dy = visorOnEdge(y0, y1, sy, tans.bottom, tans.top);
      if (Math.abs(dx) < 1e-6 && Math.abs(dy) < 1e-6) break;
      x += dx; y += dy;
    }
    return [x, y];
  }
  // A free module's `at` (degrees) kept so it stays inside the edges for its size (w x h metres
  // at a metre). The Command Bar's `at` is its held edge: its top above the middle, else its bottom.
  function visorClampAt(item, w, h, x, y, edges) {
    const across = Math.max(0, edges.side - visorDeg(Math.atan(w / 2)));
    const hh = visorDeg(Math.atan(h / 2));
    const up = item === 'bar' ? edges.top : Math.max(0, edges.top - hh);
    const down = item === 'bar' ? edges.bottom : Math.max(0, edges.bottom - hh);
    return [Math.min(across, Math.max(-across, x)), Math.min(up, Math.max(-down, y))];
  }
  // A free module's centre on the plane for its `at`.
  function visorFreeCentre(item, w, h, at) {
    const y = visorTan(at[1]);
    return [visorTan(at[0]), item === 'bar' ? y + (at[1] >= 0 ? -h / 2 : h / 2) : y];
  }
  function visorBox(item, x, y, w, h, place) {
    const corners = visorCorners(x, y, w, h), xs = corners.map(c => c[0]), ys = corners.map(c => c[1]);
    const held = item === 'bar' ? y + (y >= 0 ? h / 2 : -h / 2) : y;
    return {item, x, y, w, h, place, corners, box:[Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)],
      at:[visorDeg(Math.atan(x)), visorDeg(Math.atan(held))]};
  }
  // Where each module stands (or would, when shown), as the headset's layout(true).
  function visorMapLayout(visor) {
    const edges = {side:30, top:20, bottom:20, ...(visor.edges || {})}, items = visor.items || {};
    const tans = {side:visorTan(edges.side), top:visorTan(edges.top), bottom:visorTan(edges.bottom)};
    const on = item => items[item] && items[item].on !== false;
    const free = item => items[item]?.place === 'free';
    const size = item => item === 'bar' && Array.isArray(visor.bar_size) ? visor.bar_size : VISOR_SIZES[item];
    const freeBox = (item, w, h) => {
      const at = items[item].at || {x:0, y:0};
      const [x, y] = visorFit(...visorFreeCentre(item, w, h, visorClampAt(item, w, h, at.x, at.y, edges)), w, h, 0, 0, tans);
      return visorBox(item, x, y, w, h, 'free');
    };
    // The clock and battery ride in the Command Bar while it is on; cards only without it.
    const barOn = on('bar'), boxes = [];
    if (barOn) {
      const [w, h] = size('bar'), low = items.bar.place === 'bottom';
      const [x, y] = visorFit(0, low ? -visorInside(tans.bottom, h) : visorInside(tans.top, h), w, h, 0, low ? -1 : 1, tans);
      boxes.push(free('bar') ? freeBox('bar', w, h) : visorBox('bar', x, y, w, h, low ? 'bottom' : 'top'));
    }
    const parts = [['panel', on('panel')], ['clock', !barOn && on('clock')], ['battery', !barOn && on('battery')],
      ...VISOR_CARDS.map(card => [card, on(card)])];
    for (const [place] of VISOR_PLACES.filter(Boolean)) {
      const row = parts.filter(([item, shown]) => shown && !free(item) && items[item].place === place).map(([item]) => item);
      if (!row.length) continue;
      const gap = 0.015, total = row.reduce((sum, item) => sum + size(item)[0] + gap, -gap);
      const side = place.endsWith('right') ? 1 : place.endsWith('left') ? -1 : 0;
      let cursor = side * visorInside(tans.side, total) - total / 2;
      const sy = place.startsWith('top') ? 1 : place.startsWith('bottom') ? -1 : 0;
      const at = row.map(item => {
        const [w, h] = size(item), x = cursor + w / 2;
        cursor += w + gap;
        return [x, sy > 0 ? visorInside(tans.top, h) : sy < 0 ? -visorInside(tans.bottom, h) : 0];
      });
      // Then as the eye sees them: the row's outer end on the side edge, each card on its edge.
      for (let k = 0; k < 6; ++k) {
        // Side by side as seen, the gap between them (as seen at a metre) kept.
        for (let n = 1; n < row.length; ++n) {
          const left = visorSeen(...at[n - 1], ...size(row[n - 1]))[1], own = visorSeen(...at[n], ...size(row[n]))[0];
          at[n][0] += Math.tan(Math.atan(left) + Math.atan(gap)) - own;
        }
        let lo = Infinity, hi = -Infinity;
        row.forEach((item, n) => {
          const [x0, x1, y0, y1] = visorSeen(...at[n], ...size(item));
          lo = Math.min(lo, x0); hi = Math.max(hi, x1);
          at[n][1] += visorOnEdge(y0, y1, sy, tans.bottom, tans.top);
        });
        const dx = visorOnEdge(lo, hi, side, tans.side, tans.side);
        for (const a of at) a[0] += dx;
      }
      row.forEach((item, n) => boxes.push(visorBox(item, ...at[n], ...size(item), place)));
    }
    for (const [item, shown] of parts) if (shown && free(item)) boxes.push(freeBox(item, ...size(item)));
    return {edges, tans, boxes};
  }
  // A Look module's zone on the plane: its area grown by its zone's degrees, within the edges.
  function visorZone(box, zone, tans) {
    const grow = (at, degrees) => Math.tan(Math.max(-1.4, Math.min(1.4, Math.atan(at) + degrees * Math.PI / 180)));
    const z = {left:6, right:6, up:6, down:6, ...(zone || {})};
    const [x0, x1, y0, y1] = box.box;
    return [Math.max(-tans.side, grow(x0, -z.left)), Math.min(tans.side, grow(x1, z.right)),
            Math.max(-tans.bottom, grow(y0, -z.down)), Math.min(tans.top, grow(y1, z.up))];
  }
  // Where a module is now, as a free `at` (degrees, a tenth's precision): choosing Free keeps it there.
  function visorCurrentAt(visor, item) {
    const box = visorMapLayout(visor).boxes.find(b => b.item === item);
    const round = v => Math.round(v * 10) / 10 || 0;
    return box ? {x:round(box.at[0]), y:round(box.at[1])} : {x:0, y:0};
  }
  // A module's picture as native/overlay/visor.hpp draws it, in its own pixels (2000 a metre, as
  // the headset's cards are drawn): readings this page has (the time, the headset's battery) as
  // they are, the others as the headset shows them before its first reading.
  const VISOR_PX = 2000;
  function visorFaceMatrix(corners, w, h) {
    // The picture's corners onto the surface's (top left, top right, bottom left) on the map.
    const U = VISOR_UNIT, [bl, , tr, tl] = corners.map(([x, y]) => [x * U, -y * U]);
    const pw = w * VISOR_PX, ph = h * VISOR_PX, f = v => v.toFixed(4);
    return `matrix(${f((tr[0] - tl[0]) / pw)} ${f((tr[1] - tl[1]) / pw)} ${f((bl[0] - tl[0]) / ph)} ${f((bl[1] - tl[1]) / ph)} ${f(tl[0])} ${f(tl[1])})`;
  }
  function visorFace(item, w, h) {
    const pw = w * VISOR_PX, ph = h * VISOR_PX, g = svgNode('g', {class:'fw-visor-face'});
    const text = (x, y, value, size, attributes = {}) => {
      const t = svgNode('text', {x, y, 'font-size':size, 'font-weight':700, fill:'var(--fw-text)',
        'dominant-baseline':'central', ...attributes});
      t.textContent = value;
      return g.appendChild(t);
    };
    const dim = {'fill-opacity':0.67}, none = '–';
    const battery = (x, y, bw, bh, percent) => {
      const line = bh > 30 ? 4 : 3, gap = line + 1;
      append(g, svgNode('rect', {x, y, width:bw, height:bh, rx:bh / 6, fill:'none', stroke:'var(--fw-text)', 'stroke-width':line}),
        svgNode('rect', {x:x + bw + 2, y:y + bh / 2 - bh / 5, width:bh / 6, height:bh * 2 / 5, fill:'var(--fw-text)'}));
      if (percent >= 0) g.appendChild(svgNode('rect', {x:x + gap, y:y + gap, width:(bw - 2 * gap) * Math.min(100, percent) / 100,
        height:bh - 2 * gap, rx:3, fill:percent < 20 ? '#ffb020' : 'var(--fw-accent-blue)'}));
    };
    const card = () => g.appendChild(svgNode('rect', {x:3, y:3, width:pw - 6, height:ph - 6, rx:Math.min(ph * 0.32, 30),
      fill:'var(--fw-surface)', 'fill-opacity':0.92, stroke:'var(--fw-border)', 'stroke-width':2}));
    const nested = (svg, x, y, size) => {
      for (const [key, value] of Object.entries({x, y, width:size, height:size})) svg.setAttribute(key, String(value));
      return g.appendChild(svg);
    };
    const charge = stripStatus?.battery?.percent;
    const percent = typeof charge === 'number' ? Math.round(charge) : -1;
    if (item === 'panel') {
      // The FrameWork button: FrameWork's icon, as on the Bracer.
      nested(frameworkGlyph(), pw * 0.06, ph * 0.06, pw * 0.88);
    } else if (item === 'bar') {
      // The Command Bar: its clock, its buttons and the battery, as the panel's bar shows them.
      card();
      const time = stripItem('clock') ? clockText() : '';
      if (time) text(ph * 0.4, ph / 2, time, ph * 0.42, {fill:'var(--fw-accent)'});
      const right = stripItem('battery') ? pw - ph * 0.4 : pw - ph * 0.3;
      if (stripItem('battery')) {
        text(right, ph / 2, percent >= 0 ? percent + '%' : none, ph * 0.36, {'text-anchor':'end', fill:'var(--fw-accent)'});
        battery(right - ph * 1.65, ph * 0.34, ph * 0.5, ph * 0.32, percent);
      }
      const glyphs = {wifi:'wifi', bluetooth:'bluetooth', airplane:'airplane', audio:'speaker', brightness:'brightness',
        room_view:'room_view', playspace:'playspace', record:'record', notifications:'bell'};
      const kinds = stripOrder('buttons').filter(key => glyphs[key] && stripItem(key) && (key !== 'record' || recordingEnabled()))
        .map(key => glyphs[key]);
      const size = ph * 0.66, from = time ? ph * 0.4 + time.length * ph * 0.25 : ph * 0.3;
      const room = (stripItem('battery') ? right - ph * 1.9 : right) - from;
      const shown = kinds.slice(0, Math.max(0, Math.floor(room / (size * 1.12))));
      const start = from + (room - shown.length * size * 1.12) / 2;
      shown.forEach((kind, n) => nested(glyph(kind), start + n * size * 1.12, (ph - size) / 2, size));
    } else if (item === 'clock') {
      card();
      text(pw / 2, ph / 2, clockText().replace(/\s*[AP]\.?M\.?$/i, ''), 48, {'text-anchor':'middle'});
    } else if (item === 'battery') {
      card();
      battery(26, 30, 56, 36, percent);
      text(96, ph / 2, percent >= 0 ? percent + '%' : none, 38);
    } else if (item === 'controllers') {
      card();
      [['L', 22], ['R', 162]].forEach(([hand, x]) => {
        text(x, ph / 2, hand, 28, dim);
        battery(x + 28, 36, 40, 24, -1);
        text(x + 76, ph / 2, none, 28);
      });
    } else if (item === 'network') {
      card();
      for (let b = 0; b < 4; ++b) g.appendChild(svgNode('rect', {x:24 + b * 14, y:70 - (b + 1) * 12, width:9, height:(b + 1) * 12,
        rx:2, fill:'var(--fw-text)', 'fill-opacity':0.24}));
      text(96, 30, none + ' dBm', 28);
      text(24, 92, 'Wi-Fi and PC streaming', 24, {...dim, 'font-weight':400});
    } else if (item === 'system') {
      card();
      [['CPU', 34], ['GPU', 74], ['RAM', 114]].forEach(([name, y]) => {
        text(24, y, name, 26, dim);
        text(100, y, none, 30);
        if (name !== 'RAM') text(320, y, none, 30, {'text-anchor':'end'});
      });
    } else if (item === 'diagnostics') {
      card();
      text(24, 36, none, 40);
      text(24, 66, 'fps', 22, dim);
      [['CPU', 27], ['GPU', 57]].forEach(([name, y]) => { text(196, y, name, 24, dim); text(pw - 24, y, none + ' ms', 24, {'text-anchor':'end'}); });
      [108, 180].forEach((top, n) => {
        append(g, svgNode('rect', {x:24, y:top, width:pw - 48, height:66, fill:'var(--fw-text)', 'fill-opacity':0.1}),
          svgNode('line', {x1:24, y1:top + 33, x2:pw - 24, y2:top + 33, stroke:'var(--fw-text)', 'stroke-opacity':0.55,
            'stroke-width':1.5, 'stroke-dasharray':'6 4'}));
        text(28, top + 11, n ? 'GPU' : 'CPU', 16, dim);
      });
    } else if (item === 'recording') {
      card();
      g.appendChild(svgNode('circle', {cx:46, cy:48, r:18, fill:'#ff4d4d'}));
      text(78, ph / 2, captureState().recording ? recordingTime() : '0:00', 40);
    } else if (item === 'notifications') {
      card();
      text(24, 34, 'Latest notification', 28);
      text(24, 84, 'Steam’s newest, for 10 seconds', 24, {...dim, 'font-weight':400});
    }
    return g;
  }
  function renderVisorMap() {
    const visor = snapshot?.visor;
    if (!visor) { statusBanner('off', 'Visor unavailable', 'Update FrameWork on the Frame to use the Visor.'); return; }
    const {edges, tans, boxes} = visorMapLayout(visor), items = visor.items || {};
    // The map is the edges' frame and a little round it: the part of the view the Visor uses.
    const U = VISOR_UNIT, left = -(tans.side + VISOR_MARGIN) * U, top = -(tans.top + VISOR_MARGIN) * U;
    const width = 2 * (tans.side + VISOR_MARGIN) * U, height = (tans.top + tans.bottom + 2 * VISOR_MARGIN) * U;
    if (!visor.enabled) block(node('p', 'The Visor is off: this is where it would put things. Turn it on in its settings.', 'fw-muted'));
    if (visor.unlocked) block(node('p', 'Unlocked in the headset: every module and zone shows there, and the laser moves modules.', 'fw-muted'));
    const svg = svgNode('svg', {viewBox:`${left} ${top} ${width} ${height}`, role:'img',
      class:'fw-visor-map' + (window.FrameWorkDesktop && !visorUnlocked() ? ' fw-map-locked' : ''),
      'aria-label':`Map of the Visor: edges ${edges.side}° to the sides, ${edges.top}° up, ${edges.bottom}° down`});
    svg.dataset.fwTouchDrag = '';  // modules and zones are dragged on it
    if (!visor.enabled) svg.setAttribute('opacity', '0.55');
    const text = (x, y, value, attributes = {}) => {
      const t = svgNode('text', {x, y, 'font-size':6.5, fill:'var(--fw-text)', 'text-anchor':'middle',
        'dominant-baseline':'middle', ...attributes});
      t.textContent = value;
      return t;
    };
    const points = corners => corners.map(([x, y]) => `${(x * U).toFixed(2)},${(-y * U).toFixed(2)}`).join(' ');
    append(svg, svgNode('rect', {x:left, y:top, width, height, rx:10, fill:'var(--fw-surface-raised)'}));
    // A faint line every 10 degrees from the middle of view (unnumbered: the key under the map
    // says so), the middle's two lines a little stronger, and a ring where you look straight ahead.
    const grid = {stroke:'var(--fw-border)', 'stroke-width':0.5, 'stroke-opacity':0.3};
    for (let a = -60; a <= 60; a += 10) {
      const x = visorTan(a) * U, y = -visorTan(a) * U, axis = a === 0 ? {'stroke-opacity':0.6, 'stroke-dasharray':'1.5 1.5'} : {};
      if (x > left + 2 && x < left + width - 2) svg.appendChild(svgNode('line', {x1:x, y1:top, x2:x, y2:top + height, ...grid, ...axis}));
      if (y > top + 2 && y < top + height - 2) svg.appendChild(svgNode('line', {x1:left, y1:y, x2:left + width, y2:y, ...grid, ...axis}));
    }
    append(svg, svgNode('circle', {cx:0, cy:0, r:2.2, fill:'none', stroke:'var(--fw-inactive)', 'stroke-width':0.6}));
    // The edges: the frame the headset shows, each side's angle on a tag over its middle.
    append(svg, svgNode('rect', {x:-tans.side * U, y:-tans.top * U, width:2 * tans.side * U, height:(tans.top + tans.bottom) * U, rx:4,
      fill:'none', stroke:'var(--fw-accent)', 'stroke-width':0.9, 'stroke-dasharray':'6 4'}));
    const edgeTags = [];
    const tag = (x, y, words, label) => {
      const w = words.length * 3.3 + 5, h = 7.5;
      edgeTags.push([x - w / 2, y - h / 2, x + w / 2, y + h / 2, '']);
      const g = svgNode('g', {'data-fw-visor-edge':label});
      g.appendChild(svgNode('title')).textContent = label;
      append(svg, append(g, svgNode('rect', {x:x - w / 2, y:y - h / 2, width:w, height:h, rx:3.75, fill:'var(--fw-surface-raised)',
        stroke:'var(--fw-accent)', 'stroke-width':0.6}), text(x, y + 0.3, words, {'font-size':5, fill:'var(--fw-accent)', 'font-weight':600})));
    };
    tag(0, -tans.top * U, '↑ ' + edges.top + '°', `Top edge: ${edges.top}° above the middle of view`);
    tag(0, tans.bottom * U, '↓ ' + edges.bottom + '°', `Bottom edge: ${edges.bottom}° below the middle of view`);
    tag(-tans.side * U, 0, '← ' + edges.side + '°', `Left edge: ${edges.side}° left of the middle of view`);
    tag(tans.side * U, 0, edges.side + '° →', `Right edge: ${edges.side}° right of the middle of view`);
    // The plane under the pointer.
    const pointerAt = event => {
      const r = svg.getBoundingClientRect(), w = r.right - r.left, h = r.bottom - r.top;
      if (!(w > 0 && h > 0)) return null;
      return [(left + (event.clientX - r.left) / w * width) / U, -(top + (event.clientY - r.top) / h * height) / U];
    };
    const start = (event, drag) => {
      const at = pointerAt(event);
      if (event.button !== 0 || !at || visorDrag || (window.FrameWorkDesktop && !visorUnlocked())) return;
      visorDrag = {...drag, id:event.pointerId, x:event.clientX, y:event.clientY, moved:false, from:at};
      svg.setPointerCapture?.(event.pointerId);
      event.stopPropagation?.();
    };
    const names = Object.fromEntries(VISOR_ITEMS.map(([item, label]) => [item, label]));
    // The Look modules' zones, with a handle on each side to drag.
    const zoneSides = {left:[0, 'x'], right:[1, 'x'], down:[2, 'y'], up:[3, 'y']};
    const drawZone = (rect, zone, handles) => {
      const [x0, x1, y0, y1] = zone;
      rect.setAttribute('x', x0 * U); rect.setAttribute('y', -y1 * U);
      rect.setAttribute('width', (x1 - x0) * U); rect.setAttribute('height', (y1 - y0) * U);
      for (const [side, handle] of Object.entries(handles)) {
        const vertical = zoneSides[side][1] === 'x', at = zone[zoneSides[side][0]] * U;
        handle.setAttribute('x', vertical ? at - 3 : x0 * U); handle.setAttribute('y', vertical ? -y1 * U : -at - 3);
        handle.setAttribute('width', vertical ? 6 : (x1 - x0) * U); handle.setAttribute('height', vertical ? (y1 - y0) * U : 6);
      }
    };
    for (const box of boxes.filter(b => items[b.item]?.show === 'look')) {
      const current = items[box.item];
      const reach = Math.max(...Object.values({left:6, right:6, up:6, down:6, ...(current.zone || {})}));
      const zone = visorZone(box, {left:reach, right:reach, up:reach, down:reach}, tans);
      const rect = svgNode('rect', {fill:'var(--fw-accent)', 'fill-opacity':0.14, stroke:'var(--fw-text)',
        'stroke-opacity':0.75, 'stroke-width':0.9, 'stroke-dasharray':'2.5 2'});
      rect.dataset.fwVisorZone = box.item;
      svg.appendChild(rect);
      const handles = {};
      for (const side of Object.keys(zoneSides)) {
        const handle = svgNode('rect', {fill:'transparent'});
        handle.dataset.fwZoneHandle = box.item + ':' + side;
        handle.style.cursor = zoneSides[side][1] === 'x' ? 'ew-resize' : 'ns-resize';
        handle.addEventListener('pointerdown', event => start(event, {kind:'zone', item:box.item, side, box, rect, handles,
          zone:{left:reach, right:reach, up:reach, down:reach}}));
        handles[side] = handle;
      }
      drawZone(rect, zone, handles);
      append(svg, ...Object.values(handles));
    }
    for (const box of boxes) {
      const current = items[box.item] || {}, show = current.show || 'always';
      // What the headset shows there (its card, the Command Bar, the Panel's button), laid onto the
      // surface as the eye sees it; the outline over it says when it shows, and takes the drags.
      const face = visorFace(box.item, box.w, box.h);
      face.setAttribute('opacity', String(Math.max(0.25, (current.opacity ?? 100) / 100)));
      face.setAttribute('transform', visorFaceMatrix(box.corners, box.w, box.h));
      face.setAttribute('pointer-events', 'none');
      face.dataset.fwVisorFace = box.item;
      const shape = svgNode('polygon', {points:points(box.corners), fill:'transparent', stroke:'var(--fw-accent)',
        'stroke-width':0.7, 'stroke-linejoin':'round'});
      if (show !== 'always') shape.setAttribute('stroke-dasharray', show === 'look' ? '1.2 1.2' : '3.5 2');
      shape.dataset.fwVisorItem = box.item;
      shape.appendChild(svgNode('title')).textContent = names[box.item];
      shape.style.cursor = 'grab';
      shape.addEventListener('pointerdown', event => start(event, {kind:'module', item:box.item, box, shape, face}));
      append(svg, face, shape);
      if (box.item === 'panel') {
        // It opens from its button as set (expand), as the headset places it: Auto is toward the
        // middle across, and up when the button is below the middle of the view.
        // Moved on its own (open_at), it opens from that corner instead, the same way.
        const expand = current.expand || {}, moved = current.open_at;
        const ax = moved ? visorTan(moved.x) : box.x, ay = moved ? visorTan(moved.y) : box.y;
        const dir = expand.x === 'left' ? -1 : expand.x === 'right' ? 1 : ax >= 0 ? -1 : 1;
        const up = expand.y === 'up' || (expand.y !== 'down' && ay < -0.02);
        const from = moved ? ax * U : (dir > 0 ? box.box[1] : box.box[0]) * U + dir * 4, y = -ay * U, to = y + (up ? -8 : 8);
        const arrow = svgNode('polyline', {points:`${from},${y} ${from + dir * 12},${y} ${from + dir * 12},${to}`, fill:'none',
          stroke:'var(--fw-accent)', 'stroke-width':0.6, 'stroke-dasharray':'2 1.5'});
        arrow.dataset.fwVisorOpens = (dir > 0 ? 'right' : 'left') + ' ' + (up ? 'up' : 'down') + (moved ? ' moved' : '');
        if (moved) append(svg, svgNode('circle', {cx:from, cy:y, r:1.6, fill:'var(--fw-accent)'}));
        append(svg, arrow, text(from + dir * 14, y + (up ? 1.6 : 0), (moved ? 'Panel ' : 'opens ') + (up ? '↑' : '↓'),
          {'font-size':4.5, fill:'var(--fw-inactive)', 'text-anchor':dir > 0 ? 'start' : 'end'}));
      }
    }
    // The PC's monitors docked on the Visor, where they sit in view (as far out as they are); dragged,
    // one keeps its distance and turns to face the eye where it is let go.
    if (Date.now() - visorScreensAt > 4000) refreshVisorScreens();
    const liveScreens = visorScreens?.status?.screens || [];
    // Clipped to the map's frame: a big monitor up close is wider than the view, and its edges
    // would otherwise hang off the map. Its name stays inside the part that shows.
    const clipId = 'fw-visor-monitor-clip', monitorLayer = svgNode('g', {'clip-path':`url(#${clipId})`});
    const clip = svgNode('clipPath', {id:clipId});
    clip.appendChild(svgNode('rect', {x:left, y:top, width, height, rx:10}));
    append(svg, append(svgNode('defs'), clip), monitorLayer);
    const labelAt = (cx, cy, w, h) => [Math.max(left + 12, Math.min(left + width - 12, Math.max(cx - w / 2 + 12, Math.min(cx + w / 2 - 12, cx)))),
      Math.max(top + 6, Math.min(top + height - 6, cy))];
    for (const monitor of visorMonitors(visorScreens)) {
      const at = monitor.mount_at, d = -at.z, live = liveScreens.find(s => s.id === monitor.id) || {};
      const aspect = live.width > 0 && live.height > 0 ? live.height / live.width : 0.5625;
      const w = Number(monitor.width || 1) / d * U, h = w * aspect, cx = at.x / d * U, cy = -at.y / d * U;
      const name = 'Monitor ' + (Number(String(monitor.id).split('-')[1]) + 1);
      const rect = svgNode('rect', {x:cx - w / 2, y:cy - h / 2, width:w, height:h, rx:1.5, fill:'var(--fw-blue, #30b9ff)', 'fill-opacity':0.12,
        stroke:'var(--fw-blue, #30b9ff)', 'stroke-width':0.7});
      rect.dataset.fwVisorMonitor = monitor.id;
      rect.appendChild(svgNode('title')).textContent = name + ' (docked on the Visor)';
      rect.style.cursor = 'grab';
      const [lx, ly] = labelAt(cx, cy, w, h);
      const label = text(lx, ly, name, {'font-size':4.5, fill:'var(--fw-text)', 'pointer-events':'none'});
      rect.addEventListener('pointerdown', event => start(event, {kind:'monitor', monitor, rect, label, w, h, d, centre:[at.x / d, at.y / d], labelAt}));
      append(monitorLayer, rect, label);
    }
    // Dragging: a module follows the pointer (kept inside the edges) and is placed freely where it
    // is let go; a zone's side follows it, 0 to 30 degrees out from its module, and the other sides
    // with it (a zone reaches the same way round).
    const angle = v => visorDeg(Math.atan(v));
    const update = (drag, at) => {
      const {box} = drag;
      if (drag.kind === 'monitor') {
        const limit = Math.max(tans.side, tans.top, tans.bottom) + VISOR_MARGIN;
        drag.to = [0, 1].map(i => Math.max(-limit, Math.min(limit, drag.centre[i] + at[i] - drag.from[i])));
        drag.rect.setAttribute('x', drag.to[0] * U - drag.w / 2); drag.rect.setAttribute('y', -drag.to[1] * U - drag.h / 2);
        const [lx, ly] = drag.labelAt(drag.to[0] * U, -drag.to[1] * U, drag.w, drag.h);
        drag.label.setAttribute('x', lx); drag.label.setAttribute('y', ly);
        return;
      }
      if (drag.kind === 'module') {
        const to = [box.at[0] + angle(at[0]) - angle(drag.from[0]), box.at[1] + angle(at[1]) - angle(drag.from[1])];
        drag.to = visorClampAt(drag.item, box.w, box.h, to[0], to[1], edges);
        const [x, y] = visorFit(...visorFreeCentre(drag.item, box.w, box.h, drag.to), box.w, box.h, 0, 0, tans);
        const corners = visorCorners(x, y, box.w, box.h);
        drag.shape.setAttribute('points', points(corners));
        drag.face.setAttribute('transform', visorFaceMatrix(corners, box.w, box.h));
        return;
      }
      const [x0, x1, y0, y1] = box.box;
      const reach = {left:angle(x0) - angle(at[0]), right:angle(at[0]) - angle(x1),
        down:angle(y0) - angle(at[1]), up:angle(at[1]) - angle(y1)}[drag.side];
      drag.value = Math.round(Math.min(VISOR_ZONE_LIMIT, Math.max(0, reach)));
      // A zone grows the same on every side: dragging one side moves them all.
      const even = {left:drag.value, right:drag.value, up:drag.value, down:drag.value};
      drawZone(drag.rect, visorZone(box, even, tans), drag.handles);
    };
    svg.addEventListener('pointermove', event => {
      const drag = visorDrag;
      if (!drag || event.pointerId !== drag.id) return;
      if (!drag.moved) {
        if (Math.hypot(event.clientX - drag.x, event.clientY - drag.y) < 4) return;
        drag.moved = true; holdRender();
      }
      const at = pointerAt(event);
      if (at) update(drag, at);
    });
    const finish = (event, cancel) => {
      const drag = visorDrag;
      if (!drag || (event.pointerId != null && event.pointerId !== drag.id)) return;
      visorDrag = null;
      svg.releasePointerCapture?.(drag.id);
      if (drag.moved && !cancel) {
        const round = v => Math.round(v * 10) / 10 || 0;
        if (drag.kind === 'monitor' && drag.to) {
          // Out along the line to the new place, as far as before, facing back along it.
          const {monitor, d} = drag, x = drag.to[0] * d, y = drag.to[1] * d, r = Math.hypot(x, y, d);
          const deg = v => Math.round(v * 180 / Math.PI * 10) / 10 || 0, m = v => Math.round(v * 1000) / 1000 || 0;
          const mount_at = {x:m(x), y:m(y), z:m(-d), yaw:deg(Math.atan2(-x, d)), pitch:deg(Math.asin(y / r)), roll:Number(monitor.mount_at.roll || 0)};
          monitor.mount_at = mount_at;
          call('screens_action', {action:'set', screen:monitor.id, settings:{mount_at}}).then(reply => {
            if (!reply.ok) setError(reply.error || 'Could not place the monitor');
            visorScreensAt = 0; render();
          });
        } else if (drag.kind === 'module' && drag.to)
          setVisor({items:{[drag.item]:{place:'free', at:{x:round(drag.to[0]), y:round(drag.to[1])}}}});
        else if (drag.kind === 'zone' && drag.value != null && drag.value !== drag.zone[drag.side])
          setVisor({items:{[drag.item]:{zone:{left:drag.value, right:drag.value, up:drag.value, down:drag.value}}}});
      }
      if (drag.moved) { if (cancel) renderPending = true; releaseRender(); }
    };
    svg.addEventListener('pointerup', event => finish(event, false));
    svg.addEventListener('pointercancel', event => finish(event, true));
    svg.addEventListener('lostpointercapture', event => finish(event, true));
    // One label a place, under the row (over it at the bottom); free modules each have their own.
    // A label that would lie over another module's picture (or another label) goes to the row's
    // other side, or is left off: the picture says what it is, and hovering names it.
    const labelKey = box => box.place === 'free' ? 'free:' + box.item : box.place;
    const taken = [...boxes.map(b => [b.box[0] * U, -b.box[3] * U, b.box[1] * U, -b.box[2] * U, b.item]), ...edgeTags];
    const size = 4.8;
    for (const key of new Set(boxes.map(labelKey))) {
      const row = boxes.filter(box => labelKey(box) === key), place = row[0].place, own = new Set(row.map(b => b.item));
      const below = place === 'free' ? row[0].y >= 0 || row[0].box[2] > -tans.bottom + 0.15 : !place.startsWith('bottom');
      const left = Math.min(...row.map(b => b.box[0])) * U, right = Math.max(...row.map(b => b.box[1])) * U;
      const under = -Math.min(...row.map(b => b.box[2])) * U + 5, over = -Math.max(...row.map(b => b.box[3])) * U - 5;
      const [x, anchor] = place.endsWith('right') ? [right, 'end'] : place.endsWith('left') ? [left, 'start'] : [(left + right) / 2, 'middle'];
      const words = row.map(box => names[box.item]).join(' · '), wide = words.length * size * 0.56;
      const x0 = anchor === 'end' ? x - wide : anchor === 'middle' ? x - wide / 2 : x;
      const clear = y => taken.every(([l, t, r, b, item]) => own.has(item) || r <= x0 || l >= x0 + wide || b <= y - size / 2 || t >= y + size / 2);
      const y = [below ? under : over, below ? over : under].find(clear);
      if (y == null) continue;
      taken.push([x0, y - size / 2, x0 + wide, y + size / 2, '']);
      // (Haloed: it stays readable over the grid and the edges.)
      svg.appendChild(text(x, y, words, {'font-size':size, 'text-anchor':anchor,
        stroke:'var(--fw-surface-raised)', 'stroke-width':1.6, 'stroke-linejoin':'round', 'paint-order':'stroke'}));
    }
    block(svg);
    // What the map's marks mean.
    const key = (cls, words) => append(node('span', null, 'fw-visor-key-item'), node('span', null, 'fw-visor-key-mark ' + cls), node('span', words));
    block(append(node('div', null, 'fw-visor-key'), key('fw-key-edge', 'Visor edges: degrees from the middle of view'),
      key('fw-key-grid', 'Grid: every 10°'), ...(boxes.some(b => items[b.item]?.show === 'look') ? [key('fw-key-look', 'Look zone')] : [])));
  }
  // Settings → Updates (in the headset): FrameWork updating itself from GitHub, with no PC needed
  // (framework/frame_updates.py). Its steps run on the Frame; this asks how they are going every two
  // seconds while one runs. Installing restarts FrameWork when it has finished, so it asks first.
  let frameUpdates = null, frameUpdatesBusy = false, frameUpdatesConfirm = false, frameUpdatesPoll = 0, frameNotesOpen = false;
  async function frameUpdateAction(name, arg = {}, quiet = false) {
    if (!quiet) { frameUpdatesBusy = true; render(); }
    const reply = await call(name, arg, 20000);
    frameUpdatesBusy = false;
    if (reply.ok) frameUpdates = reply.value;
    else if (name === 'frame_update_status' && !frameUpdates) frameUpdates = {unavailable:true};
    else if (!quiet) setError(reply.error || 'The update step failed');
    render(); watchFrameUpdates();
  }
  function watchFrameUpdates() {
    clearTimeout(frameUpdatesPoll);
    const u = frameUpdates, last = u?.last_install?.state;
    // While a step runs, and while FrameWork restarts after an install (the Frame stops answering then).
    if (!stopped && u && !u.unavailable && (u.busy || last === 'running' || last === 'installed_pending'))
      frameUpdatesPoll = setTimeout(() => { if (visible && page === 'manage') frameUpdateAction('frame_update_status', {}, true); else watchFrameUpdates(); }, 2000);
  }
  function renderFrameUpdates() {
    if (!frameUpdates && !frameUpdatesBusy) { frameUpdateAction('frame_update_status', {}, true); }
    const u = frameUpdates;
    if (!u) { statusBanner('off', 'Reading update settings…'); return; }
    if (u.unavailable) { statusBanner('off', 'Updates unavailable', 'This FrameWork on the Frame cannot update itself yet; update it from the PC app.'); return; }
    const busy = frameUpdatesBusy || !!u.busy, check = u.check || {}, last = u.last_install;
    if (last?.state === 'running' || last?.state === 'installed_pending')
      statusBanner('on', 'Installing FrameWork ' + last.tag.replace(/^v/, ''), 'FrameWork restarts when it has finished; the Panel closes and comes back. SteamVR keeps running.');
    else if (last?.state === 'failed')
      statusBanner('off', 'FrameWork ' + last.tag.replace(/^v/, '') + ' was not installed', (last.log || '').trim().split('\n').slice(-3).join(' '));
    group('Updates', () => {
      const latest = check.latest ? check.latest.replace(/^v/, '') : '';
      const said = u.busy === 'checking' ? 'Checking GitHub…' : u.busy === 'downloading' ? (u.step || 'Downloading…') :
        u.busy === 'installing' ? 'Starting the install…' : u.error ? u.error :
        check.state === 'done' ? (check.available ? 'FrameWork ' + latest + ' is available.' : latest ? 'Fully up to date' :
          'No releases on this channel yet.') : 'Not checked yet';
      setting('Status', action(u.busy === 'checking' ? 'Checking…' : 'Check for Updates', () => frameUpdateAction('frame_update_check'),
        check.available && !u.prepared ? '' : 'fw-primary', busy), said);
      const buttons = [];
      if (check.available && !u.prepared)
        buttons.push(action(u.busy === 'downloading' ? 'Downloading…' : 'Download ' + latest, () => frameUpdateAction('frame_update_download'), 'fw-primary', busy));
      if (u.prepared && !frameUpdatesConfirm)
        buttons.push(action('Restart FrameWork', () => { frameUpdatesConfirm = true; render(); }, 'fw-primary', busy));
      if (buttons.length) actions(...buttons);
      if (u.prepared && frameUpdatesConfirm) {
        block(node('p', 'FrameWork ' + u.prepared.replace(/^v/, '') + ' is downloaded and checked. Installing takes about a minute; ' +
          'then FrameWork restarts, so the Panel closes and comes back. SteamVR and your game keep running.', 'fw-muted'));
        actions(action('Install and Restart', () => { frameUpdatesConfirm = false; frameUpdateAction('frame_update_install', {confirm:true}); }, 'fw-primary', busy),
          action('Cancel', () => { frameUpdatesConfirm = false; render(); }));
      }
      if (check.available && check.notes) {
        const toggle = action(frameNotesOpen ? 'Hide' : 'Show', () => { frameNotesOpen = !frameNotesOpen; render(); }, 'fw-swatch-button');
        toggle.appendChild(chevron(frameNotesOpen));
        toggle.setAttribute('aria-label', "What's New"); toggle.setAttribute('aria-expanded', String(frameNotesOpen));
        setting("What's New", toggle, 'What changed since ' + u.version + '.');
        if (frameNotesOpen) block(node('pre', check.notes.replace(/^#+ /gm, ''), 'fw-notes'));
      }
      setting('Update Channel', segmented('Update channel', [['stable', 'Stable'], ['beta', 'Beta']], u.channel,
        channel => frameUpdateAction('frame_update_channel', {channel}), busy),
        'Stable gets finished releases. Beta also gets betas and release candidates.');
    });
    // As the PC app's Updates tab has them: what to do first, the versions after.
    group('Versions', () => {
      setting('This Frame', node('span', u.version, 'fw-set-value'),
        last?.state === 'installed' ? 'Updated from ' + (last.from || 'an earlier version') + '.' : '');
    });
  }
  // About's licence and third-party notices: one open at a time, read once from the Frame (or, in
  // the PC app, from its own copies).
  const FRAMEWORK_COPYRIGHT = 'Copyright © 2026 ZoliSoft', FRAMEWORK_REPO = 'github.com/ZoliSoft/FrameWork';
  let legalOpen = '', legalText = '', legalBusy = false;
  const legalCache = new Map();
  async function showLegal(which) {
    if (legalOpen === which) { legalOpen = ''; render(); return; }
    legalOpen = which; legalText = legalCache.get(which) || '';
    if (legalText) { render(); return; }
    legalBusy = true; render();
    const reply = await call('license_text', {which});
    legalBusy = false;
    if (reply.ok && typeof reply.value?.text === 'string') { legalCache.set(which, reply.value.text); if (legalOpen === which) legalText = reply.value.text; }
    else if (legalOpen === which) { legalOpen = ''; setError(reply.error || 'The license could not be read'); return; }
    render();
  }
  // The licence files are hard-wrapped and indented for a terminal; read on a panel they leave
  // gaps. Paragraphs, headings and list items, each one flowing line, with Markdown marks dropped
  // (a link keeps its text, and its address when it is a web one).
  function legalBlocks(text) {
    const blocks = [];
    for (const para of String(text || '').replace(/\r/g, '').split(/\n\s*\n/)) {
      let open = null;
      for (const raw of para.split('\n')) {
        const line = raw.trim(), heading = /^#{1,6}\s+(.*)/.exec(line), bullet = /^[-*]\s+(.*)/.exec(line);
        if (!line) continue;
        if (heading) { blocks.push({kind:'h', text:heading[1]}); open = null; }
        else if (bullet) blocks.push(open = {kind:'li', text:bullet[1]});
        else if (open) open.text += ' ' + line;
        else blocks.push(open = {kind:'p', text:line});
      }
    }
    const plain = t => t.replace(/\[([^\]]+)\]\((https?:[^)\s]+)\)/g, '$1 ($2)').replace(/\[([^\]]+)\]\([^)]*\)/g, '$1')
      .replace(/\*\*|`/g, '').replace(/\s+/g, ' ').trim();
    return blocks.map(b => ({...b, text:plain(b.text)})).filter(b => b.text);
  }
  function legalView() {
    const box = node('div', legalText ? null : (legalBusy ? 'Reading…' : ''), 'fw-notes fw-legal');
    let list = null;
    for (const b of legalBlocks(legalText)) {
      if (b.kind !== 'li') { list = null; box.appendChild(node(b.kind === 'h' ? 'h4' : 'p', b.text)); continue; }
      if (!list) list = box.appendChild(node('ul'));
      list.appendChild(node('li', b.text));
    }
    return box;
  }
  function renderSettings() {
    if(!snapshot?.config){statusBanner('off','Waiting for Frame settings','The controls will appear when the Frame responds.');return;}
    if(snapshot.recovered)block(node('p','Configuration recovered. Review saved content before making changes.','fw-error'));
    // The PC app's Settings tab: Panel, Command Bar and Bracer settings sit beside their VR preview under Frame
    // Controls there, and folders, backups and the capture service under Settings → PC App.
    const pcSettings=desktopControls&&!desktopPanelSetup;
    // General is one pane: the interface, streaming and eye tracking, storage and backups (once General
    // and System). The modules are switched on and off under Panel, Monitors' own setup is in Monitors,
    // and About has its own tab. The PC app shows only General, with no tabs.
    // In the headset: General, Systems (each system FrameWork has: Panel, Bar, Bracers, Visor,
    // Keyboard and Monitors, as the PC app's Systems tab has them), Updates and About.
    let tab=desktopPanelSetup||(pcSettings?'general':subnav('manage','Settings sections',[
      ['general','General'],['systems','Systems'],['updates','Updates'],['about','About']]));
    if(tab==='systems')tab=subnav('systems','Systems',[['panel','Panel'],['bar','Bar'],['bracers','Bracers'],['visor','Visor'],['screens','Monitors']]);
    if(tab==='bracers')selectInitialBracer(panelControls(false));
    const panelHost=panelControls();
    if(tab==='general'){
      group('Interface',()=>{
        switchSetting('Interface Sounds',dock().sound_enabled!==false,async enabled=>{
          const result=await request('set_sounds',{enabled});if(result&&enabled)playSound('tab');
        },{aria:'Interface sounds',hint:'Play feedback for FrameWork buttons and menus.'});
      });
      renderVrSettings();
      renderPcSettings();
    }else if(tab==='panel'){
      // As the Bracers' are, three tabs. Buttons: the modules its rail offers, their icons and
      // order. Fit: its text size and how it docks. Behavior: how it shares the view with Steam.
      const section=subnav('panel','Panel sections',[['buttons','Buttons'],['fit','Fit'],['behavior','Behavior']]);
      if(section==='buttons'){
        // The modules the panel's rail offers, switched on and off (Monitors too: its own page is
        // only there while it is on).
        // Each with its rail icon, so the switch and the button it adds look alike.
        // In the rail's order; the lock at the title's right puts them in a new one (as the rail's own does).
        const modules = {home:['dock_folders', 'Apps', appsEnabled()], cooling:['cooling', 'Cooling', coolingEnabled()],
          diagnostics:['diagnostics', 'Diagnostics', diagnosticsEnabled()], devices:['devices', 'Devices', devicesEnabled()],
          controls:['controls', 'Controls', controlsEnabled()], screens:['screens', 'Monitors', screensEnabled()],
          customization:['customization', 'Customization', customizationEnabled()], capture:['capture', 'Capture', captureEnabled()]};
        group('Modules', () => arrangeGrid(panelModuleOrder().filter(rail => modules[rail]).map(rail => {
          const [id, label, enabled] = modules[rail];
          const needsPc = id === 'screens' && !enabled && !pcPaired();
          return [rail, label, enabled, on => request('set_module_enabled', {module_id:id, enabled:on}),
            {aria:id === 'screens' ? 'Enable Monitors module' : `Enable ${label} module`, icon:'module:' + rail,
             disabled:needsPc, hint:needsPc ? PC_APP_NEEDED : ''}];
        }), layoutUnlocked, order => request('set_module_order', {order})),
        arrangeLock(layoutUnlocked, 'module order', () => { layoutUnlocked = !layoutUnlocked; selected = null; render(); }));
        group('Icons', () => {
          setting('Icon Size', sizeControl('icons', dock().icon_size || 'medium', size => request('set_icon_size', {size}),
            'fwIconSize'), '', {group:'Icon Size'});
        });
      }else if(section==='fit'){
        if (panelHost) group('Text', () => {
          // The panel's text magnification (kept by the native panel with its size and position).
          const native = panelHost;
          const level = typeof native.zoomLevel === 'number' ? native.zoomLevel : 0;
          const current = Object.entries(TEXT_SIZES).find(([, value]) => Math.abs(value - level) < 0.02)?.[0] || '';
          setting('Text Size', sizeControl('text', current, size => {
            if (native.zoomTo) native.zoomTo(TEXT_SIZES[size]);
            else if (level > 0) native.zoom?.(TEXT_SIZES[size] / level);
          }, 'fwTextSize'), '', {group:'Text Size'});
        });
        group('Docking', () => {
          // Space between the active window and the docked panel.
          gapSetting('dock_gap', 'Panel Gap');
          if (panelHost) actions(action('Reset Panel', () => panelHost.reset()));
        });
      }else{
        group('Steam', () => {
          switchSetting('Hide Over PC Tabs', dock().hide_over_pc_tabs !== false,
            enabled => request('set_hide_over_pc_tabs', {enabled}), {aria:'Hide over the PC tabs',
              hint:'While streaming, they step aside on the PC’s Desktop, Library and Settings tabs.'});
        });
        group('Apps', () => {
          switchSetting('Hide Original Icons', !!dock().hide_grouped_icons, enabled => request('set_consolidation', {enabled}),
            {aria:'Hide assigned original icons', hint:'For apps assigned to the panel or a folder.'});
          const ignored = dock().ignored_apps || [];
          const row = setting(`Ignored Apps (${ignored.length})`, null, 'Apps left out of Add.');
          settingDisclosure(row, 'Ignored Apps', ignoredOpen, () => { ignoredOpen = !ignoredOpen; render(); });
          if (ignoredOpen) {
            const body = block();
            if (!ignored.length) body.appendChild(node('p', 'No ignored apps.', 'fw-muted'));
            for (const item of ignored) {
              const restore = action('Restore', async () => { await request('restore_app', {key:item.key}); }, 'fw-restore');
              restore.setAttribute('aria-label', 'Restore ' + item.label);
              body.appendChild(append(node('div', null, 'fw-ignored-row'), node('span', item.label), restore));
            }
          }
        });
      }
    }else if(tab==='bar'){
      renderBarSettings(panelHost);
    }else if(tab==='visor'){
      renderVisorSettings();
    }else if(tab==='bracers'){
      if(typeof panelHost?.wrist==='function')wristSettings(panelHost);
      else statusBanner('off','Bracer controls unavailable','Connect the Frame’s native panel to configure its bracers.');
    }else if(tab==='screens'){
      renderFrameMonitorSetup();
    }else if(tab==='updates'){
      renderFrameUpdates();
    }
    if(tab==='general'){
      if(!pcSettings){
      group('Storage', () => {
        if (customizationEnabled()) {
          const root = field('Root directory', contentRoot(), 'frame-content-root');
          root.maxLength = 480; root.setAttribute('aria-label', 'Root directory');
          const save = saveButton('Save root directory', () => request('set_content_folders', {frame_root: root.value.trim().replace(/\/+$/, ''),
            pc_transfer_folder: snapshot.config.modules.customization?.pc_transfer_folder || '~/Documents/FrameWork/Transfer'}));
          setting('Root Folder', null, 'Transfer, Logs, Boot_Videos, Splash_Images and Screenshots are kept inside it.');
          block(fieldRow(root, save));
        }
      });
      group('Backup', () => {
        if (!backupStatus && !backupBusy) backupAction('backup_status');
        setting('Configuration Backups', node('span', backupStatus?.count ? String(backupStatus.count) : '', 'fw-set-value'),
          backupNote || (backupStatus?.unavailable ? 'Backup needs FrameWork 1.0.22 or newer on the Frame.' :
          backupStatus ? (backupStatus.count ? `Latest: ${backupStatus.latest} in ${backupStatus.folder}` :
          `Backups are saved in ${backupStatus.folder}`) : 'Checking backups…'));
        const restore = action(backupConfirm ? 'Confirm Restore' : 'Restore Latest Backup', () => {
          if (!backupConfirm) { backupConfirm = true; render(); return; }
          backupAction('backup_restore', {confirm:true});
        }, backupConfirm ? 'fw-danger' : '', backupBusy || !backupStatus?.count);
        actions(action('Back Up Configuration', () => backupAction('backup_save'), 'fw-primary', backupBusy),
          restore, backupConfirm ? action('Cancel', () => { backupConfirm = false; render(); }) : null);
      });
      }
    }
    if (tab === 'about') {
      // As the PC app's About has it: the version, the licence and notices (the copies installed
      // with FrameWork, read with license_text), and where the source is.
      group('FrameWork', () => {
        setting('Frame', action('Exit FrameWork',
          () => { exitConfirm = true; render(); }, 'fw-danger'), 'FrameWork ' + (snapshot.version || '') + ' is installed on this Frame.');
        const reader = (which, label) => {
          const button = action(label, () => showLegal(which), legalOpen === which ? 'fw-swatch-button fw-on' : 'fw-swatch-button', legalBusy);
          button.appendChild(chevron(legalOpen === which));
          button.setAttribute('aria-expanded', String(legalOpen === which));
          return button;
        };
        setting('License', line(reader('license', 'License'), reader('notices', 'Third-Party Notices')),
          'GNU General Public License, version 3 or later. ' + FRAMEWORK_COPYRIGHT + '.', {stack:true});
        if (legalOpen) block(legalView());
        setting('GitHub', node('span', FRAMEWORK_REPO, 'fw-set-value'), 'Source code and releases');
      });
    }
    if (exitConfirm) {
      const backdrop = node('div', null, 'fw-confirm-backdrop');
      const confirm = node('div', null, 'fw-confirm');
      confirm.setAttribute('role', 'alertdialog'); confirm.setAttribute('aria-label', 'Exit FrameWork?');
      append(confirm, node('p', window.FrameWorkDesktop ?
        'Close FrameWork on the Frame until the next login or manual start? The PC app stays open.' :
        'Close FrameWork until the next login or manual start?'),
        line(action('Cancel', () => { exitConfirm = false; render(); }),
          action('Exit', async () => { await request('exit_framework'); }, 'fw-danger')));
      showDialog(append(backdrop, confirm));
    }
  }
