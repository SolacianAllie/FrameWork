  // Dialogs cover the panel body, not the whole page: on the headset the page can be wider or
  // taller than the part of it the panel shows (a Command Bar across the window, or its rows above).
  function showDialog(backdrop) {
    const body = /\bfw-body\b/.test(content?.parentNode?.className || '') ? content.parentNode : panel;
    body.appendChild(backdrop);
  }
  // A theme card's face: its name, an Edited mark on a changed built-in theme, its three main
  // colours and, set apart, the passthrough tint it gives the room.
  function themeCardFace(card, theme) {
    const name = append(node('span', null, 'fw-theme-name'), node('strong', theme.name));
    if (theme.edited) {
      const mark = svgNode('svg', {viewBox:'0 0 64 64',class:'fw-theme-edited',role:'img','aria-label':'Edited'});
      mark.appendChild(svgNode('title')).textContent = 'Edited: Reset to Default restores it';
      mark.appendChild(svgNode('path', {d:'M18 46l3-11 19-19 8 8-19 19z M37 19l8 8',fill:'none',stroke:'currentColor',
        'stroke-width':'5','stroke-linecap':'round','stroke-linejoin':'round'}));
      name.appendChild(mark);
    }
    card.appendChild(name);
    const swatches = node('span', null, 'fw-theme-swatches');
    for (const key of ['surface', 'blue', 'accent', 'passthrough']) {
      const swatch = node('span', null, 'fw-theme-swatch' + (key === 'passthrough' ? ' fw-theme-tint' : ''));
      swatch.style.backgroundColor = theme.colors?.[key] || THEME_DEFAULTS[key];
      if (key === 'passthrough') swatch.title = 'Passthrough tint';
      swatches.appendChild(swatch);
    }
    card.appendChild(swatches);
  }
  function themeDraftOf(theme) {
    return {id:theme.id, name:theme.name, builtin:!!theme.builtin, colors:{...THEME_DEFAULTS, ...theme.colors}};
  }
  function newThemeDraft() {
    const base = (snapshot?.themes || []).find(item => item.id === currentTheme());
    return {id:null, name:'My theme', builtin:false, colors:{...THEME_DEFAULTS, ...base?.colors}};
  }
  function openThemeEditor(id, key = '') {
    const theme = (snapshot?.themes || []).find(item => item.id === id);
    themeModalOpen = true; themeModalScroll = 0; themeDeleteConfirm = ''; themeResetConfirm = '';
    themeDraft = id === null ? newThemeDraft() : theme ? themeDraftOf(theme) : null; themeColorKey = theme ? key : '';
    render();
  }
  function renderThemeModal() {
    const backdrop = node('div', null, 'fw-confirm-backdrop');
    const dialog = node('div', null, 'fw-confirm fw-theme-dialog');
    dialog.setAttribute('role', 'dialog'); dialog.setAttribute('aria-modal', 'true');
    dialog.setAttribute('aria-label', 'Edit Themes');
    dialog.addEventListener('scroll', () => { themeModalScroll = dialog.scrollTop; });
    const closeThemes = () => {
      themeModalOpen = false; themeDraft = null; themeColorKey = ''; themeDeleteConfirm = ''; themeResetConfirm = '';
      render();
    };
    dialog.appendChild(dialogHead('Edit Themes', closeThemes, 'Close Edit Themes'));
    dialog.appendChild(node('p', 'Choose a theme to change its colors, or make a new one from the previewed colors.', 'fw-muted'));
    if (error) dialog.appendChild(node('p', error, 'fw-error'));
    const themes = snapshot.themes || [];
    const list = node('div', null, 'fw-theme-grid');
    for (const theme of themes) {
      const pick = action(null, () => {
        themeDraft = themeDraftOf(theme); themeColorKey = ''; themeDeleteConfirm = ''; themeResetConfirm = ''; render();
      }, 'fw-theme-card fw-theme-pick');
      pick.setAttribute('aria-label', 'Edit ' + theme.name + (theme.edited ? ' (edited)' : ''));
      pick.setAttribute('aria-pressed', String(themeDraft?.id === theme.id));
      themeCardFace(pick, theme);
      list.appendChild(pick);
    }
    // "New theme" is the last card in the grid rather than a row of its own.
    const custom = themes.filter(theme => theme.builtin === false).length;
    const create = action('+ New theme', () => {
      themeDraft = newThemeDraft();
      themeColorKey = ''; themeDeleteConfirm = ''; themeResetConfirm = ''; render();
    }, 'fw-theme-card fw-theme-new', custom >= 20);
    create.setAttribute('aria-label', 'New theme');
    create.setAttribute('aria-pressed', String(!!themeDraft && !themeDraft.id));
    list.appendChild(create);
    dialog.appendChild(list);
    if (themeDraft) {
      const saved = themes.find(theme => theme.id === themeDraft.id);
      const name = field('Theme name', themeDraft.name, 'theme-name');
      name.maxLength = 40;
      name.disabled = themeDraft.builtin;
      name.addEventListener('input', () => {
        themeDraft.name = name.value;
        if (themeSave) themeSave.disabled = !name.value.trim();
      });
      let themeSave = null;
      dialog.appendChild(append(node('label', 'Name', 'fw-form'), name));
      if (themeDraft.builtin) dialog.appendChild(node('p', saved?.edited ?
        'Built-in theme, edited. Reset to Default brings back its own colors.' :
        'Built-in theme. Your changes are kept apart, and Reset to Default undoes them.', 'fw-muted'));
      const colorSections = [
        ['FrameWork & SteamVR', ['accent', 'blue', 'surface', 'surface-raised', 'control-hover', 'selected', 'inactive']],
        ['FrameWork controls', ['accent-soft', 'control', 'border', 'focus', 'scroll-thumb', 'text']],
        ['Keyboard', Object.keys(KEYBOARD_COLORS).map(role => 'keyboard-' + role)],
        ['Room View', ['passthrough']]
      ];
      const gridSwatches = {};
      let pickerSection;
      const colorLabel = key => THEME_LABELS[key] || KEYBOARD_COLORS[key.slice('keyboard-'.length)][0];
      const draftColor = key => key.startsWith('keyboard-')
        ? keyboardColor({}, key.slice('keyboard-'.length), themeDraft.colors) : themeDraft.colors[key];
      for (const [title, keys] of colorSections) {
        const section = node('section');
        section.setAttribute('aria-label', title);
        section.appendChild(node('h3', title, 'fw-section'));
        if (title === 'Keyboard' && Object.keys(keyboardSettings().colors).length) {
          section.appendChild(node('p', 'Custom colors on the Keyboard tab override their matching theme colors.', 'fw-muted'));
        }
        const grid = node('div', null, 'fw-theme-colors');
        for (const key of keys) {
          const label = colorLabel(key);
          const color = action(null, () => { themeColorKey = themeColorKey === key ? '' : key; render(); }, 'fw-theme-color');
          color.setAttribute('aria-label', 'Pick ' + (title === 'Keyboard' ? 'keyboard ' + label.toLowerCase() : label) + ' color');
          color.setAttribute('aria-pressed', String(themeColorKey === key));
          const swatch = gridSwatches[key] = node('span', null, 'fw-theme-swatch');
          swatch.style.backgroundColor = draftColor(key);
          grid.appendChild(append(color, swatch, node('span', key === 'passthrough' ? 'Passthrough tint' : label)));
        }
        if (keys.includes(themeColorKey)) pickerSection = section;
        dialog.appendChild(append(section, grid));
      }
      if (pickerSection) {
        // The passthrough tint is a hue alone: SteamVR keeps no saturation or brightness for it.
        const key = themeColorKey, hueOnly = key === 'passthrough';
        const picker = node('div', null, 'fw-color-picker');
        const sample = node('span', null, 'fw-theme-swatch');
        const current = draftColor(key);
        sample.style.backgroundColor = current;
        picker.appendChild(append(node('div', null, 'fw-picker-head'),
          append(node('strong', hueOnly ? 'Passthrough tint' : colorLabel(key) + ' color'), sample),
          action('Done', () => { themeColorKey = ''; render(); })));
        if (key.startsWith('keyboard-') && themeDraft.colors[key]) {
          const role = key.slice('keyboard-'.length);
          const linked = KEYBOARD_FOLLOWS[role] ? KEYBOARD_COLORS[KEYBOARD_FOLLOWS[role]][0] : THEME_LABELS[KEYBOARD_COLORS[role][1]];
          picker.appendChild(action('Follow ' + linked, () => { delete themeDraft.colors[key]; render(); }));
        }
        if (hueOnly) picker.appendChild(node('p', 'The room view takes the hue alone.', 'fw-muted'));
        const presetGrid = node('div', null, 'fw-color-presets');
        const presets = hueOnly ? Array.from({length:12}, (_, index) => hslToHex(index * 30, 100, 50)) :
          ['#ffffff','#d4dbe2','#8a99a8','#303946',
           ...Array.from({length:12},(_,index)=>[30,58].map(light=>hslToHex(index*30,85,light))).flat()];
        for (const preset of presets) {
          // Presets keep the picker open so the sliders can fine-tune the choice.
          const choice = action(null, () => { themeDraft.colors[key] = preset; render(); }, 'fw-color-choice');
          choice.style.backgroundColor = preset;
          choice.setAttribute('aria-label', 'Choose color ' + preset);
          choice.setAttribute('aria-pressed', String(current === preset));
          presetGrid.appendChild(choice);
        }
        picker.appendChild(presetGrid);
        const values = hueOnly ? [hexToHsl(current)[0], 100, 50] : hexToHsl(current);
        const sliders = node('div', null, 'fw-color-sliders');
        const ranges = [[0,'Hue',360],[1,'Intensity',100],[2,'Brightness',100]];
        for (const [index,label,max] of hueOnly ? ranges.slice(0, 1) : ranges) {
          const range = node('input'); range.type = 'range'; range.min = 0; range.max = max;
          range.value = values[index]; range.setAttribute('aria-label', label);
          range.addEventListener('pointerdown', holdRender);
          range.addEventListener('input', () => {
            values[index] = Number(range.value);
            const next = hslToHex(...values);
            themeDraft.colors[key] = next;
            sample.style.backgroundColor = next;
            for (const [role, swatch] of Object.entries(gridSwatches)) swatch.style.backgroundColor = draftColor(role);
            applyTheme();
          });
          range.addEventListener('change', releaseRender);
          sliders.appendChild(append(node('label', null), node('span', label), range));
        }
        picker.appendChild(sliders);
        pickerSection.appendChild(picker);
      }
      const deleting = !!themeDraft.id && themeDeleteConfirm === themeDraft.id;
      const resetting = !!saved?.edited && themeResetConfirm === saved.id;
      const remove = themeDraft.builtin ?
        (saved?.edited ? action(resetting ? 'Confirm Reset' : 'Reset to Default', async () => {
          if (!resetting) { themeResetConfirm = saved.id; render(); return; }
          themeResetConfirm = '';
          const reply = await request('reset_theme', {id:saved.id});
          if (!reply) return;
          const fresh = (reply.themes || []).find(theme => theme.id === saved.id);
          if (fresh) themeDraft = themeDraftOf(fresh);
          themeColorKey = ''; render(); refreshAppearance();
        }, resetting ? 'fw-danger' : '') : null) :
        trashButton('Delete theme', async () => {
          if (!deleting) { themeDeleteConfirm = themeDraft.id; render(); return; }
          const id = themeDraft.id;
          const deleted = await request('delete_theme', {id});
          if (!deleted) return;
          themeDraft = null; themeColorKey = ''; themeModalOpen = false;
          themeDeleteConfirm = ''; render(); refreshAppearance();
        }, !themeDraft.id, deleting);
      dialog.appendChild(append(line(themeSave = saveButton('Save theme', async () => {
        const draft = themeDraft;
        const reply = await request('save_theme', {id:draft.id,name:draft.name.trim(),colors:draft.colors});
        if (!reply) return;
        themeDraft = null; themeColorKey = ''; themeModalOpen = false; themeResetConfirm = ''; render();
        refreshAppearance();
      }, !themeDraft.name.trim())), ...[remove].filter(Boolean)));
    }
    showDialog(append(backdrop, dialog));
    dialog.scrollTop = themeModalScroll;
  }
  function renderMoviePreview(movie) {
    const backdrop = node('div', null, 'fw-confirm-backdrop');
    const dialog = node('div', null, 'fw-confirm fw-video-dialog');
    dialog.setAttribute('role', 'dialog'); dialog.setAttribute('aria-modal', 'true');
    dialog.setAttribute('aria-label', 'Preview ' + movie.name);
    dialog.appendChild(dialogHead(movie.name, () => { moviePreviewId = ''; render(); }, 'Close preview'));
    // Re-attaching the same element in this task keeps playback going through a re-render.
    const fresh = previewVideo?.id !== movie.id;
    if (fresh) {
      const video = node('video'); video.controls = true; video.autoplay = true;
      video.playsInline = true; video.preload = 'metadata';
      const message = node('p', '', 'fw-error');
      const details = node('p', '', 'fw-muted');
      if (window.frameworkPreview) {
        message.textContent = 'Preparing preview…';
        window.frameworkPreview(movie, (url, failure) => {
          if (previewVideo?.id !== movie.id) return;
          if (failure) { message.textContent = failure; return; }
          message.textContent = '';
          video.src = url;
          video.play?.()?.catch?.(() => { message.textContent = 'Press play to preview this video.'; });
        });
      } else {
        video.src = window.frameworkPanel ? movie.file_url : movie.steam_url;
      }
      video.addEventListener('loadedmetadata', () => {
        if (!video.videoWidth || !video.videoHeight) return;
        const ratio = video.videoWidth / video.videoHeight;
        details.textContent = `${video.videoWidth} × ${video.videoHeight}` +
          (ratio < 1.65 || ratio > 1.9 ? ' · Steam may crop this on the startup screen. 16:9 is recommended.' : ' · Fits the startup screen.');
      });
      video.addEventListener('error', () => { message.textContent = 'This video could not play here.'; });
      previewVideo = {id:movie.id, video, message, details};
    }
    const {video, message, details} = previewVideo;
    append(dialog, video, details, message);
    showDialog(append(backdrop, dialog));
    if (fresh && !window.frameworkPreview) video.play?.()?.catch?.(() => { message.textContent = 'Press play to preview this video.'; });
  }
  async function useMovie(movie, preview) {
    if (movie?.source === 'Folder') {
      movieBusy = 'import'; render();
      const reply = await call('import_startup_movie', {path:movie.path}, 30000);
      movieBusy = '';
      if (!reply.ok) { setError(reply.error || 'Video import failed'); return; }
      customizationStatus = reply.value;
      movie = reply.value.movies?.find(item => item.filename === reply.value.imported_movie);
      if (!movie) { setError('The imported video is unavailable'); return; }
      movieChoice = movie.id;
    }
    if (preview) await previewMovie(movie);
    else await setStartupMovie(movie?.id || 'default');
  }
  async function previewMovie(movie) {
    if (movie.source === 'Owned' && !movie.downloaded) {
      movieBusy = 'download'; render();
      const reply = await call('download_startup_movie', {id:movie.id}, 200000);
      movieBusy = '';
      if (!reply.ok) { setError(reply.error || 'Could not download video'); return; }
      customizationStatus = reply.value;
    }
    error = ''; moviePreviewId = movie.id; render();
  }
  async function setStartupMovie(id) {
    movieBusy = 'set'; render();
    const reply = await call('select_startup_movie', {id}, 20000);
    movieBusy = '';
    if (!reply.ok) { setError(reply.error || 'Could not set startup video'); return; }
    error = ''; customizationStatus = reply.value; movieChoice = id; render();
  }
  async function removeStartupMovie(movie) {
    if (movieRemoveConfirm !== movie.id) { movieRemoveConfirm = movie.id; render(); return; }
    movieBusy = 'remove'; render();
    const reply = await call('remove_startup_movie', {id:movie.id}, 20000);
    movieBusy = ''; movieRemoveConfirm = '';
    if (!reply.ok) { setError(reply.error || 'Could not remove video'); return; }
    error = ''; customizationStatus = reply.value;
    if (movie.source === 'Custom') movieChoice = 'default';
    render();
  }
  let splashRefreshing = false;
  async function refreshSplash() {
    if (splashRefreshing) return;
    splashRefreshing = true;
    const previous = splashStatus;
    const reply = await call('splash_status');
    splashRefreshing = false;
    if (splashStatus !== previous) return;
    if (!reply.ok && previous && !previous.error) return;
    const status = reply.ok ? reply.value : {error:reply.error || 'Could not read splash images'};
    const changed = JSON.stringify(status) !== JSON.stringify(splashStatus);
    splashStatus = status;
    if (reply.ok) for (const [slot] of SPLASH_SLOTS) {
      const pick = splashPick[slot];
      if (pick && pick !== '@stock' && pick !== '@other' && !status.images?.some(image => image.path === pick))
        splashPick[slot] = null;
    }
    if (changed && startupShown()) renderSoon();
  }
  const SPLASH_SLOTS = [['logo', 'Logo'], ['background', 'Background']];
  // What a slot shows now: an image from the folder, '@stock', or '@other' (a custom image
  // that did not come from this folder).
  function splashCurrent(slot) {
    const info = splashStatus?.slots?.[slot] || {};
    const match = info.source && (splashStatus.images || []).find(item => item.path.split('/').pop() === info.source);
    return match ? match.path : info.installed ? '@other' : '@stock';
  }
  function splashChosen(slot) { return splashPick[slot] ?? splashCurrent(slot); }
  // Saves both pickers: sets the chosen images and returns a slot to stock where Stock is chosen.
  async function saveSplash() {
    splashBusy = true; splashOpen = ''; render();
    let failure = '';
    for (const [slot] of SPLASH_SLOTS) {
      const chosen = splashChosen(slot), current = splashCurrent(slot);
      if (chosen === current || chosen === '@other') continue;
      const reply = chosen === '@stock'
        ? (splashStatus.slots?.[slot]?.managed ? await call('restore_splash_image', {slot}, 20000) : {ok:true, value:splashStatus})
        : await call('set_splash_image', {slot, path:chosen}, 20000);
      if (!reply.ok) { failure = reply.error || 'Could not update the splash image'; break; }
      splashStatus = reply.value;
    }
    splashBusy = false;
    if (failure) { setError(failure); return; }
    error = ''; splashPick = {logo:null, background:null}; render();
  }
  // Returns both slots to the stock images.
  async function removeSplash() {
    if (!splashRemoveConfirm) { splashRemoveConfirm = true; render(); return; }
    splashRemoveConfirm = false; splashBusy = true; render();
    let failure = '';
    for (const [slot] of SPLASH_SLOTS) {
      if (!splashStatus.slots?.[slot]?.managed) continue;
      const reply = await call('restore_splash_image', {slot}, 20000);
      if (!reply.ok) { failure = reply.error || 'Could not restore the stock image'; break; }
      splashStatus = reply.value;
    }
    splashBusy = false;
    if (failure) { setError(failure); return; }
    error = ''; splashPick = {logo:null, background:null}; render();
  }
  // A setting whose value is picked from a list that opens under its row.
  function dropdownSetting(label, aria, shown, open, toggle, fill, leading = null) {
    const button = action(null, toggle, 'fw-movie-toggle fw-dropdown');
    append(button, node('span', shown, 'fw-picker-name'), chevron(open));
    button.setAttribute('aria-label', aria); button.setAttribute('aria-expanded', String(open));
    setting(label, leading ? [leading, button] : button, '', {cls:'fw-dropdown-row'});
    if (open) {
      const options = node('div', null, 'fw-movie-options'); options.setAttribute('role', 'listbox');
      fill(options);
      block(options);
    }
    return button;
  }
  function renderSplash() {
    if (!splashStatus) { block(node('p', 'Finding splash images…', 'fw-muted')); return; }
    if (splashStatus.error) { block(node('p', splashStatus.error, 'fw-error')); return; }
    const images = splashStatus.images || [];
    const nameOf = value => value === '@stock' ? 'Stock' : value === '@other' ? 'Custom image (not in the folder)' :
      images.find(item => item.path === value)?.name || 'Stock';
    for (const [slot, label] of SPLASH_SLOTS) {
      const chosen = splashChosen(slot), current = splashCurrent(slot), open = splashOpen === slot;
      dropdownSetting(label, label + ' image picker', nameOf(chosen) + (chosen !== current ? ' (not saved)' : ''), open,
        () => { splashOpen = open ? '' : slot; render(); }, options => {
          const option = (value, text) => {
            const choice = action(text + (value === current ? ' · current' : ''), () => {
              splashPick[slot] = value === current ? null : value; splashOpen = ''; splashRemoveConfirm = false; render();
            });
            choice.setAttribute('role', 'option'); choice.setAttribute('aria-selected', String(value === chosen));
            options.appendChild(choice);
          };
          option('@stock', 'Stock');
          if (current === '@other') option('@other', 'Custom image (not in the folder)');
          for (const item of images) option(item.path, item.name);
        });
    }
    const pending = SPLASH_SLOTS.some(([slot]) => splashPick[slot] !== null && splashChosen(slot) !== splashCurrent(slot));
    const managed = SPLASH_SLOTS.some(([slot]) => splashStatus.slots?.[slot]?.managed);
    const previewButton = eyeButton(splashPreview ? 'Hide splash screen preview' : 'Preview splash screen',
      () => { splashPreview = !splashPreview; render(); }, splashBusy);
    previewButton.setAttribute('aria-pressed', String(splashPreview));
    actions(node('span', null, 'fw-spacer'), previewButton,
      saveButton('Save splash screen', saveSplash, splashBusy || !pending),
      trashButton('Remove custom splash images', removeSplash, splashBusy || !managed, splashRemoveConfirm));
    // The preview sits in the section, under the pickers and buttons, as wide as the section.
    if (splashPreview) { const outer = content; content = block(); try { renderSplashPreview(); } finally { content = outer; } }
    block(node('p', (images.length ? '' : `No 2048 × 2048 PNG images in ${splashStatus.folder}. `) +
      'Shows before the startup video, from the next boot or the one after.', 'fw-muted'));
  }
  // Where a splash image can be shown: in the headset its own file; on the PC a copy fetched
  // from the Frame (keyed by path, size and time, so a changed file is fetched again).
  const splashPreviews = new Map();
  function splashPreviewSource(item) {
    if (!window.FrameWorkDesktop) return {url:item.file_url || '', error:item.file_url ? '' : 'Not available'};
    if (!window.frameworkSplashPreview) return {url:'', error:'This PC cannot show Frame images'};
    const key = [item.path, item.bytes, item.modified].join('|');
    let entry = splashPreviews.get(key);
    if (!entry) {
      entry = {url:'', error:'', pending:true};
      splashPreviews.set(key, entry);
      window.frameworkSplashPreview(item, (url, failure) => {
        entry.pending = false; entry.url = url || ''; entry.error = url ? '' : failure || 'Could not copy the image';
        if (visible && page === 'customization' && splashPreview) render();
      });
    }
    return entry;
  }
  function renderSplashPreview() {
    const stage = node('div', null, 'fw-splash-stage');
    stage.setAttribute('role', 'img'); stage.setAttribute('aria-label', 'Splash screen preview');
    const notes = [];
    for (const [slot, label] of [['background', 'Background'], ['logo', 'Logo']]) {
      const chosen = splashChosen(slot);
      const item = (splashStatus?.images || []).find(entry => entry.path === chosen);
      if (!item) {
        notes.push(`${label}: ${chosen === '@other' ? 'the installed custom image' : 'the stock image'} (not shown here)`);
        continue;
      }
      const source = splashPreviewSource(item);
      if (source.url) {
        const img = node('img'); img.src = source.url; img.alt = label + ': ' + item.name;
        // Say so rather than leave a blank where the image should be.
        img.addEventListener('error', () => { img.replaceWith(node('p', `${label} could not be shown.`, 'fw-error fw-splash-note')); });
        stage.appendChild(img);
      } else if (source.pending) notes.push(`${label}: preparing preview…`);
      else notes.push(`${label}: ${source.error}`);
    }
    content.appendChild(stage);
    for (const note of notes) content.appendChild(node('p', note, 'fw-muted'));
  }
  function currentMovieLabel(status) {
    const selection = status.selection;
    if (!status.selection_available || !selection) return '';
    if (selection.shuffle) return 'Steam is shuffling startup videos';
    if (selection.id !== '0')
      return status.movies?.find(movie => movie.item_id === selection.id)?.name || 'A Steam Points Shop video';
    if (selection.path) return status.movies?.find(movie => movie.steam_url === selection.path)?.name || 'Custom video';
    return 'Steam default';
  }
  async function applyThemeChoice(id) {
    if (applyingTheme || id === currentTheme()) return;
    applyingTheme = id;
    themeResetConfirm = '';
    render();
    const saved = await request('set_theme', {theme:id});
    applyingTheme = '';
    render();
    if (saved) refreshAppearance();
  }
  function renderThemes() {
    const systemWide = snapshot.config.modules.customization?.system_wide === true;
    const selected = applyingTheme || currentTheme();
    const themes = snapshot.themes || [];
    group('Themes', () => {
      const cards = node('div', null, 'fw-theme-grid');
      for (const theme of themes) {
        const pick = action(null, () => applyThemeChoice(theme.id), 'fw-theme-card', !!applyingTheme);
        pick.setAttribute('aria-pressed', String(theme.id === selected));
        pick.setAttribute('aria-label', 'Apply ' + theme.name + ' theme');
        themeCardFace(pick, theme);
        if (theme.id === currentTheme()) pick.appendChild(node('span', 'In use', 'fw-theme-current'));
        cards.appendChild(pick);
      }
      block(cards);
      const shown = themes.find(theme => theme.id === selected);
      const resetting = !!shown?.edited && themeResetConfirm === shown.id;
      const add = iconAction('add', 'Add theme', () => openThemeEditor(null));
      add.disabled = !!applyingTheme || themes.filter(theme => theme.builtin === false).length >= 20;
      const edit = iconAction('edit', 'Edit selected theme', () => openThemeEditor(selected));
      edit.disabled = !shown || !!applyingTheme;
      actions(shown?.edited ? action(resetting ? 'Confirm Reset' : 'Reset to Default', async () => {
          if (!resetting) { themeResetConfirm = shown.id; render(); return; }
          themeResetConfirm = '';
          if (await request('reset_theme', {id:shown.id})) refreshAppearance();
        }, resetting ? 'fw-danger' : '') : null,
        node('span', null, 'fw-spacer'), add, edit);
    });
    group('', () => {
      switchSetting('Apply System-Wide', systemWide, async enabled => {
        await request('set_system_theme', {enabled});
      }, {hint:"Use the theme in Steam's own menus too."});
    });
  }
  function renderStartupVideos() {
    if (customizationStatus?.error) { block(node('p', customizationStatus.error, 'fw-error')); return; }
    if (!customizationStatus) { block(node('p', 'Finding local videos…', 'fw-muted')); return; }
    const status = customizationStatus;
    const movies = status.movies || [];
    const folderMovies = (status.importable || []).map(item => ({...item, id:'folder:' + item.path, source:'Folder', selectable:true}));
    const current = currentMovieLabel(status);
    setting('Playing at Startup', node('span', current || 'Unknown', 'fw-set-value'),
      current ? '' : status.selection_error || 'Steam startup settings are unavailable.');
    const chosen = [...movies, ...folderMovies].find(movie => movie.id === movieChoice);
    dropdownSetting('Video', 'Startup video picker', chosen?.name || 'Steam default', movieDropdownOpen,
      () => { movieDropdownOpen = !movieDropdownOpen; render(); }, options => {
        const option = item => {
          const isCurrent = item.id === 'default' ? current === 'Steam default' :
            item.source === 'Owned' ? item.item_id === status.selection?.id :
            !!item.steam_url && item.steam_url === status.selection?.path && status.selection?.id === '0';
          const choice = action(item.name + (isCurrent ? ' · current' :
            item.source === 'Owned' && !item.downloaded ? ' · download' : ''),
            () => { movieChoice = item.id; movieDropdownOpen = false; movieRemoveConfirm = ''; render(); });
          choice.setAttribute('role', 'option');
          choice.setAttribute('aria-selected', String(movieChoice === item.id));
          options.appendChild(choice);
        };
        option({id:'default', name:'Steam default'});
        movies.filter(movie => movie.source === 'Custom').forEach(option);
        if (folderMovies.length) {
          options.appendChild(node('div', 'Videos in Folder', 'fw-movie-group'));
          folderMovies.forEach(option);
        }
        const owned = movies.filter(movie => movie.source === 'Owned');
        if (owned.length) {
          options.appendChild(node('div', 'Owned on Steam', 'fw-movie-group'));
          owned.forEach(option);
        }
        const builtIn = movies.filter(movie => !movie.selectable);
        if (builtIn.length) {
          options.appendChild(node('div', 'Steam clips · preview only', 'fw-movie-group'));
          builtIn.forEach(option);
        }
      });
    const owned = chosen?.source === 'Owned';
    const selection = status.selection || {};
    const inUse = chosen?.source !== 'Folder' && !selection.shuffle && (owned ? selection.id === chosen.item_id :
      selection.id === '0' && selection.path === (chosen?.steam_url || ''));
    const removable = !!chosen?.managed || owned && chosen.downloaded;
    const removing = removable && movieRemoveConfirm === chosen.id;
    const busy = !!movieBusy;
    actions(node('span', null, 'fw-spacer'),
      eyeButton(movieBusy === 'download' ? 'Downloading…' : owned && !chosen.downloaded ? 'Download and preview' : 'Preview video',
        () => useMovie(chosen, true), !chosen || busy),
      saveButton('Use this video at startup', () => useMovie(chosen, false),
        busy || !status.selection_available || (!!chosen && (!chosen.selectable || owned && !chosen.downloaded)) || inUse),
      removable ? trashButton(owned ? 'Remove download' : 'Remove video', async () => {
        await removeStartupMovie(chosen);
      }, busy, removing) : null);
    block(status.folder_error ? node('p', status.folder_error, 'fw-error') : null,
      status.owned_error ? node('p', status.owned_error, 'fw-muted') : null,
      movieBusy === 'download' ? node('p', 'Downloading from Steam…', 'fw-muted') : null,
      owned ? node('p', chosen.downloaded ? 'Downloaded from your Steam Points Shop items.' :
        'Owned on Steam. Preview downloads it; then save it for startup.', 'fw-muted') : null,
      node('p', 'Steam plays the saved video on its next start. 16:9 (1920 × 1080) fills the screen.', 'fw-muted'));
  }
  // Steam's headset keyboard in FrameWork's style and colours (framework/keyboard_theme.py). Each
  // colour follows the theme colour beside it until one is chosen; the key pointed at and the key
  // being pressed follow the keyboard's Highlight (KEYBOARD_FOLLOWS).
  const KEYBOARD_COLORS = {background:['Background','surface'], key:['Keys','surface-raised'], label:['Labels','text'],
    special:['Special keys','control'], highlight:['Highlight','accent'], active:['Toggled keys','selected'],
    hover:['Pointed-at key','accent'], pressed:['Pressed key','accent']};
  const KEYBOARD_FOLLOWS = {hover:'highlight', pressed:'highlight'};
  const KEYBOARD_STYLES = [['glow','Glow'],['flat','Flat'],['outline','Outline'],['raised','Raised']];
  function keyboardSettings() {
    const saved = snapshot.config.modules.customization?.keyboard || {};
    return {enabled:false, style:'glow', roundness:6, key_opacity:100, background_opacity:92, takeover:false, layout:'75', bracer_layout:'', size:100,
      ...saved, colors:{...(saved.colors || {})}};
  }
  function keyboardColor(overrides, role, theme) {
    const chosen = overrides[role] || theme['keyboard-' + role];
    if (chosen) return chosen;
    if (KEYBOARD_FOLLOWS[role]) return keyboardColor(overrides, KEYBOARD_FOLLOWS[role], theme);
    const source = KEYBOARD_COLORS[role][1];
    return theme[source] || THEME_DEFAULTS[source];
  }
  function activeKeyboardColor(keyboard, role) {
    const theme = snapshot.themes?.find(item => item.id === currentTheme())?.colors || {};
    return keyboardColor(keyboard.colors, role, theme);
  }
  // The preview's look, worked out as keyboard_theme.js does for Steam's keyboard.
  function keyboardLook(keyboard) {
    const color = role => activeKeyboardColor(keyboard, role);
    const rgba = (hex, alpha) => `rgba(${[1,3,5].map(i => parseInt(hex.slice(i, i + 2), 16)).join(',')},${alpha})`;
    const lum = hex => { const [r,g,b] = [1,3,5].map(i => parseInt(hex.slice(i, i + 2), 16) / 255); return .2126 * r + .7152 * g + .0722 * b; };
    const hi = color('highlight'), label = color('label'), hover = color('hover'), pressed = color('pressed');
    const alpha = keyboard.key_opacity / 100 * (keyboard.style === 'outline' ? .3 : 1);
    const rest = {glow:`0 0 0 1px ${rgba(hi,.35)}, inset 0 0 6px ${rgba(hi,.18)}`, flat:'none',
      outline:`inset 0 0 0 1.5px ${rgba(label,.45)}`, raised:'inset 0 1px 0 rgba(255,255,255,.14), 0 2px 0 rgba(0,0,0,.5)'}[keyboard.style];
    const lit = c => ({glow:`0 0 10px ${rgba(c,.85)}, inset 0 0 8px ${rgba(c,.5)}`, flat:`inset 0 0 0 2px ${c}`,
      outline:`inset 0 0 0 2px ${c}, 0 0 8px ${rgba(c,.5)}`, raised:`inset 0 0 0 2px ${c}, 0 2px 0 rgba(0,0,0,.5)`}[keyboard.style]);
    const on = c => lum(c) > .55 ? '#000' : '#fff';
    return {'--kb-bg':rgba(color('background'), keyboard.background_opacity / 100), '--kb-key':rgba(color('key'), alpha),
      '--kb-special':rgba(color('special'), alpha), '--kb-active':rgba(color('active'), Math.max(alpha, .85)),
      '--kb-label':label, '--kb-hi':hover, '--kb-on-hi':on(hover), '--kb-pressed':pressed, '--kb-on-pressed':on(pressed),
      '--kb-radius':keyboard.roundness + 'px', '--kb-shadow':rest, '--kb-shadow-hi':lit(hover), '--kb-shadow-pressed':lit(pressed)};
  }
  function keyboardPreview(keyboard) {
    const preview = node('div', null, 'fw-kb-preview');
    preview.setAttribute('role', 'img');
    preview.setAttribute('aria-label', 'Keyboard preview');
    const rows = [[...'QWERTYUIOP'], [...'ASDFGHJKL'], [['Shift','active'], ...'ZXCVBNM', ['⌫','special']], [['Space','space']]];
    for (const row of rows) {
      const line = node('div', null, 'fw-kb-row');
      for (const key of row) {
        // F is pointed at, J pressed.
        const [text, kind] = Array.isArray(key) ? key : [key, key === 'F' ? 'focus' : key === 'J' ? 'pressed' : ''];
        line.appendChild(node('span', text, 'fw-kb-key' + (kind ? ' fw-kb-' + kind : '')));
      }
      preview.appendChild(line);
    }
    for (const [name, value] of Object.entries(keyboardLook(keyboard))) preview.style.setProperty(name, value);
    return preview;
  }
  // The FrameWork Keyboard's chosen layout (modules/customization/keyboard_layouts.json), drawn as
  // framework_keyboard.js draws it in the headset: keys placed in key units, in the keyboard's look.
  function layoutPreview(keyboard) {
    const catalog = snapshot.keyboard_layouts, layout = catalog?.layouts?.[keyboard.layout];
    if (!layout) return keyboardPreview(keyboard);
    const preview = node('div', null, 'fw-kb-preview'), grid = preview.appendChild(node('div', null, 'fw-kbl-grid'));
    preview.setAttribute('role', 'img');
    preview.setAttribute('aria-label', (catalog.names[keyboard.layout] || keyboard.layout) + ' keyboard preview');
    const placed = [];
    let y = 0, widest = 0;
    for (const row of layout.rows) {
      let x = 0;
      for (const item of Array.isArray(row) ? row : row.keys) {
        if (item && !Array.isArray(item) && typeof item === 'object') { x += item.gap; continue; }
        const [id, w = 1, h = 1] = Array.isArray(item) ? item : [item];
        placed.push([id, x, y, w, h]);
        x += w;
      }
      widest = Math.max(widest, x);
      y += 1 + (Array.isArray(row) ? 0 : row.gap_after || 0);
    }
    grid.style.aspectRatio = `${widest} / ${y}`;
    grid.style.setProperty('--kbl-units', widest);
    for (const [id, x, top, w, h] of placed) {
      const single = [...id].length === 1;
      const text = single ? id.toUpperCase() : catalog.labels[id] ?? id;
      // F is pointed at, J pressed (as on the simple preview).
      const kind = id === 'f' ? ' fw-kb-focus' : id === 'j' ? ' fw-kb-pressed' : single || /^KP_\d|^KP_Decimal$/.test(id) || id === 'Space' ? '' : ' fw-kb-special';
      const key = node('span', text, 'fw-kb-key fw-kbl-key' + kind);
      const gap = .08;
      Object.assign(key.style, {left:(x + gap / 2) / widest * 100 + '%', top:(top + gap / 2) / y * 100 + '%',
        width:(w - gap) / widest * 100 + '%', height:(h - gap) / y * 100 + '%'});
      if (text.length > 4) key.classList.add('fw-kbl-long');
      grid.appendChild(key);
    }
    for (const [name, value] of Object.entries(keyboardLook(keyboard))) preview.style.setProperty(name, value);
    return preview;
  }
  async function setKeyboard(changes) {
    const result = await request('set_keyboard_theme', {changes});
    if (result && Object.hasOwn(changes, 'takeover')) refreshControls();
    return result;
  }
  function renderKeyboardControls(keyboard = keyboardSettings()) {
    const catalog = snapshot.keyboard_layouts, status = controlsStatus?.framework_keyboard || customizationStatus?.framework_keyboard;
    const pair = panelControls(false), native = !!pair && typeof pair.wrist === 'function';
    const arms = [['primary', pair?.wristSettings], ['secondary', pair?.secondaryWristSettings]].filter(([, s]) => s);
    group('', () => {
      switchSetting('Use FrameWork Keyboard', keyboard.takeover, takeover => setKeyboard({takeover}),
        {hint:'Off: Steam Defaults', indicator:true});
      if (!keyboard.takeover) return;
      if (status?.wanted && !status.active && status.error && status.error !== 'waiting')
        block(node('p', "Using Steam's keyboard for now: " + status.error + '. FrameWork tries again by itself.', 'fw-muted'));
      if (catalog)
        setting('Layout', segmented('Keyboard layout', catalog.order.map(layout => [layout, catalog.names[layout]]), keyboard.layout,
          layout => setKeyboard({layout}), false, true), '', {stack:true});
      const size = typeof keyboard.size === 'number' ? keyboard.size : 100;
      setting('Size', slideControl('Keyboard size', 50, 200, 5, size, value => Math.round(value) + '%',
        value => setKeyboard({size:Math.round(value)})), 'Or drag the corner grip on the keyboard.', {stack:true});
      // Kept open: the pin under the keyboard sets the same (both Bracers share it).
      if (native && arms.length)
        switchSetting('Keep Keyboard Open', arms.some(([, s]) => s.keyboardKeep === true),
          keyboardKeep => { for (const [arm] of arms) pair.wrist({keyboardKeep, bracer:arm}); }, {hint:'Only its own close key closes it.'});
    });
  }
  // Your PC: both ways of typing across, here as well as on a controller or Bracer button.
  async function refreshPcKeyboards() {
    if (pcKeyboardsLoading) return;
    pcKeyboardsLoading = true;
    const reply = await call('pc_keyboard_status');
    pcKeyboardsLoading = false;
    pcKeyboards = reply.ok ? reply.value : {paired:false};
    render();
  }
  async function pcKeyboardRequest(act, arg) {
    const reply = await call(act, arg);
    if (!reply.ok) { setError(reply.error || 'Action failed'); return null; }
    error = '';
    if (reply.value?.paired !== undefined) pcKeyboards = reply.value;
    // Type on PC answers before the keyboard opens: its state is read again once it has.
    if (act === 'desktop_keyboard') setTimeout(refreshPcKeyboards, 800);
    render();
    return reply.value;
  }
  function renderPcKeyboards() {
    if (!pcKeyboards) { refreshPcKeyboards(); return; }
    const pc = pcKeyboards;
    if (!pc.paired) return;
    group('Your PC', () => {
      switchSetting('Type on PC', pc.type_on_pc, on => pcKeyboardRequest('desktop_keyboard', {on}),
        {hint:'The headset keyboard types on your PC.' + (keyboardSettings().takeover ? ' Its Type on key switches between the PC and the Frame.' : '')});
      if (pc.available) {
        switchSetting('PC Keyboard to Frame', pc.to_frame, on => pcKeyboardRequest('pc_keyboard_switch', {on}),
          {hint:pc.streaming ? `Your PC’s keyboard types here. ${pc.hotkey || 'Its hotkey'} on the PC gives it back. ` +
            'Clicking a text field on the PC opens Type on PC.' : 'While streaming from your PC.',
          disabled:!pc.streaming && !pc.to_frame, why:pc.text_fields_reason || ''});
        switchSetting('Keep on Frame', pc.keep, keep => pcKeyboardRequest('pc_keyboard_keep', {keep}),
          {hint:'Stays here through breaks until you give it back.'});
      }
      block(node('p', 'Controls can switch both from a button; the Bracer has one for PC Keyboard to Frame.', 'fw-muted'));
    });
  }
  function renderKeyboard() {
    const keyboard = keyboardSettings(), off = !keyboard.enabled;
    let preview = null;
    renderKeyboardControls(keyboard);
    renderPcKeyboards();
    group('Keyboard Appearance', () => {
      switchSetting(keyboard.takeover ? "Theme Steam's Keyboard" : 'Theme the Keyboard', keyboard.enabled, enabled => setKeyboard({enabled}),
        {hint:keyboard.takeover ? "Shown when FrameWork's keyboard can't be." : "Steam's headset keyboard in FrameWork's style and colors."});
      preview = keyboard.takeover ? layoutPreview(keyboard) : keyboardPreview(keyboard);
      block(preview, !keyboard.takeover && off ? node('p', 'A preview: switch one on to use it.', 'fw-muted') : null);
    });
    // The preview follows a slider as it moves; the keyboard itself once it is let go.
    const showOnPreview = name => value => {
      for (const [prop, css] of Object.entries(keyboardLook({...keyboard, [name]:value}))) preview?.style.setProperty(prop, css);
    };
    group('Style', () => {
      setting('Key Style', segmented('Key style', KEYBOARD_STYLES, keyboard.style, style => setKeyboard({style})));
      setting('Roundness', slideControl('Key roundness', 0, 16, 1, keyboard.roundness, value => value + ' px',
        roundness => setKeyboard({roundness}), false, showOnPreview('roundness')));
      setting('Key Opacity', slideControl('Key opacity', 20, 100, 5, keyboard.key_opacity, value => value + '%',
        key_opacity => setKeyboard({key_opacity}), false, showOnPreview('key_opacity')));
      setting('Background Opacity', slideControl('Background opacity', 0, 100, 5, keyboard.background_opacity,
        value => value + '%', background_opacity => setKeyboard({background_opacity}), false, showOnPreview('background_opacity')));
    });
    group('Colors', () => {
      const grid = node('div', null, 'fw-theme-colors'), swatches = {};
      for (const [role, [label, follows]] of Object.entries(KEYBOARD_COLORS)) {
        const pick = action(null, () => { keyboardColorKey = keyboardColorKey === role ? '' : role; render(); }, 'fw-theme-color');
        pick.setAttribute('aria-label', 'Pick keyboard ' + label.toLowerCase() + ' color');
        pick.setAttribute('aria-pressed', String(keyboardColorKey === role));
        const swatch = swatches[role] = node('span', null, 'fw-theme-swatch');
        swatch.style.backgroundColor = activeKeyboardColor(keyboard, role);
        const theme = snapshot.themes?.find(item => item.id === currentTheme());
        const followed = keyboard.colors[role] ? 'Your color' : theme?.colors?.['keyboard-' + role] ?
          theme.name + ' theme' : KEYBOARD_FOLLOWS[role] ?
          'As ' + KEYBOARD_COLORS[KEYBOARD_FOLLOWS[role]][0].toLowerCase() : 'Theme ' + (THEME_LABELS[follows] || follows).toLowerCase();
        append(pick, swatch, append(node('span', null, 'fw-kb-color-name'), node('span', label), node('span', followed, 'fw-muted')));
        grid.appendChild(pick);
      }
      block(grid);
      const role = keyboardColorKey;
      if (!KEYBOARD_COLORS[role]) return;
      const current = activeKeyboardColor(keyboard, role);
      const picker = node('div', null, 'fw-color-picker');
      const sample = node('span', null, 'fw-theme-swatch');
      sample.style.backgroundColor = current;
      picker.appendChild(append(node('div', null, 'fw-picker-head'),
        append(node('strong', KEYBOARD_COLORS[role][0] + ' color'), sample),
        ...[keyboard.colors[role] ? action(KEYBOARD_FOLLOWS[role] && !snapshot.themes?.find(item => item.id === currentTheme())?.colors?.['keyboard-' + role] ? 'Use Highlight' : 'Use Theme Color',
          () => setKeyboard({colors:{[role]:null}})) : null,
          action('Done', () => { keyboardColorKey = ''; render(); })].filter(Boolean)));
      const presets = node('div', null, 'fw-color-presets');
      for (const preset of ['#ffffff','#d4dbe2','#8a99a8','#303946','#000000','#151515',
        ...Array.from({length:12}, (_, index) => [30,58].map(light => hslToHex(index * 30, 85, light))).flat()]) {
        const choice = action(null, () => setKeyboard({colors:{[role]:preset}}), 'fw-color-choice');
        choice.style.backgroundColor = preset;
        choice.setAttribute('aria-label', 'Choose color ' + preset);
        choice.setAttribute('aria-pressed', String(current === preset));
        presets.appendChild(choice);
      }
      picker.appendChild(presets);
      // The sliders show the change on the preview as they move, and save it when let go.
      const values = hexToHsl(current), sliders = node('div', null, 'fw-color-sliders');
      for (const [index, label, max] of [[0,'Hue',360],[1,'Intensity',100],[2,'Brightness',100]]) {
        const range = node('input'); range.type = 'range'; range.min = 0; range.max = max;
        range.value = values[index]; range.setAttribute('aria-label', label);
        range.addEventListener('pointerdown', holdRender);
        range.addEventListener('input', () => {
          values[index] = Number(range.value);
          const next = hslToHex(...values);
          sample.style.backgroundColor = next; swatches[role].style.backgroundColor = next;
          const look = keyboardLook({...keyboard, colors:{...keyboard.colors, [role]:next}});
          for (const [name, value] of Object.entries(look)) preview.style.setProperty(name, value);
        });
        range.addEventListener('change', () => { releaseRender(); setKeyboard({colors:{[role]:hslToHex(...values)}}); });
        sliders.appendChild(append(node('label', null), node('span', label), range));
      }
      picker.appendChild(sliders);
      block(picker);
    });
  }
  function renderCustomization() {
    if (!customizationEnabled()) { renderKeyboardControls(); return; }
    const tab = subnav('customization', 'Customization sections',
      [['theme', 'Themes'], ['keyboard', 'Keyboard'], ['room', 'Room'], ['startup', 'Startup']], refreshCustomization);
    if (tab === 'theme') renderThemes();
    else if (tab === 'keyboard') renderKeyboard();
    else if (tab === 'room') renderAppearance();
    else {
      group('Startup Video', renderStartupVideos);
      group('Splash Screen', renderSplash);
    }
  }
  // Sizes as three S/M/L octagons, each drawn at its own size.
  function sizeControl(noun, current, pick, key, disabled = false) {
    const wrap = node('span', null, 'fw-size-choices');
    for (const [size, letter] of [['small','S'],['medium','M'],['large','L']]) {
      const choice = action(null, () => pick(size), 'fw-icon-size', disabled);
      choice.setAttribute('aria-label', `${size[0].toUpperCase() + size.slice(1)} ${noun}`);
      choice.setAttribute('aria-pressed', String(current === size));
      if (key) choice.dataset[key] = size;
      choice.appendChild(append(node('span', null, `fw-size-example fw-size-example-${size}`),
        node('span', letter, 'fw-size-example-label')));
      wrap.appendChild(choice);
    }
    return wrap;
  }
