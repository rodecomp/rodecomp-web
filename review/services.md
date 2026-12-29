# P0.4 — Desktop imports and content gates

Run `python -B scripts/services.py` from the web checkout. It checks clean detached inputs and the plugin gitlink before and after the offline scan. Baseline: game `625f1374b1e2a22a7460c8d001f51b193223918f`, plugins `90734ce4b24e1d9c74a000b4f7996d688186041b`. Paths below are game-relative; paths in the trace tables omit `Source/`. No provider, server or native runtime was exercised.

**Decision:** full startup is blocked, even before selecting a map. Sound manager creation, security initialization, process policy and (on Stove launches) both identity and commerce initialization affect launch. Bink sound setup and a Granny file load are called before gameplay. Their return values at those sites do not prove failure is fatal. A standalone viewer can scope an authorized fixture to static RSM/RSM2 without movie textures, GR2 actors or client services; this is not evidence that a shipped map meets that scope.

## Reproducible inventory

`build/reports/services.json` is the line index. Join each `definitions` or `dynamic` row's `policy` to `policies` for proposed profile, behavior, replacement, required rights and acceptance test. Read the symbol/name as the individual operation within that contract. Rights are requirements, **not grants**; tests are proposed, not run. Client-only means outside the standalone viewer, not optional for launch. Verify actual reachability with selected-profile link maps and runtime traces before dropping anything.

* `data/decomp.json:216` and `scripts/exe/build_exe.py:377–397,661–662` select `Source/Linkage/<unit>.h` with `/FI`, including consideration of the recovered EXE extra. `linkage` maps all 427 headers to manifest units (no orphan or extra-only match), with 10,148 include occurrences and 424 headers with other nonblank, non-`//`, non-`#pragma once` lines. `body` indexes those lines, including continuations and definitions, **not** a declaration count. These include template instantiations and MSVC implementation bodies, not just forward declarations. For either profile recover needed declarations in portable headers, check affected TU compilation and ODR/link behavior, and review source/STL rights before reuse. Do not transplant forced headers. System import libraries are separately listed at `scripts/exe/build_exe.py:69–73`.
* `scripts/exe/imports/*.def`: 179 rows, 177 distinct decorated spellings. Preserve `EXPORTAS`, DATA and repeated IAPSDK `GetProductId` (20–21) and `SetOperation` (29–30). `references` gives file, line and lexical class across Source, ThirdParty and Recovered C/C++ inputs. `candidate` includes declarations without `dllimport`, same-name methods, type mentions and address-taking; it is **not** proof of an executed call. MSVC special members use class-name evidence (notably ambiguous `Result`); inspect `Client/Stove/StoveMgr.cpp` and `StovePCSDK.h` rather than assigning unrelated matches. The two `GetCategoryId` receivers differ at StoveMgr.cpp:310,328. Only `binkw32.def:8` (`BinkGoto`) has no matching source token; seek requirement unknown.
* `dynamic`: 98 API occurrences, including nested lookups, five self-module handle uses and six alternative Lua loader sites. This counts source sites, not distinct imports or active branches. `names` expands known arrays/wrappers at this pin; Lua inputs remain runtime-defined. Review these resolutions again on pin change. Scan is lexical, not a preprocessor, binary import inspection or discovery of arbitrary indirect calls.

## DEF families and path evidence

