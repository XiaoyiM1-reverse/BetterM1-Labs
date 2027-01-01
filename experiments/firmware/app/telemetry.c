#include "telemetry.h"

bm_trace_t main_trace;
_Static_assert(sizeof main_trace <= 1560, "review trace RAM and code budget");

void telemetry_boot(uint32_t cookie)
{
    bm_trace_init(&main_trace);
    bm_trace_record(&main_trace, 0, MAIN_TRACE_BOOT, 0, cookie);
}

void telemetry_selftest(uint32_t errors)
{
    bm_trace_record(&main_trace, 0, MAIN_TRACE_SELFTEST,
                    errors ? BM_TRACE_ERROR : 0, errors);
}

void telemetry_epoch(uint32_t heartbeat, uint32_t digest)
{
    /* Capture first progress immediately, then every 16 epochs. */
    if (heartbeat == 1u || heartbeat % 16u == 0u)
        bm_trace_record(&main_trace, heartbeat, MAIN_TRACE_EPOCH, 0, digest);
}
