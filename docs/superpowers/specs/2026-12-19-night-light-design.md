# Night light through the display's colour matrix — design

Date: 20 Dec 2026 (the hardware test ran at 06:31Z). Status: approved by the owner 20 Dec
("ok", with "go ahead with building it without a plan"); built and installed 20 Dec 07:06Z; the
owner's tests all passed the same day (see `PLAN.md` and `log.md`).

## Intent

At night in bed the lowest backlight setting is still too bright. The owner wants a
night light in Tablet settings that dims the whole picture by about half (below the
backlight's floor) and takes about half the blue out. One or two sliders for the
strength are a bonus.

## Goals

- In Tablet settings, Screen tab: a **Night light** switch and two sliders, **Dim** and
  **Warmth**. At the defaults (Dim 50%, Warmth 50%) the picture is half as bright with
  blue at half of that again.
- Exact per-channel filtering by the display hardware's colour matrix: blacks stay black,
  no work for the GPU, no battery cost while on.
- No blink when the night light is switched on or off or a slider moves; slider moves
  show while dragging.
- The setting survives logout, restart, sleep, hibernation and the display switching off
  and on, and covers everything on the built-in screen, the lock screen included.

## Non-goals

- A schedule (sunset times, location). Manual only for now.
- External displays: the hardware has one matrix, for the built-in screen.
- A keyboard shortcut (easy to add later through `x2-settings do`).

## Anti-goals (a failure even if it works)

- A screen left stuck dark, or a compositor crash, because of the night light.
- A blink each time it is switched on or off.
- Changing the system's wlroots package, or anything that an `apk upgrade` would break.
- A background process with a measurable battery or memory cost.

## What is known

- **Hardware (read 20 Dec with libdrm, read-only):** the built-in screen's CRTC (msm DPU,
  sc7180) has a `CTM` property and no `GAMMA_LUT`. That is why wlsunset failed on 16 Dec
  ("gamma control of output eDP-1 failed"). The second CRTC also lists `CTM`, but sc7180
  has one DSPP, paired with the first layer mixer, so a matrix on the second CRTC cannot be
  given hardware.
- **Driver behaviour (Linux 6.18, `msm_atomic.c`, `dpu_crtc.c`):** a change between no
  matrix and a matrix forces a modeset; one matrix to another is applied with the next
  flush. Coefficients are S3.15, sign dropped (only values from 0 to 1 are used here).
- **Hardware test (20 Dec, owner watching, see `log.md`):** no matrix → identity 766 ms (a
  modeset); identity → dim 50% 16 ms; → dim 50% and warm 14 ms; a fade of 122 steps in 4.2 s,
  none refused without a modeset; → none 759 ms. Owner: everything looked as hoped. The test
  took the display by a VT switch, which cost labwc its `wlr-randr` scaling (logout needed):
  later tests are done in a real session after a new login, never by VT switch.
- **Software:** labwc 0.20.3, our own build (`/usr/local/bin/labwc`, `labwc/build-x2-labwc.sh`,
  two touch patches), linked to the system's `libwlroots-0.20.so` (wlroots 0.20.2; only labwc
  depends on it). The session launcher starts our copy only if its `-v` line equals the
  packaged labwc's, otherwise `/usr/bin/labwc`. labwc passes gamma requests to the scene
  helper (`wlr_scene_set_gamma_control_manager_v1` in `src/output.c`).
- **wlroots 0.20.2 source (read 20 Dec):** the DRM backend knows no `CTM` (`backend/drm/properties.c`
  lists `ACTIVE`, `GAMMA_LUT`, `GAMMA_LUT_SIZE`, `MODE_ID`, `OUT_FENCE_PTR`, `VRR_ENABLED` for a
  CRTC). The gamma protocol asks the output for its gamma size first
  (`types/wlr_gamma_control_v1.c`), and with no `GAMMA_LUT_SIZE` that is 0, so the client is told
  "failed" at once: the wlsunset message of 16 Dec. A gamma ramp reaches the backend as a
  `COLOR_TRANSFORM_LUT_3X1D` in `drm_atomic_connector_prepare` (`backend/drm/atomic.c`), which falls
  back to the legacy gamma call when there is no `GAMMA_LUT`. The scene helper can apply the ramp
  on the GPU instead when the gamma size is 0, but only with a renderer that offers output colour
  transforms: Vulkan does, GLES2 (the one in use) does not.
