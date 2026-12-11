#!/usr/bin/env python3
"""Screenshots of every FrameWork PC tab and Frame Controls page, for reviewing UI changes:

    tools/screenshot_pc.py OUT_DIR [--size 1320x900] [--only NAME] [--display] [--no-pairing]

Saves NN-<step>.png per step, plus <step>.json with the page's title, visible text, whether it
overflows sideways, and for Bracer steps where the 3D preview's buttons sit (the v1.0.28 camera
bug was only visible in geometry like this). Runs the window from this source tree.

Scratch configuration: the window runs with XDG_CONFIG_HOME set to a new temporary folder, so the
real ~/.config/framework-pc/gui.json is never read or written. Only the Frame address is copied
from it, and the PC service's token (`token`; skip with --no-pairing) so the PC service's
status shows. The folder is deleted afterwards. The Frame is reached over the usual SSH
connection, and only what the window asks for by itself happens there (reading state and pages);
no step changes a setting. Offscreen by default (no window appears; Qt WebEngine renders
offscreen); --display uses the real desktop instead, which Bracer layout checks may need. Steps
that need the Frame show its offline state when it cannot be reached.
"""
import argparse
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REAL_STATE = Path(os.environ.get('XDG_CONFIG_HOME') or Path.home() / '.config') / 'framework-pc'


def scratch_config(pairing=True):
    """A temporary XDG_CONFIG_HOME holding only the Frame address and, optionally, the pairing."""
    root = Path(tempfile.mkdtemp(prefix='framework-screens-'))
    state = root / 'framework-pc'
    state.mkdir(mode=0o700)
    try:
        host = json.loads((REAL_STATE / 'gui.json').read_text('utf-8')).get('frame_host')
    except (OSError, ValueError, AttributeError):
        host = None
    (state / 'gui.json').write_text(json.dumps({'frame_host': host} if isinstance(host, str) else {}))
    if pairing and (REAL_STATE / 'token').is_file():
        shutil.copy2(REAL_STATE / 'token', state / 'token')
        os.chmod(state / 'token', 0o600)
    return root


