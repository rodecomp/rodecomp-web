# Test matrix

Results of 2026-12-29 on the owner's Windows machine, for game `625f137` and plugins `0376c3f`. This is not a release approval.

| Build | ID |
|---|---|
| Offline viewer | `70656aa3f00c9c1b`, WASM SHA-256 `e4d20a1e350a9c7f7dbc6bb86109095cc805f91adf6d4791d2fc207a2122fb94` |
| Earlier release client | WASM SHA-256 starting with `2007d99845cdfd13` |
| Earlier local test client | WASM SHA-256 starting with `1937577d53a04ae8` |

The two client builds have since been merged into one, which has its own section below.

The contract records are in `build/evidence/<viewer WASM SHA-256>/`. Each one names the pins, the commands and the hash of its log. Console output is in `build/gates/`. Both folders stay out of git.

| Gate | Check | Result | Limit |
|---|---|---|---|
| Source purity | `audit.py`, `verify.py --compare`, `contracts.py` compare the inputs before and after | Passed | |
| Inventory | `audit.py --all` | Passed | |
| Adapter | `adapters` contract | Passed | Authored fixtures |
| Build | `verify.py --compare`: clean and incremental, Debug and Release, identical WASM | Passed | Covers the small `viewer` and `client` test programs. The full release client linked without unresolved symbols, and three builds in fresh clones gave the same WASM, JavaScript and 822 objects as the working copy. It has one optimized configuration and no Debug build |
| ABI | `platform` and `angles` contracts | Passed | |
| VFS | `assets` contract, including an archive offset above 2 GiB, cancellation and lost quota | Passed | |
| WebGL | `gpu` contract, `browser_matrix.py` | Passed in Chromium (software and a desktop graphics card) and Firefox | The exact pixel tests are the contract's; the browser matrix checks the viewer scene |
| Map | `check_viewer.py`, `measure.py` | Passed | Authored map; five loads of the same map |
| UI | `ui` contract | Passed | Chromium only |
| Gateway | `transport` contract | Passed | Synthetic streams |
| Gameplay | `tests/client/login.py` with KRo data | Passed in Firefox and Chromium; see [operations](operations.md) | A kill was not checked |
| Upgrade | `update.py --build --ci`, see [baseline](baseline.md); `rehearse.py` | A plugins update passed, newer versions were rejected. An incomplete release was blocked and the previous one restored while three viewers and a connection stayed open | No game update has passed. The rollback rehearsal covers the offline viewer; its two versions contain the same code |

## Viewer measurements

`measure.py` ran in Chromium 153 with software rendering at 860×650, on the authored map.

| Measure | Result | Limit |
|---|---:|---:|
| First frame, cold | 593 ms | 1,000 ms |
| First frame, after a reload | 102 ms | none set |
| 95th percentile frame interval, last sample | 20.3 ms | 33.3 ms |
| WASM heap | 16,973,824 bytes | 33,554,432 bytes |

Heap and texture count did not change over the five loads. These limits apply to the viewer only; those for the full client are in [operations](operations.md).

## Full client startup

One run per browser with KRo data, from the start of the worker to the login screen, headless on the same machine: 17.3 seconds in Firefox 155 and 15.1 seconds in Chromium 153. Loading the English item table took about 5.8 and 5.0 seconds of that. The agreed limit is 20 seconds.

## Installed copy

On 2026-12-29 `install.py` made a copy of the merged client, and its questions set the game server, page address, port and plugins. The page and the game server were both reached through the machine's network address, with a self-made certificate. OptimizeSwitch and ActorLookup were on. Firefox 155 and Chromium 153, both headless, passed login, chat, a skill, map changes, character selection and exit, at 74.7 and 3.4 frames per second; Chromium drew in software. Wrong addresses, ports and plugin names were refused without changing the settings. A public address, a trusted certificate, a reverse proxy and an installation on Linux were not tested.

## Not covered

- Hosted CI first passed on 2026-12-29, for port commit `4549d0d`, on Ubuntu 24.04. Its release client matched the Windows and Debian builds byte for byte. It does not cover login, gameplay or real client data.
- WebKit is not supported: the viewer stopped with its missing-features message.
- Native parity, distribution rights and the services listed in [services](services.md) are not approved.