- **Build limits:** `wlroots0.20-dev` cannot be installed (libseat-dev conflicts with
  systemd-dev); the labwc build works round it by unpacking headers. `agent` cannot reach the
  network; builds run as a root transient unit. gitlab.freedesktop.org refuses automated
  web fetches; the release tarball is fetched by the build the way Alpine's own build does,
  with the owner's yes, and checked against Alpine's checksum.

## Approaches

1. **The display's colour matrix, through a patched wlroots built into our labwc.** Exact
   dim and blue cut, blacks stay black, no GPU or battery cost, covers the pointer and the lock
   screen. Cost: a bigger build, a patch one level below labwc. **Chosen by the owner**, "just
   1 for now", with tests before any build (the hardware test above was that first test).
2. A tinted see-through layer over the screen (layer shell, input passes through). No
   compositor change and quick, exact dim, but the blue cut only as an amber wash that lifts
   the blacks, a GPU blend on every redraw, and no cover over the lock screen. Not wanted now;
   not to be built as a fallback.
3. The compositor renders every frame through a colour pass on the GPU. As much compositor work
   as 1, a battery cost on every frame, nothing gained while the hardware matrix works.
   Dropped.

## Design

### A. wlroots patch: gamma requests become the colour matrix

In the DRM backend, for a CRTC that has `CTM` and no `GAMMA_LUT`, driving an **eDP**
connector:

- The CRTC's `CTM` property is learned (`properties.c`, `properties.h`), and the output reports
  a gamma size (256) so that the gamma protocol accepts a client instead of failing it at once.
  With a non-zero size the scene helper sends the ramps to the backend, not to the renderer.
- From the output's first modeset on, the CRTC carries an **identity matrix**, never none,
  while labwc runs. The one blink that the switch from none costs falls into the modeset that
  happens anyway at login (and at each display-on after it was off).
- A gamma request (the per-channel ramps that the scene helper hands down from the
  wlr-gamma-control protocol) becomes a **diagonal matrix**: each channel's gain is the
  least-squares slope of its ramp through the origin (exact for the straight ramps that
  `x2-nightlight` sends), clamped to 0..1; off-diagonal entries zero.
- A reset of the gamma (the client went away, or sent an identity ramp) goes back to the
  identity matrix, not to none.
- If a test commit with the matrix fails, the frame or modeset goes ahead without the
  change and the gamma request is answered as failed, as today. The patch must never block a
  frame or a modeset.
- Other outputs (an external display, the second CRTC) are untouched: no matrix, gamma
  requests fail as now.
- When labwc exits cleanly, it sets no matrix again, so the console and the next session start
  from a clean screen.
- A matrix left behind by a labwc crash (the kernel keeps it) is cleared by our labwc's next
  start (identity at the first modeset). Only the packaged labwc, which ignores the matrix,
  would leave it in place, until a reboot. Accepted, not guarded by a separate root piece:
  it needs a crash while the night light is on and then the fallback labwc, and with Dim
  capped at 80% the screen stays readable, the more so with the backlight raised. (My call,
  after the builder check.)

### B0. Source first

Done 20 Dec, with the owner's yes: `wlroots-0.20.2.tar.gz` fetched with plain `curl` from the
release page on gitlab.freedesktop.org (701254 bytes) and from Alpine's distfiles mirror (700802
bytes). The two are compressed differently but hold the same archive: sha256 of the unpacked tar
`29220f557bee55256fbc2315b628eb638c509696cc697c9a7c6b8eeaf062c2e4` for both, and the unpacked trees
are identical. The build checks that tar checksum, so either copy will do.

### B. Build: patched wlroots linked statically into our labwc

