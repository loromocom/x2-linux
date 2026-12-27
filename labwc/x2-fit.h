/* x2-fit.h: where a floating window belongs when the screen has changed.
 *
 * Part of labwc/window-fit.patch (HP Chromebook x2 11, x2-linux), used by
 * labwc's src/view.c. "Area" is the usable part of a screen (without the panel),
 * "from" the one in which the user last placed the window, "to" the one there is
 * now. Going back to the first area is not calculated at all: labwc keeps the
 * user's own placement beside the area it was made in, so nothing drifts.
 *
 * For each direction by itself:
 *  - a window that fills the area from side to side (but for X2_FIT_SLACK units
 *    or 3 percent) fills the new one;
 *  - any other keeps its size, or shrinks to the new area if it is larger;
 *  - the free space beside it is divided as before, so a window at one side stays
 *    at that side and one in the middle stays in the middle.
 * Then it lies wholly inside, title bar and borders included. If its minimum size
 * does not allow that, the top and the side with the close button are kept.
 *
 * Header only, and only struct wlr_box from outside (include wlr/util/box.h
 * first), so that labwc/test-x2-fit.c can test it anywhere. Copied into labwc's
 * include/ by labwc/build-x2-labwc.sh.
 */
#ifndef X2_FIT_H
#define X2_FIT_H

#include <stdbool.h>

#define X2_FIT_SLACK 24

/* What surrounds a window's inside, and how far that can shrink (0: not known). */
struct x2_frame {
	int left, right, top, bottom;
	int min_width, min_height;
	bool close_left; /* the close button is at the left end of the title bar */
};

/* One direction of a box: where it begins and how long it is. */
struct x2_span {
	int at, len;
};

/* s in the area, no longer than it, but no shorter than min; keep_end says which
 * end stays in view if min is longer than the area. */
static inline struct x2_span x2_span_inside(struct x2_span s, struct x2_span area,
		int min, bool keep_end) {
	if (s.len > area.len) {
		s.len = area.len;
	}
	if (s.len < min) {
		s.len = min;
	}
	int last = area.at + area.len - s.len;
	if (last < area.at) {
		s.at = keep_end ? last : area.at;
	} else if (s.at < area.at) {
		s.at = area.at;
	} else if (s.at > last) {
		s.at = last;
	}
	return s;
}

static inline struct x2_span x2_span_map(struct x2_span s, struct x2_span from,
		struct x2_span to, int min, bool keep_end) {
	int slack = from.len * 3 / 100;
	if (slack < X2_FIT_SLACK) {
		slack = X2_FIT_SLACK;
	}
	s = x2_span_inside(s, from, min, keep_end);
	int free_from = from.len - s.len;
	if (free_from <= slack) {
		s = to;
	} else {
		int free_to = to.len > s.len ? to.len - s.len : 0;
		s.at = to.at + (int)(((long long)(s.at - from.at) * free_to
			+ free_from / 2) / free_from);
	}
	return x2_span_inside(s, to, min, keep_end);
}

static inline struct x2_span x2_outer_x(struct wlr_box g, const struct x2_frame *f) {
	return (struct x2_span){ g.x - f->left, g.width + f->left + f->right };
}

static inline struct x2_span x2_outer_y(struct wlr_box g, const struct x2_frame *f) {
	return (struct x2_span){ g.y - f->top, g.height + f->top + f->bottom };
}

static inline struct wlr_box x2_inner(struct x2_span x, struct x2_span y,
		const struct x2_frame *f) {
	return (struct wlr_box){
		.x = x.at + f->left,
		.y = y.at + f->top,
		.width = x.len - f->left - f->right,
		.height = y.len - f->top - f->bottom,
	};
}

/* The window g brought wholly into the area; not touched if it is inside. */
static inline struct wlr_box x2_fit_inside(struct wlr_box g, struct wlr_box area,
		const struct x2_frame *f) {
	return x2_inner(
		x2_span_inside(x2_outer_x(g, f), (struct x2_span){ area.x, area.width },
			f->min_width + f->left + f->right, !f->close_left),
		x2_span_inside(x2_outer_y(g, f), (struct x2_span){ area.y, area.height },
			f->min_height + f->top + f->bottom, false), f);
}

static inline bool x2_fit_is_inside(struct wlr_box g, struct wlr_box area,
		const struct x2_frame *f) {
	struct x2_span x = x2_outer_x(g, f), y = x2_outer_y(g, f);
	return x.at >= area.x && x.at + x.len <= area.x + area.width
		&& y.at >= area.y && y.at + y.len <= area.y + area.height;
}

/* The window g, placed when the area was "from", in the area "to". */
static inline struct wlr_box x2_fit_map(struct wlr_box g, struct wlr_box from,
		struct wlr_box to, const struct x2_frame *f) {
	return x2_inner(
		x2_span_map(x2_outer_x(g, f), (struct x2_span){ from.x, from.width },
			(struct x2_span){ to.x, to.width },
			f->min_width + f->left + f->right, !f->close_left),
		x2_span_map(x2_outer_y(g, f), (struct x2_span){ from.y, from.height },
			(struct x2_span){ to.y, to.height },
			f->min_height + f->top + f->bottom, false), f);
}

#endif /* X2_FIT_H */
