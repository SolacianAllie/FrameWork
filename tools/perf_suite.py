#!/usr/bin/env python3
"""FrameWork performance suite: what FrameWork costs the Frame, scene by scene.

Runs on the Frame (install.sh puts it in the release's tools/). Once a second it records,
per process group, CPU time and GPU busy time, plus GPU load and clock, CPU/GPU temperatures,
fan output, CPU and memory pressure, FrameWork's memory, and SteamVR's own frame timings
(tools/perf_timing). It drives the panel through scenes itself over FrameWork's user-only
control socket, then puts the panel back the way it found it. Nothing else is changed.

  perf_suite.py run [--label NAME] [--seconds 60] [--soak SECONDS] [--off-baseline] [--no-scenes]
  perf_suite.py report FILE [FILE...]

Scenes: closed, open-apps, page-tour (a page every 5 s), open-diagnostics (live readings),
[soak-open], closed-after. --off-baseline first stops framework.service for one scene (the
panel and the taskbar button disappear) and starts it again: the cost of FrameWork at all.
--no-scenes only watches, for --seconds, whatever you do yourself.
Results: ~/Documents/FrameWork/Logs/perf/<label>-<time>.jsonl, summarised at the end.
"""
import argparse
import asyncio
import json
import os
import statistics
import subprocess
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from framework import desktop_rpc  # noqa: E402
from framework.fan_probe import sample as fan_sample  # noqa: E402

OUT = Path.home() / 'Documents/FrameWork/Logs/perf'
CLK = os.sysconf('SC_CLK_TCK')
PAGES = ('home', 'cooling', 'diagnostics', 'devices', 'customization', 'tweaks', 'manage')
GROUPS = ('fw_service', 'fw_panel', 'fw_cooling', 'steam_ui', 'compositor', 'vrserver', 'suite', 'other')
FW_GROUPS = ('fw_service', 'fw_panel', 'fw_cooling')
SETTLE = 5  # seconds left out of each scene's summary while it settles
MAX_PWM = 98


def read(path, default=None):
    try:
        return Path(path).read_text()
    except OSError:
        return default


def processes():
    """pid -> (comm, cmdline, ppid) for every process."""
    found = {}
    for pid in filter(str.isdigit, os.listdir('/proc')):
        stat = read(f'/proc/{pid}/stat')
        if not stat:
            continue
        comm = stat[stat.find('(') + 1:stat.rfind(')')]
        ppid = int(stat[stat.rfind(')') + 2:].split()[1])
        cmdline = (read(f'/proc/{pid}/cmdline', '') or '').replace('\0', ' ')
        found[int(pid)] = (comm, cmdline, ppid)
    return found


def classify(table, own):
    """pid -> group. A process inherits its parent's FrameWork group (the panel's web processes)."""
    groups = {}

    def group(pid, depth=0):
        if pid in groups:
            return groups[pid]
        comm, cmdline, ppid = table.get(pid, ('', '', 0))
        if pid in own:
            result = 'suite'
        elif 'frameworkd.py' in cmdline:
            result = 'fw_service'
        elif comm == 'frame_overlay':
            result = 'fw_panel'
        elif 'framework-cooling/controller.py' in cmdline:
            result = 'fw_cooling'
        elif comm.startswith('steamwebhelper'):
            result = 'steam_ui'
        elif comm == 'vrcompositor':
            result = 'compositor'
        elif comm == 'vrserver':
            result = 'vrserver'
        elif ppid in table and depth < 32 and group(ppid, depth + 1) in ('fw_panel', 'fw_service', 'suite'):
            result = group(ppid, depth + 1)
        else:
            result = 'other'
        groups[pid] = result
        return result
    for pid in table:
        group(pid)
    return groups


def cpu_ticks(pid):
    stat = read(f'/proc/{pid}/stat')
    if not stat:
        return None
    fields = stat[stat.rfind(')') + 2:].split()
    return int(fields[11]) + int(fields[12])


def system_ticks():
    fields = [int(value) for value in (read('/proc/stat', '') or 'cpu 0').splitlines()[0].split()[1:]]
    idle = fields[3] + (fields[4] if len(fields) > 4 else 0)
    return sum(fields), idle


def gpu_clients(pids):
    """pid -> fdinfo paths of its DRM file descriptors (only our own user's are readable)."""
    found = {}
    for pid in pids:
        try:
            fds = [fd for fd in os.listdir(f'/proc/{pid}/fd') if os.readlink(f'/proc/{pid}/fd/{fd}').startswith('/dev/dri/')]
        except OSError:
            continue
        if fds:
            found[pid] = [f'/proc/{pid}/fdinfo/{fd}' for fd in fds]
    return found


