"""Performance profiles stay inside the device's own frequency tables and always restore."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from framework import perf_profiles  # noqa: E402
from framework.cooling import PERFORMANCE_NAMES, validate_cooling  # noqa: E402

# The Frame's (SM8650) tables, as read on 2026-11-15.
CPU = {
    'policy0': ([364800, 787200, 1248000, 1804800, 2265600], 364800, 2265600),
    'policy2': ([499200, 1190400, 1920000, 2438400, 2515200, 3148800], 499200, 3148800),
    'policy7': ([480000, 1132800, 1939200, 2496000, 3052800], 480000, 3052800),
}
GPU = [231000000, 310000000, 422000000, 500000000, 629000000, 680000000, 770000000, 834000000, 903000000]


def fake_sys(root):
    for name, (table, low, high) in CPU.items():
        folder = root / 'devices/system/cpu/cpufreq' / name
        folder.mkdir(parents=True)
        (folder / 'scaling_available_frequencies').write_text(' '.join(map(str, table)) + ' \n')
        (folder / 'cpuinfo_min_freq').write_text(f'{low}\n')
        (folder / 'cpuinfo_max_freq').write_text(f'{high}\n')
        (folder / 'scaling_min_freq').write_text(f'{low}\n')
        (folder / 'scaling_max_freq').write_text(f'{high}\n')
    gpu = root / 'class/devfreq/3d00000.gpu'
    gpu.mkdir(parents=True)
    (gpu / 'available_frequencies').write_text(' '.join(map(str, GPU)) + '\n')
    (gpu / 'min_freq').write_text(f'{GPU[0]}\n')
    (gpu / 'max_freq').write_text(f'{GPU[-1]}\n')
    (root / 'class/devfreq/1d84000.ufshc').mkdir(parents=True)
    return root


class PerfProfileTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = fake_sys(Path(tmp.name))

    def read(self, relative):
        return int((self.root / relative).read_text())

    def test_names_match_the_settings_validation(self):
        self.assertEqual(tuple(perf_profiles.PROFILES), PERFORMANCE_NAMES)
        validate_cooling({'enabled': True, 'performance': 'responsive'})
        with self.assertRaises(ValueError):
            validate_cooling({'enabled': True, 'performance': 'overclock'})

    def test_every_profile_stays_inside_stock_tables(self):
        for name in perf_profiles.PROFILES:
            with self.subTest(name=name):
                for path, value in perf_profiles.plan(name, self.root):
                    folder = path.parent
                    if 'cpufreq' in str(path):
                        table = CPU[folder.name][0]
                        self.assertIn(value, table)
                        self.assertLessEqual(value, CPU[folder.name][2])
                    else:
                        self.assertIn(value, GPU)

    def test_battery_saver_caps_and_stock_restores(self):
        self.assertEqual(perf_profiles.current(self.root), 'stock')
        perf_profiles.apply('battery_saver', self.root)
        self.assertEqual(self.read('class/devfreq/3d00000.gpu/max_freq'), 629000000)
        self.assertEqual(self.read('devices/system/cpu/cpufreq/policy2/scaling_max_freq'), 1920000)
        self.assertEqual(self.read('devices/system/cpu/cpufreq/policy0/scaling_max_freq'), 1804800)
        self.assertEqual(perf_profiles.current(self.root), 'battery_saver')
        perf_profiles.apply('stock', self.root)
        self.assertEqual(self.read('class/devfreq/3d00000.gpu/max_freq'), 903000000)
        self.assertEqual(self.read('devices/system/cpu/cpufreq/policy2/scaling_max_freq'), 3148800)
        self.assertEqual(perf_profiles.current(self.root), 'stock')

    def test_responsive_raises_only_the_gpu_floor(self):
        perf_profiles.apply('responsive', self.root)
        self.assertEqual(self.read('class/devfreq/3d00000.gpu/min_freq'), 500000000)
        self.assertEqual(self.read('class/devfreq/3d00000.gpu/max_freq'), 903000000)
        self.assertEqual(self.read('devices/system/cpu/cpufreq/policy7/scaling_max_freq'), 3052800)

    def test_floor_above_a_lowered_ceiling_writes_in_a_safe_order(self):
        perf_profiles.apply('battery_saver', self.root)
        perf_profiles.apply('responsive', self.root)  # the new floor is above the old ceiling
        self.assertEqual(self.read('class/devfreq/3d00000.gpu/min_freq'), 500000000)
        self.assertEqual(self.read('class/devfreq/3d00000.gpu/max_freq'), 903000000)

    def test_unknown_profile_is_refused(self):
        with self.assertRaises(ValueError):
            perf_profiles.plan('turbo', self.root)


if __name__ == '__main__':
    unittest.main()
