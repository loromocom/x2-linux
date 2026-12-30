/*
 * x2-quick: the quick panel. A small window above the panel's right end with nine
 * tiles, two sliders and a bottom line. It is started by a button of lxqt-panel and
 * ends when it closes: nothing of it stays in memory.
 *
 * It knows nothing of how a switch works. Its child does (x2-settings panel): that
 * writes a line for each part that has something new to say, and gets one for each
 * tap. The lines: quick/README.md, x2-quick-lines.h.
 *
 * C, GTK without libadwaita and without its style sheet, pictures drawn as outlines:
 * all for the time it takes to open (quick/README.md has what each of them costs).
 *
 * Its window covers the whole screen, the bar too, and is seen through but for the
 * card at the bottom right: so it hears of a tap beside the card, which closes it,
 * and nothing else does. Nothing is dimmed (the owner, 29 Dec 2026). Not to be called
 * "launcher": for a surface of that name our labwc dims the screen
 * (labwc/dim-outside.patch).
 *
 * For tests:
 *   X2_QUICK_HELPER  the command to run in place of "x2-settings panel"
 *   X2_QUICK_T0      a time (seconds since 1970): writes to standard error how many
 *                    ms after it the first frame and the states were there, the
 *                    process number, and where the parts are on the screen
 *   X2_QUICK_IDLE    seconds without a touch after which it closes, for IDLE
 */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <glib-unix.h>
#include <gtk/gtk.h>
#include <gtk4-layer-shell.h>
#include <signal.h>
#include <stdio.h>
#include <sys/stat.h>
#include <unistd.h>
#include "x2-quick-lines.h"

#define SIDE 8          /* space to the screen's edge and to the panel */
#define PANEL 42        /* height of lxqt-panel, if its file does not say */
/* Pictures; the words are in the system's font size, as in the bar and Tablet settings.
 * The size of the tiles and buttons does not follow from either: css, below. */
#define TILE_ICON 20
#define SLIDER_ICON 20
#define FOOT_ICON 16
#define DOUBLE_TAP 0.5  /* seconds after the start in which a second tap is no new wish */
#define IDLE 120        /* seconds without a touch after which it closes: its child looks
			 * at the levels four times a second as long as it is open */

struct part {
	const char *id, *icon, *word;
	GtkWidget *widget, *label;
	bool known, on;         /* has the child spoken of it; tiles: on or off */
	bool tapped;            /* tiles: before the child had spoken */
	int sent;               /* sliders: the last value it was told */
};

static struct part tiles[] = {
	{ .id = "wifi", .icon = "network-wireless", .word = "Wi-Fi" },
	{ .id = "bluetooth", .icon = "bluetooth-active", .word = "Bluetooth" },
	{ .id = "mic", .icon = "audio-input-microphone", .word = "Microphone" },
	{ .id = "night", .icon = "night-light", .word = "Night" },
	{ .id = "dark", .icon = "x2-half", .word = "Dark" },
	{ .id = "sun", .icon = "weather-clear", .word = "Sun" },
	{ .id = "rotation", .icon = "rotation-locked", .word = "Rotation" },
	{ .id = "awake", .icon = "view-reveal", .word = "Awake" },
	{ .id = "vnc", .icon = "screen-shared", .word = "Sharing" },
};
static struct part sliders[] = {
	{ .id = "brightness", .icon = "display-brightness", .word = "Brightness" },
	{ .id = "volume", .icon = "audio-volume-high", .word = "Volume" },
};
static struct part bottom[] = {
	{ .id = "battery", .word = "" },
	{ .id = "lock", .icon = "system-lock-screen", .word = "Lock" },
	{ .id = "sleep", .icon = "weather-clear-night", .word = "Sleep" },
	{ .id = "settings", .icon = "preferences-system", .word = "Settings" },
};

static GMainLoop *loop;
static bool alone;              /* the child has ended: nothing can be switched */
static bool held;               /* a tile was held: close when the finger lifts */
static GtkWidget *window, *card, *speaker, *speaker_icons[2];   /* sound on, muted */
static bool muted;
static int from_child = -1, to_child = -1;
static double t0;               /* 0: nobody measures */
static int lock_file = -1;      /* its time is that of the start */
static gint64 used;             /* the last touch, key or movement of the pointer */

