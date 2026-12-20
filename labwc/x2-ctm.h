/* x2-ctm.h: a gamma ramp turned into the display's colour matrix.
 *
 * Part of labwc/wlroots-ctm.patch (HP Chromebook x2 11, x2-linux). The
 * built-in screen's CRTC (msm DPU, sc7180) has no gamma table (GAMMA_LUT),
 * so wlroots refuses every night-light client. It does have a 3x3 colour
 * matrix (CTM). The patch takes the per-channel ramps that a client sends
 * through wlr-gamma-control and gives the CRTC a diagonal matrix: each
 * channel's gain is the least-squares slope of its ramp through the origin.
 * That is exact for straight ramps (what x2-nightlight sends: dim and
 * warmth are plain gains) and a fair stand-in for bent ones.
 *
 * Header only, no wlroots types, so that labwc/test-x2-ctm.c can test it
 * anywhere. Copied into wlroots' backend/drm/ by labwc/build-x2-labwc.sh.
 */
#ifndef X2_CTM_H
#define X2_CTM_H

#include <stddef.h>
#include <stdint.h>

/* Ramp length offered to gamma clients where the matrix stands in. */
#define X2_CTM_GAMMA_SIZE 256

/* Gain of one channel, 0..1; no ramp, or one entry, is 1. */
static inline double x2_ctm_gain(const uint16_t *ramp, size_t n) {
	if (ramp == NULL || n < 2) {
		return 1.0;
	}
	double sxy = 0.0, sxx = 0.0;
	for (size_t i = 0; i < n; i++) {
		double x = (double)i / (double)(n - 1);
		double y = (double)ramp[i] / 65535.0;
		sxy += x * y;
		sxx += x * x;
	}
	double g = sxy / sxx;
	if (!(g > 0.0)) {
		return 0.0;
	}
	if (g > 1.0) {
		return 1.0;
	}
	return g;
}

/* One entry of struct drm_color_ctm: S31.32 sign-magnitude. Only 0..1 is
 * used (the driver drops the sign), so anything else is clamped. */
static inline uint64_t x2_ctm_fixed(double v) {
	if (!(v > 0.0)) {
		return 0;
	}
	if (v > 1.0) {
		v = 1.0;
	}
	return (uint64_t)(v * 4294967296.0 + 0.5);
}

/* The nine entries, row by row, from a 3x1D LUT (n red values, then n green,
 * then n blue). No LUT gives the identity matrix. */
static inline void x2_ctm_from_lut(const uint16_t *lut, size_t n, uint64_t m[9]) {
	double r = 1.0, g = 1.0, b = 1.0;
	if (lut != NULL && n > 0) {
		r = x2_ctm_gain(lut, n);
		g = x2_ctm_gain(lut + n, n);
		b = x2_ctm_gain(lut + 2 * n, n);
	}
	for (int i = 0; i < 9; i++) {
		m[i] = 0;
	}
	m[0] = x2_ctm_fixed(r);
	m[4] = x2_ctm_fixed(g);
	m[8] = x2_ctm_fixed(b);
}

#endif
