  // Devices: the headset, controllers and trackers, and Bluetooth pairing.
  async function refreshDevices() {
    if (devicesLoading || !visible || page !== 'devices' || !devicesEnabled()) return;
    devicesLoading = true;
    const reply = await call('devices_status');
    devicesLoading = false;
    if (!visible || page !== 'devices') return;
    devicesStatus = reply.ok ? reply.value : {error:reply.error || 'Bluetooth unavailable'};
    if (replyChanged('devices', devicesStatus)) renderSoon();
  }
  async function deviceRequest(act, arg, working = null) {
    deviceWorking = working; render();
    const reply = await call(act, arg);
    deviceWorking = null;
    if (!reply.ok) { setError(reply.error || 'Bluetooth action failed'); return; }
    error = ''; devicesStatus = reply.value; render();
  }
  function stopDeviceScan() {
    if (devicesStatus?.scanning) { devicesStatus = {...devicesStatus, scanning:false}; call('devices_scan', {enabled:false}); }
  }
  const KIND_LABELS = {phone:'Phone', computer:'Computer', headset:'Headset', headphones:'Headphones',
    speaker:'Speaker', audio:'Audio', mouse:'Mouse', joystick:'Joystick', gamepad:'Controller',
    keyboard:'Keyboard', other:'Device', vr_headset:'VR headset', vr_controller:'VR controller',
    vr_tracker:'Tracker', vr_base_station:'Base station', haptic_vest:'bHaptics vest',
    haptic_arms:'bHaptics sleeves', haptic_hands:'bHaptics hands', haptic_feet:'bHaptics feet',
    haptic_face:'bHaptics face', haptic_glove:'bHaptics glove'};
  const KIND_GLYPHS = {phone:'phone', computer:'computer', headset:'headphones', headphones:'headphones',
    speaker:'speaker', audio:'speaker', mouse:'mouse', joystick:'gamepad', gamepad:'gamepad', keyboard:'keyboard',
    vr_headset:'vr_headset', vr_controller:'vr_controller', vr_tracker:'vr_tracker', vr_base_station:'vr_base_station',
    haptic_vest:'haptic_vest', haptic_arms:'haptic_arms', haptic_hands:'haptic_hands', haptic_feet:'haptic_feet',
    haptic_face:'haptic_face', haptic_glove:'haptic_glove'};
  const SIDE_LABELS = {left:'Left', right:'Right'};
  // The kind, side and power of a device: "bHaptics sleeves · Left · Connected" then its
  // battery meter, with the plug mark while it is plugged in or charging.
  function deviceStatus(device, parts) {
    const status = node('span', null, 'fw-muted');
    status.textContent = parts.join(' · ');
    const plugged = device.plugged === true || device.charging === true;
    if (device.battery !== null && device.battery !== undefined) {
      status.appendChild(node('span', ' · '));
      status.appendChild(batteryMeter(device.battery, device.charging === true, plugged));
    } else {
      const mark = powerMark(device.charging === true, plugged);
      if (mark) { status.appendChild(node('span', ' · ')); status.appendChild(mark); }
    }
    return status;
  }
  function deviceHead(device) {
    const parts = [KIND_LABELS[device.kind] || 'Device'];
    if (SIDE_LABELS[device.side]) parts.push(SIDE_LABELS[device.side]);
    return parts;
  }
  function vrRow(device) {
    const parts = deviceHead(device);
    if (device.source === 'pc') parts.push('On PC');
    parts.push(device.connected ? 'Connected' : 'Not connected');
    const text = append(node('div', null, 'fw-device-text'), node('span', device.name, 'fw-device-name'),
      deviceStatus(device, parts));
    const row = append(node('div', null, 'fw-device' + (device.kind.startsWith('haptic_') ? ' fw-haptic' : '')),
      glyph(KIND_GLYPHS[device.kind] || 'gamepad'), text);
    row.dataset.fwDevice = device.id;
    return row;
  }
  function deviceRow(device) {
    const text = node('div', null, 'fw-device-text');
    const parts = deviceHead(device);
    if (device.pairing) parts.push('Pairing…');
    else if (device.paired) parts.push(device.connected ? 'Connected' : 'Not connected');
    append(text, node('span', device.name, 'fw-device-name'), deviceStatus(device, parts));
    const buttons = node('div', null, 'fw-device-actions');
    const busy = device.busy || deviceWorking === device.id;
    const act = (label, name, cls = '') => action(label, () => {
      forgetConfirm = null; deviceRequest('device_action', {action:name, id:device.id}, device.id);
    }, cls, busy);
    if (forgetConfirm === device.id) {
      append(buttons, action('Cancel', () => { forgetConfirm = null; render(); }),
        act('Forget', 'forget', 'fw-danger'));
    } else if (device.pairing) {
      buttons.appendChild(act('Cancel', 'cancel_pair'));
    } else if (device.paired) {
      buttons.appendChild(device.connected ? act('Disconnect', 'disconnect') : act('Connect', 'connect', 'fw-primary'));
      buttons.appendChild(trashButton('Forget ' + device.name, () => { forgetConfirm = device.id; render(); }, busy));
    } else {
      buttons.appendChild(act('Pair', 'pair', 'fw-primary'));
    }
    return append(node('div', null, 'fw-device' + (device.kind?.startsWith('haptic_') ? ' fw-haptic' : '')),
      glyph(KIND_GLYPHS[device.kind] || 'bluetooth'), text, buttons);
  }
  function renderDevices() {
    const status = devicesStatus;
    if (!status) { content.appendChild(node('p', 'Checking devices…', 'fw-muted')); return; }
    // VR hardware and controllers come from SteamVR and Steam Input, not Bluetooth, so they
    // are listed whether Bluetooth is on, off or unavailable.
    const vrSection = () => {
      if (!status.vr?.length) return;
      content.appendChild(node('div', 'VR & Controllers', 'fw-section fw-section-break'));
      for (const device of status.vr) content.appendChild(vrRow(device));
    };
    if (status.error || !status.available) {
      vrSection();
      append(content, append(node('div', null, 'fw-cooling-status fw-alert'),
        node('span', null, 'fw-cooling-dot'), node('span', 'Bluetooth is unavailable')),
        node('p', status.error || "Steam's Bluetooth service is not running.", 'fw-muted'));
      return;
    }
    const power = switchInput(status.enabled, 'Bluetooth');
    power.addEventListener('change', () => { power.disabled = true; deviceRequest('set_bluetooth', {enabled:power.checked}); });
    const search = status.enabled ? iconAction('search', status.scanning ? 'Stop searching' : 'Search for devices',
      () => deviceRequest('devices_scan', {enabled:!status.scanning}), status.scanning ? 'fw-searching' : '') : null;
    search?.setAttribute('aria-pressed', String(status.scanning === true));
    group('', () => setting('Bluetooth', [search, power]));
    vrSection();
    if (!status.enabled) return;
    if (status.scanning) {
      content.appendChild(node('div', 'Nearby Devices', 'fw-section fw-section-break'));
      content.appendChild(node('p', status.nearby.length ? 'Put the device in pairing mode. ' +
        'If it shows a code, confirm it in the prompt Steam shows.' : 'Searching… put the device in pairing mode.', 'fw-muted'));
      for (const device of status.nearby) content.appendChild(deviceRow(device));
    }
    content.appendChild(node('div', 'Bluetooth Devices', 'fw-section fw-section-break'));
    if (!status.paired.length) content.appendChild(node('p', 'No paired devices yet. Tap search to find one.', 'fw-muted'));
    for (const device of status.paired) content.appendChild(deviceRow(device));
  }