| DEF (rows) | Observed caller and consequence |
|---|---|
| BaseSDK (26), IAPSDK (38) | `Client/Application/Launcher.cpp:883–891,1140–1149,1193–1206` selects Stove and rejects initialization/manifest inconsistencies. `Client/Stove/StoveMgr.cpp:521–545` checks restart, initializes Base, waits, then requires successful IAP initialization before marking initialized. User/token access :548–580; purchase and confirmation callbacks :584–643. Do not classify commerce as merely a later shop feature. Require provider-supported web launch, account and transaction flows, asynchronous callback ordering, cancellation and shutdown. |
| D3DX9_43 (5) | `Render/DX9/RendererFogDX9.cpp:41` LH perspective with inverse aspect; `TextureDX9.cpp:243,281,494,537` mip filtering, pixel upload and surface copy; `ScreenshotDX9.cpp:50` back-buffer capture. Compare depth conventions, pixel layout and crop against approved native output. No requirement to load the desktop DLL in a viewer. |
| Mss32 (47) | `Client/Application/Launcher.cpp:1305–1310,1458` fails on sound creation and later destroys it. `Contents/Sound/SoundMgr.cpp:65–67,147–149,166–169,201–204,241–252,268–285` distinguishes disabled mode from enabled driver/provider/listener failure. Stream fade :293–301; `Resource/Audio/WaveResource.cpp:12–16` imports WAV and compressed decoders. Web Audio activation and decoder failure must remain distinguishable from successful initialization. |
| ijl15 (4) | `Resource/Bitmap/BitmapResource.cpp:95,114,216` routes JPEG; `BitmapImageJpeg.cpp:23,35` reads metadata then pixels. `Render/DX7/ScreenshotDX7.cpp:243,334` and `SurfaceDX7.cpp:210` write. Thus not capture-only; a JPEG texture can require decoding in a viewer. First startup JPEG unknown. |
| binkw32 (13) | `Client/Application/Launcher.cpp:1091` sets DirectSound backend. `Resource/Models/ModelResource.cpp:233` and `Render/Textures/TextureCache.cpp:84` recognize `.bik`; `Contents/Models/ModelMovies.cpp:11` gets a scene movie, `Contents/Movies/BinkMovies.cpp:35–45,73–81` opens/caches and `BinkMovie.cpp:51–53` opens memory or file. Inspect model textures, not just cutscenes. |
| granny2 (46) | `Client/Application/Launcher.cpp:1358–1361` initializes animation library and requests `model/3dmob/guildflag90_1.gr2` (job 5, action 0). `Resource/Models/ModelResource.cpp:680–705` checks 2.1.0.5 and returns false on version/open/read failure; launcher does not branch on result. Mesh binding, rigid copy vs deformation :408–431; deformation and sampling :1061,1113. `AnimatedModelResource.cpp:355,461` checks version and registers GR2. `Client/Mode/GameMode.cpp:8969–8970` creates a Granny actor for GR2 jobs; `Contents/Actors/Player.cpp:2720,2752` includes fixed and assembled names. Required poses, timing, textures and skinning need licensed runtime or approved conversion and parity evidence. |

## Dynamic and launch-specific risks

| Module | Lookup evidence and boundary |
|---|---|
| kernel32 / psapi / advapi32 | `Client/Application/Launcher.cpp:231–236,291–298,356–422,1313–1320` resolves process enumeration and rejects failed process check. `Security/ProcessSecurity.cpp:38–49,69–86` expands a privilege wrapper. Browser tabs cannot implement OS process inspection or debug privileges. |
| GDI32 / ws2_32 | `Contents/Schedule/CheckGDISchedule.cpp:28–30` looks up TextOutW. `Network/Connection/Connection.cpp:94–100,394–411` compares runtime exports and resolves send/recv with failure reporting. Replacing drawing or transport does not satisfy integrity requirements. |
| Mss32 | `Resource/Audio/MilesRuntime.h:90–142` loads and resolves all 47 DEF export names in addition to static references. Constructor presence does not establish instantiation. |
| libcurl / t2embed | `Network/Http/CURLMgr.cpp:13–25` resolves global, list, form and transfer APIs; `Render/Text/EmbedFont.cpp:48,82,199` deletes/loads embedded fonts. Endpoint, CORS, data-sharing and web-font permissions unresolved. libcurl is mandatory: without it `CCURLMgr::Initialize` fails, and `Launcher.cpp:968–970` then ends startup. The browser needs approved HTTP endpoints before manager startup can succeed. |
| IMESCHLP / dbghelp / self | `Client/Input/ImeHelper.cpp:18` nested query; `Client/Application/UnhandledExceptionHandler.cpp:174–183,285` crash stack/modules and dialog; `Client/Browser/BrowserAddressBar.cpp:12,27,34` current-module UI resources. No external DLL implied by a null module-name query. |
| Lua native modules | `ThirdParty/lua/src/loadlib.c:51–76,85–137,146–220` conditional Unix, Windows and Darwin loaders. Identify authorized script dependencies before enabling a module set; no arbitrary native loading. |

**Hard release gate:** `Client/Application/Launcher.cpp:892–897,1047,1058–1079,1355` includes protector, packet manager and GameGuard paths; `Security/NProtectGameGuardMgr.cpp:109–136` checks monitoring and rejects uninitialized managers. Desktop build also adds `Recovered/nProtect/GameGuard.cpp` and describes protected postprocessing (`scripts/exe/build_exe.py:32–37,377–379`). Obtain explicit operator and provider requirements and sanctioned browser support, including denial behavior. No simulated checks, launch workaround or inference of authorization from source availability. Native setup process wait (`Launcher.cpp:1275`) and callback pumps need supported nonblocking equivalents. No approved target deployment is established by this scan.

