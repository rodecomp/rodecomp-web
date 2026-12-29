#pragma once
#include "mode_platform.h"

// Exactly one provider is linked: mode_guards.cpp refuses startup, and
// mode_guards_local.cpp serves the owner's approved loopback test server.
extern char launchArguments[];
bool checkClientProcess();
// Whether the login window sends the plain account packet straight to the account server,
// instead of asking Gravity's agency for a token.
bool usePlainAccountLogin();