static const char css[] =
	"window.quick { background: none; box-shadow: none; }"
	".card { background: #2e2e32; border: 1px solid #4a4a4f; border-radius: 18px;"
	"  padding: 12px; color: #f2f2f2; }"
	".card button { background: none; border: none; color: inherit; padding: 0; }"
	".card button:focus-visible, .card scale:focus-visible {"
	"  outline: 2px solid #3584e4; outline-offset: -2px; border-radius: 10px; }"
	".card button.tile:focus-visible { outline-color: #ffffff; border-radius: 14px; }"
	".card button.tile { background: #45454b; border-radius: 14px; min-height: 76px; }"
	".card button.tile.on { background: #3584e4; color: #ffffff; }"
	".card button.tile.busy { opacity: 0.5; }"
	".card button.speaker { border-radius: 10px; }"
	".card button.foot { border-radius: 10px; min-height: 52px; min-width: 52px;"
	"  padding: 0 8px; }"
	".card button:active { filter: brightness(1.2); }"
	".card scale { padding: 0 12px; min-height: 48px; }"
	".card scale trough { background: #55555c; border: none; box-shadow: none;"
	"  min-height: 8px; border-radius: 4px; }"
	".card scale highlight { background: #3584e4; border: none; min-height: 8px;"
	"  border-radius: 4px; }"
	".card scale slider { background: #ffffff; border: none; box-shadow: none;"
	"  min-width: 26px; min-height: 26px; margin: -9px; border-radius: 14px; }"
	".card scale:disabled { opacity: 0.5; }"
	".light .card { background: #ffffff; border-color: #c4c4c9; color: #1e1e21; }"
	".light .card button.tile { background: #e4e4e8; }"
	".light .card button.tile.on { background: #3584e4; }"
	".light .card button.tile:focus-visible { outline-color: #1e1e21; }"
	".light .card button:active { filter: brightness(0.93); }"
	".light .card scale trough { background: #d2d2d8; }"
	".light .card scale highlight { background: #3584e4; }"
	".light .card scale slider { border: 1px solid #a9a9b0; }";

static double now(void)
{
	return (double)g_get_real_time() / 1e6;
}

/* The window goes, and with it the child's input: that is how it learns of it */
static void leave(void)
{
	g_main_loop_quit(loop);
}

/* ---- one at a time ---- */

/* Is the open one that young? Then a tap is the second half of a double tap. */
static bool just_started(void)
{
	struct stat file;
	return lock_file >= 0 && fstat(lock_file, &file) == 0
		&& now() - ((double)file.st_mtim.tv_sec
			+ (double)file.st_mtim.tv_nsec / 1e9) < DOUBLE_TAP;
}

/*
 * True if no other x2-quick of this desktop is open. Else that one is closed: the
 * button closes what it has opened. Not one that has only just started. (The lock says who holds it, and is gone with its
 * process however that ends.)
 */
static bool only_one(void)
{
	char path[200];
	snprintf(path, sizeof(path), "%s/x2-quick.lock", g_get_user_runtime_dir());
	lock_file = open(path, O_RDWR | O_CREAT | O_CLOEXEC, 0600);
	struct flock lock = { .l_type = F_WRLCK, .l_whence = SEEK_SET };
	if (lock_file < 0 || fcntl(lock_file, F_SETLK, &lock) == 0) {
		if (lock_file >= 0) {
			futimens(lock_file, NULL);
		}
		return true;
	}
	if (fcntl(lock_file, F_GETLK, &lock) == 0 && lock.l_type != F_UNLCK && lock.l_pid > 0
			&& !just_started()) {
		kill(lock.l_pid, SIGTERM);
	}
	return false;
}

/* ---- the child ---- */

/*
 * x2-settings under a name of its own (a copy, made by setup-lxqt.sh). When
 * /usr/local/bin/x2-settings is run, x2-launch-notify says "Opening Tablet
 * settings...", and it says nothing at a real opening while one is running already.
 */
#define CHILD "/usr/local/libexec/x2-quick-child"

static void start_child(void)
{
	const char *helper = g_getenv("X2_QUICK_HELPER");
	int in[2], out[2];
	if (pipe2(in, O_CLOEXEC) || pipe2(out, O_CLOEXEC)) {
		return;
	}
	pid_t pid = fork();
	if (pid == 0) {
		dup2(in[0], 0);
		dup2(out[1], 1);
		if (helper) {
			execl("/bin/sh", "sh", "-c", helper, (char *)NULL);
		} else {
			execl(CHILD, CHILD, "panel", (char *)NULL);
			execlp("x2-settings", "x2-settings", "panel", (char *)NULL);
		}
		_exit(127);
	}
	close(in[0]);
	close(out[1]);
	to_child = in[1];
	from_child = out[0];
}

static void tell(const char *format, ...) G_GNUC_PRINTF(1, 2);
static void tell(const char *format, ...)
{
	va_list args;
	va_start(args, format);
	if (to_child >= 0) {
		vdprintf(to_child, format, args);
	}
	va_end(args);
}

