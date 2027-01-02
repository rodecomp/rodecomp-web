# rodecomp-web

`upstream.lock` records the source baseline, not a verified browser release. Check out the game at `upstream/rodecomp` and plugins at `upstream/rodecomp-plugins` as independent detached revisions. The preview scenes have a plugins pin of their own, at `upstream/rodecomp-scenes`. Do not initialize the nested submodule. Treat all three trees as read-only. Keep private data under `private/` and generated output under `build/`.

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

`python scripts/verify.py --profile viewer --browser chromium` and the corresponding `client` command test separate P1 contract slices, not the interactive bundle. They also compare the cells of a circle from the original grid function, reject a wrong protocol version and block the module load on purpose, so one network error in the log is expected. Their exact omitted TU lists are in `build/overlay/<profile>/sources.json`. For the viewer's guarded source selections see `platform/{codec,ground,world}/generate.py`, `scripts/projection.py` and `scripts/viewer.py`. All other game translation units are outside this viewer.

## Install the web game for a server

The installer makes a folder that serves the game page and connects its players to one rAthena server with packet version 20260219. It needs Python 3.11 or newer; the first build also needs the setup above.

```sh
python install.py --build
```

It asks for the install folder, the game server's address and ports, the address players open and the plugins to turn on. Start the result with `start.bat` on Windows or `./start.sh` elsewhere. The answers are in `server.json`.

- **Dashboard:** `dashboard.bat` or `./dashboard.sh` in the installed folder opens a local page that looks and works like the window of `ro-plugins`, the desktop plugin manager: the same list, search, recommended plugins and setting controls, in English, Spanish and Portuguese. Changes are saved by themselves and reach the game when it is restarted. The game server and the page's address are behind the address at the top. From this checkout, `python local/dashboard.py` does the same and can also rebuild the game.
- **Live preview:** select a plugin in the dashboard and its preview starts, unless you turn that off in the menu. It plays the same scene as the desktop manager `ro-plugins`, with the game without the plugin left of a divider and the game with it on the right. Both sides follow the same mouse and keyboard. A changed setting restarts the preview. No game server is contacted. The scenes are the desktop manager's own code, from the version of the plugins that `upstream.lock` names under `scenes`; `scripts/preview_scenes.py` adapts it and `platform/plugins/preview` runs it.
- **Landing page pictures:** the page shows the animated scene in `local/art`. To use your own pictures, run the installer with `--art <folder>`, or set `art` in `server.json`, then restart the web game. `--art none` gives a plain background. It uses the files it finds: `background.webp` (wide), `phone.webp` (tall screens), `logo.webp` (transparent, instead of the written title), `crest.webp` (transparent wings, beside the main button, and above the title when there is no logo), `icon.png` (square, for the browser tab and the loading screen) and `scene.html` (an animated page shown instead of `background.webp` and `phone.webp`, with its WebP layers and `.bin` 3D models in the folder `scene`). Keep the upper middle of the backgrounds simple, because the title and the buttons cover it. Everyone who opens the page can download these files.
- **Plugins from the command line:** add a command to the dashboard, for example `./dashboard.sh list`, `info Zoom`, `enable Zoom`, `set Zoom Distance 840` or `export plugins.json`. `--help` lists them all. Restart the web game afterwards.
- **Change the server or plugins:** run `python install.py` inside the installed folder, or `python install.py <folder>` from this checkout, then restart it. Nothing is compiled.
- **Update the game or its plugins:** run `python install.py <folder> --build` from this checkout. New players get the new version when they open the page, and players in the game keep theirs. If the update changed `local/serve.py` or `gateway/`, restart the web game to use it.
- **Undo an update:** `python install.py --rollback` inside the installed folder returns to the version before.
- **Without questions:** `--yes` keeps every current answer; `python install.py --help` lists the options.

Browsers require HTTPS. For a public address, give the installer a certificate and its key, or let a web server such as nginx provide HTTPS and forward to this one, including WebSocket connections and the original `Host` header. A page set to `local` opens only on the same computer, with a certificate warning.

The web server in front must also send each visitor's address, because the limits against abuse count per address. For nginx, with the port the installer asked for:

```nginx
location / {
    proxy_pass http://127.0.0.1:8080;
    proxy_http_version 1.1;
    proxy_set_header Host $http_host;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection "upgrade";
    proxy_set_header X-Forwarded-For $remote_addr;
}
```

rAthena sees every web player at one address, the one of this web game. Its protections would then refuse all of them because of one: it refuses an address after 10 connections within 3 seconds, and bans its whole network after 7 wrong passwords. Before opening the page to others, change these in rAthena's `conf/import` and restart it:

- **`packet_conf.txt`:** `allow: <address of the web game>`. The web game itself then limits each visitor to 10 connections within 3 seconds.
- **`login_conf.txt`:** `ipban_dynamic_pass_failure_ban: no`. This also turns the ban off for desktop players, and the web game does not limit wrong passwords.
- **Server passwords:** change the default account that the login, character and map servers use between themselves, because web visitors can reach those ports.