def gpu_ns(paths):
    total, seen = 0, set()
    for path in paths:
        text = read(path, '')
        client = next((line for line in text.splitlines() if line.startswith('drm-client-id')), path)
        if client in seen:
            continue  # several fds of one DRM client report the same counters
        seen.add(client)
        for line in text.splitlines():
            if line.startswith('drm-engine-gpu'):
                total += int(line.split()[1])
    return total


def gpu_load_file():
    for folder in sorted(Path('/sys/kernel/debug/dri').glob('*')):
        if (read(folder / 'name', '') or '').startswith('msm ') and (folder / 'load').exists():
            return folder / 'load'
    return None


def pressure(kind):
    line = (read(f'/proc/pressure/{kind}', '') or '').splitlines()[:1]
    for part in (line[0].split() if line else []):
        if part.startswith('avg10='):
            return float(part[6:])
    return None


def pss_mib(pid):
    for line in (read(f'/proc/{pid}/smaps_rollup', '') or '').splitlines():
        if line.startswith('Pss:'):
            return int(line.split()[1]) / 1024
    return 0.0


def battery():
    for supply in Path('/sys/class/power_supply').glob('*'):
        if (read(supply / 'type', '') or '').strip() == 'Battery':
            return {'percent': int((read(supply / 'capacity', '0') or '0').strip() or 0),
                    'status': (read(supply / 'status', '') or '').strip()}
    return {}


class Sampler:
    def __init__(self, out):
        self.out = out
        self.phase = 'start'
        self.own = {os.getpid()}
        self.table, self.groups, self.clients = {}, {}, {}
        self.last_cpu, self.last_gpu = {}, {}
        self.last_system = system_ticks()
        self.last_time = time.monotonic()
        self.load = gpu_load_file()
        self.pss = {}
        self.refreshed = 0.0
        self.lock = threading.Lock()

    def refresh(self):
        self.table = processes()
        self.groups = classify(self.table, self.own)
        self.clients = gpu_clients(self.table)
        self.pss = {}
        for pid, group in self.groups.items():
            if group in FW_GROUPS:
                self.pss[group] = self.pss.get(group, 0.0) + pss_mib(pid)
        self.refreshed = time.monotonic()

    def sample(self):
        if time.monotonic() - self.refreshed > 5:
            self.refresh()
        now = time.monotonic()
        span = max(0.05, now - self.last_time)
        cpu = dict.fromkeys(GROUPS, 0.0)
        for pid, group in self.groups.items():
            ticks = cpu_ticks(pid)
            if ticks is None:
                continue
            cpu[group] += max(0, ticks - self.last_cpu.get(pid, ticks)) / CLK / span * 100
            self.last_cpu[pid] = ticks
        gpu = dict.fromkeys(GROUPS, 0.0)
        for pid, paths in self.clients.items():
            busy = gpu_ns(paths)
            gpu[self.groups.get(pid, 'other')] += max(0, busy - self.last_gpu.get(pid, busy)) / (span * 1e9) * 100
            self.last_gpu[pid] = busy
        total, idle = system_ticks()
        busy_share = 1 - (idle - self.last_system[1]) / max(1, total - self.last_system[0])
        self.last_system, self.last_time = (total, idle), now
        fan = fan_sample()
        temps = fan.get('temperatures_c', {})
        hottest = lambda prefix: max((value for name, value in temps.items() if name.startswith(prefix) and value is not None), default=None)
        mhz = read('/sys/class/devfreq/3d00000.gpu/cur_freq')
        load = read(self.load) if self.load else None
        record = {'kind': 'sample', 't': round(time.time(), 2), 'phase': self.phase,
                  'cpu': {key: round(value, 2) for key, value in cpu.items()},
                  'cpu_system': round(busy_share * 100, 1),
                  'gpu_busy': {key: round(value, 2) for key, value in gpu.items()},
                  'gpu_load': int(load.strip()) if load and load.strip().isdigit() else None,
                  'gpu_mhz': int(mhz) // 1000000 if mhz and mhz.strip().isdigit() else None,
                  'cpu_temp': hottest('cpu'), 'gpu_temp': hottest('gpu'),
                  'fan_pct': round(fan['pwm_raw'] * 100 / MAX_PWM) if fan.get('pwm_raw') is not None else None,
                  'psi_cpu': pressure('cpu'), 'psi_mem': pressure('memory'),
                  'pss_mib': {key: round(value, 1) for key, value in self.pss.items()}}
        self.write(record)

    def write(self, record):
        with self.lock:
            self.out.write(json.dumps(record) + '\n')
            self.out.flush()


