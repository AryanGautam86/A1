# A1 laptop control (Windows)

Carries out A1's commands on this laptop. Open it with `start.cmd`. Set-up: see the main README.

| File | Does |
|---|---|
| `safety.py` | Which apps, buttons and fields are allowed. Unknown means "ask" |
| `session.py` | Time limit, number of steps, pause and stop |
| `agent.py` | The fixed list of commands. Every rule is checked again here |
| `screen.py`, `apps.py`, `system.py` | Windows accessibility, apps, and volume or battery |
| `link.py`, `main.py` | Connection to A1, and the window |

Settings are in `%LOCALAPPDATA%\\A1\\companion.json`. The key in it is encrypted by Windows.
Rules: docs/FRD.md, section 8.2.
