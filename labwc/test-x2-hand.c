/* Unit tests for x2-hand.h (labwc/four-fingers.patch). Run by build-x2-labwc.sh
 * before anything is built, and by hand on any machine:
 *   cc -std=c11 -Wall -Wextra -Werror -o /tmp/t labwc/test-x2-hand.c -lm && /tmp/t
 */
#include <stdio.h>
#include "x2-hand.h"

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

struct place { double x, y; };

/* A right hand laid down for a swipe, and one spread for a pinch: the thumb
 * low at the left, the fingers above it */
static const struct place flat[5] = {
	{ 80, 70 }, { 98, 62 }, { 116, 62 }, { 134, 70 }, { 60, 100 } };
static const struct place wide[5] = {
	{ 70, 120 }, { 95, 50 }, { 120, 45 }, { 145, 55 }, { 160, 75 } };

/* The first "count" fingers go straight from one set of places to another in
 * steps of 10 ms. Returns the first verdict that is not "wait". */
static int
go(const struct place *from, const struct place *to, int count, uint32_t ms)
{
	struct x2_hand hand = { 0 };
	for (int i = 0; i < count; i++) {
		x2_hand_land(&hand, i, from[i].x, from[i].y, false, 5000);
	}
	int verdict = X2_HAND_WAIT;
	for (uint32_t t = 10; t <= ms && verdict == X2_HAND_WAIT; t += 10) {
		double part = (double)t / ms;
		for (int i = 0; i < count; i++) {
			x2_hand_move(&hand, i,
				from[i].x + (to[i].x - from[i].x) * part,
				from[i].y + (to[i].y - from[i].y) * part);
		}
		verdict = x2_hand_judge(&hand, 5000 + t);
	}
	return verdict;
}

/* All fingers by the same way */
static int
shift(const struct place *from, int count, double x, double y, uint32_t ms)
{
	struct place to[5];
	for (int i = 0; i < count; i++) {
		to[i] = (struct place){ from[i].x + x, from[i].y + y };
	}
	return go(from, to, count, ms);
}

/* Each finger goes this part of its way to a place: 1.0 is all of it */
static int
pinch(const struct place *from, int count, double x, double y, double part,
		uint32_t ms)
{
	struct place to[5];
	for (int i = 0; i < count; i++) {
		to[i].x = from[i].x + (x - from[i].x) * part;
		to[i].y = from[i].y + (y - from[i].y) * part;
	}
	return go(from, to, count, ms);
}

