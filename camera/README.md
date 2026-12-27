# Cameras

Front: OV5675, 5 MP. Rear: OV8856, 8 MP. The kernel package knows neither them
nor this chip's camera receiver, and the device tree leaves them out.

| File | Purpose |
| --- | --- |
| `build-x2-camera.sh` | Builds the four modules for the running kernel and installs them. To be run again after every kernel update. |
| `x2-camera-dt.dts`, `x2-camera-dt.c` | The camera nodes, and the module that adds them to the running system and keeps their hardware settings over a hibernation. Nothing in the boot image changes. |
| `patches/` | Changes to the kernel's own drivers, by George Chan and Jesse Osiecki (GPL-2.0), from `patches/kernel` of github.com/jesse-osiecki/trogdor-bootstrap, where they serve the Lenovo Duet 3. 0008 to 0012: the receiver on this chip. 0014 to 0017: the OV8856. 0018 and 0019, written here: both sensors go off in system sleep. |
| `x2-camera`, `x2-camera.service`, `x2-camera.conf` | Load the modules at start, one after the other; the last keeps udev from loading the sensors' drivers by itself. |

Colours: `x2-camera-colours` makes a colour file for each camera from the maker's
calibration in a ChromeOS image for this model (recovery drive, partition
`ROOT-A`, `/usr/lib64/camera/com.qti.tuned.*.bin`). Neither the calibration nor
the files made from it are in the repository: they are Google's and Qualcomm's.
Without them the cameras work, with dull, brownish colours. On the tablet, with
the recovery drive plugged in and from the folder of this repository:

```sh
lsblk -o NAME,SIZE,PARTLABEL          # find ROOT-A on the recovery drive, e.g. sda3
sudo mkdir -p /mnt/cros
sudo mount -o ro /dev/sdXN /mnt/cros  # only ever read-only
python3 camera/x2-camera-colours /mnt/cros/usr/lib64/camera ~/camera-colours
sudo umount /mnt/cros
sudo install -m 644 ~/camera-colours/ov5675.yaml ~/camera-colours/ov8856.yaml \
    /usr/share/libcamera/ipa/softisp/
```

Then close and open the camera app. (Made here from R158, with the files taken out
of the drive on another computer; the mount on the tablet itself is not tried.)
Back: delete the two files.

`x2-camera status` says what is loaded. Off: `sudo systemctl disable x2-camera`
and a restart.

- After a kernel update the cameras are gone until the build script has run; the
  rest of the system is not affected.
- If the tablet goes down while the modules load, the next start leaves them out.
  `sudo x2-camera retry` tries again.
- The light beside the front lens is on while either camera is in use. It hangs
  on the front camera's supply, so the rear camera switches that on as well (see
  `dvdd-supply` in `x2-camera-dt.dts`).
- After a sleep with the camera app open it shows a frozen or black picture until
  it is closed and opened again. The cameras deliver; the app (cosmic-ext-camera
  1.11.0) does not recover by itself.
- After a hibernation `x2-camera-dt.ko` puts back the settings that the start-up
  kernel does not know of: eight pins and the trigger of the interrupts.
- The rear lens is not focused by anything: the motor's part is not known.
