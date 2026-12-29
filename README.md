# rodecomp-web

`upstream.lock` records the source baseline, not a verified browser release. Check out the game at `upstream/rodecomp` and plugins at `upstream/rodecomp-plugins` as independent detached revisions. Do not initialize the nested submodule. Treat both trees as read-only. Keep private data under `private/` and generated output under `build/`.

## Setup

Use Python 3.11.6 in a fresh virtual environment and Docker with Linux amd64 containers. On Windows share this drive with Docker Desktop. In Linux CI use a case-sensitive checkout, a runner with Docker access and the same commands; add `--with-deps` to the Playwright install on a fresh Linux runner. No Windows game installation or MSVC objects are needed.

```sh
python -V
python scripts/checkout.py
python -m pip install playwright==1.63.0
python -m playwright install chromium --only-shell
python scripts/sandbox.py sh -ec 'emcc -v; node --version'
```

The Linux image `emscripten/emsdk:4.0.10` is pinned by digest `sha256:90b757eb11fa9a0e3ce4d2d9f76d932a56018e4accc37b5a28b2783751e60eb7` in `scripts/sandbox.py`. Expect Clang 21.0.0git (8f7e57485ee7), Node 22.16.0 and Chromium 153.0.8010.12. Cache the Docker image and Playwright's browser directory (`%LOCALAPPDATA%/ms-playwright` or `~/.cache/ms-playwright`).

The sandbox checks both detached source trees before and after compilation, records Git tree hashes in `build/inputs.json`, and mounts only `build/` writable within the checkout.

For the [compiler audit, offline fixtures and review gates](review/baseline.md), use a fresh checkout. `scripts/checkout.py` fetches missing pins only. If an existing checkout is dirty or mismatched it stops without resetting it.

## Offline map viewer

From the downstream repository root, use the Python environment, Docker and Chromium setup above. No native client or game service runs during this test. Prepare the locally authored fixture and build the viewer:

```sh
python -m pip install -r adapters/parser-requirements.txt fonttools==4.67.0 Pillow==13.0.0
python scripts/fixtures.py
python scripts/viewer.py
python scripts/check_viewer.py
python scripts/viewer.py --serve
```

Open <http://127.0.0.1:8765/> in desktop Chromium with WebGL 2, WASM SIMD, worker canvas transfer and folder selection. Select **Open fixture folder** and choose `build/fixtures/probe-v1` (not its `data` subdirectory). Drag to pan, scroll to zoom, use Rotate and Reset view, or switch to Sprite detail. Restart replaces the canvas and worker. If a local file is missing or stale, regenerate the fixture and rebuild. The server exposes `build/viewer/` only, not the selected files. Do not copy game archives there.

This is a fixed offline proof, not a general KRo viewer. It checks the selected BMP, SPR, ACT, GND, GAT, RSW and RSM bytes against the build's fixture hashes. It supports a 4×4 top-face world, two lightmaps, one static translation-only triangle model and one animated sprite. The fixture uses no game data. Desktop shader and queue logic, selected resource readers, projection and visibility are reused. The browser owns scheduling and submission. No full game loop, Windows DLLs, desktop renderer factory, native effects, animated Granny models, water, walls, full UI, accounts, remote assets or game networking are enabled. The installed KRo archive is not the supported plain fixture format. Native parity is unverified.

`python scripts/verify.py --profile viewer --browser chromium` and the corresponding `client` command test separate P1 contract slices, not the interactive bundle. They also compare nine points from the original radial grid function, reject a wrong protocol version and block the module load on purpose, so one network error in the log is expected. Their exact omitted TU lists are in `build/overlay/<profile>/sources.json`. For the viewer's guarded source selections see `platform/{codec,ground,world}/generate.py`, `scripts/projection.py` and `scripts/viewer.py`. All other game translation units are outside this viewer.

## Full client startup

