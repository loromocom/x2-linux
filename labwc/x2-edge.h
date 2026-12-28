/* x2-edge.h: is a finger that starts at an edge of the screen a swipe?
 *
 * Part of labwc/edge-swipe.patch (HP Chromebook x2 11, x2-linux), used by
 * labwc's src/input/touch.c. Only arithmetic, so that it can be tested without
 * a screen: labwc/test-x2-edge.c.
 *
 * labwc keeps a finger that lands at an edge to itself until it is clear what it
 * is. A swipe away from the edge is labwc's, and the program under the finger
 * never hears of it. Anything else (a tap, a finger that rests, one that moves
 * along the edge like on a scroll bar, a second finger) is let go: the program
 * gets the touch from its beginning, a moment late.
 *
 * All lengths in mm on the screen as it is turned, x to the right, y down;
 * times in ms.
 */
#ifndef X2_EDGE_H
#define X2_EDGE_H

#include <math.h>
#include <stdbool.h>
#include <stdint.h>

#define X2_EDGE_BOTTOM_MM 8.0	/* a swipe up starts this close to the bottom */
#define X2_EDGE_SIDE_MM 5.0	/* a swipe inwards this close to a side */
#define X2_EDGE_UP_MM 15.0	/* how far up makes it a swipe */
#define X2_EDGE_IN_MM 12.0	/* how far inwards */
#define X2_EDGE_STRAIGHT 1.5	/* so many times farther than to the side */
#define X2_EDGE_SLOP_MM 3.0	/* less than this is a finger that rests */
#define X2_EDGE_REST_MS 300	/* a finger that rests is let go after this */
#define X2_EDGE_SWIPE_MS 1000	/* a swipe has got that far within this time */

enum {
	X2_EDGE_LET_GO = -1,	/* not a swipe: the program's */
	X2_EDGE_WAIT = 0,	/* not clear yet */
	X2_EDGE_BOTTOM = 1,	/* a swipe from this edge; also bits of a set */
	X2_EDGE_LEFT = 2,
	X2_EDGE_RIGHT = 4,
};

struct x2_edge {
	int edges;	/* the edges it may be a swipe from */
	double x, y;	/* where it started */
	uint32_t start;
	double far;	/* the farthest it has been from there, in x or y */
};

/* The edges that a finger at this place is at; 0 if none. */
static inline int
x2_edge_at(double x, double y, double width, double height)
{
	int edges = 0;
	if (height - y <= X2_EDGE_BOTTOM_MM) {
		edges |= X2_EDGE_BOTTOM;
	}
	if (x <= X2_EDGE_SIDE_MM) {
		edges |= X2_EDGE_LEFT;
	}
	if (width - x <= X2_EDGE_SIDE_MM) {
		edges |= X2_EDGE_RIGHT;
	}
	return edges;
}

/*
 * The empty space beside the on-screen keyboard's keys, which its window
 * covers too. Measured for x2-gestures (OSK_SIDE_MM there): 13 mm on either
 * side when wide, 14 left and 9 right when upright. A swipe up that starts
 * there is a swipe; over the keys it is typing.
 */
static inline bool
x2_edge_beside_keys(double x, double width, double height)
{
	bool upright = height > width;
	return x <= (upright ? 14.0 : 13.0)
		|| width - x <= (upright ? 9.0 : 13.0);
}

static inline struct x2_edge
x2_edge_begin(int edges, double x, double y, uint32_t now)
{
	return (struct x2_edge){ .edges = edges, .x = x, .y = y, .start = now };
}

/* The finger is at x, y now (or still is): what is it? */
static inline int
x2_edge_judge(struct x2_edge *edge, double x, double y, uint32_t now)
{
	double right = x - edge->x;
	double up = edge->y - y;
	double sideways = fabs(right), upright = fabs(up);
	double most = fmax(sideways, upright);
	uint32_t took = now - edge->start;
	if (most > edge->far) {
		edge->far = most;
	}

	if (took >= X2_EDGE_SWIPE_MS) {
		return X2_EDGE_LET_GO;
	}
	if ((edge->edges & X2_EDGE_BOTTOM) && up >= X2_EDGE_UP_MM
			&& up > X2_EDGE_STRAIGHT * sideways) {
		return X2_EDGE_BOTTOM;
	}
	if ((edge->edges & X2_EDGE_LEFT) && right >= X2_EDGE_IN_MM
			&& right > X2_EDGE_STRAIGHT * upright) {
		return X2_EDGE_LEFT;
	}
	if ((edge->edges & X2_EDGE_RIGHT) && -right >= X2_EDGE_IN_MM
			&& -right > X2_EDGE_STRAIGHT * upright) {
		return X2_EDGE_RIGHT;
	}
	if (edge->far < X2_EDGE_SLOP_MM) {
		return took >= X2_EDGE_REST_MS ? X2_EDGE_LET_GO : X2_EDGE_WAIT;
	}
	/* It moves: may it still become a swipe from one of its edges? */
	if (((edge->edges & X2_EDGE_BOTTOM) && up >= sideways)
			|| ((edge->edges & X2_EDGE_LEFT) && right >= upright)
			|| ((edge->edges & X2_EDGE_RIGHT) && -right >= upright)) {
		return X2_EDGE_WAIT;
	}
	return X2_EDGE_LET_GO;
}

#endif /* X2_EDGE_H */
