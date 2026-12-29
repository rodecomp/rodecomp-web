# P0 reference and decision record

Use the source pair in `upstream.lock`. The owner supplied a working local KRo installation for comparison, not redistribution. Keep it separate from build inputs. Its recorded RendererCore 4.3.1, OpenGL 4.1.2 and DX12 5.6.5 differ from the 4.1.0 Core/OpenGL pins. Existing 1024×768 and 1920×1080 screenshots have no verified camera, seed, time or plugin provenance. One scene has since been compared with a Windows capture; see below. Owner targets: en_US, broad browser/OS support and low hardware requirements. Start with desktop Chromium, then exercise Firefox. The owner dropped Safari from the supported browsers on 2026-12-25. Record failures and unsupported environments; headless Chromium is not evidence for other browsers. Set hardware thresholds from measurements, not assumptions.

## Native comparison, 2026-12-24

`tests/client/native.py` captures `pay_fild01` at cell 137,170 from the Windows client on the owner's local server. The browser picture is `same-map-back.png` from `tests/client/login.py --play --gpu`. Both used the owner's archives, service type 0, OpenGL or WebGL on the same graphics card, yaw 0, pitch -45, distance 400 and fog on. The Windows window was 580×768 because the desktop was 576 pixels wide, so it is compared with the middle of the 1024×768 browser picture.

| Area without monsters, plants or windows | Pixels within 1 of 255 | Largest difference |
|---|---:|---:|
| Distant ground | 100.0% | 1 |
| Dirt | 100.0% | 1 |
| Ground beside the rock | 100.0% | 1 |
| Tree on the right | 100.0% | 0 |
| Rock | 99.8% | 51 |
| Tree on the left | 99.5% | 95 |

The larger differences in the last two rows were not traced to a cause. Elsewhere the pictures differ at monsters, plants, the cursor and the interface.

Not matched: animation time and random seed, monster positions, open windows, chat contents and window width. The Windows client used RendererCore 4.4.2 and RendererOpenGL 4.1.3, not the pinned versions. Only one outdoor scene was compared, so this does not show parity for other maps, effects, text or indoor lighting.

## Plugins pin replaced

On 2026-12-22 GitHub refused to serve the pinned plugins commit `90734ce4b24e1d9c74a000b4f7996d688186041b` (`not our ref`). The remote history has a commit with the same subject, dated 36 seconds later: `0376c3f8f27234abaf88b6357e85e7d05ed02415`. It is not the same content: 38 files differ, including `FrameStats.cpp` and `FrameStats.h` in RendererCore, whose version goes from 4.1.0 to 4.3.0. Both commits point to the same game commit.

With the old pin, `scripts/checkout.py` fails on a fresh machine and in CI, and `scripts/update.py --check` fails here. `upstream.lock` now uses the replacement. In an isolated copy it passed both clean profiles, every contract gate, the client link and the client startup check. The other files in `review/` were written against the old commit, so their plugin line numbers refer to it.

The layout review changed with the pin. The same 3,541 assertions exist in both versions: two moved from the CashShop plugin's `Plugin.cpp` to `ShopServices.h`, seven in RendererDX12 changed line, and the game's are identical. The browser port uses neither plugin.

The layout review now covers the game and the two plugin folders the port compiles from, RendererCore and RendererOpenGL: 3,363 assertions. They are identical in the old baseline and in plugins `39a7f13`, whose only new assertions are two in the Grass plugin. `scripts/client_roots.py` fails if a mode object starts using any other plugin folder.

## Update rehearsal, 2026-12-22

Run locally with `scripts/update.py --build --ci` in a throwaway snapshot, `build/rehearsal-ci2`, using the replacement plugins commit as the baseline. The report is `build/updates/tmp7fyrioc5/report.json` in that snapshot, with digest `e8437fff8527f836cd7f56b4fadfd797d77ae765c5e43a945a81c9ca5da235d4`. The 14 steps include the clean Debug and Release profiles, the contract gates, the client link and the startup refusal check. They do not include login or gameplay. Nothing was promoted, and the hosted CI workflow has not run.

| Candidate | Game | Plugins | Result |
|---|---|---|---|
| Baseline | `625f137` | `0376c3f` | All 14 steps passed |
| Default and plugin-only | `625f137` | `39a7f13` | All 14 steps passed with no change to the port |
| Game-only | `0d5b402` | `0376c3f` | Rejected by `python scripts/adapt.py --profile viewer`: unreviewed source membership |
| Combined | `0d5b402` | `39a7f13` | Rejected for the same reason |

An earlier run failed the plugins candidate because the layout review still covered every plugin. The game moved during the day, so the source comparison below is for `7768c80`, not `0d5b402`.

Game version `7768c80` adds `Archive/CGPak.cpp`, `Archive/CipherModeBase.cpp`, `Contents/Actors/ActorComdatAnchors.cpp` and Lua's `lua.c`, and removes `Archive/GPakCipherModeBase.cpp`. It also changes 80 units that have reviewed adaptations. Each of those needs review before that version can be accepted.

## Update rehearsal, 2026-12-29

Run locally with `scripts/update.py --build --ci` in a fresh clone, `build/rehearsal-1229`. The report is `build/updates/tmppzln7w0s/report.json` in that clone, with digest `099caf64412439acf8aa61dcf954fba2bd2d22b496cfed5d2f8f367fc84c83be`. Nothing was promoted.

| Candidate | Game | Plugins | Result |
|---|---|---|---|
| Baseline | `625f137` | `0376c3f` | All 14 steps passed |
| Default | `ede6967` | `0a65977` | Rejected by `python scripts/audit.py --all`: unreviewed compiler flag `/Zc:inline` |
| Game-only | `7fb14ce` | `0376c3f` | Rejected for the same reason |
| Plugin-only | `625f137` | `0a65977` | Rejected by `python scripts/viewer.py`: `RenderDevice.cpp` in RendererCore changed |
| Combined | `7fb14ce` | `0a65977` | Rejected for the same reason as game-only |

