#pragma once

void getHasUpdate();
void invalidateFirmwareUpdateDecision();
bool updateSoftware();
bool confirmRunningFirmware();

// On a community build, at start: forgets which signed release this Trainer ran
// before. On any other build it does nothing.
void forgetReplacedRelease();