The first page offers two ways to play:

- **Play now:** the game downloads the files it needs from your server while it runs and keeps them in the player's browser, so the next visit downloads only what is new or changed. The page shows how much is saved and can delete it. This needs a client folder on the server: enter it as **Game data folder** in the dashboard, or run the installer with `--data <client folder>`. Without one, only the second way is offered. Anyone who can open the page can download the archives, `System`, `SystemEN`, `AI`, `data`, `BGM` and `CustomUI` of that folder, so check that you may share them.
- **Use my game folder:** the player selects their own client folder, the one with `DATA.INI`, and the browser reads it. Nothing is uploaded, although the browser may ask to confirm an upload. The folder must be selected again each time the page loads.

Files are saved per browser and page address. A private window, a second tab, or a browser without room still plays, but downloads again. After you replace files in the folder, players get them the next time they open the page; a running game may ask to be reloaded. Do not change an archive in place while people play.

Both ways read GRF 3 archives, including encrypted entries, and follow the folder's `ReadDataFolderFirst` and `CustomPaths` desktop plugin settings.

Text needs a TrueType font with Korean characters, which every player downloads. The server finds Malgun Gothic on Windows and the `fonts-nanum` package on Debian or Ubuntu. Check that the font's licence allows this before opening the page to others, or choose another with `--font`.

The client answers the launcher's checks as the desktop plugins do: it accepts modified files, needs no patcher and has no GameGuard. The server has to do its own cheat checks. Web services, such as guild emblem upload and saved vending shops, are not available: every request fails to connect.

## Web game on GitHub Pages

`.github/workflows/pages.yml` builds the game with its plugins and publishes it with a dashboard, on every push to `main` and with **Run workflow** under Actions. There, **latest** takes the newest plugins and the game version they were made for instead of the ones in `upstream.lock`. The repository variable `RELAY` holds the relay's address, and `SERVER` the game server of players who open the page without a link; leave it out for none.

- **Server owners** open `dashboard/` on the site, enter their server, choose plugins and settings, and copy the players' link. The link contains all choices; nothing is stored on a server. To edit a link, put everything after its `?` behind the dashboard's address.
- **Players** open that link and select their own game folder, or click **Play now** when the server sends the game files (see below). **Create an account** on the page makes one on the server when rAthena's `login_conf.txt` has `new_account: yes`. The site has no game data; its landing page shows the scene in `local/art`.

The server is either a public one by name, such as `ro.example.com`, which the relay below reaches, or a Cloudflare Tunnel, such as `wss://play.example.com`, which needs no relay and hides the server's address. The tunnel needs one public hostname with three paths: `^/login$`, `^/character$` and `^/map$`, each with the service `tcp://<address>:<port>` of that server. It passes everything on, so change the default password that rAthena's servers use between themselves first, and do not put Cloudflare Access in front of it.

To offer **Play now** there too, run `python local/share.py <client folder> --origin https://rodecomp.github.io` beside the game server and give the tunnel a fourth path, `^/data/`, with the service `http://<address>:8080`. The page finds it by itself. This sends the same files as **Game data folder** above.

`python scripts/site.py --relay <address>` writes the same site to `build/site`, and `python tests/client/site.py` checks it.

## Relay on Cloudflare

`relay/` is a Cloudflare Worker with one Durable Object that carries a browser's connections to any public Ragnarok server with packet version 20260219, so that the server's owner has nothing to install.

It passes only what looks like the game: a login packet and a login server's answer first, then the character and map servers that the server before them named, through a signed pass for that visitor. It refuses private addresses, ports below 1024, pages that are not in `ORIGINS` and servers in `BLOCKED`. Cloudflare counts the limits in `relay/wrangler.jsonc` per location, so they are approximate. Two cooperating programs that imitate the game could still send other data through it.

It is made for Cloudflare's free plan. One object holds the connections of all players, because the daily allowance of 13,000 GB-s covers one object all day (about 11,000) but not one per player. The object stays near the place of its first connection, so players far from there have more delay. When a daily limit is used up, connections can fail until midnight UTC. Deploying a new version disconnects everyone. A player whose browser takes no data for 10 seconds is disconnected, so that the waiting data cannot fill the memory that all players share.

To use it, set `relay` in `server.json`, for example `"relay": {"address": "wss://rodecomp-relay.example.workers.dev", "server": "ro.example.com"}`, and restart the web game. Players then connect through the relay, and the `game` section is not used. A player can choose another server in the page's address: `?server=ro.example.com`, with `:port` when its login server is not on port 6900. `ORIGINS` in `relay/wrangler.jsonc` must name the page.

```sh
cd relay
npm install
npm test
npx wrangler secret put SECRET
npm run deploy
```

