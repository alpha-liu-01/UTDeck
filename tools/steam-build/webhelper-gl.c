/* UTDeck stage 8.8: OpenGL for Steam's web helper on a GPU X screen.
 *
 * Loaded into Steam with LD_PRELOAD by steam-run.sh when Steam runs on UTDeck's GPU X screen (a rootful
 * Xwayland), never on Xvfb. It acts only in processes named "steamwebhelper" (Steam's embedded Chromium),
 * before anything there loads OpenGL; Steam's client and everything else are left as they are (the client's
 * own windows need the system's OpenGL: zink breaks its vgui2, stage 3S).
 *
 * In the web helper:
 *   - MESA_LOADER_DRIVER_OVERRIDE=zink: OpenGL through zink on Turnip (the GPU), not llvmpipe;
 *   - LIBGL_KOPPER_DISABLE dropped: Valve's steamwebhelper.sh sets it, and without kopper (zink's way to
 *     show its picture in a window) Mesa falls back to the CPU;
 *   - __GLX_VENDOR_LIBRARY_NAME=utdeck: libglvnd loads libGLX_utdeck.so.0 (UTDeck's Mesa, in the runtime's
 *     lib/gpu/gl/) instead of the system's libGLX_mesa: Mesa 24's zink reserves a 64 MB placeholder image
 *     per GL context (768 MB in Steam's browser process), and UTDeck's Mesa carries the fixes Big Picture
 *     needs (patches 0014-0016). UTDECK_WEBHELPER_GLX names another vendor; empty keeps the system's.
 *
 * Steam passes its environment on to the web helper but writes its start script itself, so this is set
 * from inside the process. Steam's own children inherit LD_PRELOAD; in them this does nothing, and
 * UTDeck's Linux games tool unsets it (an ARM64 library cannot load into x86 programs).
 */
#define _GNU_SOURCE
#include <errno.h>
#include <stdlib.h>
#include <string.h>

__attribute__((constructor)) static void utdeck_webhelper_gl(void)
{
    if (!program_invocation_short_name || strcmp(program_invocation_short_name, "steamwebhelper") != 0)
        return;
    setenv("MESA_LOADER_DRIVER_OVERRIDE", "zink", 1);
    unsetenv("LIBGL_KOPPER_DISABLE");
    const char *vendor = getenv("UTDECK_WEBHELPER_GLX");
    if (!vendor)
        vendor = "utdeck";
    if (*vendor)
        setenv("__GLX_VENDOR_LIBRARY_NAME", vendor, 1);
}