static struct part *find(struct part *parts, size_t n, const char *id)
{
	for (size_t i = 0; i < n; i++) {
		if (!strcmp(parts[i].id, id)) {
			return &parts[i];
		}
	}
	return NULL;
}

static void set_class(GtkWidget *widget, const char *name, bool on)
{
	if (on) {
		gtk_widget_add_css_class(widget, name);
	} else {
		gtk_widget_remove_css_class(widget, name);
	}
}

static void show_mute(bool on)
{
	muted = on;
	gtk_widget_set_visible(speaker_icons[0], !on);
	gtk_widget_set_visible(speaker_icons[1], on);
}

/* A tap on a tile. It changes at once and is pale until the child has answered. */
static void tap_tile(struct part *tile)
{
	if (alone) {
		return;
	}
	if (!tile->known) {
		tile->tapped = !tile->tapped;
		return;
	}
	tile->on = !tile->on;
	set_class(tile->widget, "on", tile->on);
	set_class(tile->widget, "busy", true);
	tell("set %s %s\n", tile->id, tile->on ? "on" : "off");
}

static void all_there(void)
{
	static bool said;
	for (size_t i = 0; i < G_N_ELEMENTS(tiles); i++) {
		if (!tiles[i].known) {
			return;
		}
	}
	if (t0 && !said && sliders[0].known && sliders[1].known) {
		said = true;
		fprintf(stderr, "states %.0f ms\n", (now() - t0) * 1000);
	}
}

static void heard(const char *text)
{
	struct x2_line line = x2_read_line(text);
	struct part *part;
	switch (line.what) {
	case X2_TILE:
		part = find(tiles, G_N_ELEMENTS(tiles), line.id);
		if (!part) {
			break;
		}
		part->known = true;
		part->on = line.on;
		set_class(part->widget, "on", line.on);
		set_class(part->widget, "busy", false);
		gtk_label_set_text(GTK_LABEL(part->label), line.words);
		if (part->tapped) {
			part->tapped = false;
			tap_tile(part);
		}
		all_there();
		break;
	case X2_SLIDER:
		part = find(sliders, G_N_ELEMENTS(sliders), line.id);
		if (!part) {
			break;
		}
		part->known = true;
		gtk_range_set_range(GTK_RANGE(part->widget), line.min, line.max);
		gtk_range_set_value(GTK_RANGE(part->widget), line.value);
		part->sent = line.value;        /* moved by a key: the old place is news again */
		gtk_widget_set_sensitive(part->widget, true);
		all_there();
		break;
	case X2_MUTE:
		show_mute(line.on);
		break;
	case X2_BATTERY:
		gtk_label_set_text(GTK_LABEL(bottom[0].label), line.words);
		break;
	case X2_CLOSE:
		leave();
		break;
	case X2_NOTHING:
		break;
	}
}

static gboolean child_wrote(int fd, GIOCondition condition, gpointer data)
{
	static char buf[4096];
	static size_t have;
	(void)condition;
	(void)data;
	ssize_t got = read(fd, buf + have, sizeof(buf) - 1 - have);
	if (got < 0 && (errno == EAGAIN || errno == EINTR)) {
		return G_SOURCE_CONTINUE;
	}
	if (got <= 0) {
		alone = true;                   /* it has ended; what is shown stays */
		return G_SOURCE_REMOVE;
	}
	have += (size_t)got;
	buf[have] = 0;
	char *line = buf, *end;
	while ((end = strchr(line, '\n'))) {
		*end = 0;
		heard(line);
		line = end + 1;
	}
	have -= (size_t)(line - buf);
	memmove(buf, line, have);
	if (have == sizeof(buf) - 1) {
		have = 0;                       /* no line is that long */
	}
	return G_SOURCE_CONTINUE;
}

/* ---- taps ---- */

static void tile_clicked(GtkButton *widget, gpointer tile)
{
	(void)widget;
	tap_tile(tile);
}

/*
 * Held: its page in Tablet settings opens. The panel goes when the finger lifts, not
 * at once: x2-gestures makes a right click of a finger held for 0.7 s, and leaves it
 * out while it sees this program.
 */
static void tile_held(GtkGesture *gesture, double x, double y, gpointer data)
{
	struct part *tile = data;
	(void)x;
	(void)y;
	gtk_gesture_set_state(gesture, GTK_EVENT_SEQUENCE_CLAIMED);
	held = true;
	set_class(tile->widget, "busy", true);
	tell("hold %s\n", tile->id);
}

