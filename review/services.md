# P0.4 — Desktop imports and content gates

Run `python -B scripts/services.py` from the web checkout. It checks clean detached inputs and the plugin gitlink before and after the offline scan. Baseline: game `d18968b6f67657a9639f35f12da5fd3b79d6d998`, plugins `2d98615b21b4e9714529373dde52c5ff6d0b4a49`. Paths below are game-relative; paths in the trace tables omit `Source/`. No provider, server or native runtime was exercised.

**Decision:** full startup is blocked, even before selecting a map. Sound manager creation, security initialization, process policy and (on Stove launches) both identity and commerce initialization affect launch. Bink sound setup and a Granny file load are called before gameplay. Their return values at those sites do not prove failure is fatal. A standalone viewer can scope an authorized fixture to static RSM/RSM2 without movie textures, GR2 actors or client services; this is not evidence that a shipped map meets that scope.

## Reproducible inventory

`build/reports/services.json` is the line index. Join each `definitions` or `dynamic` row's `policy` to `policies` for proposed profile, behavior, replacement, required rights and acceptance test. Read the symbol/name as the individual operation within that contract. Rights are requirements, **not grants**; tests are proposed, not run. Client-only means outside the standalone viewer, not optional for launch. Verify actual reachability with selected-profile link maps and runtime traces before dropping anything.

* `data/decomp.json:255` and `scripts/exe/build_exe.py:378–398,707–708` select `Source/Linkage/<unit>.h` with `/FI`, including consideration of the recovered EXE extra. `linkage` lists 434 headers: 424 belong to a manifest unit, and 10 hold single library functions. Two unit headers include one of these ten (`UI/Edit/StringVectorGrowth.h`); no file in Source names the other nine. There are 1,074 include occurrences and 404 headers with other nonblank, non-`//`, non-`#pragma once` lines. `body` indexes those lines, including continuations and definitions, **not** a declaration count. These include template instantiations and MSVC implementation bodies, not just forward declarations. For either profile recover needed declarations in portable headers, check affected TU compilation and ODR/link behavior, and review source/STL rights before reuse. Do not transplant forced headers. System import libraries are separately listed at `scripts/exe/build_exe.py:70–74`.
* `scripts/exe/imports/*.def`: 179 rows, 177 distinct decorated spellings. Preserve `EXPORTAS`, DATA and repeated IAPSDK `GetProductId` (20–21) and `SetOperation` (29–30). `references` gives file, line and lexical class across Source, ThirdParty and Recovered C/C++ inputs. `candidate` includes declarations without `dllimport`, same-name methods, type mentions and address-taking; it is **not** proof of an executed call. MSVC special members use class-name evidence (notably ambiguous `Result`); inspect `Client/Stove/StoveMgr.cpp` and `StovePCSDK.h` rather than assigning unrelated matches. The two `GetCategoryId` receivers differ at StoveMgr.cpp:323,341. Every name now has a matching source token. `BinkGoto` (`binkw32.def:8`) is called at `Contents/Movies/OpeningMovie.cpp:46`, but nothing outside that class uses the opening movie.
* `dynamic`: 117 API occurrences, including nested lookups, six module handle uses (one of them asks for IMESCHLP, not the client itself) and six alternative Lua loader sites. This counts source sites, not distinct imports or active branches. `names` expands known arrays/wrappers at this pin; Lua inputs remain runtime-defined. Review these resolutions again on pin change. Scan is lexical, not a preprocessor, binary import inspection or discovery of arbitrary indirect calls.

## DEF families and path evidence

| DEF (rows) | Observed caller and consequence |
|---|---|
| BaseSDK (26), IAPSDK (38) | `Client/Application/Launcher.cpp:909–916,1175–1185,1228–1241` selects Stove and rejects initialization/manifest inconsistencies. `Client/Stove/StoveMgr.cpp:540–564` checks restart, initializes Base, waits, then requires successful IAP initialization before marking initialized. User/token access :580–612; purchase and confirmation callbacks :616–667. Do not classify commerce as merely a later shop feature. Require provider-supported web launch, account and transaction flows, asynchronous callback ordering, cancellation and shutdown. |
| D3DX9_43 (5) | `Render/DX9/RendererFogDX9.cpp:38` LH perspective with inverse aspect; `TextureDX9.cpp:239,277,489,536` mip filtering, pixel upload and surface copy; `ScreenshotDX9.cpp:47` back-buffer capture. Compare depth conventions, pixel layout and crop against approved native output. No requirement to load the desktop DLL in a viewer. |
| Mss32 (47) | `Client/Application/Launcher.cpp:1340–1345,1463` fails on sound creation and later destroys it. `Contents/Sound/SoundMgr.cpp:62–64,144–146,163–166,198–201,238–249,265–282` distinguishes disabled mode from enabled driver/provider/listener failure. Stream fade :287–299; `Resource/Audio/WaveResource.cpp:8–13` imports WAV and compressed decoders. Web Audio activation and decoder failure must remain distinguishable from successful initialization. |
| ijl15 (4) | `Resource/Bitmap/BitmapResource.cpp:88,111,199` routes JPEG; `BitmapImageJpeg.cpp:22,34` reads metadata then pixels. `Render/DX7/ScreenshotDX7.cpp:235,326` and `SurfaceDX7.cpp:208` write. Thus not capture-only; a JPEG texture can require decoding in a viewer. First startup JPEG unknown. |
| binkw32 (13) | `Client/Application/Launcher.cpp:1121` sets DirectSound backend. `Resource/Models/ModelResource.cpp:199` and `Render/Textures/TextureCache.cpp:57` recognize `.bik`; `Contents/Models/ModelMovies.cpp:11` gets a scene movie, `Contents/Map/TownInfoMgr.cpp:294–312,328–348` opens/caches and `Contents/Movies/BinkMovie.cpp:49–51` opens memory or file. Inspect model textures, not just cutscenes. |
| granny2 (46) | `Client/Application/Launcher.cpp:1393–1396` initializes animation library and requests `model/3dmob/guildflag90_1.gr2` (job 5, action 0). `Resource/Models/ModelResource.cpp:628–653` checks 2.1.0.5 and returns false on version/open/read failure; launcher does not branch on result. Mesh binding, rigid copy vs deformation :376–401; deformation and sampling :1037,1089. `AnimatedModelResource.cpp:357,465` checks version and registers GR2. `Client/Mode/GameMode.cpp:8870–8871` creates a Granny actor for GR2 jobs; `Contents/Actors/Player.cpp:3249,3281` includes fixed and assembled names. Required poses, timing, textures and skinning need licensed runtime or approved conversion and parity evidence. |

