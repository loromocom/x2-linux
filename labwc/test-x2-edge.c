/* Unit tests for x2-edge.h (labwc/edge-swipe.patch). Run by build-x2-labwc.sh
 * before anything is built, and by hand on any machine:
 *   cc -std=c11 -Wall -Wextra -Werror -o /tmp/t labwc/test-x2-edge.c -lm && /tmp/t
 */
#include <stdio.h>
#include "x2-edge.h"

static int failed, passed;

static void
check(const char *what, int got, int want)
{
	if (got == want) {
		passed++;
		return;
	}
	failed++;
	printf("FAILED %s: got %d, want %d\n", what, got, want);
}

/* A finger that goes straight from one place to another in steps of 10 ms.
 * Returns the first verdict that is not "wait". */
static int
drag(int edges, double x0, double y0, double x1, double y1, uint32_t ms)
{
	struct x2_edge edge = x2_edge_begin(edges, x0, y0, 5000);
	int verdict = X2_EDGE_WAIT;
	for (uint32_t t = 10; t <= ms && verdict == X2_EDGE_WAIT; t += 10) {
		double part = (double)t / ms;
		verdict = x2_edge_judge(&edge, x0 + (x1 - x0) * part,
			y0 + (y1 - y0) * part, 5000 + t);
	}
	return verdict;
}

int
main(void)
{
	const double W = 233, H = 155;	/* the screen, wide */

	/* Where a finger is */
	check("middle", x2_edge_at(100, 80, W, H), 0);
	check("bottom", x2_edge_at(100, 150, W, H), X2_EDGE_BOTTOM);
	check("just above the bottom strip", x2_edge_at(100, 146, W, H), 0);
	check("top is no edge", x2_edge_at(100, 1, W, H), 0);
	check("left", x2_edge_at(2, 80, W, H), X2_EDGE_LEFT);
	check("right", x2_edge_at(231, 80, W, H), X2_EDGE_RIGHT);
	check("corner", x2_edge_at(2, 153, W, H), X2_EDGE_BOTTOM | X2_EDGE_LEFT);
	check("upright, bottom", x2_edge_at(80, 230, H, W), X2_EDGE_BOTTOM);
	check("upright, right", x2_edge_at(153, 80, H, W), X2_EDGE_RIGHT);

	/* Beside the on-screen keyboard's keys */
	check("wide, left margin", x2_edge_beside_keys(12, W, H), 1);
	check("wide, over the keys", x2_edge_beside_keys(100, W, H), 0);
	check("wide, right margin", x2_edge_beside_keys(222, W, H), 1);
	check("upright, right margin is narrower", x2_edge_beside_keys(144, H, W), 0);
	check("upright, right margin", x2_edge_beside_keys(147, H, W), 1);

	/* Swipes */
	check("up", drag(X2_EDGE_BOTTOM, 100, 153, 100, 120, 200), X2_EDGE_BOTTOM);
	check("up, a little askew", drag(X2_EDGE_BOTTOM, 100, 153, 112, 120, 200), X2_EDGE_BOTTOM);
	check("from the left", drag(X2_EDGE_LEFT, 2, 80, 40, 85, 200), X2_EDGE_LEFT);
	check("from the right", drag(X2_EDGE_RIGHT, 231, 80, 190, 75, 200), X2_EDGE_RIGHT);
	check("corner, up", drag(X2_EDGE_BOTTOM | X2_EDGE_LEFT, 2, 153, 4, 120, 200), X2_EDGE_BOTTOM);
	check("corner, inwards", drag(X2_EDGE_BOTTOM | X2_EDGE_LEFT, 2, 153, 40, 150, 200), X2_EDGE_LEFT);
	check("slow, but within the time", drag(X2_EDGE_BOTTOM, 100, 153, 100, 133, 900), X2_EDGE_BOTTOM);

	/* Not swipes: the program gets the touch */
	check("along the right edge (scroll bar)", drag(X2_EDGE_RIGHT, 231, 80, 231, 120, 300), X2_EDGE_LET_GO);
	check("along the bottom (text, a slider)", drag(X2_EDGE_BOTTOM, 100, 153, 140, 153, 300), X2_EDGE_LET_GO);
	check("outwards, off the screen", drag(X2_EDGE_LEFT, 4, 80, 0, 80, 100), X2_EDGE_LET_GO);
	check("down from the bottom strip", drag(X2_EDGE_BOTTOM, 100, 148, 100, 155, 200), X2_EDGE_LET_GO);
	check("too slow", drag(X2_EDGE_BOTTOM, 100, 153, 100, 120, 4000), X2_EDGE_LET_GO);
	check("rests (long press on the panel)", drag(X2_EDGE_BOTTOM, 100, 153, 100, 152, 700), X2_EDGE_LET_GO);
	check("a tap ends undecided", drag(X2_EDGE_BOTTOM, 100, 153, 100, 152, 90), X2_EDGE_WAIT);
	check("too short ends undecided", drag(X2_EDGE_BOTTOM, 100, 153, 100, 143, 200), X2_EDGE_WAIT);

	/* A scroll bar is let go early, not at the end of the drag */
	struct x2_edge edge = x2_edge_begin(X2_EDGE_RIGHT, 231, 80, 0);
	check("2 mm along the edge", x2_edge_judge(&edge, 231, 82, 30), X2_EDGE_WAIT);
	check("4 mm along the edge", x2_edge_judge(&edge, 231, 84, 60), X2_EDGE_LET_GO);

	/* The clock of the events starts again after 49 days */
	edge = x2_edge_begin(X2_EDGE_BOTTOM, 100, 153, UINT32_MAX - 50);
	check("over the clock's end", x2_edge_judge(&edge, 100, 130, 100), X2_EDGE_BOTTOM);

	printf("test-x2-edge: %d passed, %d failed\n", passed, failed);
	return failed ? 1 : 0;
}
