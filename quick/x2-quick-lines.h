/*
 * The lines that x2-quick's child (x2-settings panel) writes, one for each part of
 * the panel that has something new to say:
 *
 *   tile ID on|off WORD              state and word of a tile
 *   slider ID VALUE MIN MAX
 *   mute on|off                      the speaker beside the volume
 *   battery WORDS
 *   close                            something else opens: go away
 *
 * Nothing here needs GTK. test-x2-quick.c tests it; quick/README.md has both
 * directions.
 */
#ifndef X2_QUICK_LINES_H
#define X2_QUICK_LINES_H

#include <stdbool.h>
#include <stdlib.h>
#include <string.h>

enum x2_what { X2_NOTHING, X2_TILE, X2_SLIDER, X2_MUTE, X2_BATTERY, X2_CLOSE };

struct x2_line {
	enum x2_what what;
	char id[16];
	bool on;
	int value, min, max;
	char words[48];
};

/* The next word into BUF; false if there is none or it does not fit */
static inline bool x2_word(const char **at, char *buf, size_t size)
{
	size_t n = strcspn(*at, " ");
	if (n == 0 || n >= size) {
		return false;
	}
	memcpy(buf, *at, n);
	buf[n] = 0;
	*at += n;
	if (**at == ' ') {
		(*at)++;
	}
	return true;
}

static inline bool x2_on_off(const char **at, bool *on)
{
	char word[4];
	if (!x2_word(at, word, sizeof(word))) {
		return false;
	}
	*on = !strcmp(word, "on");
	return *on || !strcmp(word, "off");
}

static inline bool x2_number(const char **at, int *number)
{
	char word[10], *end;
	if (!x2_word(at, word, sizeof(word))) {
		return false;
	}
	*number = (int)strtol(word, &end, 10);
	return !*end;
}

/* The rest of the line, cut between two letters if it is too long. False if there
 * is none, or if it is not UTF-8 (GTK would complain). */
static inline bool x2_rest(const char *at, char *buf, size_t size)
{
	size_t n = 0;
	while (at[n]) {
		unsigned char c = (unsigned char)at[n];
		size_t more = c < 0x80 ? 0 : c >= 0xc2 && c < 0xe0 ? 1 : c >= 0xe0 && c < 0xf0 ? 2
			: c >= 0xf0 && c < 0xf5 ? 3 : 9;
		if (more == 9) {
			return false;
		}
		for (size_t i = 1; i <= more; i++) {
			if (((unsigned char)at[n + i] & 0xc0) != 0x80) {
				return false;
			}
		}
		if (n + more + 1 >= size) {
			break;
		}
		n += more + 1;
	}
	memcpy(buf, at, n);
	buf[n] = 0;
	return n > 0;
}

/* What a line says; X2_NOTHING for anything damaged */
static inline struct x2_line x2_read_line(const char *text)
{
	struct x2_line l = { 0 };
	const struct x2_line nothing = { 0 };
	char line[256], word[8];
	size_t n = strcspn(text, "\r\n");
	if (n >= sizeof(line)) {
		return nothing;
	}
	memcpy(line, text, n);
	line[n] = 0;

	const char *at = line;
	if (!x2_word(&at, word, sizeof(word))) {
		return nothing;
	}
	bool ok = false;
	if (!strcmp(word, "tile")) {
		l.what = X2_TILE;
		ok = x2_word(&at, l.id, sizeof(l.id)) && x2_on_off(&at, &l.on)
			&& x2_rest(at, l.words, sizeof(l.words));
	} else if (!strcmp(word, "slider")) {
		l.what = X2_SLIDER;
		ok = x2_word(&at, l.id, sizeof(l.id)) && x2_number(&at, &l.value)
			&& x2_number(&at, &l.min) && x2_number(&at, &l.max)
			&& !*at && l.min < l.max;
		l.value = l.value < l.min ? l.min : l.value > l.max ? l.max : l.value;
	} else if (!strcmp(word, "mute")) {
		l.what = X2_MUTE;
		ok = x2_on_off(&at, &l.on) && !*at;
	} else if (!strcmp(word, "battery")) {
		l.what = X2_BATTERY;
		ok = x2_rest(at, l.words, sizeof(l.words));
	} else if (!strcmp(word, "close")) {
		l.what = X2_CLOSE;
		ok = !*at;
	}
	return ok ? l : nothing;
}

#endif
