#include <bsp/m1_timer.h>
#include "telemetry.h"

/* Offline loader fixture. Read through volatile lvalues even at -Os. */
#define DATA_MAGIC 0x314d4244u
#ifdef BM_SLOT
const char firmware_version[] = "BetterM1 slot v1";
#else
const char firmware_version[] = "BetterM1 offline v1";
#endif
volatile uint32_t data_cookie = DATA_MAGIC;
volatile uint32_t boot_marker;
volatile uint32_t boot_errors;
volatile uint32_t bss_probe[4];
volatile uint32_t main_heartbeat;
volatile uint32_t main_digest;
volatile uint32_t boot_stage;
volatile uint32_t main_seq;
volatile uint32_t boot_cp15[3], previous_fault[4], retention_status;
volatile uint32_t entry_incompatible;
/* No board map or controller policy is authorized by this model. */
volatile const uint32_t external_valid_mask = 0;
volatile uint32_t retained[8] __attribute__((section(".retained"),aligned(32)));

static uint32_t ror32(uint32_t v, unsigned n) { return (v>>n)|(v<<(32-n)); }

/* A direct software restart keeps RAM. A new ELF load zeroes the RW tail. */
void boot_diagnostics(void)
{
#ifdef BM_SLOT
    /* Hosted alias mapping requires MMU and little endian; vectors stay OEM. */
    entry_incompatible = (boot_cp15[0] & 0x81u) != 1u;
#else
    /* Model assumes low vectors, little endian, no MMU or enabled caches. */
    entry_incompatible = boot_cp15[0] & ((1u<<13)|(1u<<12)|(1u<<7)|(1u<<2)|1u);
#endif
    uint32_t gen=retained[1], vector=retained[4], lr=retained[5], psr=retained[6];
    int epoch_ok=gen && retained[2]==~gen;
    uint32_t check=~(gen ^ ror32(vector,7) ^ ror32(lr,13) ^ ror32(psr,19));
    if (retained[0]==0x52455431u && epoch_ok && retained[3]==gen &&
        vector>=1 && vector<=7 && retained[7]==check) {
        previous_fault[1]=vector; previous_fault[2]=lr; previous_fault[3]=psr;
        previous_fault[0]=1; retention_status=1;
    } else if (retained[0] || retained[3]) retention_status=2;
    retained[0]=0; retained[3]=0;
    gen=epoch_ok && gen!=UINT32_MAX ? gen+1u : 1u;
    retained[1]=gen; retained[2]=~gen;
}

enum { BOOT_SELF_TEST = 1, BOOT_RUNNING = 2, BOOT_FAILED = 3 };

extern volatile const uint32_t __stack_guard[8];
static int guard_ok(void)
{
    for (unsigned i = 0; i < 8; ++i)
        if (__stack_guard[i] != 0xa6a6a6a6u) return 0;
    return 1;
}

int main(void)
{
    const volatile char *version = firmware_version;
    uint32_t errors = 0;
    boot_stage = BOOT_SELF_TEST;
    telemetry_boot(data_cookie);
    if (data_cookie != DATA_MAGIC)
        errors |= 1u;
    if (boot_marker || boot_errors || bss_probe[0] || bss_probe[3])
        errors |= 2u;
    if (version[0] != 'B' || version[sizeof firmware_version - 2] != '1')
        errors |= 4u;
    if (m1_timer_elapsed(UINT32_MAX, 0u) != 1u)
        errors |= 8u;
    if (!guard_ok()) errors |= 16u;
    if (entry_incompatible) errors |= 32u;
    (void)external_valid_mask; /* bit 0: WDT evidence, bit 1: external observer */

    boot_errors = errors;
    telemetry_selftest(errors);
    boot_marker = errors ? 0u : 1u;
    boot_stage = errors ? BOOT_FAILED : BOOT_RUNNING;
    if (errors) return (int)errors;

    /* Progress is a count of completed epochs, not a hardware clock. */
    uint32_t state = DATA_MAGIC;
    for (;;) {
        for (unsigned i = 0; i < 256; ++i)
            state = state * 1664525u + 1013904223u;
        if (!guard_ok()) {
            boot_errors = 16u;
            boot_marker = 0;
            boot_stage = BOOT_FAILED;
            return 16;
        }
        /* Offline observers: accept the pair only between equal even seq reads. */
        ++main_seq;
        main_digest = state;
        ++main_heartbeat;
        telemetry_epoch(main_heartbeat, main_digest);
        ++main_seq;
#ifdef BM_SLOT
        return 0; /* exactly one epoch; no dependence on volatile counter */
#endif
    }
}
