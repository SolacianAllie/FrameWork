from pathlib import Path
import os, shutil, subprocess, tempfile, unittest

ROOT = Path(__file__).resolve().parents[1]


class EisTests(unittest.TestCase):
    def test_current_regions_route_the_right_monitor_after_resize(self):
        if not shutil.which('g++') or not shutil.which('pkg-config'):
            self.skipTest('requires native build tools')
        packages = ['Qt6Core', 'libei-1.0', 'libeis-1.0']
        if subprocess.run(['pkg-config', '--exists', *packages]).returncode:
            self.skipTest('requires Qt and libei/libeis development packages')
        headers = os.environ.get('FRAMEWORK_OPENVR_HEADERS', '/tmp/framework-openvr-sdk')
        if not Path(headers, 'openvr.h').is_file():
            self.skipTest('requires OpenVR SDK headers')
        flags = subprocess.check_output(['pkg-config', '--cflags', '--libs', *packages], text=True).split()
        with tempfile.TemporaryDirectory() as tmp:
            binary = str(Path(tmp) / 'eis-test')
            built = subprocess.run(['g++', '-std=c++17', '-O2', '-Wall', '-Werror', '-pthread', '-fPIC', '-I' + headers, str(ROOT / 'tests/screens_eis_test.cpp'), *flags, '-o', binary], capture_output=True, text=True)
            self.assertEqual(built.returncode, 0, built.stdout + built.stderr)
            result = subprocess.run([binary], capture_output=True, text=True, timeout=10)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn('Distinct EIS monitor regions', result.stdout)


if __name__ == '__main__':
    unittest.main()
