"""Each sub-package is one independent tool (a tab in the app).

A tool imports only from ``core`` — never from another tool — and contains:
  tool.py   TOOL = ToolSpec(...): its name, tab order and widget class
  logic.py  the work, with no window code (usable from the command line and tests)
  ui.py     the tab
  cli.py    command-line entry (python -m tools.<name>)
  tests/    its own tests (python -m pytest tools/<name>)
"""