def steps(win, js, preview_js):
    """(name, [actions]) for the tour. Actions run 400 ms apart; the shot follows."""
    from pc_gui.common import TAB_ABOUT, TAB_DASHBOARD, TAB_FRAME, TAB_MODULES, TAB_SETTINGS, TAB_UPDATES, TAB_UTILITIES
    from pc_gui.common import SETTINGS_FRAMEWORK, SETTINGS_PC
    tab = lambda key: lambda: win._select_tab(key)
    frame = lambda view: lambda: (win._select_tab(TAB_FRAME),
                                  win.frame_switch.setCurrentIndex(list(win.FRAME_VIEWS).index(view)))
    # A module opened in the settings pane and in the VR Preview (which opens as the rail alone,
    # as the headset does, until a module is chosen).
    page = lambda name: lambda: (js(f'window.FrameWorkUI?.openPage?.({json.dumps(name)})'),
                                 preview_js(f'window.FrameWorkUI?.openPage?.({json.dumps(name)})'))
    click = lambda selector: lambda: js(f'document.querySelector({json.dumps(selector)})?.click()')
    settings = lambda index: lambda: win.settings_tabs.setCurrentIndex(index)
    module = lambda name: lambda: (win._select_tab(TAB_MODULES),
                                   win.module_switch.setCurrentIndex(list(win.MODULE_VIEWS).index(name)))
    to_bottom = ('for (const e of document.querySelectorAll("*")) if (e.scrollHeight > e.clientHeight + 40 && '
                 'getComputedStyle(e).overflowY !== "visible") e.scrollTop = e.scrollHeight;')
    # The Dashboard as it starts, then with the quick-control widgets added (in the scratch settings only).
    widgets = lambda: [win.add_dashboard_widget(name) for name in
                       ('files', 'capture', 'customization', 'controls', 'cooling', 'devices', 'playspaces', 'clipboard')]
    tour = [('dashboard', [tab(TAB_DASHBOARD)]), ('dashboard-widgets', [tab(TAB_DASHBOARD), widgets, *[lambda: None] * 6]),
            ('utilities', [tab(TAB_UTILITIES)]),
            ('frame-panel-home', [frame('panel'), page('home')])]
    for name in ('cooling', 'diagnostics', 'devices', 'controls', 'screens', 'customization', 'playspaces', 'manage'):
        tour.append((f'frame-panel-{name}', [frame('panel'), page(name)]))
    tour.append(('frame-panel-customization-keyboard', [frame('panel'), page('customization'),
                                                        click('[data-fw-tab="customization:keyboard"]')]))
    for name in ('knocks', 'more'):
        tour.append((f'frame-panel-controls-{name}', [frame('panel'), page('controls'),
                                                      click(f'[data-fw-tab="controls:{name}"]')]))
    tour.append(('frame-bar', [frame('bar')]))
    # The Panel's settings are one pane: its top, and scrolled to the end (Docking and Apps).
    tour.append(('frame-panel-settings', [frame('panel')]))
    tour.append(('frame-panel-settings-bottom', [frame('panel'), lambda: js(to_bottom)]))
    tour.append(('frame-bracer', [frame('bracer')]))
    for name in ('buttons', 'fit', 'behavior'):
        tour.append((f'frame-bracer-{name}', [frame('bracer'),
                                              click(f'[data-fw-tab$=":{name}"][data-fw-tab^="bracer-"]')]))
    tour.append(('frame-bracer-secondary', [frame('bracer'),
                                            lambda: preview_js("window.FrameWorkUI?.selectBracer?.('secondary')"),
                                            lambda: js("window.FrameWorkUI?.selectBracer?.('secondary')")]))
    # Monitors: its settings, and this PC's display arrangement beside them.
    tour.append(('frame-monitors', [frame('screens')]))
    tour.append(('frame-visor', [frame('visor')]))
    tour.append(('frame-visor-bottom', [frame('visor'), lambda: js(to_bottom)]))
    # Settings → General is a single pane: its top and its end.
    tour.append(('settings-framework', [tab(TAB_SETTINGS), settings(SETTINGS_FRAMEWORK)]))
    tour.append(('settings-framework-bottom', [tab(TAB_SETTINGS), settings(SETTINGS_FRAMEWORK), lambda: js(to_bottom)]))
    tour.append(('settings-pc', [tab(TAB_SETTINGS), settings(SETTINGS_PC)]))
    # Modules: each module's page, as the headset has it, with its own switch at the top.
    for name in ('home', 'cooling', 'diagnostics', 'devices', 'controls', 'customization', 'capture', 'playspaces'):
        tour.append((f'modules-{name}', [module(name)]))
    tour.append(('modules-capture-screenshots', [module('capture'), click('[data-fw-tab="capture:screenshots"]')]))
    # Playspaces with a playspace's editor open, then its list unlocked for ordering (page state only).
    tour.append(('modules-playspaces-edit', [module('playspaces'), click('[aria-label^="Edit "]')]))
    tour.append(('modules-playspaces-arrange', [module('playspaces'), click('[aria-label="Unlock playspace order"]')]))
    tour.append(('updates', [tab(TAB_UPDATES)]))
    tour.append(('about', [tab(TAB_ABOUT)]))
    # The headset's About, as the VR Preview shows it.
    tour.append(('frame-panel-about', [frame('panel'), page('manage'), lambda: preview_js(
        'document.querySelector(\'[data-fw-tab="manage:about"]\')?.click()')]))
    return tour


# JSON text: Qt WebEngine hands objects back unreliably.
PAGE = '''JSON.stringify((() => ({title: document.querySelector('.fw-title,h1,h2')?.textContent || '',
  overflowX: document.documentElement.scrollWidth > innerWidth + 1,
  text: (document.querySelector('.fw-page,.fw-body,main,body')?.innerText || '').slice(0, 2500)}))())'''
