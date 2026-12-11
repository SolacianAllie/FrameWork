"""tools/check_code.py: the repository is clean, and the checks find what they are for."""
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import check_code  # noqa: E402


class CodeCheckTests(unittest.TestCase):
    def test_repository_has_no_undefined_names_unused_imports_or_unparsable_scripts(self):
        result = subprocess.run([sys.executable, str(ROOT / 'tools/check_code.py')], capture_output=True, text=True,
                                check=False)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_shell_scripts_and_modules_that_do_not_parse_are_found(self):
        import tempfile
        with tempfile.TemporaryDirectory() as root:
            good, bad = Path(root) / 'good.sh', Path(root) / 'bad.sh'
            good.write_text('if true; then echo ok; fi\n')
            bad.write_text('if then\n')
            self.assertEqual(check_code.check_shell([str(good)]), [])
            self.assertEqual(len(check_code.check_shell([str(bad)])), 1)
            module = Path(root) / 'broken.mjs'
            module.write_text('import { x } from "./y.mjs";\nexport const = 1;\n')
            if check_code.shutil.which('node'):
                self.assertEqual(len(check_code.check_javascript([str(module)])), 1)
        self.assertIn('install.sh', check_code.tracked('.sh'))

    def test_undefined_names_are_found_in_every_function_and_lambda(self):
        source = '''import os
TOP = 1
try:
    import json
except ImportError:
    json = None
def outer():
    global LATER
    LATER = 2
    return [lambda: missing_in_lambda + TOP + LATER + len(os.sep) + json.dumps(1)]
class Thing:
    def method(self):
        return missing_in_method, __file__
'''
        self.assertEqual(set(check_code.undefined_names('x.py', source)), {'missing_in_lambda', 'missing_in_method'})

    def test_unused_imports_unless_kept_on_purpose(self):
        source = '''import os
import sys  # noqa: E402,F401
import json  # noqa: E402
from pathlib import (Path,
                     PurePath)  # noqa: F401
import re
re.compile('x')
'''
        self.assertEqual(set(check_code.unused_imports('x.py', source)), {'os', 'json'})


    def test_one_statement_per_line(self):
        source = """a = 1; b = 2
if a: b = 3
for x in (): pass
try: a = 4
except ValueError: pass
else: a = 5
if a:
    b = 6
else:
    b = 7
text = 'x; y: z'
f = lambda v: v
"""
        self.assertEqual(check_code.crowded_lines('x.py', source), [1, 2, 3, 4, 5, 6])

if __name__ == '__main__':
    unittest.main()
