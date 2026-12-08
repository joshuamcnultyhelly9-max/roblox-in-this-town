# InThisTown tools: command sheet

Read this page instead of the source code. All commands run in this folder and use `py -3.11`. `python` on PATH is only the Store stub.

## Paths
- Tools: `<project>\tools` (e.g. `%USERPROFILE%\OneDrive\Desktop\InThisTown\tools`)
- Skill + videos: `..\skill` and `..\skill\videos\<video>\` (script.txt, voice.mp3, words.json, plan.json, hook.luau)
- Renders, outside OneDrive: `%USERPROFILE%\InThisTownRenders\<video>\{stills,frames,out}` (override with the `ITT_RENDERS` environment variable)
- Studio is picked from `config.json` (`{"place": "..."}`): a substring of the Studio name, file or place ID. Best is
  your town's cloud place ID (`"YOUR_PLACE_ID"` in the repo copy), which stays the same when the window is renamed or the place is saved as a file.
  Studio must be **visible and not covered** while capturing.

## Commands (measured times on this laptop: i5-10210U, Intel UHD, 150 % scaling)
| Step | Command | Time |
|---|---|---|
| Bridge (start once, leave running) | `py -3.11 bridge.py` (background) | ~5 s to connect |
| Run a Luau snippet or file | `py -3.11 studio.py "return 1+1"` / `py -3.11 studio.py file.luau` | 0.2-0.3 s per call |
| Resolve plan | `py -3.11 plan.py <video>` writes plan.resolved.json (+ hook.resolved.luau) and prints every anchor with its time and line | <1 s |
| Word -> all times | `py -3.11 plan.py <video> --words [word]` | <1 s |
| Load everything (also after a Studio restart) | `py -3.11 load.py <video> [--rebuild]` | ~2 s (+ ~1 s per new character) |
| Stills sheet | `py -3.11 stills.py <video> 0 1.7 3.4 ... --name sheet --cols 8` or `--every 1.0` | ~6 s per still |
| Render (background) | `py -3.11 render.py <video> [t0 t1] [--fps 30] [--force]` | **5.5-7.6 s/frame** measured (60 frames in 329 s and in 458 s); 1 s of video at 30 fps takes ~3-4 min |
| Assemble | `py -3.11 assemble.py <video> [t0 t1] [--src-fps 30] [--name x] [--no-captions]` | ~0.25 s per output frame (266 frames in 69 s; 60 frames in 54 s incl. loudness and phone copy) |
| Quality report | `py -3.11 report.py <mp4> [--compose <video>]` | ~10 s; compose ~0.3 s per 0.5 s sample |

Capture speed is the bottleneck: `screen_capture` takes **~4-5 s per frame** in a busy scene and 1.6 s on empty sky.
Studio's own `CaptureService` is just as slow, so the limit is Studio's screenshot on this graphics chip, not the tools.
For a 30 fps render, 1 s of video takes about 3-4 minutes (a 74 s video is about 4-5 hours). To save time, render at `--fps 15` and assemble with `--src-fps 15`:
each frame is shown twice, which halves the time. Check the result on the whip pans.

## Plan format (plan.json; every string starting with `@` is a word anchor)
- `"@salt#2+0.3"`: the 2nd "salt", its start time, +0.3 s. `.e` uses the end time (`"@salt#1.e"`), `"@end"` is the end of the voice.
  Common words appear several times: the resolver flags them, so check which line each anchor lands on.
- `range`: [t0, t1] of this place.
- `cast`: `{id: {skin, shirt, pants: [r,g,b], hair, hat (asset ids), shirtId, pantsId, words, wordsColor}}`.
  Built by code as R6 with Motor6D joints, a drawn face card (frames, no uploads) and a floating words sign
  (a SurfaceGui part that faces the camera; BillboardGuis are not captured).
- `beats`: `{id: [ ... ]}`, entries in time order:
  `{"t", "at":[x,z], "yaw"}` place a character (yaw 0 = facing -Z, 180 = facing +Z) ·
  `{"t0","t1","walk":[[x,z],...], "endYaw", "speed"}` ·
  `{"t0","t1","pose":{rArm,lArm (forward swing), rRaise,lRaise (sideways), rLeg,lLeg, nod, headTurn}}` ·
  `{"t0","t1","mood":"smile|shock|sad"}` · `{"t0","t1","talk":true}` (mouth moves) ·
  `{"t0","t1","sign":"text","signColor":[r,g,b]}` · `{"t","hide":true|false}`.
- `shots`: `[{t0, why, size?, fov?, stations:[{t, pos:[x,y,z], look:[x,y,z]|"id", fov?, ease?:"linear"}
  | {t, subject:"id", dist, yaw (world degrees; yaw = the character's facing yaw puts the camera in front), h?, lookDy?}]}]`.
  Between stations the camera eases, and directions are blended as yaw/pitch.
- Per-story extras: `hook.luau` next to the plan defines `_G.ITT.hook = function(t, camPos, camLook) ... end`,
  a pure function of t. Inside it, `@T(word#n+off)` placeholders are filled in with seconds.
- Checks printed by plan.py: unknown characters, shots without `why`, one static station over 3 s, two close-ups in a row.

## Query helpers (Luau through studio.py)
- Character state at t: `return game:GetService("HttpService"):JSONEncode(_G.ITT.charState("okafor", 5.3))`
- Camera at t: `return _G.frame(5.3)` returns "cx,cy,cz,lx,ly,lz". Afterwards run `_G.ITT.renderMode(false)` to set the camera back to Fixed.
- Ground height: `return _G.ITT.ground(x, z)` (skips characters, accessories and invisible parts).
- Composition: `return _G.ITT.composeRange(t0, t1, 0.5)` gives rows of `t,people,headShare,fov,camHeight`.

## Place: "Untitled Experience" (cloud place YOUR_PLACE_ID; game.Name "Place1")
LightingStyle Realistic, PrioritizeLightingQuality on (checked 23:27). AvatarJointUpgrade cannot be read by script: the user set it by hand.
- Town plaza around the origin: a sand square of about x -12..12, z -8..8 with benches, cobblestone around it, a tall brick tower
  north of it (-Z), brick houses east and west, a street with a bus stop and crossing south of it (+Z), lamp posts at the square's corners.
  Ground y is about 0.
- Earlier work in this place, kept as is: `workspace.Town` (Buildings, Props, Story, SwordStone, Superpower, RedEyes, BodySwap),
  `workspace.Cast` (leo stands at 0,0; mia, hero, tom and others are parked at y -500), `RIT_FX`, and Lighting `RIT_CC` / `RIT_Bloom`.
  **Leo stands in the middle of the plaza and appears in shots there.** Park him (y -500) before filming the plaza, or stage around him.
- My objects live only in `workspace.ITT` (Cast, Parked).

## Gotchas found while building (on top of the skill's troubleshooting.md)
- **Set `Camera.Focus` along with `Camera.CFrame`** (`setCam` does both). Otherwise `screen_capture` re-aims the edit camera
  at the old Focus, and every frame of a shot showed the floor. Stills looked fine by luck.
- The bridge picks the Studio again when StudioMCP answers "`studio_id` is not connected" (Studio reopened, place reloaded).
  If the user opens several Studio windows with similar names, set `config.json` to the place ID or the file name.
- Rigs from `CreateHumanoidModelFromDescription` have their pivot 4.5 studs above the feet, not 3: `makeChar` measures it
  (`c.feet`) and `place()` uses that. Before this fix the characters stood 1.5 studs deep in the ground. The smoke clip was rendered before it.
- When a Studio window is reopened, `_G` is empty: run `load.py <video> --rebuild`.
- The loudness numbers in report.py are not reliable for clips under ~3 s (the 2 s smoke clip read -18.5 LUFS after normalising).
- `screen_capture` needs `capture_id` ("ScreenCapture_N") and takes `camera_position` / `look_at_position` as **arrays**. The tools set the
  camera in Luau and capture without camera arguments.
- Read StudioMCP's stdout **buffered**. With an unbuffered pipe each 0.5 MB image took several seconds longer.
- Right after StudioMCP starts, `list_roblox_studios` often returns `[]` or `"name": null`; the client retries for ~15 s.
- A second StudioMCP client sees a different/empty list while the bridge owns the connection: use the bridge (`studio.connect()`).
- On Windows a second bridge could bind the same port silently, so bridge.py now refuses to start if port 8765 is taken.
  To stop it: `Get-CimInstance Win32_Process | ? CommandLine -match 'bridge.py' | % { Stop-Process -Id $_.ProcessId }`.
- Globals defined in one `execute_luau` call are not globals in the next one: always call `_G.frame(t)` and `_G.ITT...`.
- When Luau code is built inside Python strings, `\n` easily turns into a real line break inside a Luau string ("Failed to parse").
  Put snippets in .luau files.
- `StarterPlayer.AvatarJointUpgrade` cannot even be **read** by script (needs RobloxScript). Rigs from
  `CreateHumanoidModelFromDescription` came out with Motor6D joints, and posing by C0 works in Edit mode.
- `lightReset()` switches off only DepthOfField/Blur. `lightReset(true)` also switches off foreign colour effects (RIT_CC/RIT_Bloom);
  use that only once our own light preset exists.
- Viewport: Studio reports ViewportSize in logical pixels (991x429). Captures are 1.5x that (1487x644) because of 150 % scaling.
  The 9:16 crop is only ~362 px wide and looks soft. For finals: a portrait custom device in the Device Simulator and 100 % scaling while
  rendering (skill pipeline.md 2).