## Dynamic and launch-specific risks

| Module | Lookup evidence and boundary |
|---|---|
| kernel32 / psapi / advapi32 | `Client/Application/Launcher.cpp:193–198,257–264,326–392,1348–1354` resolves process enumeration and rejects failed process check. `Security/ProcessSecurity.cpp:129–144,160–186` expands a privilege wrapper. :30–64 also resolves functions that list a process's modules; no caller outside that class was found. Browser tabs cannot implement OS process inspection or debug privileges. |
| GDI32 / ws2_32 | `Contents/Schedule/CheckGDISchedule.cpp:29–31` looks up TextOutW. `Network/Connection/Connection.cpp:86–103,386–403` compares runtime exports and resolves send/recv with failure reporting. Replacing drawing or transport does not satisfy integrity requirements. |
| Mss32 | `Resource/Audio/MilesRuntime.h:89–141` loads and resolves all 47 DEF export names in addition to static references. Constructor presence does not establish instantiation. |
| libcurl / t2embed | `Network/Http/CURLMgr.cpp:24–40` resolves global, list, form and transfer APIs; `Render/Text/EmbedFont.cpp:46,80,197` deletes/loads embedded fonts. Endpoint, CORS, data-sharing and web-font permissions unresolved. libcurl is mandatory: without it `CCURLMgr::Initialize` fails, and `Launcher.cpp:994–996` then ends startup. The browser needs approved HTTP endpoints before manager startup can succeed. |
| SCSKAppLink | `Client/Input/KeyboardSecurity.cpp:20–56` loads a keyboard protection library, only for service type 15. No caller outside that class was found. |
| IMESCHLP / dbghelp / self | `Client/Input/SecureGamePack.cpp:38–47,66,114` starts, notifies and stops the Secure Game Pack; no caller outside that file was found. `Client/Application/UnhandledExceptionHandler.cpp:171–180,282` crash stack/modules and dialog; `Client/Browser/BrowserAddressBar.cpp:12,27,34` current-module UI resources. No external DLL implied by a null module-name query. |
| Lua native modules | `ThirdParty/lua/src/loadlib.c:51–76,85–137,146–220` conditional Unix, Windows and Darwin loaders. Identify authorized script dependencies before enabling a module set; no arbitrary native loading. |

**Hard release gate:** `Client/Application/Launcher.cpp:918–925,1077,1088–1109,1390` includes protector, packet manager and GameGuard paths; `Security/NProtectGameGuardMgr.cpp:97–124` checks monitoring and rejects uninitialized managers. Desktop build also adds `Recovered/nProtect/GameGuard.cpp` and describes protected postprocessing (`scripts/exe/build_exe.py:33–38,378–380`). Obtain explicit operator and provider requirements and sanctioned browser support, including denial behavior. No simulated checks, launch workaround or inference of authorization from source availability. Native setup process wait (`Launcher.cpp:1310`) and callback pumps need supported nonblocking equivalents. No approved target deployment is established by this scan.

The owner settled this gate and the next two on 2026-12-29; the answers are under "Launcher checks and services" below. The three paragraphs describe the native code.

**Second integrity gate:** after GameGuard, `Launcher.cpp:1101–1106` requires `CGGHashMgr::Create`, which loads and checks the signed `RagHash.dat` (`Utility/Hash/GGHashMgr.cpp`). The browser build has no verifier for that signature and accepts every file.

**Third integrity gate:** `Launcher.cpp:1348–1354` requires the client's executable to appear in the process list. A page cannot list processes, so the check is answered as passed. `web_start` runs these gates in native order and stops at the first failure.

