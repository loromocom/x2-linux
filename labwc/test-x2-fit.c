/* Tests for labwc/x2-fit.h (where a floating window goes when the screen is turned
 * or gets another size; labwc/window-fit.patch). Built and run by
 * labwc/build-x2-labwc.sh before anything is built, and on any machine with a C
 * compiler:
 *   cc -std=c11 -Wall -Wextra -Werror -o /tmp/t labwc/test-x2-fit.c && /tmp/t
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

struct wlr_box {
	int x, y;
	int width, height;
};
#include "x2-fit.h"

static int failures;

static void check(const char *what, bool ok, struct wlr_box g) {
	printf("%s  %s", ok ? "ok  " : "FAIL", what);
	if (!ok) {
		failures++;
		printf("  [%dx%d at %d,%d]", g.width, g.height, g.x, g.y);
	}
	printf("\n");
}

static bool is(struct wlr_box g, int x, int y, int w, int h) {
	return g.x == x && g.y == y && g.width == w && g.height == h;
}

static bool same(struct wlr_box a, struct wlr_box b) {
	return is(a, b.x, b.y, b.width, b.height);
}

/* The screen at scale 1.625, with a panel of 34 at the bottom, a title bar of 26
 * and borders of 1. */
static const struct wlr_box WIDE = { 0, 0, 1329, 852 }, TALL = { 0, 0, 886, 1295 };
static const struct x2_frame F = { .left = 1, .right = 1, .top = 27, .bottom = 1 };

/* What labwc keeps for each window (view->last_placement): the user's placement and
 * the area it was made in. This is the patch's use of it, in small. */
struct win {
	struct wlr_box set, on, now;
	struct x2_frame f;
};

static void place(struct win *w, struct wlr_box g, struct wlr_box area) {
	w->set = w->now = g;
	w->on = area;
}

static void turn(struct win *w, struct wlr_box area) {
	if (memcmp(&w->on, &area, sizeof(area)) == 0) {
		w->now = w->set;
		return;
	}
	w->set = x2_fit_inside(w->set, w->on, &w->f);
	w->now = x2_fit_map(w->set, w->on, area, &w->f);
}

