/* x2-hand.h: what are four fingers on the screen doing?
 *
 * Part of labwc/four-fingers.patch (HP Chromebook x2 11, x2-linux), used by
 * labwc's src/input/touch.c. Only arithmetic, so that it can be tested without
 * a screen: labwc/test-x2-hand.c.
 *
 * Pinched together: the window switcher. All to one side: the other desktop.
 * Up: the switcher with the windows of both desktops. Down: away with it.
 * From the fourth finger on, no program gets any of them.
 *
 * All lengths in mm on the screen as it is turned, x to the right, y down;
 * times in ms.
 */
#ifndef X2_HAND_H
#define X2_HAND_H

#include <math.h>
#include <stdbool.h>
#include <stdint.h>

#define X2_HAND_FINGERS 4	/* so many (or more) make a gesture */
#define X2_HAND_MOST 10		/* the screen reports no more than this */
#define X2_HAND_PINCH_PART 0.78	/* pinched: this much of the spread is left */
#define X2_HAND_PINCH_MM 6.0	/* ... and it is at least so much smaller */
#define X2_HAND_SWIPE_MM 20.0	/* how far one way, on average */
#define X2_HAND_SWIPE_PART 0.85	/* ... with this much of the spread left */
#define X2_HAND_STRAIGHT 1.5	/* ... so many times farther than across it */
#define X2_HAND_MS 1200		/* it has got that far within this time */

/*
 * Four fingers never land at once. The first ones are held back this long, so
 * that a program sees nothing of a hand that is still landing. (To cancel a
 * touch that a program already has is not enough: a GTK 3 program, Remmina for
 * one, has made a mouse press of it and never sees it released.)
 */
#define X2_LAND_ONE_MS 60	/* a finger that stays alone */
#define X2_LAND_MORE_MS 120	/* two or three, counted from the first */
#define X2_LAND_MOVE_MM 3.0	/* one that moves this far scrolls: no waiting */

enum {
	X2_HAND_WAIT = 0,	/* not clear yet */
	X2_HAND_NOTHING,	/* it took too long, or fingers have left */
	X2_HAND_TOGETHER,
	X2_HAND_LEFT,
	X2_HAND_RIGHT,
	X2_HAND_UP,
	X2_HAND_DOWN,
};

struct x2_finger {
	int32_t id;
	double x, y;	/* where it is */
	double x0, y0;	/* where it was when the last finger landed */
	bool typing;	/* it landed on the on-screen keyboard */
};

struct x2_hand {
	int count;
	struct x2_finger finger[X2_HAND_MOST];
	uint32_t start;	/* when the last finger landed */
};

static inline struct x2_finger *
x2_hand_find(struct x2_hand *hand, int32_t id)
{
	for (int i = 0; i < hand->count; i++) {
		if (hand->finger[i].id == id) {
			return &hand->finger[i];
		}
	}
	return NULL;
}

/* A finger lands. Everything is measured from here on. */
static inline void
x2_hand_land(struct x2_hand *hand, int32_t id, double x, double y, bool typing,
		uint32_t now)
{
	struct x2_finger *finger = x2_hand_find(hand, id);
	if (!finger) {
		if (hand->count == X2_HAND_MOST) {
			return;
		}
		finger = &hand->finger[hand->count++];
	}
	*finger = (struct x2_finger){ .id = id, .x = x, .y = y, .typing = typing };
	for (int i = 0; i < hand->count; i++) {
		hand->finger[i].x0 = hand->finger[i].x;
		hand->finger[i].y0 = hand->finger[i].y;
	}
	hand->start = now;
}

static inline void
x2_hand_move(struct x2_hand *hand, int32_t id, double x, double y)
{
	struct x2_finger *finger = x2_hand_find(hand, id);
	if (finger) {
		finger->x = x;
		finger->y = y;
	}
}

static inline void
x2_hand_lift(struct x2_hand *hand, int32_t id)
{
	struct x2_finger *finger = x2_hand_find(hand, id);
	if (finger) {
		*finger = hand->finger[--hand->count];
	}
}

/* Enough fingers for a gesture, and nobody is typing */
static inline bool
x2_hand_is_full(const struct x2_hand *hand)
{
	for (int i = 0; i < hand->count; i++) {
		if (hand->finger[i].typing) {
			return false;
		}
	}
	return hand->count >= X2_HAND_FINGERS;
}

/* The middle of the fingers, and how far they are from it on average */
static inline double
x2_hand_spread(const struct x2_hand *hand, bool then, double *x, double *y)
{
	double spread = 0;
	*x = *y = 0;
	for (int i = 0; i < hand->count; i++) {
		const struct x2_finger *finger = &hand->finger[i];
		*x += (then ? finger->x0 : finger->x) / hand->count;
		*y += (then ? finger->y0 : finger->y) / hand->count;
	}
	for (int i = 0; i < hand->count; i++) {
		const struct x2_finger *finger = &hand->finger[i];
		spread += hypot((then ? finger->x0 : finger->x) - *x,
			(then ? finger->y0 : finger->y) - *y) / hand->count;
	}
	return spread;
}

static inline int
x2_hand_judge(const struct x2_hand *hand, uint32_t now)
{
	if (hand->count < X2_HAND_FINGERS || now - hand->start >= X2_HAND_MS) {
		return X2_HAND_NOTHING;
	}
	double x0, y0, x, y;
	double before = x2_hand_spread(hand, true, &x0, &y0);
	double spread = x2_hand_spread(hand, false, &x, &y);
	/*
	 * The pinch first: the thumb mostly stays where it is, so the middle of
	 * the hand moves too, and that must not count as a swipe.
	 */
	if (spread <= before * X2_HAND_PINCH_PART
			&& before - spread >= X2_HAND_PINCH_MM) {
		return X2_HAND_TOGETHER;
	}
	if (spread < before * X2_HAND_SWIPE_PART) {
		return X2_HAND_WAIT;
	}
	double right = x - x0, down = y - y0;
	if (fabs(right) >= X2_HAND_SWIPE_MM
			&& fabs(right) > X2_HAND_STRAIGHT * fabs(down)) {
		return right < 0 ? X2_HAND_LEFT : X2_HAND_RIGHT;
	}
	if (fabs(down) >= X2_HAND_SWIPE_MM
			&& fabs(down) > X2_HAND_STRAIGHT * fabs(right)) {
		return down < 0 ? X2_HAND_UP : X2_HAND_DOWN;
	}
	return X2_HAND_WAIT;
}

#endif /* X2_HAND_H */
