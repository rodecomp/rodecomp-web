#pragma once
#include "mode_platform.h"

// The launcher's checks. mode_guards.cpp answers them as the desktop plugins do.
extern char launchArguments[];
bool checkClientProcess();
// Whether the login window sends the plain account packet straight to the account server,
// instead of asking Gravity's agency for a token.
bool usePlainAccountLogin();
