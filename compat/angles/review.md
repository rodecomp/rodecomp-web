# ClientAngles replacement boundary

Use only the three `float(float)` definitions from `compat/angles/ClientAngles.cpp` for the corresponding recovered IDs in `Source/Utility/Math/ClientAngles.cpp`. Require one matching definition and reviewed body per ID: `fn_02038` ClientCos (FCOS), `fn_02039` ClientSin (FSIN), `fn_02040` SquareRoot (FSQRT), each with FLD and FSTP of the same float argument. Keep the upstream declarations in `AffineMatrix.h`, all other functions, globals and table initialization. Do not link the isolated implementation alongside a rewritten TU containing those definitions.

The tests exercise the declared signatures through typed pointers without integer conversions. They compare binary32 results, not x87 exception flags, alternate control words, NaN payloads or hardware traces. In particular libm range reduction below 2^63 can differ from x87 for large radians. The isolated test does not compile the full matrix/effects dependency graph.

## SEH and adjacent indirect calls (source review only)

- `Client/Application/Launcher.cpp`, `fn_46733`: the Win9x process walk resolves snapshot and first/next callbacks dynamically. `__finally` releases kernel32; the invalid-snapshot path also explicitly frees it and an early match skips snapshot close. Do not translate this into a fall-through cleanup or model DLL addresses as WASM callbacks.
- Same file, `fn_46734`: the NT process walk resolves enumeration, module enumeration and basename callbacks with distinct signatures. `__finally` frees psapi even on early returns; an early match skips process close. Neither Windows process inspection path is provided by the offline math slice. No simulated check result.
- `Utility/Threading/NThread.cpp`, `fn_07647`: the exception is a debugger thread-name notification, not memory-fault recovery. A worker port needs a diagnostic naming channel independent of thread startup. Its `fn_07648` entry returns unsigned and takes `void*`; do not cast it to a worker callback with another return type.

No SEH or indirect callback conversion is needed in the three angle bodies. This review does not certify other callbacks or implement a launcher or thread backend.
