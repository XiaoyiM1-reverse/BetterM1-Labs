#ifndef BETTERM1_FIRMWARE_TELEMETRY_H
#define BETTERM1_FIRMWARE_TELEMETRY_H

#include <betterm1/trace.h>

enum {
    MAIN_TRACE_BOOT = 1,       /* value: observed data cookie */
    MAIN_TRACE_SELFTEST = 2,   /* value: error mask */
    MAIN_TRACE_EPOCH = 3       /* value: digest */
};

/* Single main-loop writer. Inspect while halted between calls. Timestamps
 * count completed epochs, not clock ticks. Oldest entries roll off first. */
extern bm_trace_t main_trace;

void telemetry_boot(uint32_t cookie);
void telemetry_selftest(uint32_t errors);
void telemetry_epoch(uint32_t heartbeat, uint32_t digest);

#endif
