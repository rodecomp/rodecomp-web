#include "mode_platform.h"
#include <list>
#include "Client/Session/Session.h"
#include "Network/Connection/Connection.h"
#include "Security/ReassemblyPacketMgr.h"
#include <timeapi.h>

// The queue bound is enforced by Flush: an overfull stream fails its next Update.
#include "Send.inc"
