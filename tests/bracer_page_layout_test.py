"""Real native bracer HTML on both arms; no OpenVR client or external service."""

import json
import os
from pathlib import Path
import sys
import tempfile

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
os.environ.setdefault('QTWEBENGINE_CHROMIUM_FLAGS', '--no-sandbox --disable-gpu --disable-dev-shm-usage')
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from PySide6.QtCore import QTimer, QUrl
from PySide6.QtWidgets import QApplication
from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile
from PySide6.QtWebEngineWidgets import QWebEngineView
from framework.config import default
from framework.overlay import DEFAULT_WRIST, DEFAULT_SECONDARY_WRIST

app = QApplication([])
workspace = tempfile.TemporaryDirectory(prefix='framework-bracer-pages-')
profile = QWebEngineProfile(app)
profile.setCachePath(workspace.name)
state = {
    'config': default(),
    'themes': [],
    'candidates': [],
    'panel_state': {
        'available': True,
        'wrist': {**DEFAULT_WRIST, 'panelWidth': 0.24, 'panelHeight': 0.20, 'panelZoom': 0.9},
        'wristSecondary': {**DEFAULT_SECONDARY_WRIST, 'on': True, 'panelWidth': 0.22, 'panelHeight': 0.16},
    },
}
errors = []
reports = []
layout_reports = []
views = []
loaded = set()


class Page(QWebEnginePage):
    def javaScriptConsoleMessage(self, level, message, line, source):
        if message.startswith('FW_RPC:'):
            request = json.loads(message[7:])
            action = request['action']
            value = state
            if action == 'controls_status':
                value = {
                    'settings': state['config']['modules']['controls'],
                    'status': {'available': True, 'running': True},
                    'replaced': {},
                }
            elif action == 'screens_status':
                value = {'settings': {'enabled': True}, 'status': {'connected': True, 'screens': [], 'features': {}}}
            elif action == 'devices_status':
                value = {'available': True, 'enabled': True, 'paired': [], 'found': [], 'vr': []}
            elif action in ('settings_status', 'tweaks_status', 'desktop_status'):
                value = {'paired': False, 'status': {}}
            elif action in ('cooling_status', 'diagnostics_status', 'customization_status', 'strip_status'):
                value = {}
            reply = json.dumps({'ok': True, 'value': value})
            QTimer.singleShot(
                0, lambda: self.runJavaScript(f'window.FrameWorkUI&&FrameWorkUI.receive({request["id"]},{reply})')
            )
        elif message.startswith('FW_PANEL:'):
            request = json.loads(message[9:])
            if request.get('action') == 'wristLayout':
                layout_reports.append(request)
        elif level == QWebEnginePage.JavaScriptConsoleMessageLevel.ErrorMessageLevel:
            errors.append(f'{source}:{line}: {message}')


for arm in ('primary', 'secondary'):
    view = QWebEngineView()
    page = Page(profile, view)
    view.setPage(page)
    view.resize(688, 500)
    view.show()
    views.append(view)
    page.loadFinished.connect(lambda ok, arm=arm: loaded.add(arm) if ok else errors.append(f'{arm} failed to load'))
    url = QUrl.fromLocalFile(str(ROOT / 'native/panel.html'))
    url.setQuery('view=wrist&bracer=' + arm)
    view.load(url)

modules = ['home', 'cooling', 'diagnostics', 'devices', 'controls', 'screens', 'customization', 'tweaks', 'manage']
cases = [
    (arm, index, module, mode)
    for arm, index in (('primary', 0), ('secondary', 1))
    for mode in (0, 1)
    for module in modules
]
position = 0


def inspect(arm, index, module, mode, epoch):
    page = views[index].page()

    def receive(raw):
        report = json.loads(raw)
        reports.append({'arm': arm, 'module': module, 'mode': mode, **report})
        if (
            abs(report['bodyWidth'] - report['viewportWidth']) > 1
            or abs(report['bodyHeight'] - report['viewportHeight']) > 1
        ):
            errors.append('Module does not fill its own bracer viewport: ' + json.dumps(reports[-1]))
        if report['fraction'] != '1':
            errors.append('Main-panel width fraction leaked into ' + arm)
        if not any(r['epoch'] == epoch for r in layout_reports):
            errors.append('Missing resize acknowledgement for ' + arm + ' ' + module)
        QTimer.singleShot(0, next_case)

    page.runJavaScript(
        "JSON.stringify({bodyWidth:document.querySelector('.fw-body')?.getBoundingClientRect().width,bodyHeight:document.querySelector('.fw-body')?.getBoundingClientRect().height,viewportWidth:innerWidth,viewportHeight:innerHeight,fraction:document.documentElement.style.getPropertyValue('--fw-panel-frac')})",
        receive,
    )


def next_case():
    global position
    if position >= len(cases):
        for view in views:
            view.close()
        QTimer.singleShot(0, app.quit)
        return
    arm, index, module, mode = cases[position]
    position += 1
    epoch = position
    view = views[index]
    view.resize(688 if mode == 0 else 1024, 500 if mode == 0 else 768)
    view.setZoomFactor(1 if mode == 0 else 1.4)
    native = {
        'panelFraction': 0.45,
        'stripFraction': 0.5,
        'barView': True,
        'stripDetached': True,
        'wrist': state['panel_state']['wrist'],
        'wristSecondary': state['panel_state']['wristSecondary'],
    }
    view.page().runJavaScript(
        f'frameworkPanel.setState({json.dumps(native)});FrameWorkUI.wristShow({json.dumps(module)});frameworkPanel.wristLayout({epoch})'
    )
    QTimer.singleShot(180, lambda: inspect(arm, index, module, mode, epoch))


def start():
    if len(loaded) < 2:
        QTimer.singleShot(100, start)
        return
    QTimer.singleShot(300, next_case)


QTimer.singleShot(100, start)
QTimer.singleShot(30000, app.quit)
app.exec()
if len(reports) != len(cases):
    errors.append(f'Only {len(reports)} of {len(cases)} module layouts completed')
Path('/tmp/framework-bracer-page-layout-results.json').write_text(
    json.dumps({'reports': reports, 'errors': errors}, indent=2)
)
if errors:
    raise SystemExit('\n'.join(errors))
print(f'{len(reports)} native module layouts fill their own arm viewport with resize acknowledgements')