The test runs the Worker in Cloudflare's local runtime, and needs rAthena on this machine with the account `tester2`. Set `SECRET` to a long random text. rAthena sees Cloudflare's addresses instead of the players', so the changes to `login_conf.txt` and `packet_conf.txt` described above matter here too.
 To play through a local relay, start `npx wrangler dev --port 8787 --var SECRET:test ORIGINS:https://127.0.0.1:8444 ALLOW_PRIVATE:yes` there and run `tests/client/login.py` with `--relay ws://127.0.0.1:8787`.

## Client tests

```sh
python -m pip install websockets==13.1 cryptography==50.0.2 lz4==4.4.5 xxhash==3.7.0
python scripts/link_modes.py
python tests/client/check.py
python local/serve.py
python tests/client/login.py --content <client folder>
```

The first script compiles and links the client into `build/modes/`. The second checks in Chromium that startup passes the launcher's checks; with `--content` it also requires every `System` table of a client folder to load. `local/serve.py` runs the page from this checkout for a game server on the same machine. With `--content <client folder>` it reads the folder itself instead of asking in the page. `python tests/client/folder.py --content <client folder>` checks that both ways return the same files.

`tests/client/login.py` opens the login window in Chromium, types in both fields and saves screenshots to `build/login/`; look at them, since it only checks for errors and drawn frames. With `--account` and `--password` it also logs in and opens character selection; `--enter` then presses Game Start. `--play` also chats, casts a skill, fights and changes maps, `--disconnect` cuts the map connection and logs in again (`--cycles` repeats this), `--exit` leaves through the game menu, `--models` shows the Granny models, `--select` selects the folder in the page, `--address` tests a running installed copy, `--gpu` draws with the graphics card in Chromium, which otherwise draws in software, and `--browser firefox` runs the test in Firefox. Granny models are drawn by `platform/mode_granny.cpp`; one missing from the client folder appears as a placeholder sprite.

### Plugins

The build finds every plugin by its `plugin.toml`: the desktop ones in `upstream/rodecomp-plugins`, compiled from their unmodified sources, and the ones written for the browser in `platform/plugins/web`. To add one, put its folder there and run `python scripts/link_modes.py`. The build links each plugin that compiles and finds everything it needs in this client, after the plugins it depends on. It prints a reason for each one it leaves out and writes both lists to `build/modes/plugins/manifests.json`. Plugins that need DirectX, Windows or PC hardware are out of scope.

Graphics plugins draw through the desktop plugin RenderLayer, which uses the `reshade::api` interface. `platform/plugins/web/RenderLayer` provides that interface on WebGL 2 and translates the effects' shaders, so the effects need no browser version. A web plugin takes the place of a desktop one with `replaces = "<version>"` in its `plugin.toml`; a new desktop version stops the build until someone reviews it. The few desktop sources that have to differ here are changed by the exact replacements in `EDITS` in `scripts/plugin_units.py`, at present in Grass, ScreenFade, FixSkillWindowFps and CustomUI.

A plugin may bring a portable C++ library in the `[vendor]` table of its `plugin.toml`; `THIRD_PARTY` in `scripts/plugin_units.py` lists the ones that work here. Add the notice of each to `scripts/notices.py`. CustomUI reads its style files, `theme.rcss` and `<window>.rml`, from the `CustomUI` folder of the client folder when the game starts, and the browser keeps the window positions the player chose.

A browser cannot patch running code, so the linker routes every call of a hooked function through a slot, and `platform/plugins/host.cpp` provides the plugin API. `HookSystem` replaces Windows functions, so it works only for the few that this client has a version of: `SYSTEM` in `scripts/plugin_units.py` lists them. A plugin that changes any other is left out. A setting that names a file means one in the player's own client folder, under `System`, `SystemEN`, `AI`, `data` or `BGM`, for example `data/shop/0.bmp`; every player needs that file. Settings that name a folder are not supported. Linked means that a plugin can be turned on, not that its effect was checked in the game. The plugins that `ro-plugins` recommends are on by default, with its first settings, as far as they work in a browser; the build reads that list from its source. Four more that make the web game faster are on too: `ActorInstances`, `FastItemTable`, `ResourceNameCache` and `UiDrawCache`. The others are off; the dashboard and the installer change that. Change a plugin's settings in the dashboard or in `server.json`, for example `"settings": {"ActorLookup": {"Verify": true}}`. Page options do both for one visit, for example `https://127.0.0.1:8443/?ActorLookup=0` or `?ActorLookup.Verify=1`. Typing `/optimize on` or `/optimize off` in chat switches the enabled plugins while playing. `tests/client/login.py --crowd 100` compares both states with a crowd on screen; without `OptimizeSwitch` its two states are the same. `FixMinimapWindowFps` and `FixShortcutWindowFps` do not follow that command.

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
