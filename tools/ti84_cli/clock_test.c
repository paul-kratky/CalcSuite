// SPDX-License-Identifier: GPL-3.0-or-later
/* A host test of ti84_cli.c's 12-hour clock logic, never shipped: tools/selftest/
   transfer_checks.py builds and runs it where a gcc is found. ti84_cli.c is included with its
   main renamed; no link is opened. */
#define main ti84_cli_main
#include "ti84_cli.c"
#undef main

static int fails = 0;
#define CHECK(c, what) do { if (c) printf("PASS %s\n", what); else { printf("FAIL %s\n", what); fails++; } } while (0)

/* A parameter answer: count, then id(2) ok(1) size(2) value */
static uint32_t answer(unsigned char *b, const uint16_t *ids, const unsigned char vals[][4],
                       const unsigned *sizes, int n) {
    uint32_t p = 2;
    b[0] = 0;
    b[1] = (unsigned char)n;
    for (int i = 0; i < n; i++) {
        b[p++] = (unsigned char)(ids[i] >> 8);
        b[p++] = (unsigned char)ids[i];
        b[p++] = 0;
        b[p++] = 0;
        b[p++] = (unsigned char)sizes[i];
        memcpy(b + p, vals[i], sizes[i]);
        p += sizes[i];
    }
    return p;
}

int main(void) {
    CHECK(hour_12(0) == 12 && hour_12(12) == 12 && hour_12(13) == 1 && hour_12(23) == 11 &&
          hour_12(7) == 7, "hour_12: 0->12, 12->12, 13->1, 23->11");
    CHECK(hours_match(13, 1, 1) && hours_match(13, 13, 0) && !hours_match(13, 1, 0),
          "12-hour CE: wrote 13, reads 1 = taken (24-hour: not)");
    CHECK(hours_match(0, 12, 2) && hours_match(12, 12, 1) && !hours_match(14, 1, 1) &&
          !hours_match(13, 0, 1), "12-hour: midnight and noon read 12; 14 isn't 1");
    /* The classic count gives the hour of the day: 2026-11-28 13:05:00 */
    uint32_t t = secs_since_1997(2026, 11, 28, 13, 5, 0);
    unsigned char b[64];
    uint16_t ids[1] = {PID_CLK_SECS_1997};
    unsigned char v[1][4] = {{(unsigned char)(t >> 24), (unsigned char)(t >> 16), (unsigned char)(t >> 8),
                              (unsigned char)t}};
    unsigned sz[1] = {4};
    uint32_t n = answer(b, ids, v, sz, 1);
    int h = 1;
    CHECK(clock_hour_24(b, n, 2026, 11, 28, &h, 5) == 1 && h == 13,
          "12-hour: the classic count makes 1 the 13th hour");
    h = 2;
    CHECK(clock_hour_24(b, n, 2026, 11, 28, &h, 5) == 0 && h == 2,
          "12-hour: a count that disagrees is not used");
    h = 1;
    CHECK(clock_hour_24(b, 2, 2026, 11, 28, &h, 5) == 0 && h == 1,
          "12-hour: no count, the hour stays as read (AM or PM not known)");
    printf("%s\n", fails ? "FAILED" : "ALL PASSED");
    return fails != 0;
}