static void hold_over(GtkGesture *gesture, GdkEventSequence *sequence, gpointer data)
{
	(void)gesture;
	(void)sequence;
	(void)data;
	if (held) {
		leave();
	}
}

static void tile_right_clicked(GtkGesture *gesture, int n, double x, double y, gpointer data)
{
	struct part *tile = data;
	(void)gesture;
	(void)n;
	(void)x;
	(void)y;
	tell("hold %s\n", tile->id);
	leave();
}

static void listen_to_tile(struct part *tile)
{
	g_signal_connect(tile->widget, "clicked", G_CALLBACK(tile_clicked), tile);
	GtkGesture *hold = gtk_gesture_long_press_new();
	gtk_event_controller_set_propagation_phase(GTK_EVENT_CONTROLLER(hold), GTK_PHASE_CAPTURE);
	g_signal_connect(hold, "pressed", G_CALLBACK(tile_held), tile);
	g_signal_connect(hold, "end", G_CALLBACK(hold_over), tile);
	gtk_widget_add_controller(tile->widget, GTK_EVENT_CONTROLLER(hold));
	GtkGesture *right = gtk_gesture_click_new();
	gtk_gesture_single_set_button(GTK_GESTURE_SINGLE(right), GDK_BUTTON_SECONDARY);
	g_signal_connect(right, "released", G_CALLBACK(tile_right_clicked), tile);
	gtk_widget_add_controller(tile->widget, GTK_EVENT_CONTROLLER(right));
}

static void foot_clicked(GtkButton *widget, gpointer data)
{
	const struct part *part = data;
	(void)widget;
	tell("press %s\n", part->id);
	leave();
}

static void speaker_clicked(GtkButton *widget, gpointer data)
{
	(void)widget;
	(void)data;
	if (!alone) {
		show_mute(!muted);
		tell("mute %s\n", muted ? "on" : "off");
	}
}

/* Moved by hand (gtk_range_set_value() does not come here) */
static gboolean slid(GtkRange *range, GtkScrollType scroll, double value, gpointer data)
{
	struct part *slider = data;
	(void)scroll;
	GtkAdjustment *ends = gtk_range_get_adjustment(range);
	int whole = (int)(CLAMP(value, gtk_adjustment_get_lower(ends),
		gtk_adjustment_get_upper(ends)) + 0.5);
	if (slider == &sliders[1] && muted) {
		show_mute(false);
		tell("mute off\n");
	}
	if (whole != slider->sent) {
		slider->sent = whole;
		tell("slide %s %d\n", slider->id, whole);
	}
	return FALSE;
}

/* ---- closing ---- */

static gboolean key_pressed(GtkEventControllerKey *keys, guint key, guint code,
		GdkModifierType state, gpointer data)
{
	(void)keys;
	(void)code;
	(void)state;
	(void)data;
	if (key == GDK_KEY_Escape) {
		leave();
		return TRUE;
	}
	return FALSE;
}

/* The keyboard has gone to something else: a click on another screen, a new window.
 * Not if there is no keyboard any more, or if it is back in a moment. */
static gboolean still_inactive(gpointer data)
{
	(void)data;
	GdkSeat *seat = gdk_display_get_default_seat(gdk_display_get_default());
	if (!gtk_window_is_active(GTK_WINDOW(window)) && seat
			&& (gdk_seat_get_capabilities(seat) & GDK_SEAT_CAPABILITY_KEYBOARD)) {
		leave();
	}
	return G_SOURCE_REMOVE;
}

static void active_changed(GObject *object, GParamSpec *spec, gpointer data)
{
	static bool was;
	(void)spec;
	(void)data;
	bool is = gtk_window_is_active(GTK_WINDOW(object));
	if (was && !is) {
		g_timeout_add(60, still_inactive, NULL);
	}
	was = is;
}

/*
 * A press beside the card, and its release, wherever that is: closes it. Not at the
 * press, or what lies underneath would get the release. A press that began on the
 * card, on a slider above all, may end anywhere. The second tap of a double tap on the
 * button comes here too, once the window is there.
 */
static gboolean anything(GtkEventControllerLegacy *any, GdkEvent *event, gpointer data)
{
	static bool beside;
	GdkEventType type = gdk_event_get_event_type(event);
	(void)any;
	(void)data;
	used = g_get_monotonic_time();
	if (type == GDK_BUTTON_PRESS || type == GDK_TOUCH_BEGIN) {
		double x, y, left, top;
		graphene_rect_t box;
		gtk_native_get_surface_transform(GTK_NATIVE(window), &left, &top);
		beside = !just_started() && gdk_event_get_position(event, &x, &y)
			&& gtk_widget_compute_bounds(card, window, &box)
			&& !graphene_rect_contains_point(&box,
				&GRAPHENE_POINT_INIT((float)(x - left), (float)(y - top)));
	} else if (type == GDK_TOUCH_CANCEL) {
		beside = false;
	} else if (beside && (type == GDK_BUTTON_RELEASE || type == GDK_TOUCH_END)) {
		leave();
	}
	return FALSE;
}

