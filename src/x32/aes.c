/* Select the surface-backed workstation for the pTOS GEM context. */
#include "libaes.h"

extern AESGLOBAL aes_global;

/* RCS tracks one synchronous mouse gesture at a time. */
static AES_XOR_SCOPE rubber_band;
static AES_WINDOW_SCOPE icon_workspace;

short rcs_surface_workstation(void)
{
    return mt_graf_surface_handle(&aes_global);
}

short rcs_xor_begin(short x, short y, short w, short h)
{
    const GRECT bounds = { x, y, w, h };

    if (rubber_band.token)
        return 0;
    return mt_graf_xor_begin(&bounds, &rubber_band, &aes_global);
}

void rcs_xor_end(void)
{
    (void)mt_graf_xor_end(&rubber_band, &aes_global);
}

short rcs_icon_begin(short window)
{
    return mt_wind_draw_begin(window, &icon_workspace, &aes_global);
}

void rcs_icon_end(void)
{
    (void)mt_wind_draw_end(&icon_workspace, &aes_global);
}