These rejections name only the first difference. Game version `7fb14ce` also adds and removes source files. In RendererCore, `Queues.cpp`, `Renderer.cpp` and `Renderer.h` changed too: queue entries are now pairs, and a DX12-only cache for opaque draws was added. Accepting either version needs that review.

A routine update was then replayed in a second clone, `build/rehearsal-routine`. Its only change was `upstream.lock`, which pointed at local mirrors whose newest commits were game `625f137` and plugins `39a7f13`. The plugins update passed all 14 steps, with no edit to the port or to either upstream checkout. The game did not change in this replay, so it does not show a routine game update. The report is `build/updates/tmp3655yiyp/report.json` in that clone, with digest `5d8d72c6a0ea9bd236fbc91cfde18a13f6695be74500ee3a74f28efe058b6c27`. The steps do not include login or gameplay, and the hosted CI workflow has still not run.

## Moving to game `ede6967` and plugins `0a65977`

Tried on 2026-12-29 in a separate clone, `build/next-pair`. The pins stay at `625f137` and `0376c3f`.

After `/Zc:inline` was reviewed, `audit.py --all` and `dependencies.py` completed. The unit list went from 988 to 985: 27 removed and 24 added. To see the later failures, the clone accepted the new unit list without a review. Of the 24 generator commands then run, 21 stopped. Each reports only its first difference.

The port pins 193 game files by hash that changed in this version. Ten were removed, two changed only in comments or layout, and 181 changed in code. `scripts/window_lifetimes.py` alone depends on 138 of the 193. Functions of the removed units mostly moved into other files, such as `GameActor.cpp`, `UIWindow.cpp` and `Replay.cpp`. This needs a file-by-file review of the port, followed by the full release checks and gameplay tests.

## Reproduction

Follow the README tool bootstrap. Run `python scripts/audit.py --all`, `python scripts/reproduce.py`, `python scripts/dependencies.py`, `python scripts/abi_review.py`, `python scripts/services.py`, then `python scripts/smoke.py`. The second compiler audit uses a new directory and checks six normalized outputs; require `verified.json` there. Both checks use read-only checkout mounts. The browser proof asserts all nine ordered grid points from upstream `GenerateRadialGrid` at center (3.5, -2), radius 1. Clang ignores two `__stdcall` annotations on unrelated UI declarations; no Windows ABI compatibility is implied.

At this pin 34/928 Source and 52/60 ThirdParty files passed syntax only. One additional desktop probe passed. Of 989 probes, 775 reported missing `windows.h`, 433 unknown `__forceinline` and 338 disabled `__declspec`. Counts overlap. See `build/reports/diagnostics.json` for callers and exact commands. First reproduction from the port root:

```sh
python scripts/sandbox.py em++ -x c++ -fsyntax-only -DNOMINMAX -DWIN32_LEAN_AND_MEAN -Iupstream/rodecomp/Source -Iupstream/rodecomp/ThirdParty/jsoncons/include -Iupstream/rodecomp/ThirdParty/zlib -fexceptions -DNDEBUG -std=c++20 upstream/rodecomp/Source/Archive/GPak.cpp
```

Expected failure: `Source/Archive/PakFile.h:6` cannot include `windows.h`. Start P1 with a browser-only exact-width compatibility surface for the selected slice. Do not select Windows backends globally or relax external layouts. For service risks see `services.md`: launch integrity and account provider requirements are a release gate. Require a supported web integration from an authorized operator; no always-success substitutes. Use synthetic byte streams only until approved.

## Offline fixture contract

Install `python -m pip install fonttools==4.67.0` and run `python scripts/fixtures.py`. The generated `build/fixtures/probe-v1/manifest.json` identifies local authored data by SHA-256. No commercial content, server, proprietary animation or video is needed to inspect this pack. Compare against these fixed expectations, not against an automatically regenerated screenshot:

- RSW 2.1: one marker at (2.5, 0, 2.5), 1,365 spatial nodes. Exactly one distinct RSM 1.4 model, one placement, one triangle with `corners.bmp`. Zero RSM2, GR2 and BIK. This counts the synthetic pack only, not a production map.
- GND 1.7: 4×4 flat grid, unique top indices 0–15, alternating luminance 255 and 128, texture slot 1. GAT 1.2: 8×8, cell (4,4) blocked, others walkable.
- BMP: top row red/green, bottom blue/white. Read row padding, convert BGR, reject a flipped or red/blue-swapped reference.
- SPR 2.0: two indexed 4×4 frames with transparent background and different palette indices. ACT 2.5: one action, image indices 0 then 1, horizontal offsets 0 then 1, speed 4. Verify progression through the original decoder before declaring rendering parity.
- Authored font has only space and `T`, both with advance 600/1000 em. Audio is 800 unsigned mono PCM samples at 8 kHz, alternating 160 and 96 every eight samples. These are isolated probes, not a complete en_US font or production audio set.

## External gates

The owner replaced independent PR review with local solo review. Both sweeps agreed on all six outputs and source trees; the first missing-header diagnostic was replayed separately. The audit reports syntax only, excludes MSVC forced linkage headers explicitly and does not establish profile readiness. The browser test is a real function proof, not a map benchmark. Continue offline engineering. Before native comparisons obtain a matched executable, plugins and fixture, and record camera, viewport, seed, timing and locale. Before online verification obtain a cooperating operator, permitted client and content profile, approved route and login contracts, secure test-account provisioning, plus service and distribution terms. Do not collect secrets in issue text. No external deployment or public PR is authorized by this record.