int
main(void)
{
	/* Sideways */
	check("to the left", shift(flat, 4, -60, 0, 250), X2_HAND_LEFT);
	check("to the right", shift(flat, 4, 60, 5, 250), X2_HAND_RIGHT);
	check("a flick", shift(flat, 4, -30, 3, 60), X2_HAND_LEFT);
	check("a little down on the way", shift(flat, 4, 50, 25, 300), X2_HAND_RIGHT);
	check("five fingers", shift(flat, 5, -60, 0, 250), X2_HAND_LEFT);
	check("too short", shift(flat, 4, 15, 0, 200), X2_HAND_WAIT);
	check("too slow", shift(flat, 4, 30, 0, 3000), X2_HAND_NOTHING);
	check("three fingers", shift(flat, 3, -60, 0, 250), X2_HAND_NOTHING);
	check("aslant is nothing", shift(flat, 4, 40, 40, 250), X2_HAND_WAIT);
	/* fingers draw together a little in a swipe */
	struct place closer[4] = { { 24, 70 }, { 40, 63 }, { 56, 63 }, { 72, 70 } };
	check("swipe, fingers closing a little", go(flat, closer, 4, 250), X2_HAND_LEFT);

	/* Up and down */
	check("up", shift(flat, 4, 0, -60, 250), X2_HAND_UP);
	check("down", shift(flat, 4, 4, 60, 250), X2_HAND_DOWN);
	check("a flick up", shift(flat, 4, 3, -30, 60), X2_HAND_UP);
	check("up, a little aside on the way", shift(flat, 4, 25, -50, 300), X2_HAND_UP);
	check("up with five", shift(flat, 5, 0, -60, 250), X2_HAND_UP);
	check("up with three", shift(flat, 3, 0, -60, 250), X2_HAND_NOTHING);
	check("up, too short", shift(flat, 4, 0, -15, 200), X2_HAND_WAIT);
	check("up, too slow", shift(flat, 4, 0, -30, 3000), X2_HAND_NOTHING);
	struct place higher[4] = { { 84, 20 }, { 99, 13 }, { 115, 13 }, { 130, 20 } };
	check("up, fingers closing a little", go(flat, higher, 4, 250), X2_HAND_UP);

	/* Together */
	check("pinch to the middle", pinch(wide, 4, 110, 70, 0.7, 300), X2_HAND_TOGETHER);
	check("pinch of five", pinch(wide, 5, 115, 75, 0.7, 300), X2_HAND_TOGETHER);
	check("pinch to a thumb that stays",
		pinch(wide, 4, 70, 120, 0.7, 300), X2_HAND_TOGETHER);
	struct place level[4] = { { 60, 80 }, { 135, 70 }, { 140, 85 }, { 138, 100 } };
	struct place above[4] = { { 110, 130 }, { 85, 45 }, { 110, 40 }, { 135, 45 } };
	check("downward pinch to a thumb that stays",
		pinch(above, 4, 110, 130, 0.7, 300), X2_HAND_TOGETHER);
	check("sideways pinch to a thumb that stays",
		pinch(level, 4, 60, 80, 0.6, 300), X2_HAND_TOGETHER);
	check("pinch, a small hand", pinch(flat, 4, 107, 66, 0.6, 250), X2_HAND_TOGETHER);
	check("hardly a pinch", pinch(wide, 4, 110, 70, 0.12, 300), X2_HAND_WAIT);
	check("spreading is nothing", pinch(wide, 4, 110, 70, -0.6, 300), X2_HAND_WAIT);
	check("a hand that lies there", shift(wide, 4, 1, 1, 1100), X2_HAND_WAIT);
	check("and stays", shift(wide, 4, 1, 1, 1300), X2_HAND_NOTHING);

	/* Fingers that come and go */
	struct x2_hand hand = { 0 };
	for (int i = 0; i < 3; i++) {
		x2_hand_land(&hand, i, flat[i].x, flat[i].y, false, 1000 + 20 * i);
	}
	check("three are no hand", x2_hand_is_full(&hand), 0);
	x2_hand_move(&hand, 0, flat[0].x - 18, flat[0].y);
	x2_hand_land(&hand, 7, flat[3].x, flat[3].y, false, 1100);
	check("four are", x2_hand_is_full(&hand), 1);
	check("measured from the last landing", x2_hand_judge(&hand, 1110), X2_HAND_WAIT);
	x2_hand_land(&hand, 7, flat[3].x, flat[3].y, false, 1110);
	check("the same finger again is not a fifth", hand.count, 4);
	x2_hand_lift(&hand, 1);
	check("one has left", hand.count, 3);
	check("the others are still known",
		x2_hand_find(&hand, 0) && x2_hand_find(&hand, 2)
			&& x2_hand_find(&hand, 7) && !x2_hand_find(&hand, 1), 1);
	check("no gesture any more", x2_hand_judge(&hand, 1120), X2_HAND_NOTHING);
	x2_hand_lift(&hand, 42);
	check("a finger nobody knows", hand.count, 3);
	x2_hand_land(&hand, 8, 100, 140, true, 1130);
	check("one on the keyboard: typing", x2_hand_is_full(&hand), 0);
	for (int i = 20; i < 40; i++) {
		x2_hand_land(&hand, i, 1, 1, false, 1140);
	}
	check("no more than fit", hand.count, X2_HAND_MOST);

	printf("x2-hand: %d passed, %d failed\n", passed, failed);
	return failed ? 1 : 0;
}