int main(void) {
	struct wlr_box g;

	g = x2_fit_map((struct wlr_box){ 1, 200, 1327, 400 }, WIDE, TALL, &F);
	check("full width stays full width, wide to upright", g.x == 1 && g.width == 884 && g.height == 400, g);
	g = x2_fit_map((struct wlr_box){ 1, 200, 884, 400 }, TALL, WIDE, &F);
	check("full width stays full width, upright to wide", g.x == 1 && g.width == 1327 && g.height == 400, g);
	g = x2_fit_map((struct wlr_box){ 12, 200, 1300, 400 }, WIDE, TALL, &F);
	check("nearly full width counts as full", g.x == 1 && g.width == 884, g);
	g = x2_fit_map((struct wlr_box){ 1, 200, 1280, 400 }, WIDE, TALL, &F);
	check("47 units free is not full width, but shrinks to fit", g.x == 1 && g.width == 884, g);
	g = x2_fit_map((struct wlr_box){ 1, 200, 830, 400 }, TALL, WIDE, &F);
	check("54 units free is not full width: size kept", g.x == 1 && g.width == 830, g);
	g = x2_fit_map((struct wlr_box){ 300, 27, 500, 824 }, WIDE, TALL, &F);
	check("full height stays full height, wide to upright", g.y == 27 && g.height == 1267 && g.width == 500, g);
	g = x2_fit_map((struct wlr_box){ 300, 27, 500, 1267 }, TALL, WIDE, &F);
	check("full height stays full height, upright to wide", g.y == 27 && g.height == 824 && g.width == 500, g);
	g = x2_fit_map((struct wlr_box){ 1, 27, 1327, 824 }, WIDE, TALL, &F);
	check("full both ways", is(g, 1, 27, 884, 1267), g);

	g = x2_fit_map((struct wlr_box){ 1, 27, 500, 400 }, WIDE, TALL, &F);
	check("in the top left corner stays there", is(g, 1, 27, 500, 400), g);
	g = x2_fit_map((struct wlr_box){ 828, 451, 500, 400 }, WIDE, TALL, &F);
	check("in the bottom right corner stays there", is(g, 885 - 500, 1294 - 400, 500, 400), g);
	g = x2_fit_map((struct wlr_box){ 415, 239, 500, 400 }, WIDE, TALL, &F);
	check("in the middle stays in the middle", abs(g.x - 193) <= 1 && abs(g.y - 461) <= 1
		&& g.width == 500 && g.height == 400, g);
	g = x2_fit_map((struct wlr_box){ 1 + 827 / 3, 100, 500, 400 }, WIDE, TALL, &F);
	check("a third of the free space at its left stays a third", abs(g.x - 1 - 384 / 3) <= 1, g);

	g = x2_fit_map((struct wlr_box){ 200, 100, 1000, 700 }, WIDE, TALL, &F);
	check("too wide shrinks to fit, height kept", g.x == 1 && g.width == 884 && g.height == 700
		&& x2_fit_is_inside(g, TALL, &F), g);
	g = x2_fit_map((struct wlr_box){ 90, 130, 700, 1000 }, TALL, WIDE, &F);
	check("too high shrinks to fit, width kept", g.y == 27 && g.height == 824 && g.width == 700
		&& x2_fit_is_inside(g, WIDE, &F), g);

	struct x2_frame big = F;
	big.min_width = 1259;
	big.min_height = 300;
	g = x2_fit_map((struct wlr_box){ 30, 27, 1259, 800 }, WIDE, TALL, &big);
	check("minimum width too large: right end and top in view", g.width == 1259
		&& g.x + g.width + 1 == 886 && g.y >= 27, g);
	big.close_left = true;
	g = x2_fit_map((struct wlr_box){ 30, 27, 1259, 800 }, WIDE, TALL, &big);
	check("the same with the close button at the left", g.width == 1259 && g.x == 1, g);
	big.min_height = 1100;
	g = x2_fit_map((struct wlr_box){ 1, 100, 500, 1100 }, TALL, WIDE, &big);
	check("minimum height too large: top in view", g.height == 1100 && g.y == 27, g);
	big = F;
	big.min_width = 700;
	g = x2_fit_map((struct wlr_box){ 200, 100, 800, 400 }, WIDE, (struct wlr_box){ 0, 0, 760, 1295 }, &big);
	check("does not shrink below a minimum that fits", g.width == 758 && x2_fit_is_inside(g, (struct wlr_box){ 0, 0, 760, 1295 }, &big), g);

	/* Turns, by way of what labwc keeps. */
	static const struct wlr_box start[] = {
		{ 217, 127, 800, 600 }, { 828, 451, 500, 400 }, { 3, 28, 1291, 821 },
		{ 101, 33, 1101, 777 }, { 1, 27, 1327, 824 }, { 777, 27, 401, 824 },
	};
	bool back = true, inside = true, alike = true;
	for (size_t i = 0; i < sizeof(start) / sizeof(start[0]); i++) {
		struct win w = { .f = F };
		struct wlr_box first = { 0 };
		place(&w, start[i], WIDE);
		for (int n = 0; n < 10; n++) {
			turn(&w, TALL);
			if (n == 0) {
				first = w.now;
			}
			alike &= same(first, w.now);
			inside &= x2_fit_is_inside(w.now, TALL, &F);
			turn(&w, WIDE);
			back &= same(w.now, start[i]);
			g = w.now;
		}
	}
	check("ten turns there and back: size and place as set", back, g);
	check("ten turns: upright the same each time", alike, g);
	check("ten turns: always inside", inside, g);

	struct win w = { .f = F };
	place(&w, (struct wlr_box){ 217, 127, 1000, 600 }, WIDE);
	turn(&w, TALL);
	place(&w, (struct wlr_box){ 285, 700, 600, 594 }, TALL);
	turn(&w, WIDE);
	check("moved and resized while upright: from there", is(w.now, 1328 - 600, 851 - 594, 600, 594), w.now);
	turn(&w, TALL);
	check("and back to where it was put upright", is(w.now, 285, 700, 600, 594), w.now);

	place(&w, (struct wlr_box){ 1000, 500, 600, 500 }, WIDE);
	check("dragged partly off by hand: known as such", !x2_fit_is_inside(w.now, WIDE, &F), w.now);
	turn(&w, TALL);
	check("brought in by the turn", x2_fit_is_inside(w.now, TALL, &F) && w.now.width == 600, w.now);
	turn(&w, WIDE);
	check("and still in after turning back", is(w.now, 1328 - 600, 851 - 500, 600, 500), w.now);

	/* The small VNC screen lies over the panel and is taken for it, so both have the
	 * same area. At its own rounding (one unit) a window must not move or change. */
	struct wlr_box vnc = { 0, 0, 1330, 852 };
	g = x2_fit_map((struct wlr_box){ 217, 127, 800, 600 }, WIDE, vnc, &F);
	check("VNC screen one unit wider: same size, at most one unit away",
		abs(g.x - 217) <= 1 && g.y == 127 && g.width == 800 && g.height == 600, g);
	/* A screen that does not begin at 0,0 of its area (a panel at the top or left). */
	g = x2_fit_map((struct wlr_box){ 41, 61, 500, 400 }, (struct wlr_box){ 40, 34, 1289, 852 },
		(struct wlr_box){ 40, 34, 846, 1295 }, &F);
	check("an area that does not begin at 0,0", is(g, 41, 61, 500, 400), g);

	/* Scale 1.75 to 1.625 and to 1.5; the panel appearing. */
	struct wlr_box old = { 0, 0, 1234, 789 };
	g = x2_fit_map((struct wlr_box){ 1, 27, 1232, 761 }, old, WIDE, &F);
	check("scale change: full stays full", is(g, 1, 27, 1327, 824), g);
	g = x2_fit_map((struct wlr_box){ 733, 388, 500, 400 }, old, WIDE, &F);
	check("scale change: corner stays corner, size kept", is(g, 828, 451, 500, 400), g);
	g = x2_fit_map((struct wlr_box){ 1, 27, 1327, 858 }, (struct wlr_box){ 0, 0, 1329, 886 }, WIDE, &F);
	check("panel appearing: a full window makes room", is(g, 1, 27, 1327, 824), g);

	/* No title bar of labwc's (GTK 4 draws its own). */
	struct x2_frame bare = { 0 };
	g = x2_fit_map((struct wlr_box){ 0, 0, 1329, 852 }, WIDE, TALL, &bare);
	check("without borders: full both ways", same(g, TALL), g);

	if (failures) {
		printf("%d checks failed\n", failures);
		return 1;
	}
	printf("all checks passed\n");
	return 0;
}
