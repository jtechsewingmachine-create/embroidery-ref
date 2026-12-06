"""List every Ink/Stitch @param (name, group, unit, default) by reading its source as text.

Usage: python tools/inkstitch_params.py path/to/inkstitch/lib/elements > params.md
Get the source with: git clone --depth 1 https://github.com/inkstitch/inkstitch.git
Nothing from Ink/Stitch is imported or run; the files are only parsed.
"""
import ast
import pathlib
import sys

KEYS = ("unit", "default", "group", "type")


def text(node):
    # _('Label') or a plain string -> the string; anything else -> its source
    if isinstance(node, ast.Call) and node.args and isinstance(node.args[0], ast.Constant):
        return str(node.args[0].value)
    if isinstance(node, ast.Constant):
        return repr(node.value) if not isinstance(node.value, str) else node.value
    return ast.unparse(node)


def params(path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and getattr(node.func, "id", None) == "param" and node.args:
            row = {"name": text(node.args[0]), "label": text(node.args[1]) if len(node.args) > 1 else ""}
            row.update({k.arg: text(k.value) for k in node.keywords if k.arg in KEYS})
            yield row


root = pathlib.Path(sys.argv[1])
print("| File | Group | Param | Label | Unit | Default |")
print("| --- | --- | --- | --- | --- | --- |")
for f in sorted(root.rglob("*.py")):
    for p in params(f):
        print(f"| {f.relative_to(root)} | {p.get('group', '')} | {p['name']} | {p['label']} "
              f"| {p.get('unit', '')} | {p.get('default', '(none)')} |")
