/* Album mode cannot provide enough memory for the client and its renderer. */
#include "guide.h"
#include <stdio.h>
#include <switch.h>

void vera20k_applet_guide(void) {
    PadState pad;
    padConfigureInput(1, HidNpadStyleSet_NpadStandard);
    padInitializeDefault(&pad);
    printf("\n  VERA20K\n\n"
           "  This launch has limited memory.\n\n"
           "  1. Return to HOME and hold R while starting a game.\n"
           "  2. Keep holding R until the homebrew menu opens.\n"
           "  3. Start VERA20K there.\n\n"
           "  Press B or + to exit.\n");
    consoleUpdate(NULL);
    while (appletMainLoop()) {
        padUpdate(&pad);
        if (padGetButtonsDown(&pad) & (HidNpadButton_B | HidNpadButton_Plus)) break;
        svcSleepThread(16000000ULL);
    }
    consoleExit(NULL);
}