**Second integrity gate:** after GameGuard, `Launcher.cpp:1071–1076` requires `CGGHashMgr::Create`, which loads and checks the signed `RagHash.dat` (`Utility/Hash/GGHashMgr.cpp`). The browser build has no verifier for that signature and reports it as invalid, so startup ends here. The decision to leave out GameGuard does not cover this check.

**Third integrity gate:** `Launcher.cpp:1313–1319` requires the client's executable to appear in the process list. A page cannot list processes, so the check fails. `web_start` runs these gates in native order and stops at the first failure. `platform/mode_launch.cpp` also keeps the launcher's refusal to start without a patcher switch; the page passes none.

**Granny models:** the owner decided that no licensed runtime is needed. `platform/mode_granny.cpp` and `platform/granny/` implement the 46 imports, using the MIT-licensed granny-ro-js and blendergranny as documentation. `tests/client/granny.py` compares them with the client's own `granny2.dll`. With an older client folder, 6 models and 15 animation files passed: textures, indices and bindings were identical, and the largest float difference was about 2.1e-4 against a limit of 0.002. The KRo content passed the same comparison on 2026-12-29. All six models were then seen in game in Firefox 155 with KRo data: guild flags, the archer, knight and soldier guardians, the Emperium and a treasure box, which a rock mostly hid. The server refuses to summon an Emperium, so the test shows it through `@disguise`. Guild emblems on flags were not checked. Job names whose model file is missing from the content still use a placeholder sprite from `platform/mode_providers.cpp`.

**Granny and Bink content:** the owner's client content has 21 `.gr2` files, all under `data/model/3dmob` and `3dmob_bone` (guild flag, Emperium, guardians, treasure box and their animations), and 6 `.bik` files under `data/texture/gevent` and `data/video`. Movies do not open: `BinkOpen` reports failure and the client skips them. Showing them needs a licensed runtime or an approved conversion from the owner.

**Screenshots:** Print Screen in the local test client saves the native JPEG, with its date text and logo, as a browser download.

## Release blockers

A public release is blocked until every row except GameGuard has an approved provider or an owner decision to remove it. The release build reports the others as failed and stops before login.

| Service | Release build | Local test build | Owner decision |
|---|---|---|---|
| GameGuard | Not included, nothing is monitored | Stand-in, verifies nothing | 2026-12-29: not wanted in the public client |
| Signed file list `RagHash.dat` | Invalid signature | Stand-in, verifies nothing | 2026-12-24: local server only |
| Process list check | Fails | Stand-in, verifies nothing | 2026-12-24: local server only |
| Patcher switch | Missing | Passed by the page's build | 2026-12-24: local server only |
| HTTP services (libcurl) | Library missing | Every request fails to connect | None recorded for a release |
| Stove identity and shop (BaseSDK, IAPSDK) | Manager absent, calls throw | Same | None recorded; needed only for a Stove launch |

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

The desktop build links `Recovered/nProtect/GameGuard.cpp`, a stand-in that reports success and performs no checks. The release browser build answers the same calls with success, because the owner does not want GameGuard in it. On 2026-12-24 the owner confirmed running this server and approved stand-ins for GameGuard and the three other startup checks, for this server only. They are in `platform/mode_guards_local.cpp`, linked only by `scripts/link_modes.py --local`. The test page's gateway reaches only the three loopback ports above.

## Representative content evidence

No loose RSM, RSM2, GR2, RSW, GRF or BIK file was found in the pinned game tree. `formats` counts suffix-matching quoted Source strings (occurrences / exact distinct spellings): RSM **20/20**, RSM2 **4/4**, GR2 **9/6**, RSW **94/14**, GRF **2/2**, BIK **2/1**. Includes suffixes, format strings and diagnostics; these are **not asset counts**. Examples: `Contents/Actors/Skill.cpp:119–164` names trap RSM/RSM2 models; `Contents/World/SkyBox.cpp:120` requests an RSM. `Resource/Models/ModelResource.cpp:199,1158,1206,1625` checks GRSM and registers both versions. `Contents/World/WorldModelLoading.cpp:107,146,172,186,251` loads world, terrain, ground and placement-selected models. A model extension alone does not classify embedded textures or spawned actors.

Actual per-map prevalence remains unknown. Obtain a licensed representative archive/override manifest and named maps, spawn roster, launch resources and native baselines. Count distinct resolved resources and placement instances separately, including missing/unknown extensions, model textures, animation companions and actor jobs. Record archive precedence, fixture hashes and reviewer; compare static, animated and movie cases before making a scope claim. Do not publish content or credentials.
