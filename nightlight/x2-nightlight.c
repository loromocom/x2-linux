/* x2-nightlight: the night light's Wayland client (HP Chromebook x2 11).
 *
 * While the night light is on it holds gamma control of the built-in screen
 * (wlr-gamma-control-unstable-v1) and sends straight ramps for the Dim and
 * Warmth that Tablet settings writes to ~/.config/x2-nightlight.conf. labwc
 * built with labwc/wlroots-ctm.patch turns them into the display's colour
 * matrix: no work for the GPU. The file is watched: a change applies at once,
 * and "on=0" ends the program, which puts the screen back to normal (the
 * compositor drops a client's ramps when it goes).
 *
 *   x2-nightlight          started by Tablet settings, and by labwc's autostart
 *
 * One copy at a time: a second one finds the first (a lock in
 * $XDG_RUNTIME_DIR) and ends; the first reads the file itself.
 * Exit status: 0 switched off, off already, or another copy runs;
 * 1 a fault (no compositor, no files); 3 the compositor gives no gamma control
 * for the screen. $XDG_RUNTIME_DIR/x2-nightlight.status says "on" while the
 * ramps are in place and "unavailable" after status 3; it goes at a normal end.
 * X2_OUTPUT names the screen (default eDP-1).
 */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <limits.h>
#include <poll.h>
#include <signal.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/file.h>
#include <sys/inotify.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <time.h>
#include <unistd.h>
#include <wayland-client.h>
#include "wlr-gamma-control-unstable-v1-client-protocol.h"
#include "x2-nightlight-math.h"

#define CONFIG_NAME "x2-nightlight.conf"
#define MAX_FAILURES 3

struct output {
	struct wl_output *wl;
	uint32_t global;
	char *name;
	struct wl_list link;
};

static struct wl_display *display;
static struct zwlr_gamma_control_manager_v1 *manager;
static struct wl_list outputs;
static struct output *target;
static struct zwlr_gamma_control_v1 *control;
static uint32_t gamma_size;
static struct x2nl_config config;
static const char *output_name = "eDP-1";
static char config_dir[PATH_MAX], config_path[PATH_MAX], status_path[PATH_MAX], lock_path[PATH_MAX];
static int failures;            /* refusals in a row */
static time_t control_since;    /* when the compositor last took our ramps */
static time_t retry_at;         /* when to ask again after a refusal; 0: not */
static int exit_code = -1;      /* set: leave the loop with it */
static volatile sig_atomic_t stop, reload;

static void status(const char *word) {
	if (word == NULL) {
		unlink(status_path);
		return;
	}
	FILE *f = fopen(status_path, "w");
	if (f != NULL) {
		fprintf(f, "%s\n", word);
		fclose(f);
	}
}

static void read_config(void) {
	char buf[4096] = "";
	FILE *f = fopen(config_path, "r");
	if (f != NULL) {
		size_t n = fread(buf, 1, sizeof(buf) - 1, f);
		buf[n] = '\0';
		fclose(f);
	}
	config = x2nl_parse(buf);
}

static void apply(void) {
	if (control == NULL || gamma_size == 0) {
		return;
	}
	size_t bytes = 3 * (size_t)gamma_size * sizeof(uint16_t);
	int fd = memfd_create("x2-nightlight", MFD_CLOEXEC);
	if (fd < 0) {
		perror("x2-nightlight: memfd_create");
		return;
	}
	if (ftruncate(fd, (off_t)bytes) != 0) {
		perror("x2-nightlight: ftruncate");
		close(fd);
		return;
	}
	uint16_t *lut = mmap(NULL, bytes, PROT_READ | PROT_WRITE, MAP_SHARED, fd, 0);
	if (lut == MAP_FAILED) {
		perror("x2-nightlight: mmap");
		close(fd);
		return;
	}
	x2nl_fill_ramps(lut, gamma_size, x2nl_gains(config.dim, config.warmth));
	munmap(lut, bytes);
	zwlr_gamma_control_v1_set_gamma(control, fd);
	close(fd);
	wl_display_flush(display);
}

static void gamma_handle_size(void *data, struct zwlr_gamma_control_v1 *c, uint32_t size) {
	(void)data;
	(void)c;
	gamma_size = size;
	control_since = time(NULL);
	apply();
	status("on");
}

static void drop_control(void) {
	if (control != NULL) {
		zwlr_gamma_control_v1_destroy(control);
		control = NULL;
	}
	gamma_size = 0;
}