`labwc/build-x2-labwc.sh` also fetches the wlroots 0.20.2 release tarball (checked against the
checksum from B0), applies `labwc/wlroots-ctm.patch`, and builds it as labwc's meson
subproject, linked into `/usr/local/bin/labwc`. The system's wlroots package stays as it is.
The `-v` line must still equal the packaged labwc's (the launcher's check). Without our copy
(after a labwc upgrade, or if it fails), the packaged labwc runs and the night light is
simply unavailable. `setup-lxqt.sh` step 8i replays the build as now.

### C. Helper: `x2-nightlight` (C, small)

A Wayland client, built in the same run, that holds gamma control of eDP-1 while the night
light is on and sends straight ramps with these gains (d = Dim, w = Warmth, both 0..1):

    red   = 1 - d
    green = (1 - d) * (1 - 0.4 w)
    blue  = (1 - d) * (1 - w)

At Dim 50%, Warmth 50% that is (0.50, 0.40, 0.25), the matrix of step C of the hardware test.
Dim stops at 80% so that the screen cannot go black. The helper reads `on`, `dim`, `warmth`
from a small file in the owner's config folder and applies a change within a frame or two
while a slider is dragged. When switched off it exits; wlroots then goes back to identity.
labwc's autostart starts it at login when the file says on. If gamma control is refused (the
packaged labwc runs), it exits with a status of its own, which Tablet settings shows.

### D. Tablet settings

Screen tab, after Brightness: **Night light** (switch; note "Dims and warms the picture,
below the lowest brightness"), then **Dim** (0 to 80%) and **Warmth** (0 to 100%) sliders,
always shown so that they can be set before switching on. Defaults 50 and 50, remembered.
When the night light cannot work (packaged labwc), the switch is greyed and the note says
why. `x2-settings show` and `do` know the three rows.

### E. Tests, before and after the build

- **Written first, failing first:** unit tests for the pure parts: gains from (Dim, Warmth),
  the ramps, the slope fit from ramps to gains, the S31.32 encoding, the clamping and the
  identity case. Run on the Mac, and on the tablet in the build.
- **Build gate:** the build stops if the `-v` line differs or a unit test fails; the new
  labwc starts and stops cleanly headless as `agent` (no DRM there, so this proves only that
  it runs).
- **Hardware, the owner's, after a new login, one at a time:** no visible change at login
  (and the CRTC's `CTM` reads non-zero with the read-only probe); switching on and off with
  no blink; sliders live; 50/50 looks like the test's step C; Dim 80% still readable; after the
  display switched off and on, a sleep, the lock screen, a hibernation and resume; an external
  display unaffected, if one is at hand.
- **Measured once:** idle draw with the identity matrix against none. If the always-on
  identity costs something measurable, the owner chooses between that cost and a blink at
  each switch.

### F. Undo

`sudo rm /usr/local/bin/labwc` and a new login: the packaged labwc, no matrix. Or rebuild
without the wlroots patch. The helper and the settings rows do no harm without it.

## Left to the builder

- The details of the patch in wlroots 0.20.2. Starting points: `drm_atomic_connector_prepare`,
  `atomic_connector_add`, `drm_atomic_connector_apply_commit` and `_rollback_commit` in
  `backend/drm/atomic.c`; `drm_connector_get_gamma_size` and `finish_drm_resources` in
  `backend/drm/drm.c`; the connector's name (`eDP-`) or type for the eDP test. The libliftoff
  path (`backend/drm/libliftoff.c`) is used only when forced and may be left alone.
- How Tablet settings tells the helper about a change (signal, file watch, socket), as long
  as dragging stays live; how the helper finds eDP-1 and copes with the output going away and
  coming back.
- File names and where the helper's source lives in the repository.

## Calls made by me, not by the owner

- Two separate sliders rather than one (proposed in the approaches message, not objected to).
- Dim capped at 80%; warmth's effect on green (0.4 of blue's).
- The identity matrix kept on from login, to avoid blinks.
- Settings remembered over logins; night light restarted at login if it was on.
