/* Tests for labwc/x2-ctm.h (the gamma ramp to colour matrix step of
 * labwc/wlroots-ctm.patch). Built and run by labwc/build-x2-labwc.sh before
 * anything is built, and on any machine with a C compiler:
 *   cc -std=c11 -Wall -Wextra -Werror -o /tmp/t labwc/test-x2-ctm.c -lm && /tmp/t
 */
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include "x2-ctm.h"

static int failures;

#define CHECK(cond, ...) do { \
	if (!(cond)) { failures++; printf("FAIL %s:%d: ", __FILE__, __LINE__); printf(__VA_ARGS__); printf("\n"); } \
} while (0)

static void ramp(uint16_t *out, size_t n, double gain) {
	for (size_t i = 0; i < n; i++) {
		out[i] = (uint16_t)lround(gain * (double)i / (double)(n - 1) * 65535.0);
	}
}

static double as_double(uint64_t fixed) {
	return (double)fixed / 4294967296.0;
}

int main(void) {
	uint16_t r[256];

	ramp(r, 256, 1.0);
	CHECK(fabs(x2_ctm_gain(r, 256) - 1.0) < 1e-9, "identity ramp gives %f", x2_ctm_gain(r, 256));
	ramp(r, 256, 0.5);
	CHECK(fabs(x2_ctm_gain(r, 256) - 0.5) < 2e-5, "half ramp gives %f", x2_ctm_gain(r, 256));
	ramp(r, 256, 0.0);
	CHECK(x2_ctm_gain(r, 256) == 0.0, "zero ramp gives %f", x2_ctm_gain(r, 256));
	CHECK(x2_ctm_gain(r, 1) == 1.0, "a ramp of one entry counts as identity");
	CHECK(x2_ctm_gain(NULL, 256) == 1.0, "no ramp counts as identity");

	/* A ramp that a client bent (gamma 2.2 at full strength): the fit stays in 0..1. */
	for (size_t i = 0; i < 256; i++) {
		r[i] = (uint16_t)lround(pow((double)i / 255.0, 2.2) * 65535.0);
	}
	double bent = x2_ctm_gain(r, 256);
	CHECK(bent > 0.0 && bent <= 1.0, "bent ramp gives %f", bent);

	CHECK(x2_ctm_fixed(1.0) == (UINT64_C(1) << 32), "1.0 is 1 << 32");
	CHECK(x2_ctm_fixed(0.5) == (UINT64_C(1) << 31), "0.5 is 1 << 31");
	CHECK(x2_ctm_fixed(0.0) == 0, "0 is 0");
	CHECK(x2_ctm_fixed(1.7) == (UINT64_C(1) << 32), "above 1 is clamped to 1");
	CHECK(x2_ctm_fixed(-0.3) == 0, "below 0 is clamped to 0 (no sign bit)");
	CHECK(x2_ctm_fixed(NAN) == 0, "NaN is 0");

	uint64_t m[9];
	x2_ctm_from_lut(NULL, 0, m);
	for (int i = 0; i < 9; i++) {
		uint64_t want = (i % 4 == 0) ? (UINT64_C(1) << 32) : 0;
		CHECK(m[i] == want, "identity matrix entry %d is %llu", i, (unsigned long long)m[i]);
	}

	/* The night light at Dim 50%, Warmth 50%: gains 0.50, 0.40, 0.25. */
	uint16_t lut[3 * 256];
	ramp(lut, 256, 0.50);
	ramp(lut + 256, 256, 0.40);
	ramp(lut + 512, 256, 0.25);
	x2_ctm_from_lut(lut, 256, m);
	CHECK(fabs(as_double(m[0]) - 0.50) < 2e-5, "red gain %f", as_double(m[0]));
	CHECK(fabs(as_double(m[4]) - 0.40) < 2e-5, "green gain %f", as_double(m[4]));
	CHECK(fabs(as_double(m[8]) - 0.25) < 2e-5, "blue gain %f", as_double(m[8]));
	for (int i = 0; i < 9; i++) {
		if (i % 4 != 0) {
			CHECK(m[i] == 0, "off-diagonal entry %d is %llu", i, (unsigned long long)m[i]);
		}
	}
	CHECK((m[0] >> 63) == 0 && (m[4] >> 63) == 0 && (m[8] >> 63) == 0, "no sign bits");

	CHECK(X2_CTM_GAMMA_SIZE == 256, "gamma size offered to clients");

	if (failures) {
		printf("%d failed\n", failures);
		return 1;
	}
	printf("x2-ctm: all passed\n");
	return 0;
}
