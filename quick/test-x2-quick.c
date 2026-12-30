/*
 * Test of x2-quick-lines.h: what x2-quick makes of the lines its child writes.
 *   cc -std=c11 -Wall -Wextra -Werror -o test-x2-quick quick/test-x2-quick.c && ./test-x2-quick
 * build-x2-quick.sh runs it before it builds anything.
 */
#include <stdio.h>
#include "x2-quick-lines.h"

static int failed;

static void check(const char *what, bool ok)
{
	if (!ok) {
		printf("FAIL  %s\n", what);
		failed++;
	}
}

static void damaged(const char *line)
{
	check(line, x2_read_line(line).what == X2_NOTHING);
}

int main(void)
{
	struct x2_line l = x2_read_line("tile wifi on Wi-Fi");
	check("a tile", l.what == X2_TILE && !strcmp(l.id, "wifi") && l.on && !strcmp(l.words, "Wi-Fi"));
	l = x2_read_line("tile awake on 58 min\n");
	check("words with a space, a line end", l.what == X2_TILE && !strcmp(l.words, "58 min"));
	l = x2_read_line("tile vnc off Sharing");
	check("a tile that is off", l.what == X2_TILE && !l.on);
	l = x2_read_line("slider volume 40 0 100");
	check("a slider", l.what == X2_SLIDER && !strcmp(l.id, "volume") && l.value == 40 && l.min == 0 && l.max == 100);
	l = x2_read_line("slider brightness 1400 3 1200");
	check("a slider past its end stands at it", l.what == X2_SLIDER && l.value == 1200);
	l = x2_read_line("mute off");
	check("mute", l.what == X2_MUTE && !l.on);
	l = x2_read_line("battery 79%, 11 h");
	check("the battery", l.what == X2_BATTERY && !strcmp(l.words, "79%, 11 h"));
	check("close", x2_read_line("close\n").what == X2_CLOSE);

	damaged("");
	damaged("\n");
	damaged("tile");
	damaged("tile wifi");
	damaged("tile wifi on");
	damaged("tile wifi maybe Wi-Fi");
	damaged("tile  on Wi-Fi");
	damaged("slider volume x 0 100");
	damaged("slider volume 40 0");
	damaged("slider volume 40 0 100 7");
	damaged("slider volume 40 100 0");
	damaged("slider volume 40 5 5");
	damaged("slider volume 99999999999 0 100");
	damaged("mute");
	damaged("mute maybe");
	damaged("battery");
	damaged("closed");
	damaged("tile aaaaaaaaaabbbbbbbbbbccccccccccdddddddddd on Long");

	char many[301], longish[400];
	memset(many, 'a', 300);
	many[300] = 0;
	damaged(many);

	/* 46 letters and one of two bytes: byte 47 is the last that fits, so it goes */
	snprintf(longish, sizeof(longish), "battery %.46s\303\251%.20s", many, many);
	l = x2_read_line(longish);
	check("long words are cut", l.what == X2_BATTERY && strlen(l.words) == 46);
	check("and not in the middle of a letter", l.words[45] == 'a');
	check("damaged letters are not passed on", x2_read_line("battery 7\3779%").what == X2_NOTHING);

	printf("x2-quick-lines: %s\n", failed ? "FAILED" : "all passed");
	return failed != 0;
}
