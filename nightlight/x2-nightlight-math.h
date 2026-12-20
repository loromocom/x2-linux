/* x2-nightlight-math.h: the night light's numbers, apart from Wayland.
 *
 * Dim d and Warmth w (percent, from Tablet settings) become plain gains:
 *   red   = 1 - d
 *   green = (1 - d) * (1 - 0.4 w)
 *   blue  = (1 - d) * (1 - w)
 * At 50 and 50: 0.50, 0.40, 0.25, the matrix of the hardware test of
 * 20 Dec 2026 (log.md). Dim stops at 80% so the screen cannot go black.
 * Header only; tested by nightlight/test-x2-nightlight.c.
 */
#ifndef X2_NIGHTLIGHT_MATH_H
#define X2_NIGHTLIGHT_MATH_H

#include <stddef.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

#define X2NL_DIM_MAX 80
#define X2NL_DEFAULT_DIM 50
#define X2NL_DEFAULT_WARMTH 50

struct x2nl_gains {
	double r, g, b;
};

struct x2nl_config {
	int on, dim, warmth;
};

static inline int x2nl_clamp(int v, int lo, int hi) {
	return v < lo ? lo : (v > hi ? hi : v);
}

static inline struct x2nl_gains x2nl_gains(int dim, int warmth) {
	double d = x2nl_clamp(dim, 0, X2NL_DIM_MAX) / 100.0;
	double w = x2nl_clamp(warmth, 0, 100) / 100.0;
	struct x2nl_gains g = { 1.0 - d, (1.0 - d) * (1.0 - 0.4 * w), (1.0 - d) * (1.0 - w) };
	return g;
}

/* Straight ramps of n entries each: red, then green, then blue. */
static inline void x2nl_fill_ramps(uint16_t *lut, size_t n, struct x2nl_gains g) {
	const double gain[3] = { g.r, g.g, g.b };
	for (int c = 0; c < 3; c++) {
		for (size_t i = 0; i < n; i++) {
			double v = n > 1 ? gain[c] * (double)i / (double)(n - 1) : gain[c];
			v = v * 65535.0 + 0.5;
			lut[c * n + i] = v >= 65535.0 ? 65535 : (v <= 0.0 ? 0 : (uint16_t)v);
		}
	}
}

static inline int x2nl_number(const char *s, int *out) {
	while (*s == ' ' || *s == '\t') {
		s++;
	}
	char *end;
	long v = strtol(s, &end, 10);
	if (end == s) {
		return 0;
	}
	while (*end == ' ' || *end == '\t' || *end == '\r') {
		end++;
	}
	if (*end != '\0') {
		return 0;
	}
	if (v < -1000) {
		v = -1000;
	} else if (v > 1000) {
		v = 1000;
	}
	*out = (int)v;
	return 1;
}

/* The settings file: "on=1", "dim=50", "warmth=50", one per line; "#" starts
 * a comment. Missing or bad values keep the defaults; on is 1 only for "1". */
static inline struct x2nl_config x2nl_parse(const char *text) {
	struct x2nl_config c = { 0, X2NL_DEFAULT_DIM, X2NL_DEFAULT_WARMTH };
	const char *p = text;
	while (p != NULL && *p != '\0') {
		const char *nl = strchr(p, '\n');
		size_t len = nl != NULL ? (size_t)(nl - p) : strlen(p);
		char line[128];
		if (len >= sizeof(line)) {
			len = sizeof(line) - 1;
		}
		memcpy(line, p, len);
		line[len] = '\0';
		p = nl != NULL ? nl + 1 : NULL;

		char *key = line;
		while (*key == ' ' || *key == '\t') {
			key++;
		}
		char *eq = strchr(key, '=');
		if (*key == '#' || eq == NULL) {
			continue;
		}
		*eq = '\0';
		for (char *k = eq; k > key && (k[-1] == ' ' || k[-1] == '\t'); k--) {
			k[-1] = '\0';
		}
		int v = 0;
		int ok = x2nl_number(eq + 1, &v);
		if (strcmp(key, "on") == 0) {
			c.on = ok && v == 1;
		} else if (strcmp(key, "dim") == 0 && ok) {
			c.dim = x2nl_clamp(v, 0, X2NL_DIM_MAX);
		} else if (strcmp(key, "warmth") == 0 && ok) {
			c.warmth = x2nl_clamp(v, 0, 100);
		}
	}
	return c;
}

#endif