The full client links and loads, but it is not playable. It does not include GameGuard. Startup stops at the signed file list check, which has no approved browser provider.

```sh
python scripts/link_modes.py
python tests/client/check.py
python tests/client/check.py --content <client folder>
```

The first command compiles and links the native modes into `build/modes/modes.wasm`. The second checks in Chromium that startup stops at the signed file list. With `--content`, the check also mounts the `System` tables from a local client folder and requires all of them to load. The files are served on the loopback address for the test only and are not copied.

## Local test client

This separate build is for an rAthena server on the same machine, with packet version 20260219 and login, character and map ports 6900, 6121 and 5121. It replaces GameGuard, the signed file check, the process check and the patcher switch with stand-ins that verify nothing, and works only on a page served from `https://127.0.0.1`. It is not part of a release.

```sh
python -m pip install websockets==13.1 cryptography==50.0.2 lz4==4.4.5 xxhash==3.7.0
python scripts/link_modes.py --local
python local/serve.py
python tests/client/login.py --content <client folder>
```

The server needs the `openssl` command and a TrueType font with Korean characters. It finds Malgun Gothic on Windows and the `fonts-nanum` package on Debian or Ubuntu; elsewhere pass `--font <file>`.

The third command prints the page address. The page asks for the client folder, the one with `DATA.INI`, and reads it in the browser; nothing is uploaded, although the browser may ask to confirm an upload. The folder must be selected again each time the page loads. With `--content <client folder>` the server reads the folder instead and sends each file when the game opens it. Both ways read GRF 3 archives, including encrypted entries, and follow the folder's `ReadDataFolderFirst` and `CustomPaths` desktop plugin settings. `python tests/client/folder.py --content <client folder>` checks that both return the same files.

The last command opens the login window in Chromium, types in both fields and saves screenshots to `build/login/`; look at them, since it only checks for errors and drawn frames. With `--account` and `--password` it also logs in to the local server and opens character selection; `--enter` then presses Game Start. `--play` also chats, casts a skill, fights and changes maps, `--disconnect` cuts the map connection and logs in again (`--cycles` repeats this), `--exit` leaves through the game menu, `--models` shows the Granny models, `--select` selects the folder in the page, `--gpu` draws with the graphics card in Chromium, which otherwise draws in software, and `--browser firefox` runs the test in Firefox. Web requests always fail to connect. Granny models are drawn by `platform/mode_granny.cpp`; one missing from the client folder appears as a placeholder sprite.

### Plugins

The local client links the desktop plugins named in `SELECTED` in `scripts/plugin_units.py`, compiled from their unmodified sources in `upstream/rodecomp-plugins`. The linker routes every call of a function they hook through a slot, and `platform/plugins/host.cpp` provides the plugin API. Typed hooks of game functions and number or on/off settings work. `Replace`, `HookSystem`, `HookNamed` and text settings do not, and there is no plugin manager. The linked plugins are off by default, because none made the measured scene faster. Page options turn them on or change a setting, for example `https://127.0.0.1:8443/?ActorLookup=1&ActorLookup.Verify=1`. With `?OptimizeSwitch=1`, typing `/optimize on` or `/optimize off` in chat switches the enabled plugins while playing. `tests/client/login.py --crowd 100 --query "?OptimizeSwitch=1&ActorLookup=1"` compares both states with a crowd on screen; without `OptimizeSwitch` its two states are the same.

## Ownership

| Paths | Responsible role |
| --- | --- |
| `upstream/`, `upstream.lock`, `scripts/`, `build/` | Build and release engineering |
| `adapters/`, `compat/include/`, `compat/src/` | Source adapter engineering |
| `platform/`, `web/` | Browser platform engineering |
| `renderer/RendererWebGL/` | Graphics engineering |
| `tools/assets/` | Content engineering |
| `gateway/` | Network and server engineering |
| `tests/` | Feature owners, with release engineering responsible for cross-profile gates |
