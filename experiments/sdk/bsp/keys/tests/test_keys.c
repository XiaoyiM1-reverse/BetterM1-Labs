#include "bsp/m1_keys.h"
#define CHECK(x) do { if (!(x)) return __LINE__; } while (0)

int main(void)
{
    m1_keys_filter_t f = {0};
    for (unsigned i = 0; i < 64; ++i) {
        m1_key_sample_t sample = {
            ~((i & 8u) >> 3 | (i & 4u) >> 1 | (i & 16u) << 15),
            ~((i & 3u) << 3 | (i & 32u) >> 3)
        };
        CHECK(m1_keys_candidates(sample) == i);
    }
    CHECK(!m1_keys_update(&f, 0));
    CHECK(!m1_keys_update(&f, M1_KEY_HALF));
    CHECK(!m1_keys_update(&f, 0));
    CHECK(!m1_keys_update(&f, 1));
    CHECK(m1_keys_update(&f, 3) == M1_KEY_HALF && f.stable == 1);
    CHECK(m1_keys_update(&f, 3) == M1_KEY_FULL && f.stable == 3);
    CHECK(!m1_keys_update(&f, 0));
    CHECK(m1_keys_update(&f, 0) == 3 && !f.stable);
    static const unsigned phase[] = {0,1,3,2,0};
    for (unsigned i = 0; i < 4; ++i) {
        CHECK(m1_dial_delta(phase[i], phase[i+1]) == 1);
        CHECK(m1_dial_delta(phase[i+1], phase[i]) == -1);
        CHECK(!m1_dial_delta(i, i ^ 3u));
        CHECK(!m1_dial_delta(i, i));
    }
    CHECK(!m1_dial_delta(4, 5));
    return 0;
}