def control(request):
    return asyncio.run(desktop_rpc.call(request))


def performance_profile():
    """The performance profile the Cooling controller reports as applied ('stock' without one)."""
    try:
        state = json.loads(Path('/run/framework-cooling/status.json').read_text())
        return (state.get('performance') or {}).get('profile') or 'stock'
    except (OSError, ValueError, AttributeError):
        return 'stock'


def scene(opened=None, page=None):
    arg = {key: value for key, value in (('open', opened), ('page', page)) if value is not None}
    reply = control({'id': 1, 'action': 'panel_scene', 'arg': arg})
    if not reply.get('ok'):
        raise RuntimeError(reply.get('error', 'FrameWork did not answer'))
    return reply['value']


def wait_for_service(seconds=45):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        try:
            if control({'id': 1, 'action': 'get_state', 'arg': {}}).get('ok'):
                return True
        except OSError:
            pass
        time.sleep(1)
    return False


def start_timing(sampler, seconds):
    probe = HERE / 'perf_timing'
    if not probe.exists():
        sampler.write({'kind': 'note', 'text': 'perf_timing is not built; no SteamVR frame timings'})
        return None
    process = subprocess.Popen([str(probe), str(seconds)], stdout=subprocess.PIPE, text=True)
    sampler.own.add(process.pid)

    def pump():
        for line in process.stdout:
            try:
                value = json.loads(line)
            except ValueError:
                continue
            value['kind'] = 'timing' if 'frames' in value else 'timing_info'
            value['phase'] = sampler.phase
            sampler.write(value)
    threading.Thread(target=pump, daemon=True).start()
    return process


def run(args):
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"{args.label}-{time.strftime('%Y%m%d-%H%M%S')}.jsonl"
    plan = []
    if not args.no_scenes:
        if args.off_baseline:
            plan.append(('service-off', None))
        plan += [('closed', {'open': False}), ('open-apps', {'open': True, 'page': 'home'}),
                 ('page-tour', 'tour'), ('open-diagnostics', {'open': True, 'page': 'diagnostics'})]
        if args.soak:
            plan.append(('soak-open', {'open': True, 'page': 'diagnostics'}))
        plan.append(('closed-after', {'open': False}))
    else:
        plan.append(('observe', None))
    total = sum(args.soak if name == 'soak-open' else args.seconds for name, _ in plan) + 60 * args.off_baseline
    with path.open('w') as out:
        sampler = Sampler(out)
        initial = None if args.no_scenes else scene()
        sampler.write({'kind': 'header', 'label': args.label, 'started': time.time(), 'seconds': args.seconds,
                       'plan': [name for name, _ in plan], 'battery': battery(), 'panel_at_start': initial,
                       'performance': performance_profile()})
        timing = start_timing(sampler, total + 30)
        stopped = False
        print(f'Recording to {path}', flush=True)
        try:
            for name, step in plan:
                length = args.soak if name == 'soak-open' else args.seconds
                if name == 'service-off':
                    subprocess.run(['systemctl', '--user', 'stop', 'framework.service'], check=True)
                    stopped = True
                elif stopped:
                    subprocess.run(['systemctl', '--user', 'start', 'framework.service'], check=True)
                    stopped = False
                    if not wait_for_service():
                        raise RuntimeError('FrameWork did not come back after the off baseline')
                    time.sleep(10)
                sampler.phase = name
                print(f'  {name}: {length} s', flush=True)
                end = time.monotonic() + length
                tour = 0
                if isinstance(step, dict):
                    scene(opened=step['open'], page=step.get('page'))
                while time.monotonic() < end:
                    if step == 'tour' and (time.monotonic() - (end - length)) >= tour * 5:
                        scene(opened=True, page=PAGES[tour % len(PAGES)])
                        tour += 1
                    sampler.sample()
                    time.sleep(max(0.0, 1.0 - (time.monotonic() % 1.0)))
        except KeyboardInterrupt:
            print('Stopped early.', flush=True)
        finally:
            if stopped:
                subprocess.run(['systemctl', '--user', 'start', 'framework.service'], check=False)
                wait_for_service()
            if initial is not None:
                try:
                    scene(opened=initial['open'], page='home')
                except (OSError, RuntimeError) as exc:
                    print('Could not put the panel back:', exc, flush=True)
            if timing:
                timing.terminate()
                timing.wait(5)
    report([path])


