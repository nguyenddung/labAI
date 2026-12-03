"""Completed Day 14 evaluation solution.

The canonical implementation stays in ``template.py`` so the runnable lab
file and submitted module cannot drift apart.  Executing it in this module's
namespace also supports the lab's direct file-based test loader.
"""

from pathlib import Path

_source = Path(__file__).resolve().parent.parent / "template.py"
exec(compile(_source.read_text(encoding="utf-8"), str(_source), "exec"), globals())
