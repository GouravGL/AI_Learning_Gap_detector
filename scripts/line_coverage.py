from pathlib import Path
import sys
import dis
import types
import pytest

root = Path.cwd()
files = [root / "app.py"]
for name in ("agents","ai","database","datasets","engine","evaluation","frontend"):
    files.extend((root/name).glob("*.py"))
names = {str(f) for f in files}
seen = {name:set() for name in names}
mon = sys.monitoring
tool = 4
mon.use_tool_id(tool, "release line probe")

def started(code, _):
    if code.co_filename in names:
        mon.set_local_events(tool, code, mon.events.LINE)

def line(code, n):
    seen[code.co_filename].add(n)

mon.register_callback(tool, mon.events.PY_START, started)
mon.register_callback(tool, mon.events.LINE, line)
mon.set_events(tool, mon.events.PY_START)
sys.path.insert(0,str(root))
status = pytest.main(["-q"])
mon.set_events(tool, 0)

def executable(code):
    result={line for _,line in dis.findlinestarts(code) if line and line!=0}
    for child in code.co_consts:
        if isinstance(child, types.CodeType):
            result |= executable(child)
    return result

hit=total=0
for f in files:
    eligible=executable(compile(f.read_text(),str(f),"exec",dont_inherit=True))
    hit+=len(eligible & seen[str(f)])
    total+=len(eligible)
print(f"Observed source lines: {hit}/{total} ({hit/total:.1%})")
raise SystemExit(status)