def mean(values):
    values = [value for value in values if isinstance(value, (int, float))]
    return statistics.fmean(values) if values else None


def summarise(path):
    header, samples, timings = {}, {}, {}
    starts = {}
    for line in Path(path).read_text().splitlines():
        record = json.loads(line)
        kind, phase = record.get('kind'), record.get('phase')
        if kind == 'header':
            header = record
        elif kind == 'sample':
            starts.setdefault(phase, record['t'])
            if record['t'] - starts[phase] >= SETTLE:
                samples.setdefault(phase, []).append(record)
        elif kind == 'timing' and phase in starts and record['t'] - starts[phase] >= SETTLE:
            timings.setdefault(phase, []).append(record)
    phases = {}
    for phase, rows in samples.items():
        times = timings.get(phase, [])
        rendered = [row for row in times if row['frames'] > 0]
        frames = sum(row['frames'] for row in times)
        phases[phase] = {
            'seconds': len(rows),
            'cpu': {group: mean(row['cpu'][group] for row in rows) for group in GROUPS},
            'cpu_system': mean(row['cpu_system'] for row in rows),
            'gpu_busy': {group: mean(row['gpu_busy'][group] for row in rows) for group in GROUPS},
            'gpu_load': mean(row['gpu_load'] for row in rows), 'gpu_mhz': mean(row['gpu_mhz'] for row in rows),
            'cpu_temp': mean(row['cpu_temp'] for row in rows), 'gpu_temp': mean(row['gpu_temp'] for row in rows),
            'cpu_temp_max': max((row['cpu_temp'] for row in rows if row['cpu_temp'] is not None), default=None),
            'fan_pct': mean(row['fan_pct'] for row in rows), 'psi_cpu': mean(row['psi_cpu'] for row in rows),
            'pss_mib': rows[-1]['pss_mib'],
            'fps': frames / len(times) if times else None,
            'dropped_per_min': sum(row['dropped'] for row in times) * 60 / len(times) if frames else None,
            'reprojected_pct': 100 * sum(row['reprojected'] for row in times) / frames if frames else None,
            'compositor_gpu_p50': statistics.median(row['compositor_gpu_ms'][0] for row in rendered) if rendered else None,
            'compositor_gpu_p95': statistics.median(row['compositor_gpu_ms'][1] for row in rendered) if rendered else None,
            'compositor_cpu_p95': statistics.median(row['compositor_cpu_ms'][1] for row in rendered) if rendered else None,
        }
    return header, phases


def fmt(value, digits=1, suffix=''):
    return '—' if value is None else f'{value:.{digits}f}{suffix}'


def report(paths):
    for path in paths:
        header, phases = summarise(path)
        print(f"\n{Path(path).name}  ({header.get('label', '?')}, performance {header.get('performance') or '?'}, "
              f"battery {header.get('battery', {})})")
        columns = (('scene', 18), ('FW svc', 7), ('FW panel', 9), ('Steam UI', 9), ('compos.', 8), ('sys CPU', 8),
                   ('panel GPU', 10), ('GPU load', 9), ('GPU MHz', 8), ('cmp GPU p95', 12), ('drop/min', 9),
                   ('reproj', 7), ('CPU °C', 7), ('fan', 5), ('FW MiB', 7))
        print(''.join(name.ljust(width) for name, width in columns))
        for phase, data in phases.items():
            fw_mib = sum(data['pss_mib'].values()) if data['pss_mib'] else None
            cells = (phase, fmt(data['cpu']['fw_service'], 1, '%'), fmt(data['cpu']['fw_panel'], 1, '%'),
                     fmt(data['cpu']['steam_ui'], 1, '%'), fmt(data['cpu']['compositor'], 1, '%'),
                     fmt(data['cpu_system'], 1, '%'), fmt(data['gpu_busy']['fw_panel'], 2, '%'),
                     fmt(data['gpu_load'], 0, '%'), fmt(data['gpu_mhz'], 0), fmt(data['compositor_gpu_p95'], 2, ' ms'),
                     fmt(data['dropped_per_min'], 1), fmt(data['reprojected_pct'], 1, '%'), fmt(data['cpu_temp'], 1),
                     fmt(data['fan_pct'], 0, '%'), fmt(fw_mib, 0))
            print(''.join(str(cell).ljust(width) for cell, (_, width) in zip(cells, columns)))
        print('CPU columns are % of one core; system CPU and GPU load are % of the whole chip.')
        no_frames = [name for name, data in phases.items() if data['fps'] == 0]
        if no_frames:
            print('No SteamVR frames rendered in: ' + ', '.join(no_frames) + '. Frame-timing comparisons require rendered frames.')
        for line in checks(phases):
            print(line)


