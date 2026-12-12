  // Cooling's profiles: Stock (Valve's fan control), the built-in curves, and the user's saved ones.
  const COOLING_BUILT_IN = [['stock','Stock'],['quiet','Quiet'],['balanced','Balanced'],['performance','Performance'],['full','Full']];
  const COOLING_DEFAULT_CURVE = [[40,30],[55,40],[70,58],[80,80],[90,98]];
  // What is chosen: its name and curve (none for Stock). The built-in curves come with the Frame's status.
  function coolingChoice(status = coolingStatus) {
    const conf = coolingConfig(), selected = conf.profile || 'stock', saved = conf.saved_profiles || [];
    const active = selected === 'custom' ? saved.find(profile => profile.id === conf.active_profile) || null : null;
    const name = selected === 'custom' ? active?.name || 'Custom' : COOLING_BUILT_IN.find(([id]) => id === selected)?.[1] || 'Stock';
    const curve = selected === 'stock' ? null : selected === 'custom' ? active?.curve || conf.custom_curve || null :
      status?.profile_curves?.[selected] || null;
    return {conf, selected, saved, active, name, curve};
  }
  function coolingSummary(status) {
    const live = status.framework_controller && status.controller_mode === 'custom';
    const stock = (status.stock_control || (status.framework_controller && status.controller_mode === 'stock'));
    const healthy = (live || stock) && status.fan_alarm === 0;
    return {healthy, message:healthy ? (live ? coolingChoice(status).name : 'Stock') + ' cooling is active' :
      status.offline ? 'Connect the Frame to see its fan' : 'Check the fan controller'};
  }
  function coolingBanner(status) {
    const {healthy, message} = coolingSummary(status);
    const banner = node('div', null, 'fw-cooling-status' + (healthy ? '' : ' fw-alert'));
    return append(banner, node('span', null, 'fw-cooling-dot'), node('span', message));
  }
  // The status, the curve right under it, then the readings. Refreshed in place (refreshCooling): the
  // curve's picture is kept, so an edit in progress is not redrawn under the pointer.
  function coolingLive(status) {
    const grid = node('div', null, 'fw-cooling-grid');
    function card(value, label) {
      return append(node('div', null, 'fw-cooling-card'),
        node('span', value, 'fw-cooling-value'), node('span', label, 'fw-cooling-label'));
    }
    append(grid,
      card(status.rpm_estimate == null ? '—' : '≈' + status.rpm_estimate.toLocaleString() + ' RPM', 'Fan speed'),
      card(status.hottest ? status.hottest.celsius.toFixed(1) + ' °C' : '—', 'Hottest sampled CPU/GPU'),
      card(status.pwm == null ? '—' : fanPercent(status.pwm, status.pwm_max || 98), 'Fan output setting'),
      card(status.fan_alarm == null ? '—' : status.fan_alarm === 0 ? 'Clear' : 'Alarm', 'Fan alarm'));
    // Not editing, the chosen profile's curve (drawn again as readings arrive: the built-in curves come with them).
    if (!coolingEditing()) {
      const curve = coolingChoice(status).curve;
      coolingGraphElement = curve ? coolingGraph(curve) : null;
    }
    return [...(desktopControls ? [] : [coolingBanner(status)]), ...(coolingGraphElement ? [coolingGraphElement] : []), grid];
  }
  function coolingEditing() { return coolingNew || coolingEdit; }
  // Editing starts from the chosen profile: a saved one is changed (and can be renamed); a built-in
  // one, or a curve from before profiles had names, becomes a new profile to name.
  function startCoolingEdit(draw = true) {
    const {selected, active, curve} = coolingChoice();
    coolingPickerOpen = false; coolingDeleteConfirm = false; coolingDirty = false;
    coolingDraft = (curve || coolingConfig().custom_curve || COOLING_DEFAULT_CURVE).map(point => [...point]);
    coolingNew = !active; coolingEdit = !!active; coolingName = active?.name || '';
    coolingDraftKey = active?.id || 'new:' + selected;
    if (draw) render();
  }
  function stopCoolingEdit() {
    coolingNew = false; coolingEdit = false; coolingDraftKey = ''; coolingDirty = false; coolingDeleteConfirm = false;
  }
  function renderCooling() {
    const status = coolingStatus;
    if (!status) {
      content.appendChild(node('p', 'Reading fan and temperature sensors…', 'fw-muted'));
      return;
    }
    if (status.error) {
      content.appendChild(node('p', status.error, 'fw-error'));
      return;
    }
    const {conf, selected, saved, active, name, curve} = coolingChoice(status);
    const editing = coolingEditing();
    if (editing && !coolingDraft) startCoolingEdit(false);
    coolingGraphElement = editing ? coolingGraph(coolingDraft) : null;
    coolingLiveElement = node('div', null, 'fw-cooling-live');
    coolingLiveElement.replaceChildren(...coolingLive(status));
    content.appendChild(coolingLiveElement);
    // The profile picker, and beside it the pencil that edits the chosen profile.
    const profileBox = node('div', null, 'fw-cooling-profile');
    const row = node('div', null, 'fw-cooling-profile-row');
    const toggle = action(null, () => {
      coolingPickerOpen = !coolingPickerOpen; render();
    }, 'fw-cooling-profile-toggle fw-dropdown');
    append(toggle, node('span', 'Profile: ' + (coolingNew ? 'New Profile' : name), 'fw-picker-name'), chevron(coolingPickerOpen));
    toggle.setAttribute('aria-label', 'Choose Cooling profile');
    toggle.setAttribute('aria-expanded', String(coolingPickerOpen));
    row.appendChild(toggle);
    if (selected !== 'stock' || editing) {
      const pencil = iconAction('edit', editing ? 'Stop editing' : active ? 'Edit ' + active.name :
        selected === 'custom' ? 'Name and edit this curve' : 'Edit a copy of ' + name, () => {
        if (editing) { stopCoolingEdit(); render(); } else startCoolingEdit();
      }, 'fw-state' + (editing ? ' fw-on' : ''));
      pencil.setAttribute('aria-pressed', String(editing));
      row.appendChild(pencil);
    }
    profileBox.appendChild(row);
    if (coolingPickerOpen) {
      const list = node('div', null, 'fw-picker-list');
      const option = (label, chosen, pick) => {
        const item = action(label, () => { coolingPickerOpen = false; stopCoolingEdit(); pick(); }, 'fw-picker-option');
        item.setAttribute('aria-selected', String(chosen));
        list.appendChild(item);
      };
      for (const [id, label] of COOLING_BUILT_IN)
        option(label, !coolingNew && id === selected, () => request('set_cooling_profile', {profile:id}));
      for (const profile of saved)
        option(profile.name, !coolingNew && active?.id === profile.id, () => request('use_cooling_profile', {id:profile.id}));
      // A custom curve from before profiles had names stays selectable until it is saved under one.
      if (selected === 'custom' && !active) option('Custom', !coolingNew, () => render());
      option('+ New Profile', coolingNew, () => {
        coolingNew = true; coolingName = ''; coolingDirty = false;
        coolingDraft = (curve || COOLING_DEFAULT_CURVE).map(point => [...point]); coolingDraftKey = 'new:' + selected;
        render();
      });
      profileBox.appendChild(list);
    }
    content.appendChild(profileBox);
    if (selected !== 'stock' && !status.framework_controller && !status.offline) content.appendChild(node('p',
      'Profile saved. Install FrameWork again with your Frame password to apply it; stock cooling stays on.', 'fw-muted'));
    else if (status.framework_controller && status.controller_current === false) content.appendChild(node('p',
      'Install FrameWork again with your Frame password to update the Cooling controller.', 'fw-muted'));
    if (editing) renderCoolingEditor(active, saved.length);
    renderPerformance(status, conf);
  }
  // The fan curve's picture (a draft being edited, or the chosen profile's).
  function coolingGraph(points) {
    const plot = svgNode('svg', {viewBox:'0 0 520 118',class:'fw-curve-preview',
      role:'img','aria-label':'Fan speed curve'});
    const x = temp => 24 + (temp - 40) * 9.44, y = pwm => 88 - (pwm - 30) * 1.15;
    // Dotted guides: one upright line at each temperature the curve is set at, and the
    // lowest and highest fan output across.
    for (const pwm of [30, 98]) plot.appendChild(svgNode('line', {x1:10, x2:510, y1:y(pwm), y2:y(pwm),
      stroke:'var(--fw-inactive)', 'stroke-width':1, 'stroke-dasharray':'2 5', 'stroke-opacity':0.6}));
    for (const [temp] of points) {
      plot.appendChild(svgNode('line', {x1:x(temp), x2:x(temp), y1:6, y2:94, stroke:'var(--fw-inactive)',
        'stroke-width':1, 'stroke-dasharray':'2 4', 'data-fw-guide':temp}));
      const label = svgNode('text', {x:x(temp), y:110, 'text-anchor':'middle', 'font-size':11, fill:'var(--fw-inactive)'});
      label.textContent = temp + '°';
      plot.appendChild(label);
    }
    const graph = svgNode('polyline', {fill:'none',stroke:'var(--fw-accent)',
      'stroke-width':4,'stroke-linecap':'round','stroke-linejoin':'round'});
    plot.appendChild(graph);
    const dots = points.map(() => plot.appendChild(svgNode('circle', {r:5, fill:'var(--fw-surface)',
      stroke:'var(--fw-accent-blue)', 'stroke-width':2.5})));
    plot.update = () => {
      graph.setAttribute('points', points.map(([temp,pwm]) => `${x(temp)},${y(pwm)}`).join(' '));
      points.forEach(([temp, pwm], index) => { dots[index].setAttribute('cx', x(temp)); dots[index].setAttribute('cy', y(pwm)); });
    };
    plot.update();
    return plot;
  }
  // Standalone performance profiles: stock-limit CPU/GPU clock ranges, applied by the Cooling controller.
  const PERFORMANCE = [['stock','Stock'],['responsive','Responsive'],['balanced_battery','Balanced Battery'],
    ['battery_saver','Battery Saver']];
  const PERFORMANCE_HELP = {
    stock:'SteamOS decides CPU and GPU clocks across their full range.',
    responsive:'Keeps the GPU from dropping below 500 MHz, so it ramps up sooner: steadier frames, more power.',
    balanced_battery:'Caps the GPU at 770 MHz and the CPU at 2.5 GHz: longer battery, small headroom loss.',
    battery_saver:'Caps the GPU at 629 MHz and the CPU at 1.95 GHz: longest battery, for light apps and video.',
  };
  function renderPerformance(status, conf) {
    const chosen = conf.performance || 'stock', applied = status.performance;
    const box = node('section', null, 'fw-cooling-performance');
    box.appendChild(node('h3', 'Performance', 'fw-section-title'));
    box.appendChild(segmented('Performance profile', PERFORMANCE, chosen,
      value => request('set_performance_profile', {profile:value}), false, true));
    box.appendChild(node('p', PERFORMANCE_HELP[chosen] + ' Never above stock clocks; thermal limits still apply.', 'fw-muted'));
    let state = '';
    if (!applied || !applied.available) {
      if (chosen !== 'stock') state = 'Saved. Install FrameWork again with your Frame password to apply it; stock clocks remain.';
    } else if (applied.detail) state = applied.detail;
    else if (applied.profile !== chosen) state = 'Applying…';
    if (state) box.appendChild(node('p', state, applied?.detail ? 'fw-error' : 'fw-muted'));
    content.appendChild(box);
  }
  // Editing a profile: its name, then its five points (the curve above follows them).
  function renderCoolingEditor(active, savedCount) {
    const name = field('Profile name', coolingName, 'cooling-profile-name'); name.maxLength = 30;
    name.setAttribute('aria-label', 'Profile name');
    const canSave = () => !!coolingName.trim() && (coolingDirty || coolingNew || !active || coolingName.trim() !== active.name);
    const save = saveButton('Save fan profile', async () => {
      const result = await request('save_cooling_profile',
        {id:coolingNew ? null : active?.id || null, name:coolingName.trim(), points:coolingDraft});
      if (result) { stopCoolingEdit(); render(); }
    }, !canSave());
    name.addEventListener('input', () => { coolingName = name.value; save.disabled = !canSave(); });
    const buttons = [save, action('Cancel', () => { stopCoolingEdit(); render(); })];
    if (!coolingNew && active) buttons.push(trashButton('Remove fan profile ' + active.name, async () => {
      if (!coolingDeleteConfirm) { coolingDeleteConfirm = true; render(); return; }
      coolingDeleteConfirm = false;
      if (await request('delete_cooling_profile', {id:active.id})) { stopCoolingEdit(); render(); }
    }, false, coolingDeleteConfirm));
    content.appendChild(fieldRow(name, ...buttons));
    if (coolingNew && savedCount >= 12)
      content.appendChild(node('p', 'Twelve profiles are saved. Remove one before saving another.', 'fw-error'));
    content.appendChild(node('div', 'Fan output (% of max)', 'fw-section'));
    coolingDraft.forEach((point, index) => {
      const row = node('div', null, 'fw-curve-row');
      const value = node('span', fanPercent(point[1]), 'fw-curve-pwm');
      const floor = index === 3 ? 78 : index === 4 ? 98 : index ? coolingDraft[index - 1][1] : 30;
      const ceiling = index === 4 ? 98 : index < 4 ? coolingDraft[index + 1][1] : 98;
      const step = (delta) => {
        point[1] = Math.max(floor, Math.min(ceiling, point[1] + delta));
        coolingDirty = true; value.textContent = fanPercent(point[1]); coolingGraphElement?.update?.(); render();
      };
      const down = action('−', () => step(-1), 'fw-curve-step');
      const up = action('+', () => step(1), 'fw-curve-step');
      down.disabled = point[1] <= floor; up.disabled = point[1] >= ceiling;
      down.setAttribute('aria-label', `Decrease fan output at ${point[0]} degrees`);
      up.setAttribute('aria-label', `Increase fan output at ${point[0]} degrees`);
      append(content, append(row, node('span', `${point[0]} °C`, 'fw-curve-temp'), down,
        value, up));
    });
    content.appendChild(node('p', 'Available output: 31–100%. At 80 °C the minimum is 80%; at 90 °C it is 100%. Charging keeps at least 41%.', 'fw-muted'));
  }