/* Left open: closes */
static gboolean unused(gpointer data)
{
	double most = *(double *)data;
	double left = most - (double)(g_get_monotonic_time() - used) / 1e6;
	if (left <= 0) {
		leave();
	} else {
		g_timeout_add((guint)(left * 1000) + 10, unused, data);
	}
	return G_SOURCE_REMOVE;
}

static gboolean asked_to_close(gpointer data)
{
	(void)data;
	leave();
	return TRUE;
}

/* The screen was turned, or has another size: the panel would stand elsewhere */
static void screen_changed(GdkMonitor *monitor, GParamSpec *spec, gpointer data)
{
	GdkRectangle *before = data, is;
	(void)spec;
	gdk_monitor_get_geometry(monitor, &is);
	if (!gdk_rectangle_equal(before, &is)) {
		leave();
	}
}

static void listen_for_the_end(void)
{
	GtkEventController *keys = gtk_event_controller_key_new();
	gtk_event_controller_set_propagation_phase(keys, GTK_PHASE_CAPTURE);
	g_signal_connect(keys, "key-pressed", G_CALLBACK(key_pressed), NULL);
	gtk_widget_add_controller(window, keys);
	g_signal_connect(window, "notify::is-active", G_CALLBACK(active_changed), NULL);
	GtkEventController *any = gtk_event_controller_legacy_new();
	gtk_event_controller_set_propagation_phase(any, GTK_PHASE_CAPTURE);
	g_signal_connect(any, "event", G_CALLBACK(anything), NULL);
	gtk_widget_add_controller(window, any);
	/* labwc closes it when its screen goes */
	gtk_layer_set_respect_close(GTK_WINDOW(window), TRUE);
	g_signal_connect_swapped(window, "close-request", G_CALLBACK(asked_to_close), NULL);
	/* SIGTERM (x2-gestures at a swipe in from a side; a second start) is left to
	 * end the program at once, even one that no longer answers: this window takes
	 * every tap on the screen. */

	static double most = IDLE;
	const char *idle = g_getenv("X2_QUICK_IDLE");
	if (idle && g_ascii_strtod(idle, NULL) > 0) {
		most = g_ascii_strtod(idle, NULL);
	}
	used = g_get_monotonic_time();
	unused(&most);

	GListModel *monitors = gdk_display_get_monitors(gdk_display_get_default());
	for (guint i = 0; i < g_list_model_get_n_items(monitors); i++) {
		GdkMonitor *monitor = g_list_model_get_item(monitors, i);    /* kept: until the end */
		GdkRectangle *is = g_new(GdkRectangle, 1);
		gdk_monitor_get_geometry(monitor, is);
		g_signal_connect(monitor, "notify::geometry", G_CALLBACK(screen_changed), is);
	}
}

/* ---- the window ---- */

/*
 * A picture: the outlines in one of Adwaita's symbolic icons, filled with the
 * colour of the text. By way of GtkImage the fifteen of them took 0.1 s.
 */
#define ICONS "/usr/share/icons/Adwaita/symbolic"
#define FAINT 0.35f     /* the second shade that a few of the icons have */

struct picture {
	GtkWidget parent;
	GskPath *full, *faint;
	int size;
};
struct picture_class {
	GtkWidgetClass parent;
};
typedef struct picture picture;
typedef struct picture_class pictureClass;
static GType picture_get_type(void);
G_DEFINE_FINAL_TYPE(picture, picture, GTK_TYPE_WIDGET)

static void picture_measure(GtkWidget *widget, GtkOrientation orientation, int for_size,
		int *min, int *natural, int *min_baseline, int *natural_baseline)
{
	(void)orientation;
	(void)for_size;
	*min = *natural = ((picture *)widget)->size;
	*min_baseline = *natural_baseline = -1;
}

static void picture_snapshot(GtkWidget *widget, GtkSnapshot *snapshot)
{
	picture *p = (picture *)widget;
	GdkRGBA colour;
	gtk_widget_get_color(widget, &colour);
	gtk_snapshot_translate(snapshot, &GRAPHENE_POINT_INIT(
		(float)(gtk_widget_get_width(widget) - p->size) / 2,
		(float)(gtk_widget_get_height(widget) - p->size) / 2));
	gtk_snapshot_scale(snapshot, (float)p->size / 16, (float)p->size / 16);
	if (p->full) {
		gtk_snapshot_append_fill(snapshot, p->full, GSK_FILL_RULE_WINDING, &colour);
	}
	if (p->faint) {
		colour.alpha *= FAINT;
		gtk_snapshot_append_fill(snapshot, p->faint, GSK_FILL_RULE_WINDING, &colour);
	}
}