BRACER = '''JSON.stringify((() => { const s = document.querySelector('.fw-cuff-stage'); if (!s) return null;
  const svg = s.querySelector('svg'), r = s.getBoundingClientRect();
  return {stage: [r.width, r.height], viewBox: svg && svg.getAttribute('viewBox'),
    facing: document.querySelector('.fw-cuff-facing')?.textContent || '',
    buttons: [...s.querySelectorAll('.fw-bracer-arm')].map(e => ({label: (e.getAttribute('aria-label') || '').slice(0, 24),
      left: e.style.left, top: e.style.top, opacity: e.style.opacity, facing: e.dataset.fwFacing}))}; })())'''


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('out', type=Path)
    parser.add_argument('--size', default='1320x900')
    parser.add_argument('--only', default='', help='only steps whose name contains this')
    parser.add_argument('--display', action='store_true', help='use the real desktop, not offscreen')
    parser.add_argument('--no-pairing', action='store_true', help='do not copy the PC service pairing')
    args = parser.parse_args(argv)
    width, height = (int(n) for n in args.size.lower().split('x'))
    config = scratch_config(not args.no_pairing)
    os.environ['XDG_CONFIG_HOME'] = str(config)
    if not args.display:
        os.environ['QT_QPA_PLATFORM'] = 'offscreen'
    os.environ.setdefault('QTWEBENGINE_CHROMIUM_FLAGS', '--disable-features=MediaRouter --disable-background-networking')
    args.out.mkdir(parents=True, exist_ok=True)
    try:
        return tour(args, width, height)
    finally:
        shutil.rmtree(config, ignore_errors=True)


def tour(args, width, height):
    sys.path.insert(0, str(ROOT / 'pc'))
    import framework_gui
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication
    app = QApplication(['screenshot_pc'])
    app.setQuitOnLastWindowClosed(False)
    win = framework_gui.Window()
    win.check_for_updates = lambda *a, **k: None
    win.resize(width, height)
    win.show()
    js = lambda code: win.frame_view and win.frame_view.page().runJavaScript(code)
    preview_js = lambda code: win.preview_view and win.preview_view.page().runJavaScript(code)
    tour = [step for step in steps(win, js, preview_js) if args.only in step[0]]
    saved = []

    def save_json(name, key, value):
        path = args.out / f'{name}.json'
        data = json.loads(path.read_text()) if path.exists() else {}
        try:
            data[key] = json.loads(value) if isinstance(value, str) and value else None
        except ValueError:
            data[key] = None
        path.write_text(json.dumps(data, indent=1))

    def run(index=0):
        if index >= len(tour):
            app.quit()
            return
        name, actions = tour[index]
        for number, action in enumerate(actions):
            QTimer.singleShot(400 * number, action)

        def shoot():
            path = args.out / f'{index:02d}-{name}.png'
            win.grab().save(str(path))
            saved.append(path)
            if win.frame_view:
                win.frame_view.page().runJavaScript(PAGE, 0, lambda value, n=name: save_json(n, 'page', value))
            if 'bracer' in name and win.preview_view:
                win.preview_view.page().runJavaScript(BRACER, 0, lambda value, n=name: save_json(n, 'bracer', value))
            QTimer.singleShot(300, lambda: run(index + 1))
        QTimer.singleShot(400 * len(actions) + 2600, shoot)

    QTimer.singleShot(9000, run)  # the first Frame state arrives over SSH
    QTimer.singleShot(60000 + 4000 * len(tour), app.quit)
    app.exec()
    print(f'{len(saved)} of {len(tour)} screenshots in {args.out}')
    return 0 if len(saved) == len(tour) else 1


if __name__ == '__main__':
    sys.exit(main())
