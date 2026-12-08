#pragma once

#include <cstdint>
#include <string>
#include <vector>

// A capture of an X11 screen, and taps and key presses sent to it (stage 4.2: hidden Steam's screen,
// Xvfb :50). Kept apart from Qt and ZXing: X11's headers define macros (None, Bool, Status, ...)
// that clash with their names.
struct XScreenImage
{
  std::vector<uint8_t> pixels;  // 4 bytes per pixel, B G R X
  int width = 0;
  int height = 0;
  int stride = 0;  // bytes per row
};

// The whole screen of DISPLAY (":50"); false when the display cannot be opened or read.
bool CaptureXScreen(const char* display, XScreenImage* image);

// Stage 4.2, fallback B (hidden Steam's sign-in window inside the app), through X11's test extension
// (XTest), as a real mouse and keyboard would:
// a left click at X,Y of the screen;
bool XClick(const char* display, int x, int y);
// STEPS turns of the mouse wheel at X,Y (negative: up), as one notch each;
bool XScroll(const char* display, int x, int y, int steps);
// the characters of TEXT typed (a character missing from the screen's keyboard map gets a spare key
// for the moment); nothing of the text is kept;
bool XTypeText(const char* display, const std::u32string& text);
// one named key pressed and released ("BackSpace", "Return", "Tab").
bool XPressKey(const char* display, const char* keysym_name);
// Stage 4.8: one named key at X,Y: the pointer moved there first (with no window manager on the hidden
// screen, the keyboard goes to the window under the pointer).
bool XPressKeyAt(const char* display, int x, int y, const char* keysym_name);

// Stage 4.3, hidden Steam's dialogs: the screen's mapped top-level windows, bottom to top (the
// last one is in front).
struct XWindowRect
{
  unsigned long id = 0;
  int x = 0;
  int y = 0;
  int width = 0;
  int height = 0;
};
std::vector<XWindowRect> ListXWindows(const char* display);
// Every mapped top-level window at least WIDTH x HEIGHT (SteamMainWindowSize) asked to close, as its close button would
// (WM_DELETE_WINDOW): Steam then hides its main window. On UTDeck's GPU screen (stage 8.8, see below),
// where Steam ignores that request, minimized instead (MinimizeLargeXWindows). The number asked.
int CloseLargeXWindows(const char* display, int width, int height);

// Stage 8.8, Steam on UTDeck's GPU screen (a rootful Xwayland of the port's, P18): the screen is one
// window on Lomiri, shown and hidden through the root window's _XWAYLAND_SHOWN (CARDINAL, 1 or 0), which
// Xwayland itself sets to 0 when Lomiri closes the window (its card swiped away).
// 1 shown, 0 hidden, -1 when DISPLAY is not such a screen (Xvfb, an Xwayland without P18) or cannot be
// opened.
int XScreenShown(const char* display);
bool SetXScreenShown(const char* display, bool shown);
// As a window manager minimizes and restores (there is none on the screen), for every top-level window
// at least WIDTH x HEIGHT (Steam's main window and Big Picture, never a dialog): minimized, WM_STATE
// Iconic and _NET_WM_STATE_HIDDEN, then unmapped; restored, the reverse for the windows minimized that
// way, mapped, raised and focused. Never a bare unmap: a window Steam maps again after one stays white.
// The number of windows changed.
int MinimizeLargeXWindows(const char* display, int width, int height);
int RestoreLargeXWindows(const char* display, int width, int height);
// Stage 8.8: the least size of Steam's main window and Big Picture, as against its dialogs, on DISPLAY. On the
// GPU screen (it has _XWAYLAND_SHOWN) Steam draws at 2x and an Install dialog is 1080x960, while its desktop
// window and Big Picture fill the screen: 90 % of the screen's width and 70 % of its height. On Xvfb (1x),
// 1000x500, as since stage 4.3.
void SteamMainWindowSize(const char* display, int* width, int* height);

// Stage 8.8, Big Picture by default: the top-level windows at least WIDTH x HEIGHT, with whether each is
// mapped, minimized as above, and Steam's Big Picture (named "Big Picture" in its _NET_WM_NAME, or, for a
// Steam in another language, exactly the screen's size: Steam's desktop window is smaller).
struct XLargeWindow
{
  unsigned long id = 0;
  bool mapped = false;
  bool minimized = false;
  bool big_picture = false;
};
std::vector<XLargeWindow> ListLargeXWindows(const char* display, int width, int height);
// One window minimized or restored (and raised, focused) as above.
bool MinimizeXWindow(const char* display, unsigned long window);
bool RestoreXWindow(const char* display, unsigned long window);
