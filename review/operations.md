# Offline viewer operating guide

Follow the [clean setup and import instructions](../README.md). Local testing only. The owner approved continuing offline client engineering with the authored baseline. That decision does not authorize distribution, a public service or pretending that an unavailable client service succeeded.

## Tested matrix and limits

On Windows, Chromium 153 (ANGLE with a desktop graphics card, DPR 2, and SwiftShader, DPR 1) and Firefox 155 (ANGLE, DPR 1) loaded the local fixture. WebKit 26.6 on this machine reported missing browser capabilities before canvas startup. Playwright WebKit is not a Safari test. macOS, Safari, Linux browser execution and mobile are not verified. No minimum GPU has been established. en_US is the initial locale. Pointer, keyboard, mouse wheel, volume, test audio, label, reset, rotate and pause operate locally; this build does not expose a game login.

Run `python -m playwright install chromium firefox webkit`, then `python scripts/browser_matrix.py`. Keep `build/browser-matrix.json` with the software and hardware captures. Identical reset frames must have zero changed pixels on the same renderer at a matching animation phase. During progression only the sprite region should change. No cross-driver tolerance or native parity follows from this test. `python scripts/measure.py` records the hardware, compressed bundle estimate, frame intervals, loading and heap samples in `build/viewer-metrics.json`. It measures completion at the worker, not scanout. CPU-side buffers are not a complete GPU allocation census. Do not extrapolate synthetic map throughput to production.

The owner-approved regression limits for this reference machine and `probe-v1` at 860×650 with Chromium SwiftShader are: cold worker first frame ≤1,000 ms, p95 frame interval ≤33.3 ms, WASM heap ≤32 MiB and stable texture count and heap after warm-up. These gates are not production performance claims.

The local test client was run separately on 2026-12-24, on a desktop graphics card and the owner's server. Chromium 153 passed login, map entry, chat, a skill, combat, map changes, five disconnect and login cycles, a screenshot and exit. It drew about 55 frames per second on `pay_fild01`. WASM memory stayed at 283,377,664 bytes over the five cycles, with 202 or 203 live textures. Firefox 155 passed the same steps with one disconnect and login. It drew about 35 frames per second on the same map, and WASM memory was 408,092,672 bytes before and after the reconnect, with 204 live textures. Its attacks showed damage, but no monster died in that run, so a kill was not confirmed in Firefox. The owner dropped Safari from the supported browsers on 2026-12-25; it was never tested.

The server's records were compared with the Firefox run. It logged three logins and three logoffs, matching the first entry, the return from character selection and the reconnect. The saved position, 141,175 on `pay_fild01`, matched the client's minimap after combat. Experience did not change, which fits a run without a kill. The map server logged no warnings or errors for the run. This is one test account on the owner's machine, not operator approval for wider access. No frame rate or memory budget has been agreed for this client.