static void picture_finalize(GObject *object)
{
	picture *p = (picture *)object;
	g_clear_pointer(&p->full, gsk_path_unref);
	g_clear_pointer(&p->faint, gsk_path_unref);
	G_OBJECT_CLASS(picture_parent_class)->finalize(object);
}

static void picture_class_init(pictureClass *class)
{
	G_OBJECT_CLASS(class)->finalize = picture_finalize;
	GTK_WIDGET_CLASS(class)->measure = picture_measure;
	GTK_WIDGET_CLASS(class)->snapshot = picture_snapshot;
}

static void picture_init(picture *p)
{
	(void)p;
}

/* The file of an icon, wherever the theme keeps it; NULL if it has none */
static char *icon_file(const char *name)
{
	static const char *const folders[] = { "status", "devices", "actions", "categories", "legacy" };
	/* Adwaita's own for this is a photograph of an outline: a circle, half full */
	if (!strcmp(name, "x2-half")) {
		return g_strdup("<path d=\"M8 1A7 7 0 0 1 8 15A7 7 0 0 1 8 1Z"
			"M8 3A5 5 0 0 0 8 13Z\"/>");
	}
	for (size_t i = 0; i < G_N_ELEMENTS(folders); i++) {
		char path[160], *text;
		snprintf(path, sizeof(path), ICONS "/%s/%s-symbolic.svg", folders[i], name);
		if (g_file_get_contents(path, &text, NULL, NULL)) {
			return text;
		}
	}
	return NULL;
}

static GtkWidget *picture_of(const char *name, int size)
{
	picture *p = g_object_new(picture_get_type(), NULL);
	p->size = size;
	char *text = icon_file(name);
	GskPathBuilder *full = gsk_path_builder_new(), *faint = gsk_path_builder_new();
	for (char *at = text; at && (at = strstr(at, "<path")); ) {
		char *end = strchr(at, '>'), *d = strstr(at, " d=\""), *quote;
		if (!end || !d || d > end || !(quote = strchr(d + 4, '"')) || quote > end) {
			break;
		}
		*end = 0;
		bool shade = strstr(at, "fill-opacity=\"") != NULL;
		*quote = 0;
		GskPath *path = gsk_path_parse(d + 4);
		if (path) {
			gsk_path_builder_add_path(shade ? faint : full, path);
			gsk_path_unref(path);
		}
		at = end + 1;
	}
	p->full = gsk_path_builder_free_to_path(full);
	p->faint = gsk_path_builder_free_to_path(faint);
	g_free(text);
	return GTK_WIDGET(p);
}

/* A button with a picture above its word */
static GtkWidget *button(struct part *part, const char *class, int size)
{
	GtkWidget *box = gtk_box_new(GTK_ORIENTATION_VERTICAL, 5);
	gtk_widget_set_valign(box, GTK_ALIGN_CENTER);
	if (part->icon) {
		gtk_box_append(GTK_BOX(box), picture_of(part->icon, size));
	}
	part->label = gtk_label_new(part->word);
	gtk_box_append(GTK_BOX(box), part->label);
	part->widget = gtk_button_new();
	gtk_button_set_child(GTK_BUTTON(part->widget), box);
	gtk_widget_add_css_class(part->widget, class);
	return part->widget;
}

/* How high lxqt-panel is. The card leaves its place free by itself and does not
 * ask labwc to: it would jump each time the panel is started again. */
static int panel_height(void)
{
	char *path = g_build_filename(g_get_user_config_dir(), "lxqt", "panel.conf", NULL);
	char *text = NULL;
	int height = PANEL;
	if (g_file_get_contents(path, &text, NULL, NULL)) {
		char *at = strstr(text, "\npanelSize=");
		int n = at ? atoi(at + 11) : 0;
		height = n >= 16 && n <= 200 ? n : PANEL;
	}
	g_free(text);
	g_free(path);
	return height;
}