static void gamma_handle_failed(void *data, struct zwlr_gamma_control_v1 *c) {
	(void)data;
	(void)c;
	/* Refused at once (no gamma control for this screen), or taken back:
	 * the screen went, or a change was refused. Ask again a few times. */
	bool lived = control_since != 0 && time(NULL) - control_since >= 60;
	drop_control();
	control_since = 0;
	failures = lived ? 1 : failures + 1;
	if (failures >= MAX_FAILURES) {
		fprintf(stderr, "x2-nightlight: no gamma control for %s\n", output_name);
		status("unavailable");
		exit_code = 3;
		return;
	}
	retry_at = time(NULL) + 1;
}

static const struct zwlr_gamma_control_v1_listener gamma_listener = {
	.gamma_size = gamma_handle_size,
	.failed = gamma_handle_failed,
};

static void start_control(void) {
	if (manager == NULL || target == NULL || control != NULL) {
		return;
	}
	control = zwlr_gamma_control_manager_v1_get_gamma_control(manager, target->wl);
	zwlr_gamma_control_v1_add_listener(control, &gamma_listener, NULL);
	wl_display_flush(display);
}

static void output_geometry(void *data, struct wl_output *o, int32_t x, int32_t y,
		int32_t pw, int32_t ph, int32_t sub, const char *make, const char *model, int32_t tr) {
	(void)data; (void)o; (void)x; (void)y; (void)pw; (void)ph; (void)sub; (void)make; (void)model; (void)tr;
}

static void output_mode(void *data, struct wl_output *o, uint32_t flags, int32_t w, int32_t h, int32_t r) {
	(void)data; (void)o; (void)flags; (void)w; (void)h; (void)r;
}

static void output_done(void *data, struct wl_output *o) {
	(void)o;
	struct output *out = data;
	if (target == NULL && out->name != NULL && strcmp(out->name, output_name) == 0) {
		target = out;
		start_control();
	}
}

static void output_scale(void *data, struct wl_output *o, int32_t factor) {
	(void)data; (void)o; (void)factor;
}

static void output_name_event(void *data, struct wl_output *o, const char *name) {
	(void)o;
	struct output *out = data;
	free(out->name);
	out->name = strdup(name);
}

static void output_description(void *data, struct wl_output *o, const char *description) {
	(void)data; (void)o; (void)description;
}

static const struct wl_output_listener output_listener = {
	.geometry = output_geometry,
	.mode = output_mode,
	.done = output_done,
	.scale = output_scale,
	.name = output_name_event,
	.description = output_description,
};

static void registry_global(void *data, struct wl_registry *registry, uint32_t global,
		const char *interface, uint32_t version) {
	(void)data;
	if (strcmp(interface, wl_output_interface.name) == 0 && version >= 4) {
		struct output *out = calloc(1, sizeof(*out));
		if (out == NULL) {
			return;
		}
		out->global = global;
		out->wl = wl_registry_bind(registry, global, &wl_output_interface, 4);
		wl_output_add_listener(out->wl, &output_listener, out);
		wl_list_insert(&outputs, &out->link);
	} else if (strcmp(interface, zwlr_gamma_control_manager_v1_interface.name) == 0) {
		manager = wl_registry_bind(registry, global, &zwlr_gamma_control_manager_v1_interface, 1);
	}
}

static void registry_global_remove(void *data, struct wl_registry *registry, uint32_t global) {
	(void)data;
	(void)registry;
	struct output *out, *tmp;
	wl_list_for_each_safe(out, tmp, &outputs, link) {
		if (out->global != global) {
			continue;
		}
		if (out == target) {
			/* The screen went (switched off by the dock helper, say); start
			 * again when it is back. */
			drop_control();
			control_since = 0;
			target = NULL;
		}
		wl_list_remove(&out->link);
		wl_output_release(out->wl);
		free(out->name);
		free(out);
	}
}

static const struct wl_registry_listener registry_listener = {
	.global = registry_global,
	.global_remove = registry_global_remove,
};

static void on_signal(int sig) {
	if (sig == SIGHUP) {
		reload = 1;
	} else {
		stop = 1;
	}
}

static void config_changed(void) {
	read_config();
	if (!config.on) {
		stop = 1;
		return;
	}
	apply();
}

static void read_inotify(int fd) {
	char buf[4096] __attribute__((aligned(__alignof__(struct inotify_event))));
	bool ours = false;
	for (;;) {
		ssize_t n = read(fd, buf, sizeof(buf));
		if (n <= 0) {
			break;
		}
		for (char *p = buf; p < buf + n;) {
			struct inotify_event *ev = (struct inotify_event *)p;
			if (ev->len > 0 && strcmp(ev->name, CONFIG_NAME) == 0) {
				ours = true;
			}
			p += sizeof(*ev) + ev->len;
		}
	}
	if (ours) {
		config_changed();
	}
}

static int path_join(char *out, const char *dir, const char *name) {
	int n = snprintf(out, PATH_MAX, "%s/%s", dir, name);
	return n > 0 && n < PATH_MAX;
}