On 2026-12-29 the game code was first compiled with optimization, and the KRo folder was selected in the page. One startup was timed per browser and build, from the start of the worker to the login screen: headless Firefox 155 went from 21.9 to 16.8 seconds, and headless Chromium 153 from 18.7 to 13.7 seconds. The WASM file went from 26.4 to 20.4 MB, with five plugins added. In headless Firefox with up to 100 summoned plants (300 were requested, but the server's `atcommand_spawn_quantity_limit` is 100), the game spent 25.8 ms per frame in the one run of the old build, and 20.4 and 19.4 ms in two runs of the new build with the four actor and resource plugins off. Equal runs differed by up to 3.2 ms, so read these as rough figures.

The desktop plugins ResourceNameCache, ActorLookup, ActorPickPool and ActorInstances load in the browser from unmodified sources. In one run, the self-checks of ActorLookup compared 7,185,822 answers and those of ActorPickPool 281,149, with no mismatch. The other two have no self-check. Switching all four within one session, eight times 20 seconds with the same crowd, gave medians of 19.61 ms per frame without them and 19.84 ms with them: no measurable gain. One session per plugin gave, without and with it: ResourceNameCache 21.09 and 22.23 ms, ActorLookup 19.98 and 20.27 ms, ActorPickPool 22.67 and 22.67 ms, ActorInstances 18.24 and 18.57 ms. A control session with none of them gave 20.08 and 19.95 ms. They were therefore off by default at first. Plants are monsters without equipment, so this scene does not exercise what ActorInstances does for players.

Firefox 155 often showed a black or flickering picture for the canvas drawn by the worker, although the worker's own picture was complete. In Firefox the worker therefore sent each picture to the page at first, which cost 7 to 9 ms per frame.

On 2026-12-30 drawing straight to the page was tried again in headless Firefox 155, with 40 screenshots each at login, character selection, Prontera and `pay_fild01`. The build from before the speed work was still black in 8 and 10 of 40 screenshots in Prontera and stopped drawing there. The current build was never black: 0 of 480 in three sessions with the speed plugins on, at 1.5 to 2.2 ms per frame and 175 to 179 frames per second, and 0 of 640 in four sessions with the plugins off, three of them slowed down to about 60 or 30 frames per second. The cause in the old build was not isolated. Firefox now draws straight to the page like Chromium. Only one computer and one graphics card were tested. The full gameplay test then ran to a clean exit with two reconnects on a separate test server, at 178.4 frames per second in Firefox and 180.2 in Chromium, with 341,180,416 bytes of WASM memory. The skill command of the Firefox run named a character that does not exist on that server. Two more Firefox runs used the right name, at 178.0 and 177.5 frames per second. None of the skill pictures of these runs were reviewed, so the skill's effect on screen is not confirmed in Firefox.

The optimized build then ran the full gameplay test with KRo data, the folder selected in the page and plugins off: login, chat, a skill, map changes, clicks on monsters, return to character selection, two cut connections with a new login each, and exit. A kill was not checked. An update build was running on the same machine, so the frame rates are rough.

| Browser | Renderer | Frames per second on `pay_fild01` | Last position in the picture and in the database |
|---|---|---:|---|
| Firefox 155, headless | ANGLE Direct3D 11 (the browser masks the exact card) | 47.5 | 139,171 |
| Chromium 153, headless shell | SwiftShader, software | 4.0 | 136,172 |
| Chromium 153, new headless | ANGLE Direct3D 11, desktop graphics card | 176.6 | 137,168 |

In all three runs WASM memory stayed at 340,066,304 bytes over the three logins, with 206 or 207 live textures. For the first two runs the server's records were also compared: three account logins, four map logins and four logoffs each, and the seven administrator commands the test typed. No discrepancy was found.

A profile of the game worker in Chromium then showed interface redraws, text layout and texture creation among the largest costs. Repeated text is now drawn from kept pixels, a plain texture gets a framebuffer only when something copies from or to it, and five more desktop plugins are linked: UiDrawCache, FixMinimapWindowFps, FixShortcutWindowFps, FixNameBalloonFps and TerrainPickCache. In 864 text draws compared with the previous code, Chromium gave the same pixels every time; Firefox differed once, by two edge pixels of a bold italic text cut off by the surface border. Each build then ran one session per browser, headless on the desktop graphics card. The table gives the median game time per frame of three 6-second samples.

| Browser | Scene | Previous build | New build, plugins off | New build, all ten plugins on |
|---|---|---:|---:|---:|
| Chromium 153 | Prontera | 3.60 ms | 2.91 ms | 2.05 ms |
| Chromium 153 | 100 plants | 4.83 ms | 3.23 ms | 2.04 ms |
| Firefox 155 | Prontera | 13.91 ms | 12.58 ms | 9.77 ms |
| Firefox 155 | 100 plants | 11.60 ms | 12.02 ms | 8.82 ms |

The Prontera screenshots of the previous build and of the new build with all ten plugins on were compared pixel by pixel. In Chromium no pixel differed by more than 16 of 255 levels. In Firefox 266 did, in two small areas. Their position and shape suggest the mouse pointer and the blinking text cursor, but the pictures of them were not reviewed.

The plugins are therefore on by default. In Firefox, `transferToImageBitmap`, which hands each picture to the page, took 7.2 to 9.3 ms of each frame. The full gameplay test with all ten plugins on ran to a clean exit in both browsers, with two reconnects, at 109.2 frames per second in Firefox and 180.3 in Chromium on `pay_fild01`. WASM memory stayed at 340,066,304 bytes. The server's records were not compared for these two runs.

The owner played the local test client on 2026-12-29 and reported good rendering, but a game cursor that trailed the real pointer. Asked later that day about walking, chat, skills, map changes and logging in again, the owner confirmed that all of them work and approved the result. A public release is planned for later. After the fix the owner called the cursor perfect, and accepted these limits for now: login screen within 20 seconds, at least 30 frames per second on the owner's machine and at most 400 MB of game memory.

The cursor trailed because each frame took one queued mouse move. Waiting moves are now merged, while button and wheel changes keep their order. The time from the last pointer move until the game showed its cursor there was measured at the login screen, headless, with a script sending the moves for one second. Each figure is the median of five tries.

| Moves sent | Firefox 155, before | Firefox 155, after | Chromium 153, before | Chromium 153, after |
|---|---:|---:|---:|---:|
| One per displayed frame | 903 ms | 34 ms | 31 ms | 25 ms |
| 250 per second | 412 ms | 29 ms | 437 ms | 24 ms |
| 1,000 per second | 200 ms | 33 ms | 279 ms | 27 ms |

Chrome's folder picker API hides `.ini` files from pages, so the page could not find `DATA.INI`. The page now uses a folder field in every browser. Chrome 159, Chromium 153 and Firefox 155 then reached the login screen with KRo data, and a folder without `DATA.INI` was still refused.

## Opening the client folder (2026-12-30)

The page now decodes the archive's 241,294 file names together instead of one by one, and builds the file tree without splitting every path. The old and new readers were timed in turn, five startups each, with the KRo folder. Medians, with the range in brackets:

| Browser | Step | Old | New |
|---|---|---|---|
| Firefox 155 | Open the folder | 0.66 s (0.56-0.80) | 0.59 s (0.51-0.62) |
| Firefox 155 | Load the WASM and build the tree | 0.54 s (0.42-0.70) | 0.45 s (0.43-0.48) |
| Firefox 155 | Whole startup | 6.55 s (5.87-8.15) | 6.94 s (6.30-7.48) |
| Chromium 153 | Open the folder | 0.94 s (0.85-1.11) | 0.70 s (0.55-0.79) |
| Chromium 153 | Load the WASM and build the tree | 0.50 s (0.46-0.51) | 0.40 s (0.29-0.48) |
| Chromium 153 | Whole startup | 6.59 s (6.25-7.09) | 6.48 s (5.42-6.94) |

The two changed steps are faster, but the whole startup varies more between runs than they save, so no gain in the total was shown. In both browsers the page listed the same files as the Python reader, and 1,800 sampled files were identical.

## Loading the item table (2026-12-30)

FastItemTable 1.1.0 also hashes long strings whole while the item table loads. Lua 5.1 hashes only some characters of a string of 32 or more, so the 27,408 database links of the KRo table shared 84 hashes and were compared with each other. The clients with version 1.0.0 and 1.1.0 were timed in turn, five startups each. Medians, with the range in brackets:

| Browser | Step | 1.0.0 | 1.1.0 |
|---|---|---|---|
| Firefox 155 | Pass the items to the game | 1.48 s (1.08-2.15) | 1.13 s (0.83-1.40) |
| Firefox 155 | Whole startup | 6.79 s (6.18-9.81) | 7.33 s (6.49-8.32) |
| Chromium 153 | Pass the items to the game | 1.08 s (0.86-1.71) | 0.71 s (0.67-0.76) |
| Chromium 153 | Whole startup | 7.17 s (5.64-8.60) | 6.01 s (5.29-7.16) |

The step is shorter in both browsers. The whole startup varied too much to show a gain: its median fell in Chromium and rose in Firefox. In a separate Node program that ran the same table with the plugin's code on and off, the 575,056 calls that pass item data to the game were identical.

The same startup was then timed with FastItemTable 1.1.0 off and on in turn, seven times each. Medians, with the range in brackets; the whole startup leaves out the wait for the folder:

| Browser | Step | Off | On |
|---|---|---|---|
| Firefox 155 | Pass the items to the game | 2.59 s (1.98-3.18) | 0.89 s (0.77-1.16) |
| Firefox 155 | Whole startup | 9.25 s (7.82-11.44) | 7.69 s (6.54-8.26) |
| Chromium 153 | Pass the items to the game | 1.82 s (1.14-2.26) | 0.66 s (0.48-0.86) |
| Chromium 153 | Whole startup | 7.58 s (5.22-9.25) | 5.69 s (4.29-7.85) |

The step was shorter in every run with the plugin than in any run without it. The whole startup has a lower median in both browsers, but its ranges overlap. An earlier series of five runs each, partly on a busy machine, showed the same.

A version that also stored the description lines with fewer copies was timed in the same series. The step took 1.05 s in Firefox and 0.63 s in Chromium, so it showed no clear gain over 1.1.0 and was dropped.

With 1.1.0 on, the largest cost left in the startup is reading the 23 MB item file itself: 1.33 s in Firefox and 0.84 s in Chromium, as medians of the same seven runs. No other file took more than 0.4 s.

## Security review (2026-12-30)

A separate reviewer read the gateway, page server, publisher, dashboard, installer and page scripts. It found no way to read server files, choose where a connection goes, take over a session from another site or insert a script. The game's own packet and file parsers were not covered. Its main findings were then tried against a server on this machine, before and after the fixes:

| Tried | Before | After |
|---|---|---|
| About 620 silent connections, on Windows | the server stopped | it kept running and answered |
| Pings from a client that never reads | 111 MB sent, server memory grew by 127 MB | cut after 3 MB, memory grew by 1 MB |
| 1,050 anonymous logins while a player changes servers | the player was refused | the player connected |
| Many invalid game connections at once | a player was refused | the player connected |
| Half a request | open for more than 25 s | closed after 6 s |
| 40 unread downloads of the game | memory grew by 218 MB, one small answer took 3.58 s | 20 MB, 0.06 s |

The logins, connections and pings came from one address. An attack from many addresses was not tried, and a public server still needs protection in front of it. The README's nginx configuration was run in a container: the page, the WASM file and a game connection passed through it, and a forged address header was ignored.

- **Left to the operator:** rAthena sees all web players at one address and can block them together. The README names the settings to change. They were read in rAthena's configuration, not tried, and the web game does not limit wrong passwords.
- **Not changed:** the dashboard trusts every account on its computer, and the page has only a partial content policy.

## Updating an installed copy (2026-12-30)

`install.py` publishes the files players load as `versions/<id>/`, named after their contents, and then replaces `current.json`. The server follows that file without a restart and keeps the version before it available. `python install.py --rollback` returns to that version.

`tests/client/versions.py` rehearses this on this machine with the built client, a script changed by one comment line and a local echo server in place of the game server. Two updates and a rollback passed while one game connection stayed open, and a damaged version was refused. The slowest answer on that connection while the server loaded an update was 5 ms in one run. A copy made by `install.py` then reached the first game screen with KRo data in headless Chromium 153 and Firefox 155. An update during real play, and an update of the server's own code, which needs a restart, were not tested.

## Agreed limits (2026-12-30)

One session per browser with KRo data, headless, on the owner's PC with its graphics card, a separate test server and the default plugins. The page was opened in a new profile, then twice more. The session then changed maps, summoned 100 plants and cut the connection five times.

| Measure | Limit | Firefox 155 | Chromium 153 |
|---|---:|---:|---:|
| Worker start to login screen, first | 20 s | 9.48 s | 6.78 s |
| The same, opened again | 20 s | 8.98 and 8.96 s | 6.92 and 6.64 s |
| Frames drawn in 20 s: `pay_fild01`, Prontera, 100 plants | 600 | 3,554, 3,570, 3,554 | 3,600, 3,599, 3,601 |
| Largest WASM memory | 400 MB | 341,180,416 bytes | 341,180,416 bytes |

- **Long frames:** in those three 20 second samples the longest frame took 60 ms in Firefox and 4 ms in Chromium. Map changes, logins and the arrival of 100 plants had single frames of 277 to 824 ms. No limit was agreed for these.
- **Reconnects:** all five logins returned to the map. Memory did not grow, and 205 textures were live after each one. Each reconnect also shows one step of about 5.7 seconds: the game waits in its disconnect message until OK is pressed. Pressing OK three seconds earlier in a separate Chromium run shortened it to 2.7 seconds.
- **Queues:** at most 16,527 of 65,536 bytes waited for the game, when the plants appeared, and at most 55 bytes waited to be sent.

## All linked plugins in game (2026-12-30)

One session in Chromium 153 with the desktop graphics card ran the gameplay test with all 94 linked plugins on and their default settings: login, chat, a skill, map changes, clicks on monsters, return to character selection and exit. All 94 loaded and the game drew 180.0 frames per second. The pictures show some effects, such as the AP bar of ApBarAllJobs, but most plugins were not checked one by one, and many do nothing visible with their default settings. CustomShields reported `[GetShieldID] attempt to call a nil value` repeatedly: it needs the `ShieldTable` and `ShieldTable_F` scripts, whose function was not defined with this client folder. Leave it off without them. From the Prontera picture onward the page also showed the notice `native-error`, which means that the game opened an error message box. All four notices in the saved events directly follow this CustomShields message.

A second check played one scene in Chromium 153 with every plugin off, then with eight on and settings that stand out, and compared the pictures:

| Plugin | Setting tried | Seen in the game |
|---|---|---|
| HealthBars | larger player and monster bars | yes |
| ExpBars | numbers and bottom bar | yes; the 20 pixel bottom bar covers the chat input. The experience bars cover most of the numbers: this plugin version draws them before the bars, and version 1.3.3 draws them after |
| ChatColors | own chat in orange | yes |
| ChatWindowStyle | dark blue background | yes |
| CamAngle | starting angle -65 | yes |
| FixWheelZoom | five quick wheel turns | yes; the camera zoomed further than without it |
| BalloonText | yellow text, size 20 | size yes; the text was cyan. This plugin version swaps red and blue; version 1.2.2 reads the colour correctly |
| NumberFormats | inventory limit 250 | not in this run; see the next table |

A third check compared six more plugins in Chromium 153, off and on:

| Plugin | Setting tried | Seen in the game |
|---|---|---|
| Zoom | distance 840, `/zoom` on | yes; the camera went further out |
| FreeIndoorCamera | on, in `prt_in` | yes; the view was much wider than the fixed indoor one. Turning it with a right drag was not confirmed: only the pictures after the drag were reviewed |
| NumberFormats | inventory limit 250, tilde for MATK | yes; 0/250 instead of 0/100, and MATK 125 ~ 0 instead of 125 + 0 |
| NameColors | both, with `@font 3` | not confirmed in this run: the pictures of the name and chat bubble were not reviewed |
| MapQuality | 32-bit lightmaps | not confirmed: the plugin loaded, but the pictures were not reviewed |
| InventoryWindow | 600 by 500 | not checked: the plugin loaded, but the window was not resized |

Settings that name files now work, and CashShop is linked with them: 95 plugins. In Chromium 153 and Firefox 155 the shop window showed a custom tab name, two tab pictures from the client folder, one with a Korean file name, and the search field with its tab list. In both, a picture that did not exist was reported and the original kept. The test shop had no items, so searching and buying were not checked.

## Dashboard: live previews (2026-12-30)

The dashboard had a page for the plugins of the desktop game for a short time. It was removed, because `ro-plugins` has its own window for that. Before that, the page was tried in Chromium 153 on a throwaway client with the original exe. `ro-plugins` installed 165 plugins, changed settings, a list and a switch, updated and restored. A setting survived the update, and the restored exe was identical to the original. The desktop preview showed `Zoom` at an unsaved distance of 700, and saving closed it. The game itself was not started, and a folder that needs administrator rights was not tried.

The web preview ran in Chromium 153 and Firefox 155 in the town, indoors and at the login screen, without a request outside the dashboard. Reviewed pictures:

- **Zoom, Chromium:** after wheel turns, the side with the plugin showed much more of the town.
- **Input, Chromium:** after a click and a typed chat line, the character had moved and showed the line on both sides.
- **NameColors, Firefox:** the companion's chat bubble was green instead of white. The name under a character was not checked.
- **Indoors, Firefox:** the room, both characters, the guide and two monsters were drawn.

Other plugins were not previewed one by one.

## Previews with the desktop manager's scenes (2026-12-30)

This replaces the scene described above. The previews now run the scene code of `ro-plugins` itself, from the plugins commit under `scenes` in `upstream.lock`, with its divider, buttons, example values and hints.

- **Every plugin with a live scene:** 78 of the 95 linked plugins have one. Each was previewed alone in Chromium 153 and Firefox 155 and was still drawing about five seconds after it appeared. In Chromium `TextDrawHooks` failed once, because the page could not fetch a script, and passed when repeated. These runs came before the map light fix below and before `DebugTools` could show its frame rate; afterwards only ten were repeated in both browsers.
- **Controls:** the divider, its double-click, the three buttons, turning and zooming both sides together, and a restart after an edit passed in both browsers.
- **Side by side with the Windows manager:** about a dozen plugins were compared by eye. The floor of the empty room has the same colour in both. The other plugins were not compared.
- **Map light:** the native game keeps `g_worldLighting` inside `g_weatherEffect`. Here they were two objects, so a map's own light never dimmed its ground and models: the room was 193 instead of 158 of 255. The pinned game now stores the light in `g_weatherEffect` itself. This changes the game too, on maps whose light is below full.
- **Wall of StableModelDepth:** the scene had small wall pieces on top of the large ones, which looked like a rendering fault. The pinned scenes have the corrected room.
- **Korean folder names:** a translation can store them as Windows reads their bytes, and such files were not found. `local/folder.js` and `local/content.py` now recognise them. This was seen as a black Cash Shop banner.
- **Build time:** when only plugins, scenes or the page's own code change, `scripts/link_modes.py` skips the game code. Such a build took 3 minutes instead of about 11. Linking with `-O1` halves that step, but the client then crashed in every scene with a map, so it is not offered.

## Window size, hidden tabs and text (2026-12-31)

- **Size:** the game takes the size of the browser window when it starts, with one game pixel on one screen pixel, and at least 1024x768. A window resized later scales the picture. At 125% scaling, a 1536x816 page gave a 1920x1020 game in Chromium 153 and Firefox 155, and both entered the map.
- **Hidden tabs:** browsers stop animation frames there, so the game sent nothing and rAthena closed the connection after its `stall_time` of 60 seconds. A timer now runs about four frames a second. The test held back the animation frames for 100 seconds in Firefox: without the timer the client was disconnected, with it the client stayed on the map. A real background tab and Chromium were not tried.
- **Text:** edges are now smooth on filled backgrounds. On empty pixels of a window they stay hard, because the client makes every other pixel opaque.
- **Korean titles:** `TranslateText` is now recommended here. It translates the few Korean words built into the game, not the pictures of the client folder, such as the age notice.

## Dashboard like the desktop manager (2026-12-30)

The page now follows the window of `ro-plugins`, and its recommended plugins are on by default: 22 of the 95 linked ones. Of the manager's own 31, 18 are linked here and one, `SleepDelays`, is replaced by the browser's own pacing. Four more were added for speed. `AdaptiveCorpses`, `FastSoundUpdate` and `SimulationClock` were on before and are now off, as in the manager. `ClientInfo` always connects to the page's own server, so a `clientinfo.xml` in the player's folder does not choose the server.

- **Checked in Chromium 153 and Firefox 155, on an installed copy:** typed numbers, a slider, choices, a list, reset, plugins that need each other, refused values, search, keyboard, export and import, Spanish, and a change that waits for a restart. Previews of `Zoom` and `NameColors` started, followed the selection and used an unsaved value.
- **Logins:** with the 22 plugins on, both browsers logged in to the test server, entered the map and left cleanly. Neither the visible effect of each newly enabled plugin nor a folder with a `clientinfo.xml` was tried.
- **Every plugin previewed:** each of the 95 was previewed alone with its first settings, in both browsers. All were loaded, entered the scene or the login screen and were still drawing 2.5 seconds later, without a page error. This does not show that their effects are right. In the Chromium pictures most looked the same with and without the plugin; `FreeIndoorCamera` clearly differed.
- **Windows client capture:** `tests/client/native.py` logged in to the test server, reached the map and took its picture, and no sound was measured from the client. Its last check failed, because the picture must be 768 pixels high and this desktop is 576.

## Landing page and streamed game files (2026-12-30)

The first page offers the server's files or the player's own folder. The server sends byte ranges of its client folder, and the page decodes the archives itself. The browser keeps the ranges in its private file storage, under a tag that changes with the file's size or time.

Checked in Chromium 153 and Firefox 155 against the test server, with server and browser on one computer, so the times say nothing about a real connection:

| Visit | Requests before the login screen | Data |
|---|---:|---:|
| First | 26 | 20.8 MB |
| Second, in a restarted browser | 0 | 0 MB |
| After one 23 MB script changed | 6 | 2.2 MB |
| Second tab while the first plays | 26 | 20.8 MB, not saved |

- **Data:** sizes are as sent, with text compressed. Entering `pay_fild01` for the first time took 5.7 MB more in 36 to 43 requests, and at most one request on the second visit. After it, 67 MB were saved.
- **Also checked:** deleting the saved files in both browsers, and a full storage in Chromium, where the game started without saving.
- **Not checked:** a slow or interrupted connection, many players at once, other maps, and files replaced while a game runs.

## Plugins in their own files (trial, 2026-12-30)

A trial build loaded FastItemTable (2 KB) and UiDrawCache (16 KB) from their own `.wasm` files and reached the login screen in Chromium in three of three runs. Plugins are still linked into the published client. Separate files need the whole game compiled as movable code, a slot on nearly every game function (14,919 in the trial) and those names visible to the files. The page must also wait for each file while plugins start; without that wait, the game crashed when both files were on.

| Client | Compressed download | Startup step, Firefox 155 | Startup step, Chromium 153 |
|---|---:|---:|---:|
| Published build | 5.4 MB | 5.66 s | 4.62 s |
| Trial build open to any plugin file | 7.7 MB | 5.33 s | 4.30 s |

Times are medians of five alternating runs with the speed plugins off. Runs of the same build differed by up to 2 seconds, so they show no clear difference. The timed trial build had its plugins linked in, and two plugin files were tried only in Chromium. Speed in the game was not measured. The trial also needed a hand-made fix to the generated loader, for browser functions without a recorded type.

## Graphics effects on WebGL (2026-12-31)

RenderLayer now runs on WebGL 2. This first linked 112 plugins instead of 95; the current numbers are further down. New were RenderLayer, GraphicsCore, EnhancedWater, Grass, Foliage, Trees, Critters, LitWindows, TorchFire, RealTimeShadows, Antialiasing, PostProcessing, DayNightCycle, DeathGrayscale, SmoothSprites, SmoothMapAnimations and DamageDigits.

- **Shaders:** all 136 translated effect programs compiled and linked in Chromium and Firefox.
- **In game:** twelve effects together on `prt_fild08` in both browsers, without page errors.
- **Previews:** the 14 of them with a live scene loaded and kept drawing in both browsers. At first the pictures of Grass, Critters, LitWindows and DayNightCycle showed no difference between the two sides in Chromium. All four now change the picture in both browsers:
  - **Grass:** WebGL gives points no default size, so the pass that prepares the grass wrote nothing. The translated shaders now set a point size of 1.
  - **LitWindows:** it read an environment variable that the web client did not answer. It now gets the preview's value.
  - **Small changes:** Critters changes the picture by 0.2 %, and AmbientParticles, linked later, by under 0.1 %.
- **Companion plugins:** the preview now runs them as the desktop manager does: Foliage with Grass, and DayNightCycle with LitWindows, TorchFire and RealTimeShadows. LitWindows, TorchFire and AmbientParticles are shown at night.
- **Torch flame:** the new flame of TorchFire did not draw, because its pictures are BC3 textures, which WebGL 2 only has through an extension. They are now unpacked when they are loaded. The flame looks as in the Windows manager's preview.
- **Water:** EnhancedWater 1.12.6 was compared by eye with the same version in the Windows manager's preview, in the same scene. No difference was seen. An older comparison that looked darker had used an older plugin version.
- **Cost:** measured in Chromium 153 without its frame limit, at `izlude 135 100` with some water in view, 1280x800, on the owner's PC with its graphics card. Two rounds, while other builds ran on the same machine, so the numbers are rough:

| Plugins on | Frames per second | Game work per frame |
|---|---:|---:|
| No effects | 378 to 536 | 1.5 ms |
| EnhancedWater | 381 to 497 | 1.8 to 2.2 ms |
| Eleven effects | 233 to 272 | 2.6 to 3.1 ms |

The table was measured with the earlier plugin versions. Grass probably drew nothing in them; this is inferred from the fault above, not measured. The cost with visible grass is therefore not known.

- **Not done yet:** a comparison of the other effects with the Windows version, and the cost on a slower computer or in Firefox.

Later the same day 121 plugins were linked. New are IgnoreErrors, MessageBoxes, NetworkTweaks, ReadDataFolderFirst, ScreenFade, ScreenshotQuality, ShortcutWindow, ThirdPerson and FixSkillWindowFps. All nine loaded in one game session per browser, in Chromium and Firefox:

- **Seen to work:** ThirdPerson turned the view with the mouse held in the game and let go of it with Ctrl+Shift+V. ScreenFade shortened the fade to 60 ms. ScreenshotQuality at 10 wrote a coarser JPEG. The skill window of FixSkillWindowFps was drawn completely.
- **Only loaded, effect not checked:** IgnoreErrors, MessageBoxes, NetworkTweaks, ReadDataFolderFirst and ShortcutWindow. In NetworkTweaks only the packet keys can be set, because the page's server makes the connections.
- **Korean text in plugins** was compiled as UTF-8, so the names of the game's Korean files were wrong. It is now converted to the game's code page. This concerned 13 of the linked plugins.

With game `d18968b6` and plugins `54828b44`, 133 plugins are linked, with 848 hook points, and 31 are left out. Compared with the 121:

- **Ported with web versions of their text drawing:** CustomUI and Fonts.
- **New in the desktop version:** AmbientOcclusion, AmbientParticles, Atmosphere, CombatImpact, DynamicLights, InterfaceFixes, SmartEffects, SpriteDepth and WeaponTrails.
- **Already there, but linked only now:** ParticleRenderer and WeatherEffects.
- **Gone:** SmoothMapAnimations, which the desktop version no longer has.
- **In game:** 21 plugins at once at Izlude, in both browsers. All loaded without page errors, at 164 frames per second in Chromium and 140 in Firefox. The separate effects of InterfaceFixes, ParticleRenderer, SmartEffects, CombatImpact, WeaponTrails and DynamicLights were not checked in the game.
- **Service types:** this version started only with the Korean one. See "Service types" below.

Window text now takes its letter sizes from a table measured with Windows' own text drawing. In Chromium and Firefox the weight and zeny line of the basic information window fits with `1678 / 32400` and `1,587,901,269`.

## Shared renderer (2026-12-31)

The web client now compiles the shared files of RendererCore 5.0.0 unchanged. Before, `renderer/CoreBridge/generate.py` made patched copies of them; it is removed. The browser's own part is `renderer/CoreBridge/Device.cpp` and `Platform.cpp`.

- **Picture on Windows:** the same before and after the change with DirectX 12, OpenGL and Vulkan at `prontera`. Only the cursor and moving pixels differed, 0.03 % of the picture or less.
- **Speed on Windows:** the PC was busy, and frame rates varied too much between runs of the same build to show a difference.
- **In the browser:** in Chromium at `izlude 135 100` with 17 plugins on, the new build ran at 159 to 169 frames per second and the one before at 167 to 169, two runs each in turns. The tests of the renderer and of the WebGL driver pass.
- **ThirdPerson is slow with effects:** with it on, the same place ran at 36 to 46 frames per second. It shows the map to the horizon, so far more is drawn. The next section has what was done about it.

## Upscaler on every renderer (2026-12-31)

Upscaler 1 only worked with DirectX 12. RendererCore 6.0.0 now has its settings, the choice of what is filtered and the cache of enlarged sprites. A renderer only runs shader passes. DirectX 12, OpenGL, Vulkan and WebGL do. The filters exist twice, in GLSL (`RendererCore/ScaleShaders.h`) and in HLSL for DirectX 12.

- **Picture on Windows:** at `prontera 156 180`, zoomed in, xBRZ with DirectX 12 is the same before and after the change. Vulkan differs from it in less than 0.01 % of the picture and OpenGL in 0.23 %. With ScaleFX the differences are 0.01 % for DirectX 12, less than 0.01 % for Vulkan and 0.31 % for OpenGL.
- **Speed on Windows:** the PC was busy. With DirectX 12, its render thread and xBRZ, three runs each gave 416 to 510 frames per second with the new version, 347 to 578 with the version just before it and 281 to 436 with an older one. These runs show no slowdown, but they vary too much to exclude a small one.

- **In the browser:** 134 plugins are linked now and 30 are left out, with plugins `773eba5b`. The previews of xBRZ, ScaleFX and the scenery filter change the picture in Chromium and Firefox. The scenery filter changes little at the preview's distance. Its cost in the browser was not measured, and it was not tried in the game itself.

## Upscaler with DirectX 7 and 9 (2027-01-01)

RendererCore 6.1.0 also enlarges sprites and scenery on the game's own two renderers. The browser client only takes its shared files, where nothing it draws changed.

- **DirectX 9:** pixel shaders on the game's device. In Izlude, zoomed in on the character, Sharp gives the same picture as DirectX 12 there, ScaleFX differs in 0.05 % of it and xBRZ in 1.9 %. With magnification off the two already differ in 0.5 %.
- **DirectX 7:** it has no shaders, so the processor makes the enlarged textures, about 3 ms a frame, and keeps them. All three filters change the character in the game. One run each gave 324 frames per second without the Upscaler, 183 with xBRZ, 243 with ScaleFX and 260 with Sharp, on a PC that was not idle.
- **Not tried:** lost surfaces, full screen, map changes and resolution changes with DirectX 7.

## Shadows from torches and spells (2027-01-01)

RealTimeShadows 3.8.0 lets characters and monsters cast shadows away from the torches of TorchFire and the spells of DynamicLights. Torches needed no change for the browser, spells one.

- **Picture:** seen in the torch room of the previews at night, in Chromium and Firefox, with the setting at 0 and 70 %. The shadow points away from the torch in both.
- **Speed:** the same room at 992x682 without the previews' limit of 30 frames per second, with 30 monsters beside the torches, two runs each on a busy PC. Chromium drew about 470 frames per second without these shadows and 395 with them. Firefox drew about 177 either way, close to the screen's 180, so its cost is not known.
- **Spells:** until 2027-01-02 they gave no light here, and so no shadows. GraphicsCore lights a spell at layer number 0 of `CRagEffect::RenderAniClip`, but the game never reads that number, so the compiler passes another value. `EDITS` in `scripts/plugin_units.py` looks up the first drawn layer instead. Fire Wall then lit the floor and a Poring beside it cast a shadow, in Chromium and Firefox. The 12 other lit effects were cast one by one in the cave room at night: all light the scene in both browsers. Storm Gust, Meteor Storm, Lord of Vermilion, Thunder Storm and the Fire Pillar blast also cast a visible shadow from a Poring three cells away. Lightning Bolt, Fire Pillar before its blast, the ice effects and the fire, wind and holy hits light a smaller area, and showed no clear shadow at that distance.
- **Reduced effects option:** since DynamicLights 1.3.0 and GraphicsCore 1.14.0, the simpler versions of Storm Gust, Meteor Storm and Lord of Vermilion that this option draws give light too. Each was cast in the cave room at night, in Chromium and Firefox.
- **A map of the game:** gl_cas01_ at night, opened in the preview without a login. The character casts a shadow away from the nearest torch in both browsers.
- **Same risk elsewhere:** a hook must not rely on a parameter that the game's own function ignores.
- **Left out:** FullScreenDX7, which only works with DirectX 7.

## Smooth text in windows (2027-01-01)

Lines of an NPC dialog are controls without a background. Their surface only knows empty and filled pixels, so the soft edges of letters were lost when it was copied onto the window. SmoothText, a plugin of this client only, remembers how much of each pixel a letter covers and blends it after the copy. It is on by default, and its Strength setting makes the letters darker, because browsers draw small ones pale.

Seen in the game in Chromium and Firefox with the same dialog, off and on. Both ran at the screen's 180 frames per second. Text that is not copied onto a window, such as names above characters, keeps its hard edges.

## Black pictures in Firefox tests (2026-12-31)

Screenshots of a preview in Firefox were sometimes black, and the page stood still for 10 seconds. This only happens while Playwright takes a screenshot. In five complete runs of 30 seconds without screenshots, with and without a window, no frame took longer than 0.4 seconds.

## Speed of ThirdPerson (2026-12-31)

Measured once each in Chromium without its frame limit, at `izlude 135 100`, 1280x800, on the owner's PC:

| Plugins on | Before | After | Game work per frame before | After |
|---|---:|---:|---:|---:|
| ThirdPerson | 98 | 113 | 10.1 ms | 8.7 ms |
| ThirdPerson and 15 graphics plugins | 34 | 55 | 29.2 ms | 18.1 ms |

Without ThirdPerson, the same 15 plugins ran at 200 frames per second before the change, and no plugins at 610.

- **Water:** EnhancedWater draws each cell of the water by itself. RenderLayer now collects quads with the same state and sends them as one draw.
- **Renderer:** it sends its constants and its vertex layout again only when they change.
- **Drawing loops:** the functions in `scripts/never_suspend.txt` have no code for pausing the game, which Asyncify otherwise adds. A function that can reach a fade, `Sleep`, the clipboard or the decoding of a JPEG must never be in that list.
- **Picture:** the place looks the same before and after, and so does the water preview in Chromium and Firefox.
- **Not measured:** the frame rate in Firefox and on a slower computer.

## Service types (2026-12-31)

The client now starts with every service type. Each has its own alphabet and font, from the game's own tables, for drawing, typing, copying and pasting.

- **In game:** in Chromium `langtype` 1, 2, 5, 12, 14 and 15, in Firefox 0, 1 and 12. All logged in and entered the map. Chat showed Portuguese, Vietnamese, Thai, Russian, Japanese and Korean text. The other types were not tried in the game.
- **The game's own rule:** with `langtype` 1 it refuses chat with letters outside plain English.
- **Accents:** a letter the alphabet lacks is typed without its accent, so `café` becomes `cafe` in the Korean service.
- **Different from Windows:** Thai lines can break inside a word, because the game's Thai dictionary is not used. Chile uses code page 1252, because browsers do not have the 1145 that the game names.

## Keyboard layouts (2026-12-31)

The page sent every key by its place on the keyboard, so letter shortcuts were wrong on layouts such as AZERTY. It now sends the key of the player's layout, as Windows does. It learns the layout from what the keys type, because Firefox cannot be asked for it.

- **Test:** `tests/input/keyboard.py` checks QWERTY, AZERTY, QWERTZ, Dvorak and Russian in Chromium and Firefox with simulated keys. No real AZERTY keyboard was tried.
- **In game, simulated AZERTY keys:** in Chromium, Alt+Q opened the equipment and Alt+A the status window. In both browsers the chat got `azqwm`, and ThirdPerson walked forward with Z and stopped after its release.
- **Can still be wrong:** without help from the browser, the first key pressed may be taken for another layout's, mostly punctuation. Typing other keys usually settles it.

## HTTPS and version selection

Use `python scripts/https_viewer.py --cert <certificate-chain> --key <private-key>` on a trusted development machine. Supply a certificate valid for 127.0.0.1. Keep keys outside build output and source control. Open `https://127.0.0.1:9443/`. Only the public viewer directory is served. `python scripts/check_https.py` uses a temporary test certificate and OpenSSL CLI to verify the TLS endpoint, MIME types, CSP, cache and origin constraints. The controller checks the certificate separately; the isolated browser test accepts the temporary certificate. Do not disable browser validation for deployment.

The local HTTPS process snapshots one bundle. For hosting after approval, publish each immutable `/build/<digest>/` directory separately and retain earlier versions until sessions drain. Serve `/current.json` with revalidation, route `/` to its entry and keep worker and WASM URLs within that version directory. Use the same MIME, CSP and same-origin resource policies as `scripts/https_viewer.py`. No cross-origin CDN, shared memory, public TCP routing or production auth is enabled. Never publish `build/` as a whole. A failed stage must not change the active pointer. Rollback affects new sessions, not an already running game.

The optional `--fixture` switch on `scripts/https_viewer.py` also serves the authored fixture by digest on loopback. Select **Load bundled fixture** instead of the folder picker. A complete validated pack is required before switching the cache pointer. `scripts/check_https.py` evicts a ground file, supplies a corrupt response, verifies that the old pointer survives and then reloads the valid data. This does not publish an asset release.

## Archive boundary

The supplied local `DATA.INI` selects `data.grf`. Its 46-byte header reports version 0x300, a 64-bit table offset of 4,647,995,354 and 241,538 entries. It is not the supported unencrypted GRF 2.0 format. Do not mount that archive as the authored pack. `PakRegistry.cpp` uses last-registered archive first, then loose fallback; the VFS test exercises this order. `PakName::Assign` lowercases the path using `_strlwr` but does not itself translate separators. Windows CRT checks on `DATA\\Texture\\한.BMP` preserved the CP949 character and lowercased the ASCII components. `MakeResourcePath` adds `data\\` and collapses doubled forward slashes. The browser intentionally canonicalizes both separators at its boundary and rejects ambiguous names. This is not a claim of byte-for-byte equivalence for all legacy filenames. No encrypted archive payload was decoded.
## Diagnostics and recovery

- **Storage loss or quota:** reopen the selected files. OPFS is disposable scratch. Read directly from the selected File when scratch is unavailable. Regenerate the fixture if it was removed locally.
- **Unsupported graphics:** use an engine with transferable canvas, wasm32 SIMD and WebGL 2 in a worker. Check shader diagnostics, backend, texture limits and browser GPU settings. Context restoration reinitializes the device. Restart replaces the canvas and releases the previous worker if recovery fails.
- **Load errors:** verify the named logical file and the matching fixture manifest. Never mix revisions. Cancel or reselect the whole directory. A failed reload must leave the previous scene intact.
- **Authentication or integrity:** the offline viewer does not authenticate. For any future deployment, reject an expired or unauthorized session and use the operator's approved sign-in. Do not pass credentials in URLs or diagnostics. If a mandatory service is missing, stop at that boundary.
- **Upgrade failure:** keep the existing version, attach redacted build ID, pins, rule, observed diagnostic and reproduction command. Do not upload chat, local paths, private files or credentials. If stale browser data persists, close the viewer and reopen the entry URL; avoid forcing a reload during active play.

## Responsibilities

The local maintainer owns offline fixture and compatibility reviews. The release owner must verify clean pins, exact payload hashes, negative fixtures and the whole gate matrix, including rights, hardware, provider and operator acceptance. `scripts/update.py --check` and `--build --ci` require a clean committed downstream checkout. `--promote <run> --review <review>` requires a signed approval and evidence bound to that artifact. `--rollback <version>` is restricted to the verified predecessor. Do not promote the local-only pack. A release operator must retain the previous compatible assets, gateway and client and rehearse rollback with connected sessions before publication. See [controlled transport](../gateway/README.md) for the loopback-only test boundary.