static GtkWidget *contents(void)
{
	card = gtk_box_new(GTK_ORIENTATION_VERTICAL, 0);
	gtk_widget_add_css_class(card, "card");
	gtk_widget_set_size_request(card, 400, -1);
	/* Above the bar, whose place it keeps free by itself (panel_height()) */
	gtk_widget_set_halign(card, GTK_ALIGN_END);
	gtk_widget_set_valign(card, GTK_ALIGN_END);
	gtk_widget_set_margin_end(card, SIDE);
	gtk_widget_set_margin_bottom(card, panel_height() + SIDE);

	for (size_t i = 0; i < G_N_ELEMENTS(sliders); i++) {
		GtkWidget *row = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 0);
		GtkWidget *head = picture_of(sliders[i].icon, SLIDER_ICON);
		if (i == 1) {
			GtkWidget *both = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 0);
			gtk_widget_set_halign(both, GTK_ALIGN_CENTER);
			speaker_icons[0] = head;
			speaker_icons[1] = picture_of("audio-volume-muted", SLIDER_ICON);
			gtk_box_append(GTK_BOX(both), speaker_icons[0]);
			gtk_box_append(GTK_BOX(both), speaker_icons[1]);
			show_mute(false);
			head = speaker = gtk_button_new();
			gtk_button_set_child(GTK_BUTTON(speaker), both);
			g_signal_connect(speaker, "clicked", G_CALLBACK(speaker_clicked), NULL);
			gtk_widget_add_css_class(speaker, "speaker");
			gtk_accessible_update_property(GTK_ACCESSIBLE(speaker),
				GTK_ACCESSIBLE_PROPERTY_LABEL, "Mute", -1);
		}
		gtk_widget_set_size_request(head, 48, 48);
		gtk_box_append(GTK_BOX(row), head);
		GtkWidget *scale = sliders[i].widget =
			gtk_scale_new_with_range(GTK_ORIENTATION_HORIZONTAL, 0, 100, 1);
		gtk_scale_set_draw_value(GTK_SCALE(scale), FALSE);
		gtk_widget_set_hexpand(scale, TRUE);
		gtk_widget_set_sensitive(scale, FALSE);
		gtk_accessible_update_property(GTK_ACCESSIBLE(scale),
			GTK_ACCESSIBLE_PROPERTY_LABEL, sliders[i].word, -1);
		sliders[i].sent = -1;
		g_signal_connect(scale, "change-value", G_CALLBACK(slid), &sliders[i]);
		gtk_box_append(GTK_BOX(row), scale);
		gtk_box_append(GTK_BOX(card), row);
	}

	GtkWidget *grid = gtk_grid_new();
	gtk_grid_set_column_homogeneous(GTK_GRID(grid), TRUE);
	gtk_grid_set_row_spacing(GTK_GRID(grid), 8);
	gtk_grid_set_column_spacing(GTK_GRID(grid), 8);
	gtk_widget_set_margin_top(grid, 8);
	gtk_widget_set_margin_bottom(grid, 8);
	for (int i = 0; i < (int)G_N_ELEMENTS(tiles); i++) {
		gtk_grid_attach(GTK_GRID(grid), button(&tiles[i], "tile", TILE_ICON), i % 3, i / 3, 1, 1);
		gtk_widget_add_css_class(tiles[i].widget, "busy");
		listen_to_tile(&tiles[i]);
	}
	gtk_box_append(GTK_BOX(card), grid);

	GtkWidget *foot = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 0);
	for (size_t i = 0; i < G_N_ELEMENTS(bottom); i++) {
		gtk_box_append(GTK_BOX(foot), button(&bottom[i], "foot", FOOT_ICON));
		g_signal_connect(bottom[i].widget, "clicked", G_CALLBACK(foot_clicked), &bottom[i]);
	}
	gtk_widget_set_hexpand(bottom[0].widget, TRUE);
	gtk_widget_set_halign(bottom[0].widget, GTK_ALIGN_START);
	gtk_box_append(GTK_BOX(card), foot);
	return card;
}

static void follow_look(GSettings *settings, const char *key, gpointer data)
{
	(void)data;
	char *scheme = g_settings_get_string(settings, key);
	set_class(window, "light", strcmp(scheme, "prefer-dark") != 0);
	g_free(scheme);
}

static void look(void)
{
	GtkCssProvider *provider = gtk_css_provider_new();
	gtk_css_provider_load_from_string(provider, css);
	gtk_style_context_add_provider_for_display(gdk_display_get_default(),
		GTK_STYLE_PROVIDER(provider), GTK_STYLE_PROVIDER_PRIORITY_APPLICATION);

	const char *schema = "org.gnome.desktop.interface";
	GSettingsSchema *there = g_settings_schema_source_lookup(
		g_settings_schema_source_get_default(), schema, TRUE);
	if (there) {
		g_settings_schema_unref(there);
		GSettings *settings = g_settings_new(schema);
		g_signal_connect(settings, "changed::color-scheme", G_CALLBACK(follow_look), NULL);
		follow_look(settings, "color-scheme", NULL);
	}
}