def checks(phases):
    """Provisional budgets: what 'no negative impact' means until the first runs refine it."""
    lines = []

    def check(ok, text):
        lines.append(('PASS  ' if ok else 'WARN  ') + text)
    closed = phases.get('closed')
    if closed:
        check(closed['cpu']['fw_service'] <= 1.0, f"panel closed: service {closed['cpu']['fw_service']:.2f}% of a core (budget 1%)")
        check(closed['cpu']['fw_panel'] <= 1.0 and closed['gpu_busy']['fw_panel'] <= 0.5,
              f"panel closed: helper {closed['cpu']['fw_panel']:.2f}% CPU, {closed['gpu_busy']['fw_panel']:.2f}% GPU (budget 1% / 0.5%)")
    for name in ('open-apps', 'page-tour', 'open-diagnostics', 'soak-open'):
        data = phases.get(name)
        if not data or not closed:
            continue
        check(data['cpu']['fw_panel'] + data['cpu']['fw_service'] <= 25.0,
              f"{name}: FrameWork {data['cpu']['fw_panel'] + data['cpu']['fw_service']:.1f}% of a core (budget 25%)")
        if data['compositor_gpu_p95'] is not None and closed['compositor_gpu_p95'] is not None:
            delta = data['compositor_gpu_p95'] - closed['compositor_gpu_p95']
            check(delta <= 1.0, f"{name}: compositor GPU p95 {delta:+.2f} ms vs closed (budget +1 ms)")
        if data['dropped_per_min'] is not None and closed['dropped_per_min'] is not None:
            delta = data['dropped_per_min'] - closed['dropped_per_min']
            check(delta <= 1.0, f"{name}: dropped frames {delta:+.1f}/min vs closed (budget +1/min)")
        if data['reprojected_pct'] is not None and closed['reprojected_pct'] is not None:
            delta = data['reprojected_pct'] - closed['reprojected_pct']
            check(delta <= 1.0, f"{name}: reprojected frames {delta:+.1f} points vs closed (budget +1)")
    after = phases.get('closed-after')
    if closed and after:
        if (closed['fps'] == 0) != (after['fps'] == 0) and closed['fps'] is not None and after['fps'] is not None:
            lines.append('INFO  SteamVR rendered frames in only one closed scene. Compare closed CPU and memory in the same headset state.')
        else:
            before_mib, after_mib = sum(closed['pss_mib'].values()), sum(after['pss_mib'].values())
            check(after['cpu']['fw_panel'] + after['cpu']['fw_service'] <= closed['cpu']['fw_panel'] + closed['cpu']['fw_service'] + 0.5,
                  'closed again: FrameWork CPU back to the closed level (within 0.5%)')
            check(after_mib - before_mib <= 25, f'closed again: FrameWork memory {after_mib - before_mib:+.0f} MiB (budget +25 MiB)')
    off = phases.get('service-off')
    if off and closed:
        lines.append(f"INFO  FrameWork running, panel closed vs off: system CPU {closed['cpu_system'] - off['cpu_system']:+.1f} points, "
                     f"Steam UI {closed['cpu']['steam_ui'] - off['cpu']['steam_ui']:+.1f}% of a core, "
                     f"GPU load {(closed['gpu_load'] or 0) - (off['gpu_load'] or 0):+.0f} points")
    return lines


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest='command', required=True)
    runner = sub.add_parser('run')
    runner.add_argument('--label', default='standalone')
    runner.add_argument('--seconds', type=int, default=60, help='per scene (20-600)')
    runner.add_argument('--soak', type=int, default=0, help='an extra open scene this long, for temperatures')
    runner.add_argument('--off-baseline', action='store_true')
    runner.add_argument('--no-scenes', action='store_true')
    reader = sub.add_parser('report')
    reader.add_argument('files', nargs='+')
    args = parser.parse_args()
    if args.command == 'report':
        report(args.files)
        return
    if not 20 <= args.seconds <= 600 or not 0 <= args.soak <= 3600 or not args.label.replace('-', '').isalnum():
        parser.error('--seconds 20-600, --soak 0-3600, and a label of letters, digits and dashes')
    run(args)


if __name__ == '__main__':
    main()
