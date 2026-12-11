#!/usr/bin/env python3
"""Static checks with the standard library only, run by tests/test_code_checks.py (and CI).

Python: names a module reads but never defines (from its bytecode, so every function and lambda is
covered), imports it never uses, and lines holding more than one statement (`a; b`, `if x: y`). An
import kept on purpose (a re-export) is marked on its line with `# noqa: F401`, as for ruff.
JavaScript: every script parses (`node --check`). Shell: every script parses (`bash -n`).

Usage: tools/check_code.py [paths...]   (default: every tracked .py, .js, .mjs and .sh file)
"""
import ast
import builtins
import dis
import io
import shutil
import subprocess
import sys
import tokenize
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODULE_NAMES = {'__file__', '__name__', '__doc__', '__spec__', '__loader__', '__package__',
                '__builtins__', '__path__', '__annotations__', '__dict__', '__module__', '__qualname__',
                '__class__', '__debug__', '__conditional_annotations__', '__annotate__',
                '__classdictcell__', '__static_attributes__', '__firstlineno__'}


def tracked(suffix):
    try:
        out = subprocess.run(['git', 'ls-files', '*' + suffix], cwd=ROOT, capture_output=True, text=True,
                             check=True).stdout
    except (OSError, subprocess.CalledProcessError):
        return sorted(p.relative_to(ROOT).as_posix() for p in ROOT.rglob('*' + suffix) if '.git' not in p.parts)
    # Tracked and still present (a deletion not yet committed is still listed).
    return [line for line in out.splitlines() if line and (ROOT / line).is_file()]


def module_definitions(tree):
    """Names bound at module level: imports, assignments, defs and classes (also inside if/try/with)."""
    names = set()
    for node in tree.body:
        stack = [node]
        while stack:
            item = stack.pop()
            if isinstance(item, (ast.Import, ast.ImportFrom)):
                for alias in item.names:
                    names.add((alias.asname or alias.name).split('.')[0])
            elif isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                names.add(item.name)
                continue  # their bodies are not module scope
            elif isinstance(item, ast.Name) and isinstance(item.ctx, (ast.Store, ast.Del)):
                names.add(item.id)
            elif isinstance(item, ast.ExceptHandler) and item.name:
                names.add(item.name)
            elif isinstance(item, ast.MatchAs) and item.name:
                names.add(item.name)
            stack.extend(ast.iter_child_nodes(item))
    return names


def undefined_names(path, source):
    tree = ast.parse(source, path)
    if any(isinstance(n, ast.ImportFrom) and any(a.name == '*' for a in n.names) for n in ast.walk(tree)):
        return {}
    defined = module_definitions(tree) | MODULE_NAMES
    code = compile(source, path, 'exec')
    stored, loads = set(), {}

    def walk(block):
        for instruction in dis.get_instructions(block):
            if instruction.opname in ('STORE_GLOBAL', 'DELETE_GLOBAL'):
                stored.add(instruction.argval)
            elif instruction.opname in ('LOAD_GLOBAL', 'LOAD_NAME', 'LOAD_FROM_DICT_OR_GLOBALS'):
                loads.setdefault(instruction.argval, instruction.positions.lineno if instruction.positions else 0)
        for constant in block.co_consts:
            if isinstance(constant, types.CodeType):
                walk(constant)
    walk(code)
    # LOAD_NAME also reads class-body names (methods defined above in the same class body).
    class_names = {t.id for c in ast.walk(tree) if isinstance(c, ast.ClassDef)
                   for s in c.body for t in ast.walk(s) if isinstance(t, ast.Name) and isinstance(t.ctx, ast.Store)}
    class_names |= {s.name for c in ast.walk(tree) if isinstance(c, ast.ClassDef) for s in c.body
                    if isinstance(s, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))}
    return {name: line for name, line in loads.items()
            if name not in defined and name not in stored and name not in class_names and not hasattr(builtins, name)}


def kept(line):
    """`# noqa` alone, or a `# noqa:` list naming F401: an import kept on purpose."""
    if '# noqa' not in line:
        return False
    codes = line.split('# noqa', 1)[1].strip()
    return not codes.startswith(':') or 'F401' in codes


