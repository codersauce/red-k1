#pragma once
#include <stdint.h>

/* Keep this in sync with disk/stamp. A mode change can share the same
 * timestamp as the previous write. Windows supplies the read-only flag. */
struct rk_stamp {
    uint64_t device, inode;
    int64_t size, msec, mnsec, csec, cnsec;
    int32_t readonly, mode;
};
_Static_assert(sizeof(struct rk_stamp) == 64, "disk/stamp size");