int main(void) {
	const char *run = getenv("XDG_RUNTIME_DIR");
	const char *xdg_config = getenv("XDG_CONFIG_HOME");
	const char *home = getenv("HOME");
	if (getenv("X2_OUTPUT") != NULL && *getenv("X2_OUTPUT") != '\0') {
		output_name = getenv("X2_OUTPUT");
	}
	if (run == NULL || *run == '\0') {
		fprintf(stderr, "x2-nightlight: XDG_RUNTIME_DIR is not set\n");
		return 1;
	}
	if (xdg_config != NULL && *xdg_config != '\0') {
		snprintf(config_dir, sizeof(config_dir), "%s", xdg_config);
	} else if (home != NULL) {
		snprintf(config_dir, sizeof(config_dir), "%s/.config", home);
	} else {
		fprintf(stderr, "x2-nightlight: no HOME\n");
		return 1;
	}
	if (!path_join(config_path, config_dir, CONFIG_NAME) ||
			!path_join(status_path, run, "x2-nightlight.status") ||
			!path_join(lock_path, run, "x2-nightlight.lock")) {
		fprintf(stderr, "x2-nightlight: path too long\n");
		return 1;
	}

	int lock = open(lock_path, O_RDWR | O_CREAT | O_CLOEXEC, 0600);
	if (lock < 0) {
		perror("x2-nightlight: lock file");
		return 1;
	}
	if (flock(lock, LOCK_EX | LOCK_NB) != 0) {
		return 0;       /* another copy runs and reads the file itself */
	}

	read_config();
	if (!config.on) {
		status(NULL);
		return 0;
	}

	struct sigaction sa = { .sa_handler = on_signal };
	sigemptyset(&sa.sa_mask);
	sigaction(SIGTERM, &sa, NULL);
	sigaction(SIGINT, &sa, NULL);
	sigaction(SIGHUP, &sa, NULL);

	int ino = inotify_init1(IN_NONBLOCK | IN_CLOEXEC);
	if (ino < 0 || inotify_add_watch(ino, config_dir,
			IN_CLOSE_WRITE | IN_MOVED_TO | IN_CREATE | IN_DELETE | IN_MOVED_FROM) < 0) {
		perror("x2-nightlight: watching the settings file");
		return 1;
	}

	display = wl_display_connect(NULL);
	if (display == NULL) {
		fprintf(stderr, "x2-nightlight: no Wayland compositor\n");
		return 1;
	}
	wl_list_init(&outputs);
	struct wl_registry *registry = wl_display_get_registry(display);
	wl_registry_add_listener(registry, &registry_listener, NULL);
	wl_display_roundtrip(display);  /* globals */
	wl_display_roundtrip(display);  /* output names */
	if (manager == NULL) {
		fprintf(stderr, "x2-nightlight: the compositor has no gamma control\n");
		status("unavailable");
		return 3;
	}
	if (target == NULL) {
		fprintf(stderr, "x2-nightlight: no output %s yet; waiting for it\n", output_name);
	}

	struct pollfd fds[2] = {
		{ .fd = wl_display_get_fd(display), .events = POLLIN },
		{ .fd = ino, .events = POLLIN },
	};
	int code = 0;
	while (!stop && exit_code < 0) {
		while (wl_display_prepare_read(display) != 0) {
			if (wl_display_dispatch_pending(display) < 0) {
				code = 1;
				goto gone;
			}
		}
		wl_display_flush(display);
		int timeout = retry_at != 0 ? 1000 : -1;
		if (poll(fds, 2, timeout) < 0) {
			wl_display_cancel_read(display);
			if (errno != EINTR) {
				code = 1;
				goto gone;
			}
		} else if (fds[0].revents & POLLIN) {
			if (wl_display_read_events(display) < 0) {
				code = 1;
				goto gone;
			}
		} else {
			wl_display_cancel_read(display);
		}
		if (fds[0].revents & (POLLERR | POLLHUP)) {
			code = 1;
			goto gone;
		}
		if (wl_display_dispatch_pending(display) < 0) {
			code = 1;
			goto gone;
		}
		if (fds[1].revents & POLLIN) {
			read_inotify(ino);
		}
		if (reload) {
			reload = 0;
			config_changed();
		}
		if (retry_at != 0 && time(NULL) >= retry_at) {
			retry_at = 0;
			start_control();
		}
	}
	if (exit_code >= 0) {
		code = exit_code;
	}
	drop_control();
	wl_display_roundtrip(display);
	if (code != 3) {
		status(NULL);
	}
	wl_display_disconnect(display);
	return code;

gone:
	status(NULL);
	return code;
}