def unused_imports(path, source):
    tree = ast.parse(source, path)
    lines = source.splitlines()
    used = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
    used |= {n.value.id for n in ast.walk(tree) if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name)}
    exported = set()
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == '__all__' for t in node.targets):
            exported |= {e.value for e in getattr(node.value, 'elts', []) if isinstance(e, ast.Constant)}
    # String annotations and type comments name things too.
    strings = ' '.join(n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str))
    unused = {}
    for node in tree.body:
        if not isinstance(node, (ast.Import, ast.ImportFrom)) or (isinstance(node, ast.ImportFrom) and node.module == '__future__'):
            continue
        span = lines[node.lineno - 1:(node.end_lineno or node.lineno)]
        if any(kept(line) for line in span):
            continue
        for alias in node.names:
            name = (alias.asname or alias.name).split('.')[0]
            if name not in used and name not in exported and name not in strings.split():
                unused[name] = node.lineno
    return unused


COMPOUND = (ast.If, ast.For, ast.AsyncFor, ast.While, ast.With, ast.AsyncWith, ast.Try, ast.FunctionDef,
            ast.AsyncFunctionDef, ast.ClassDef, ast.ExceptHandler)


def crowded_lines(path, source):
    """Lines holding more than one statement: `a; b`, or a block's body on its header's line."""
    tree = ast.parse(source, path)
    found = set()
    for node in ast.walk(tree):
        if isinstance(node, COMPOUND) and node.body and node.body[0].lineno == node.lineno:
            found.add(node.lineno)
        for field in ('body', 'orelse', 'finalbody'):
            block = getattr(node, field, None)
            if isinstance(block, list):
                found |= {b.lineno for a, b in zip(block, block[1:])
                          if isinstance(a, ast.stmt) and isinstance(b, ast.stmt) and a.end_lineno == b.lineno}
    # `else:`, `try:` and `finally:` have no node of their own: their tokens are read instead.
    tokens = [t for t in tokenize.generate_tokens(io.StringIO(source).readline)
              if t.type not in (tokenize.COMMENT, tokenize.NL, tokenize.INDENT, tokenize.DEDENT)]
    for keyword, colon, after in zip(tokens, tokens[1:], tokens[2:]):
        if keyword.type == tokenize.NAME and keyword.string in ('else', 'try', 'finally') and \
                colon.string == ':' and after.type != tokenize.NEWLINE:
            found.add(keyword.start[0])
    return sorted(found)


def check_python(paths):
    problems = []
    for path in paths:
        source = (ROOT / path).read_text('utf-8')
        try:
            undefined = undefined_names(path, source)
            unused = unused_imports(path, source)
            crowded = crowded_lines(path, source)
        except SyntaxError as exc:
            problems.append(f'{path}:{exc.lineno}: syntax error: {exc.msg}')
            continue
        problems += [f'{path}:{line}: undefined name {name!r}' for name, line in sorted(undefined.items(), key=lambda i: i[1])]
        problems += [f'{path}:{line}: unused import {name!r}' for name, line in sorted(unused.items(), key=lambda i: i[1])]
        problems += [f'{path}:{line}: more than one statement on the line' for line in crowded]
    return problems


def check_javascript(paths):
    node = shutil.which('node')
    if not node:
        return []
    problems = []
    for path in paths:
        result = subprocess.run([node, '--check', str(ROOT / path)], capture_output=True, text=True, check=False)
        if result.returncode:
            problems.append(f'{path}: {result.stderr.strip().splitlines()[-1] if result.stderr.strip() else "does not parse"}')
    return problems


def check_shell(paths):
    problems = []
    for path in paths:
        result = subprocess.run(['bash', '-n', str(ROOT / path)], capture_output=True, text=True, check=False)
        if result.returncode:
            problems.append(f'{path}: {result.stderr.strip().splitlines()[-1] if result.stderr.strip() else "does not parse"}')
    return problems


def main(argv):
    # The panel's ui/ parts are fragments of one script: main_ui.js, built from them, is checked.
    paths = argv or [p for p in tracked('.py') + tracked('.js') + tracked('.mjs') + tracked('.sh') if '/ui/' not in p]
    problems = check_python([p for p in paths if p.endswith('.py')]) + \
        check_javascript([p for p in paths if p.endswith(('.js', '.mjs'))]) + \
        check_shell([p for p in paths if p.endswith('.sh')])
    for problem in problems:
        print(problem)
    return 1 if problems else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