/* For tests: the middle of a part on the screen, and its width */
static void say_place(const char *id, GtkWidget *widget)
{
	graphene_rect_t box;
	if (gtk_widget_compute_bounds(widget, window, &box)) {
		fprintf(stderr, "at %s %.0f %.0f %.0f\n", id, box.origin.x + box.size.width / 2,
			box.origin.y + box.size.height / 2, box.size.width);
	}
}

static gboolean say_places(gpointer data)
{
	(void)data;
	for (size_t i = 0; i < G_N_ELEMENTS(tiles); i++) {
		say_place(tiles[i].id, tiles[i].widget);
	}
	for (size_t i = 0; i < G_N_ELEMENTS(sliders); i++) {
		say_place(sliders[i].id, sliders[i].widget);
	}
	for (size_t i = 0; i < G_N_ELEMENTS(bottom); i++) {
		say_place(bottom[i].id, bottom[i].widget);
	}
	say_place("speaker", speaker);
	say_place("card", card);
	return G_SOURCE_REMOVE;
}

static void painted(GdkFrameClock *clock, gpointer data)
{
	(void)data;
	fprintf(stderr, "first frame %.0f ms\n", (now() - t0) * 1000);
	fprintf(stderr, "renderer %s\n",
		G_OBJECT_TYPE_NAME(gtk_native_get_renderer(GTK_NATIVE(window))));
	g_signal_handlers_disconnect_by_func(clock, painted, NULL);
	g_timeout_add(300, say_places, NULL);
}

static void open_window(void)
{
	window = gtk_window_new();
	gtk_widget_add_css_class(window, "quick");
	gtk_window_set_title(GTK_WINDOW(window), "Quick panel");
	gtk_window_set_child(GTK_WINDOW(window), contents());
	look();

	gtk_layer_init_for_window(GTK_WINDOW(window));
	gtk_layer_set_namespace(GTK_WINDOW(window), "x2-quick");
	gtk_layer_set_layer(GTK_WINDOW(window), GTK_LAYER_SHELL_LAYER_OVERLAY);
	gtk_layer_set_exclusive_zone(GTK_WINDOW(window), -1);
	for (int edge = 0; edge < GTK_LAYER_SHELL_EDGE_ENTRY_NUMBER; edge++) {
		gtk_layer_set_anchor(GTK_WINDOW(window), edge, TRUE);
	}
	/* Not "exclusive": a click on another screen has to take the keyboard away */
	gtk_layer_set_keyboard_mode(GTK_WINDOW(window), GTK_LAYER_SHELL_KEYBOARD_MODE_ON_DEMAND);
	listen_for_the_end();

	gtk_window_present(GTK_WINDOW(window));
	if (t0) {
		g_signal_connect(gtk_widget_get_frame_clock(window), "after-paint",
			G_CALLBACK(painted), NULL);
	}
}

int main(void)
{
	const char *start = g_getenv("X2_QUICK_T0");
	t0 = start ? g_ascii_strtod(start, NULL) : 0;

	/* Away from lxqt-panel, which starts this and is itself started again when
	 * the look changes */
	pid_t pid = fork();
	if (pid > 0) {
		return 0;
	}
	setsid();
	signal(SIGPIPE, SIG_IGN);
	signal(SIGTERM, SIG_DFL);
	if (t0) {
		fprintf(stderr, "pid %d\n", (int)getpid());
	}
	if (!only_one()) {
		return 0;
	}
	start_child();

	/* Drawn by the processor: GTK's OpenGL died in Mesa's driver on this tablet
	 * (see window() in settings/x2-settings). The session asks for OpenGL, and
	 * GTK loads the driver even when it does not draw with it. */
	g_setenv("GSK_RENDERER", "cairo", TRUE);
	g_setenv("GDK_DISABLE", "gl,vulkan,dmabuf", TRUE);
	/* Every style it needs is in css above; to read GTK's own takes 0.06 s */
	g_setenv("GTK_THEME", "Empty", TRUE);
	if (!gtk_init_check() || !gtk_layer_is_supported()) {
		fprintf(stderr, "x2-quick: needs a Wayland desktop with layer-shell\n");
		return 1;
	}
	loop = g_main_loop_new(NULL, FALSE);
	open_window();
	if (from_child >= 0) {
		g_unix_set_fd_nonblocking(from_child, TRUE, NULL);
		g_unix_fd_add(from_child, G_IO_IN | G_IO_HUP, child_wrote, NULL);
	}
	g_main_loop_run(loop);
	return 0;
}
