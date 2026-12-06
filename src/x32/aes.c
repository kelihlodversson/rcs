/* Select the surface-backed workstation for the pTOS GEM context. */
#include "libaes.h"

extern AESGLOBAL aes_global;

short rcs_surface_workstation(void)
{
    return mt_graf_surface_handle(&aes_global);
}
