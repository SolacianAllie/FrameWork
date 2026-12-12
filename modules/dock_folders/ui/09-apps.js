  // In-page choice buttons instead of <select>: native select popups are separate
  // windows that the OpenVR panel cannot display or click.
  function choices(label, items, value, onChange) {
    const group = node('div', null, 'fw-choices');
    group.setAttribute('role', 'radiogroup'); group.setAttribute('aria-label', label);
    for (const item of items) {
      const btn = action(item.icon !== undefined ? null : item.name, () => onChange(item.id), 'fw-choice');
      if (item.icon !== undefined) append(btn, iconFrame(item.name, item.icon), node('span', item.name));
      btn.setAttribute('role', 'radio'); btn.dataset.fwChoice = item.id;
      btn.setAttribute('aria-checked', String(item.id === value));
      group.appendChild(btn);
    }
    return group;
  }
  function appPicker(items, value, onChange) {
    const chosen = items.find(item => item.key === value);
    const wrap = node('div', null, 'fw-picker');
    const toggle = action(null, () => { appPickerOpen = !appPickerOpen; locationOpen = false; render(); }, 'fw-picker-toggle');
    toggle.setAttribute('aria-label', 'Choose app');
    toggle.setAttribute('aria-expanded', String(appPickerOpen));
    if (chosen) toggle.appendChild(iconFrame(chosen.label, chosen.icon));
    append(toggle, node('span', chosen?.label || 'Select App...', 'fw-picker-name'),
      chevron(appPickerOpen));
    wrap.appendChild(toggle);
    if (appPickerOpen) {
      const list = node('div', null, 'fw-picker-list');
      pickerListElement = list;
      list.setAttribute('role', 'listbox'); list.setAttribute('aria-label', 'Available apps');
      const placeholder = action('Select App...', () => { appPickerOpen = false; onChange(''); }, 'fw-picker-option');
      placeholder.dataset.fwChoice = '';
      placeholder.setAttribute('role', 'option'); placeholder.setAttribute('aria-selected', String(!value));
      list.appendChild(placeholder);
      for (const item of items) {
        const row = node('div', null, 'fw-picker-app-row');
        const option = action(null, () => { appPickerOpen = false; onChange(item.key); }, 'fw-picker-option');
        option.dataset.fwChoice = item.key;
        option.setAttribute('role', 'option'); option.setAttribute('aria-selected', String(item.key === value));
        append(option, iconFrame(item.label, item.icon), node('span', item.label));
        const ignore = action('−', async () => {
          const scroll = list.scrollTop;
          const result = await request('ignore_app', {key:item.key});
          if (result) {
            if (addChoice === item.key) addChoice = '';
            if (pickerListElement) pickerListElement.scrollTop = scroll;
          }
        }, 'fw-ignore-app');
        ignore.setAttribute('aria-label', 'Ignore ' + item.label);
        ignore.title = 'Ignore ' + item.label;
        list.appendChild(append(row, option, ignore));
      }
      wrap.appendChild(list);
    }
    return wrap;
  }
  function locationSelect(value, onChange) {
    const items = [{id:PANEL, name:'Apps'}, ...folders()];
    return listPicker({label:'Location', toggleLabel:'Choose destination', items, value, onChange,
      placeholder:items[0].name, open:locationOpen,
      setOpen:open => { locationOpen = open; appPickerOpen = false; render(); }});
  }
  function iconFrame(label, icon) {
    const shell = node('span', null, 'fw-app-icon-shell');
    const face = node('span', null, 'fw-app-icon-face');
    const fallback = node('span', label.slice(0, 2).toUpperCase(), 'fw-tile-fallback');
    if (icon) {
      const img = node('img', null, 'fw-tile-icon'); img.src = icon; img.alt = ''; img.draggable = false;
      fallback.style.display = 'none';
      img.addEventListener('error', () => { img.style.display = 'none'; fallback.style.display = ''; });
      face.appendChild(img);
    }
    face.appendChild(fallback); shell.appendChild(face); return shell;
  }
  function memberIcon(member, candidate) {
    return (member?.icon && snapshot.custom_icons?.[member.icon]) || candidate?.icon;
  }
  function resetIconPicker() { iconPicker = {open:false, source:'system', query:'', results:null, loading:false}; }
  async function searchIcons() {
    iconPicker.loading = true; render();
    const value = await request('search_icons', {source:iconPicker.source, query:iconPicker.query.trim()});
    iconPicker.loading = false; iconPicker.results = value?.results || []; render();
  }
  // "Choose icon": installed theme icons or the user's own images; onPick receives a result.
  function iconChooser(hasCustom, onPick, onDefault) {
    const wrap = node('div', null, 'fw-form');
    wrap.appendChild(node('div', 'Icon', 'fw-label'));
    wrap.appendChild(line(
      action(iconPicker.open ? 'Hide icons' : 'Choose icon', () => {
        iconPicker.open = !iconPicker.open;
        if (iconPicker.open && !iconPicker.results) searchIcons(); else render();
      }),
      action('Use app icon', onDefault, '', !hasCustom)));
    if (!iconPicker.open) return wrap;
    wrap.appendChild(choices('Icon source', [{id:'system',name:'Installed icons'}, {id:'files',name:'My images'}],
      iconPicker.source, value => { iconPicker.source = value; iconPicker.results = null; searchIcons(); }));
    const query = field(iconPicker.source === 'system' ? 'Search icon names' : 'Search file names',
      iconPicker.query, 'icon-search:' + iconPicker.source);
    query.maxLength = 255;
    query.addEventListener('input', () => { iconPicker.query = query.value; });
    query.addEventListener('keydown', event => { if (event.key === 'Enter') { event.preventDefault(); searchIcons(); } });
    wrap.appendChild(line(query, action('Search', () => searchIcons())));
    wrap.appendChild(node('p', iconPicker.source === 'system'
      ? 'Icons installed by apps and themes. You can also type a full file path.'
      : 'Images in Pictures, Downloads, Desktop and Documents. You can also type a full file path.', 'fw-muted'));
    if (iconPicker.loading) { wrap.appendChild(node('p', 'Searching…', 'fw-muted')); return wrap; }
    const results = iconPicker.results || [];
    if (!results.length) { wrap.appendChild(node('p', 'No images found.', 'fw-muted')); return wrap; }
    const grid = node('div', null, 'fw-icon-results');
    for (const entry of results) {
      const option = action(null, () => onPick(entry), 'fw-icon-option', !!entry.too_large);
      option.title = entry.too_large ? entry.name + ' is too large to use' : 'Use ' + entry.name;
      option.setAttribute('aria-label', option.title);
      append(option, iconFrame(entry.name, entry.preview), node('span', entry.name));
      grid.appendChild(option);
    }
    wrap.appendChild(grid);
    return wrap;
  }
  function suppress(key) { suppressClick = {key,until:Date.now() + 700}; }
  function resolveDrop(source, element, x, y) {
    const trash = element?.closest?.('[data-fw-trash]');
    if (trash) return {element:trash, placement:'target', label:'Remove ' + source.label,
      destination:{trash:true}};
    if (source.kind === 'folder') {
      const row = element?.closest?.('[data-fw-folder]');
      const targetId = row?.dataset.fwFolder;
      if (!targetId || targetId === source.folderId) return null;
      const order = folders();
      const index = order.findIndex(folder => folder.id === targetId);
      if (index < 0) return null;
      const rect = row.getBoundingClientRect?.();
      const after = !!rect && y >= rect.top + rect.height / 2;
      const beforeId = after ? order[index + 1]?.id || null : targetId;
      if (beforeId === source.folderId) return null;
      return {element:row,placement:after ? 'after' : 'before',
        label:'Place ' + source.label + (after ? ' after ' : ' before ') + order[index].name,
        beforeFolderId:beforeId};
    }
    const tile = element?.closest?.('[data-fw-key]');
    if (tile) {
      const location = tile.dataset.fwLocation;
      const targetKey = tile.dataset.fwKey;
      if (!location || !targetKey || targetKey === source.key) return null;
      const rect = tile.getBoundingClientRect?.();
      const after = !!rect && x >= rect.left + rect.width / 2;
      const items = members(location).filter(member => member.key !== source.key);
      const index = items.findIndex(member => member.key === targetKey);
      if (index < 0) return null;
      const beforeKey = after ? items[index + 1]?.key || null : targetKey;
      return {element:tile,placement:after ? 'after' : 'before',
        label:'Place ' + source.label + (after ? ' after ' : ' before ') + items[index].label,
        destination:{folder_id:location,before_key:beforeKey}};
    }
    const zone = element?.closest?.('[data-fw-location]');
    const location = zone?.dataset.fwLocation;
    if (!location) return null;
    const row = zone.closest?.('[data-fw-folder]');
    const name = location === PANEL ? 'Panel apps' : folders().find(folder => folder.id === location)?.name;
    if (!name) return null;
    return {element:row || zone,placement:'into',label:'Move ' + source.label + ' to ' + name,
      destination:{folder_id:location,before_key:null}};
  }
  async function place(source, destination) {
    if (!destination) return;
    const result = destination.trash
      ? await request('remove_member', {folder_id:source.location,key:source.key})
      : await request('place_member', {key:source.key,...destination});
    if (result) {
      selected = null;
      if (!destination.trash && destination.folder_id !== PANEL) setFolderOpen(destination.folder_id, true);
      render();
    }
  }
  function askRemoveFolder(folderId) { removeFolderId = folderId; render(); }
  function markDrop(resolved) {
    if (dropMarked?.element?.classList) {
      dropMarked.element.classList.remove('fw-drop-target');
      dropMarked.element.classList.remove('fw-drop-' + dropMarked.placement);
    }
    dropMarked = resolved;
    if (resolved?.element?.classList) {
      resolved.element.classList.add('fw-drop-target');
      resolved.element.classList.add('fw-drop-' + resolved.placement);
    }
    if (dragHint) dragHint.textContent = resolved?.label || 'Move over an app, folder, or Trash';
  }
  function onPointerMove(event) {
    if (!press) return;
    if (!press.dragging && Math.hypot(event.clientX - press.x, event.clientY - press.y) > 10) {
      clearTimeout(press.timer); press.dragging = true;
      if (press.entry.isConnected) press.entry.className += ' fw-dragging';
      panel.classList.add('fw-drag-active');
    }
    if (press.dragging) {
      const under = document.elementFromPoint?.(event.clientX, event.clientY);
      markDrop(resolveDrop(press, under, event.clientX, event.clientY));
    }
  }
  function holdRender() { renderHeld = true; }
  function releaseRender() {
    if (!renderHeld) return;
    renderHeld = false;
    if (renderPending) { renderPending = false; render(); }
  }
  function onPointerUp(event) {
    releaseRender();
    if (!press) return;
    const state = press; press = null; clearTimeout(state.timer);
    // Hit-test while the trash is visible; hiding it first makes elementFromPoint miss it.
    const target = state.dragging ? document.elementFromPoint?.(event.clientX, event.clientY) || event.target : null;
    const drop = state.dragging ? resolveDrop(state, target, event.clientX, event.clientY) : null;
    markDrop(null); panel.classList.remove('fw-drag-active');
    state.entry.className = state.entry.className.replace(' fw-dragging', '');
    if (state.dragging) {
      suppress(state.kind === 'folder' ? 'folder:' + state.folderId : state.key);
      if (state.kind === 'folder') {
        if (drop?.destination?.trash) askRemoveFolder(state.folderId);
        else if (drop?.beforeFolderId !== undefined)
          request('reorder_folder', {folder_id:state.folderId,before_folder_id:drop.beforeFolderId});
      }
      else place(state, drop?.destination);
    } else if (state.held) suppress(state.key);
  }
  function onPointerCancel() {
    releaseRender();
    markDrop(null);
    panel.classList.remove('fw-drag-active');
    if (press) {
      clearTimeout(press.timer);
      press.entry.className = press.entry.className.replace(' fw-dragging', '');
    }
    press = null;
  }
  function launchables() {
    // Launch-menu programs stay launchable while closed; running windows only while open.
    const map = new Map((snapshot.candidates || []).map(c => [c.key,c]));
    for (const p of snapshot.programs || []) map.set(p.key, p);
    return map;
  }
  function running(key) { return Number((snapshot.running || {})[key]) || 0; }
  function renderMembers(location) {
    const grid = node('div', null, 'fw-grid' + (layoutUnlocked ? ' fw-unlocked' : ''));
    grid.dataset.fwLocation = location;
    const candidates = launchables();
    const items = members(location);
    for (const member of items) {
      const candidate = candidates.get(member.key);
      const entry = node('div', null, 'fw-tile' + (selected?.key === member.key ? ' fw-selected' : ''));
      entry.dataset.fwKey = member.key; entry.dataset.fwLocation = location;
      entry.draggable = false;
      const launch = action(null, event => {
        if (!candidate) return;
        if (suppressClick?.key === member.key && Date.now() < suppressClick.until) {
          suppressClick = null; event?.preventDefault?.(); return;
        }
        request('activate_member', {folder_id:location,key:member.key});
      }, 'fw-tile-button', !candidate && !layoutUnlocked);
      launch.title = candidate ? 'Open ' + member.label : member.label + ' is unavailable';
      launch.setAttribute('aria-label', launch.title);
      append(launch, iconFrame(member.label, memberIcon(member, candidate)), node('span', member.label, 'fw-tile-name'));
      const open = member.key.startsWith('program:') ? running(member.key) : 0;
      if (open) {
        launch.appendChild(node('span', null, 'fw-running'));
        if (open > 1) launch.appendChild(node('span', String(open), 'fw-count'));
        launch.title = 'Show ' + member.label + (open > 1 ? ' (' + open + ' windows open)' : '');
        launch.setAttribute('aria-label', launch.title);
      }
      entry.appendChild(launch);
      if (open) {
        // Steam's own Close for the app's windows, as on its taskbar item.
        entry.appendChild(iconAction('close', 'Close ' + member.label, () => {
          request('close_member', {folder_id:location,key:member.key});
        }, 'fw-tile-close'));
      }
      if (layoutUnlocked) {
        entry.dataset.fwTouchDrag = '';  // rearranged by a held touch on the Bracer
        entry.addEventListener('pointerdown', event => {
          if (event.target?.closest?.('.fw-tile-edit') || event.target?.closest?.('.fw-tile-close') ||
              event.button > 0) return;
          onPointerCancel();
          press = {kind:'member',location,key:member.key,label:member.label,
            x:event.clientX,y:event.clientY,entry,dragging:false,held:false,
            timer:setTimeout(() => {
              if (!press || press.key !== member.key || press.dragging) return;
              press.held = true; selected = {location,key:member.key}; suppress(member.key); render();
            }, 500)};
        });
        // Pointer events only: HTML5 drag is cancelled by Qt's offscreen platform.
        entry.addEventListener('dragstart', event => event.preventDefault());
        // Unlocked: every tile offers its name and icon for editing.
        entry.appendChild(iconAction('edit', 'Edit ' + member.label, () => {
          edit = {location,key:member.key}; editName = member.label; resetIconPicker(); page = 'edit'; render();
        }, 'fw-tile-edit'));
      }
      grid.appendChild(entry);
    }
    if (!items.length) grid.appendChild(node('p',
      location === PANEL ? 'No apps yet.' : 'This folder is empty.', 'fw-muted'));
    return grid;
  }
  // Any number of folders can be open; which ones is kept in the Frame's settings, so it lasts
  // across restarts and the PC's Frame Controls shows the same. The change shows at once.
  function folderOpen(id) { return (dock().open_folders || []).includes(id); }
  function setFolderOpen(id, open) {
    if (folderOpen(id) === open) return;
    const others = (dock().open_folders || []).filter(item => item !== id);
    dock().open_folders = open ? [...others, id] : others;
    render();
    call('set_folder_open', {folder_id:id, open}).then(reply => { if (!reply.ok) setError(reply.error || 'Folder state not saved'); });
  }
  function renderHome() {
    if (desktopControls) content.appendChild(append(node('div', null, 'fw-folder-row'),
      append(node('h3', null, 'fw-quick-access-heading'), node('span', 'Quick Access', 'fw-folder-name'))));
    const apps = renderMembers(PANEL);
    apps.classList.add('fw-home-grid');
    content.appendChild(apps);
    content.appendChild(node('div', null, 'fw-home-divider'));
    for (const folder of folders()) {
      const expanded = folderOpen(folder.id);
      const button = action(null, event => {
          if (suppressClick?.key === 'folder:' + folder.id && Date.now() < suppressClick.until) {
            suppressClick = null; event?.preventDefault?.(); return;
          }
          setFolderOpen(folder.id, !expanded);
        }, 'fw-folder', false, 'tab');
      append(button, chevron(expanded, 'fw-chevron-side'), node('span', folder.name, 'fw-folder-name'),
        node('span', String(folder.members.length), 'fw-folder-count'));
      button.setAttribute('aria-label', `${folder.name}, ${folder.members.length} items`);
      button.setAttribute('aria-expanded', String(expanded));
      button.dataset.fwLocation = folder.id;
      const row = node('div', null, 'fw-folder-row' + (layoutUnlocked ? ' fw-unlocked' : ''));
      row.dataset.fwFolder = folder.id; row.dataset.fwLocation = folder.id;
      if (layoutUnlocked) {
        button.title = 'Tap to expand; drag to reorder ' + folder.name;
        button.dataset.fwTouchDrag = '';
        button.addEventListener('pointerdown', event => {
          if (event.button > 0) return;
          onPointerCancel();
          press = {kind:'folder',folderId:folder.id,label:folder.name,x:event.clientX,y:event.clientY,
            entry:row,dragging:false,held:false,timer:0};
        });
        button.addEventListener('dragstart', event => event.preventDefault());
      }
      row.appendChild(button);
      if (layoutUnlocked) row.appendChild(iconAction('folder_settings', 'Folder settings for ' + folder.name, () => {
        folderEditId = folder.id; folderEditName = folder.name; page = 'folder_edit'; render();
      }, 'fw-folder-gear'));
      content.appendChild(row);
      if (expanded) content.appendChild(append(node('div', null, 'fw-foldout'), renderMembers(folder.id)));
    }
    if (!folders().length) content.appendChild(node('p', 'No folders yet. Use + to create one.', 'fw-muted'));
    if (layoutUnlocked) {
      dragHint = node('div', 'Move over an app, folder, or Trash', 'fw-drag-hint');
      dragHint.setAttribute('role', 'status');
      panel.appendChild(dragHint);
      const trash = node('div', null, 'fw-trash-zone');
      trash.dataset.fwTrash = '1';
      trash.setAttribute('aria-label', 'Remove app or folder from FrameWork');
      append(trash, glyph('trash'), node('span', 'Trash'));
      panel.appendChild(trash);
    } else dragHint = null;
  }
  function availableCandidates() {
    const assigned = new Set([...members(PANEL), ...folders().flatMap(f => f.members)].map(m => m.key));
    const aliased = new Set(Object.keys(snapshot.aliases || {}));
    const ignored = new Set((dock().ignored_apps || []).map(item => item.key));
    return [...(snapshot.programs || []),
      ...(snapshot.candidates || []).filter(c => !aliased.has(c.key))]
      .filter(c => !assigned.has(c.key) && !ignored.has(c.key));
  }
  function renderAdd() {
    content.appendChild(choices('Add type', [{id:'app',name:'App'}, {id:'folder',name:'Folder'}],
      addMode, value => { addMode = value; render(); }));
    if (addMode === 'folder') {
      const form = node('div', null, 'fw-form');
      const name = field('Folder name', newFolderName, 'add-folder'); name.maxLength = 42;
      name.addEventListener('input', () => { newFolderName = name.value; });
      append(form, append(node('label', 'Folder name'), name),
        action('Create folder', async () => {
          const result = await request('create_folder', {name:newFolderName.trim()});
          if (result) { if (folders().length) setFolderOpen(folders().at(-1).id, true); newFolderName = '';
            page = 'home'; render(); }
        }, 'fw-primary'));
      content.appendChild(form);
      return;
    }
    const available = availableCandidates();
    if (!available.some(c => c.key === addChoice)) addChoice = '';
    const form = node('div', null, 'fw-form');
    const candidate = available.find(c => c.key === addChoice);
    form.appendChild(node('div', 'App', 'fw-label'));
    if (available.length) form.appendChild(appPicker(available, addChoice,
      value => { addChoice = value; render(); }));
    else form.appendChild(node('p', 'No unassigned apps were found.', 'fw-muted'));
    append(form, node('div', 'Place in', 'fw-label'),
      locationSelect(addDestination, value => { addDestination = value; render(); }));
    const name = field('Optional display name', addName, 'add-app');
    name.addEventListener('input', () => { addName = name.value; });
    append(form, append(node('label', 'Display name (optional)'), name));
    if (candidate) {
      form.appendChild(append(node('div', null, 'fw-preview'),
        iconFrame(addName.trim() || candidate.label, addIcon?.preview || candidate.icon),
        node('span', addIcon ? 'Custom icon: ' + addIcon.name : 'App icon')));
      form.appendChild(iconChooser(!!addIcon, entry => { addIcon = entry; iconPicker.open = false; render(); },
        () => { addIcon = null; render(); }));
    }
    form.appendChild(action('Add app', async () => {
      if (!addChoice) return;
      const result = await request('add_member', {folder_id:addDestination,key:addChoice,
        ...(addName.trim() ? {name:addName.trim()} : {}), ...(addIcon ? {icon_path:addIcon.path} : {})});
      if (result) { page = 'home'; addName = ''; addIcon = null; resetIconPicker();
        if (addDestination !== PANEL) setFolderOpen(addDestination, true); render(); }
    }, 'fw-primary', !candidate));
    content.appendChild(form);
  }
  function renderEdit() {
    const member = members(edit?.location).find(m => m.key === edit?.key);
    if (!member) { page = 'home'; edit = null; renderHome(); return; }
    const candidate = launchables().get(member.key);
    content.appendChild(append(node('div', null, 'fw-preview'),
      iconFrame(member.label, memberIcon(member, candidate)), node('span', member.label)));
    const input = field('Display name', editName, 'edit-member:' + edit.location + ':' + edit.key);
    input.addEventListener('input', () => { editName = input.value; });
    append(content, append(node('label', 'Display name', 'fw-form'), fieldRow(input,
      saveButton('Save name', async () => {
        const result = await request('rename_member', {folder_id:edit.location,key:edit.key,name:editName.trim()});
        if (result) { page = 'home'; edit = null; render(); }
      }),
      trashButton('Remove ' + member.label + ' from FrameWork', async () => {
        const result = await request('remove_member', {folder_id:edit.location,key:edit.key});
        if (result) { page = 'home'; edit = null; selected = null; render(); }
      }))));
    const setIcon = async path => {
      const result = await request('set_member_icon', {folder_id:edit.location,key:edit.key,path});
      if (result) { iconPicker.open = false; render(); }
    };
    content.appendChild(iconChooser(!!member.icon, entry => setIcon(entry.path), () => setIcon('')));
  }
  function renderFolderEdit() {
    const folder = folders().find(f => f.id === folderEditId);
    if (!folder) { page = 'home'; renderHome(); return; }
    const form = node('div', null, 'fw-form');
    const name = field('Folder name', folderEditName, 'edit-folder:' + folder.id); name.maxLength = 42;
    name.addEventListener('input', () => { folderEditName = name.value; });
    append(form, append(node('label', 'Folder name'), fieldRow(name,
      saveButton('Save name', async () => {
        const result = await request('rename_folder', {folder_id:folder.id,name:folderEditName.trim()});
        if (result) { folderEditId = ''; folderEditName = ''; page = 'home'; render(); }
      }),
      trashButton('Remove folder ' + folder.name, () => askRemoveFolder(folder.id)))));
    content.appendChild(form);
  }
