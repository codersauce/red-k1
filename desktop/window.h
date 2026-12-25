// Platform callbacks share one ABI with desktop/bridge.k1. Event bytes
// remain valid until the next call to rk_gui_event.
#pragma once

#include <stddef.h>
#include <stdint.h>

typedef struct {
    int64_t type, x, y, button, release;
    const void *text;
    int64_t length;
    // Wheel reports keep positive-up ticks, or points and the height
    // of one text row measured in the same units. Zero height means ticks.
    float wheel, height;
} RKInput;

// Match SGR mouse reports so native and terminal input share one decoder.
static inline int rk_mouse_modifiers(int shift, int alt, int control) {
    return (shift ? 4 : 0) | (alt ? 8 : 0) | (control ? 16 : 0);
}

_Static_assert(sizeof(RKInput) == 64 && offsetof(RKInput, text) == 40 &&
               offsetof(RKInput, wheel) == 56 && offsetof(RKInput, height) == 60, "K1 input layout");

// Each run borrows aligned triangles from K1. The window consumes or
// copies them before the next run reuses the frame's vertex storage.
typedef struct { float x, y; } RKPoint;
typedef struct { float pitch, line, inset, scale; } RKGrid;
_Static_assert(sizeof(RKPoint) == 8 && sizeof(RKGrid) == 16, "K1 grid layout");

enum { RK_BOLD = 1, RK_ITALIC = 2, RK_UNDERLINE = 4, RK_FACE_COUNT = 8 };
// A committed composition can contain just one ASCII character. Keep it
// distinct from a direct key even in that case.
enum { RK_IME_COMMIT = 9, RK_WHEEL = 10 };

// K1 owns the settings. Copy the family during the call, before the
// settings arena can be replaced by a later configuration reload.
typedef struct {
    const char *family;
    float size, padding;
    int32_t weight, option_as_alt;
} RKAppearance;

_Static_assert(sizeof(RKAppearance) == 24 && offsetof(RKAppearance, weight) == 16, "K1 appearance layout");
int rk_gui_start(int hidden, const RKAppearance *settings);
void rk_gui_appearance(const RKAppearance *settings);
int rk_gui_icons(void);
void rk_gui_end(void);
int rk_gui_event(RKInput *input, int timeout);
void rk_gui_size(int64_t *cols, int64_t *rows);
void rk_gui_frame(int64_t rows, uint32_t background, uint32_t accent, int light, const char *title,
                  RKGrid *grid);
void rk_gui_run(int64_t x, int64_t y, int64_t width, uint32_t fg, uint32_t bg,
                int face, const void *data, size_t n, const RKPoint *points, size_t count);
// A piece of one text row in physical pixels. Copy the opaque 0xffRRGGBB
// strip during this call. The editor releases its scratch storage on return.
void rk_gui_pixels(int64_t row, int64_t x, int64_t y, int64_t width, int64_t height, const uint32_t *data);
void rk_gui_cursor(int64_t x, int64_t y, int bar, int visible);
#ifdef __APPLE__
// The text and column boundaries borrow a single K1 frame.
void rk_gui_access_row(int64_t y, const void *data, size_t n, const uint32_t *offsets, size_t count);
void rk_gui_access_focus(const char *label, int64_t x, int64_t y, int64_t end_x, int64_t end_y);
int rk_gui_test_access(void);
void rk_gui_test_option(void);
#endif
int rk_gui_copy(const void *data, size_t n, int primary);
void rk_gui_paste(int64_t request, int primary);
const char *rk_gui_destination(const char *suggested);
int rk_gui_close_decision(void);
int rk_gui_capture(const char *destination);
void rk_gui_test_key(const char *text);
void rk_gui_test_shortcut(void);
void rk_gui_test_alt_click(int column, int row);
void rk_gui_test_wheel(void);
int rk_gui_test_commit(const char *text);