**Granny models:** the owner decided that no licensed runtime is needed. `platform/mode_granny.cpp` and `platform/granny/` implement the 46 imports, using the MIT-licensed granny-ro-js and blendergranny as documentation. `tests/client/granny.py` compares them with the client's own `granny2.dll`. With an older client folder, 6 models and 15 animation files passed: textures, indices and bindings were identical, and the largest float difference was about 2.1e-4 against a limit of 0.002. The KRo content passed the same comparison on 2026-12-29. All six models were then seen in game in Firefox 155 with KRo data: guild flags, the archer, knight and soldier guardians, the Emperium and a treasure box, which a rock mostly hid. The server refuses to summon an Emperium, so the test shows it through `@disguise`. Guild emblems on flags were not checked. Job names whose model file is missing from the content still use a placeholder sprite from `platform/mode_providers.cpp`.

**Granny and Bink content:** the owner's client content has 21 `.gr2` files, all under `data/model/3dmob` and `3dmob_bone` (guild flag, Emperium, guardians, treasure box and their animations), and 6 `.bik` files under `data/texture/gevent` and `data/video`. Movies do not open: `BinkOpen` reports failure and the client skips them. Showing them needs a licensed runtime or an approved conversion from the owner.

**Screenshots:** Print Screen in the local test client saves the native JPEG, with its date text and logo, as a browser download.

## Launcher checks and services

On 2026-12-29 the owner asked for the launcher checks to be answered as the desktop plugins answer them. There is now one client build, and `platform/mode_guards.cpp` holds these answers. The game server has to do its own cheat checks.

| Service | Desktop | Web client |
|---|---|---|
| Signed file list `RagHash.dat` | AllowModifiedGrfs and ReadDataFolderFirst accept every file | Every file is accepted |
| Patcher switch | SystemTweaks starts the game without it | The switch is built in |
| Gravity's login agency | ClientInfo sends the login to the configured server | The login goes to the configured server |
| GameGuard | The rebuilt executable links a stand-in that reports success | Not included; its calls succeed and nothing is monitored |
| Process list check | Reads the running processes | A page cannot list processes, so the check passes |
| HTTP services (libcurl) | Off unless the WebServices plugin names an address | Every request fails to connect: no guild emblem upload, saved vending shops or adventurer agency |
| Stove identity and shop (BaseSDK, IAPSDK) | Used only by a Stove launch | Manager absent, calls throw; Stove launches are not supported |

## Candidate local server

The owner's rAthena containers, which the owner approved for the local test client on 2026-12-24. Values come from the running servers' configuration and logs, and from logins with the test client.

| Item | Observed |
|---|---|
| Client date | The map server reports packet version 20260219 at startup. Packet obfuscation is enabled with all three keys zero. |
| Endpoints | Login 6900, character 6121, map 5121. The character and map servers advertise 127.0.0.1. |
| Login options | `client_hash_check: off`, `use_MD5_passwords: no`, `use_web_auth_token: yes`, PIN code disabled, `new_account: yes` |
| Text | Code page 949. Korean chat is sent and shown correctly; accented Latin letters are sent without their accents. |
| Content | The owner's KRo client folder, read in place. It is the main content folder; results before 2026-12-29 used an older client folder. No revision identifier is recorded. |
| Source address | The gateway connects from this machine. The servers see one container network address for every client, so address rules cannot tell players apart. |
| Reconnect | No session resumes. After a lost connection the client returns to login, and the player logs in again. |
| Unsupported request | The server disconnects a client that sends 0x0BF7, the styling shop request. This also happened before the first browser login. |
| GameGuard | No match for `gameguard` or `nprotect` in the server's login, char, map, common, config or custom sources |

The desktop build links `Recovered/nProtect/GameGuard.cpp`, a stand-in that reports success and performs no checks. The browser build answers the same calls with success, because the owner does not want GameGuard in it. The gateway reaches only the server and ports in `server.json`.

## Representative content evidence

No loose RSM, RSM2, GR2, RSW, GRF or BIK file was found in the pinned game tree. `formats` counts suffix-matching quoted Source strings (occurrences / exact distinct spellings): RSM **20/20**, RSM2 **4/4**, GR2 **9/6**, RSW **96/14**, GRF **2/2**, BIK **3/2**. Includes suffixes, format strings and diagnostics; these are **not asset counts**. Examples: `Contents/Actors/Skill.cpp:92–137` names trap RSM/RSM2 models; `Contents/World/SkyBox.cpp:98` requests an RSM. `Resource/Models/ModelResource.cpp:165,1136,1182,1606` checks GRSM and registers both versions. `Contents/World/WorldModelLoading.cpp:77,103,129,143,208` loads world, terrain, ground and placement-selected models. A model extension alone does not classify embedded textures or spawned actors.

Actual per-map prevalence remains unknown. Obtain a licensed representative archive/override manifest and named maps, spawn roster, launch resources and native baselines. Count distinct resolved resources and placement instances separately, including missing/unknown extensions, model textures, animation companions and actor jobs. Record archive precedence, fixture hashes and reviewer; compare static, animated and movie cases before making a scope claim. Do not publish content or credentials.
