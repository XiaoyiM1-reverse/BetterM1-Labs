/* Link roots only: no executable startup, no calls or peripheral access. */
#ifdef USB
#include "m1_cdc.h"
#include "bsp/m1_fotg_dcd.h"
#include "bsp/m1_usb_physical.h"
#endif
#ifdef SD
#include "bsp/m1_sd.h"
#endif

typedef void (*root_t)(void);
const root_t io_roots[] = {
#ifdef USB
    (root_t)m1_usb_physical_prepare, (root_t)m1_usb_physical_hal,
    (root_t)m1_usb_physical_clock_ok, (root_t)m1_usb_physical_release,
    (root_t)m1_fotg_bind, (root_t)m1_cdc_begin, (root_t)m1_cdc_poll,
    (root_t)m1_cdc_mounted, (root_t)m1_cdc_connected, (root_t)m1_cdc_read,
    (root_t)m1_cdc_write, (root_t)m1_cdc_flush, (root_t)m1_cdc_stop,
#endif
#ifdef SD
    (root_t)m1_sd_bind, (root_t)sd_open_hc_discover, (root_t)sd_read_sector,
#endif
};
