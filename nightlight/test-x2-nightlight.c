/* Tests for nightlight/x2-nightlight-math.h, and the whole way from the
 * sliders to the colour matrix (with labwc/x2-ctm.h). Built and run by
 * labwc/build-x2-labwc.sh before anything is built, and on any machine:
 *   cc -std=c11 -Wall -Wextra -Werror -I labwc -o /tmp/t nightlight/test-x2-nightlight.c -lm && /tmp/t
 */
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include "x2-nightlight-math.h"
#include "x2-ctm.h"

static int failures;

#define CHECK(cond, ...) do { \
	if (!(cond)) { failures++; printf("FAIL %s:%d: ", __FILE__, __LINE__); printf(__VA_ARGS__); printf("\n"); } \
} while (0)

static int near(double a, double b) {
	return fabs(a - b) < 1e-9;
}

int main(void) {
	struct x2nl_gains g;

	g = x2nl_gains(50, 50);
	CHECK(near(g.r, 0.50) && near(g.g, 0.40) && near(g.b, 0.25), "50/50 gives %f %f %f", g.r, g.g, g.b);
	g = x2nl_gains(0, 0);
	CHECK(near(g.r, 1) && near(g.g, 1) && near(g.b, 1), "0/0 gives %f %f %f", g.r, g.g, g.b);
	g = x2nl_gains(0, 100);
	CHECK(near(g.r, 1) && near(g.g, 0.6) && near(g.b, 0), "warmth 100 gives %f %f %f", g.r, g.g, g.b);
	g = x2nl_gains(95, 0);
	CHECK(near(g.r, 0.2) && near(g.g, 0.2) && near(g.b, 0.2), "dim stops at 80: %f %f %f", g.r, g.g, g.b);
	g = x2nl_gains(-10, 250);
	CHECK(near(g.r, 1) && near(g.g, 0.6) && near(g.b, 0), "out of range values clamped: %f %f %f", g.r, g.g, g.b);
	CHECK(X2NL_DIM_MAX == 80, "dim maximum");

	uint16_t lut[3 * 256];
	x2nl_fill_ramps(lut, 256, x2nl_gains(50, 50));
	CHECK(lut[0] == 0 && lut[256] == 0 && lut[512] == 0, "ramps start at 0");
	CHECK(lut[255] == 32768 && lut[511] == 26214 && lut[767] == 16384,
		"ramp ends %u %u %u", lut[255], lut[511], lut[767]);
	x2nl_fill_ramps(lut, 256, x2nl_gains(0, 0));
	CHECK(lut[255] == 65535 && lut[128] == 32896, "identity ramp %u %u", lut[255], lut[128]);

	/* Sliders to matrix: what the patched wlroots will make of the helper's ramps. */
	int pairs[][2] = { {50, 50}, {0, 0}, {80, 100}, {30, 70}, {80, 0} };
	for (size_t k = 0; k < sizeof(pairs) / sizeof(pairs[0]); k++) {
		g = x2nl_gains(pairs[k][0], pairs[k][1]);
		x2nl_fill_ramps(lut, 256, g);
		uint64_t m[9];
		x2_ctm_from_lut(lut, 256, m);
		double r = (double)m[0] / 4294967296.0, gg = (double)m[4] / 4294967296.0, b = (double)m[8] / 4294967296.0;
		CHECK(fabs(r - g.r) < 2e-5 && fabs(gg - g.g) < 2e-5 && fabs(b - g.b) < 2e-5,
			"%d/%d: matrix %f %f %f, wanted %f %f %f", pairs[k][0], pairs[k][1], r, gg, b, g.r, g.g, g.b);
	}

	struct x2nl_config c;
	c = x2nl_parse("");
	CHECK(c.on == 0 && c.dim == 50 && c.warmth == 50, "empty file: defaults, off");
	c = x2nl_parse("# x2-nightlight\non=1\ndim=30\nwarmth=70\n");
	CHECK(c.on == 1 && c.dim == 30 && c.warmth == 70, "full file: %d %d %d", c.on, c.dim, c.warmth);
	c = x2nl_parse("  on = 1 \r\nwarmth=\nbogus=3\ndim=abc\n");
	CHECK(c.on == 1 && c.dim == 50 && c.warmth == 50, "spaces, CR, bad numbers: %d %d %d", c.on, c.dim, c.warmth);
	c = x2nl_parse("on=1\ndim=95\nwarmth=-5");
	CHECK(c.dim == 80 && c.warmth == 0, "clamped on reading, no newline at the end: %d %d", c.dim, c.warmth);
	c = x2nl_parse("on=0\n");
	CHECK(c.on == 0, "off");
	c = x2nl_parse("on=yes\n");
	CHECK(c.on == 0, "anything but 1 is off");

	if (failures) {
		printf("%d failed\n", failures);
		return 1;
	}
	printf("x2-nightlight: all passed\n");
	return 0;
}
