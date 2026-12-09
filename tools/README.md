# Reference toolkit (Last Words run, Dec 2026)

A working Studio toolkit built with this skill on Windows, kept so later sessions can reuse it instead of rebuilding it.
**Read [TOOLS.md](TOOLS.md) first**: it is the command sheet, with measured times, the plan format and every gotcha found.

- Python 3.11 (`py -3.11`), `pip install -r requirements.txt`, ffmpeg and ffprobe on PATH.
- Talks to Roblox Studio through `StudioMCP.exe` directly (no Claude CLI needed); `bridge.py` keeps one shared connection.
- `config.json` picks the Studio window by place ID or name: replace `YOUR_PLACE_ID` with your own place ID.
- Frames go to `%USERPROFILE%\InThisTownRenders` (keep it outside OneDrive); set `ITT_RENDERS` to change it.
- Expects videos in `../skill/videos/<video>/` next to this folder (script.txt, voice.mp3, words.json, plan.json, optional hook.luau).
