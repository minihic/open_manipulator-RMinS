# OpenManipulator-X AprilTag Grasp Project

A project fork of the RMinS OpenManipulator course repository, focused on a
single robot: the classic **OpenManipulator-X** mounted on the course base.

The target application is:

1. detect an AprilTag on a target with a gripper-mounted UVC camera,
2. track the target,
3. plan and execute a grasp with MoveIt 2.

## Status

This fork is being rebuilt for a smaller, Docker-based project environment.

- [x] Fork created
- [x] Course-only packages and assets removed
- [x] Minimal Docker environment
- [ ] Camera and AprilTag packages
- [ ] Hand-eye calibration
- [ ] Tag tracking and grasping

The camera/AprilTag integration is the next phase. The arm stack can already be
built and run in the container.

## Robot

- **Arm:** OpenManipulator-X (4 DOF + gripper), not the newer OMX variants.
- **Base:** Christmas platform (`meshes/platform/christmas_base.stl`) and the
  existing `world -> base_link -> link1` transforms.
- **Scene prop:** `meshes/platform/sleigh.stl` is mounted on the platform as the
  `sleigh_link` link, fixed to `world`. The arm plans around it; only the
  `base_link`/`sleigh_link` pair is excluded from collision checking.
- **Gifts:** `gift1` (30x50x30 mm), `gift2` (25x35x25 mm) and `gift3`
  (20x20x20 mm) are MoveIt collision objects that sit in the sled's three
  locating slots. See [Gift boxes](#gift-boxes).
- **Control:** U2D2 / Dynamixel hardware, `ros2_control`.
- **Camera:** InnoMaker UVC camera, mounted on the gripper (mount transform to
  be calibrated).

### Scene props

Both platform meshes are millimetre CAD exports, so the URDF applies
`scale="0.001 0.001 0.001"`. The sled pose is set from launch arguments, in the
`world` frame, and defaults to its footprint centre resting on the platform
between the two raised guide tracks (the tracks sit at `y = -0.1185..-0.1150`
and `y = -0.0245..-0.0210`, leaving a 90.5 mm gap for the 90 mm sled):

```bash
# the defaults, spelled out: centred in the track gap, long axis along X,
# nose pointing away from the arm
ros2 launch open_manipulator_moveit_config open_manipulator_x_moveit.launch.py \
  sleigh_xyz:="0 -0.06975 0.01" sleigh_rpy:="0 0 3.14159"

# nose pointing towards the arm
ros2 launch open_manipulator_moveit_config open_manipulator_x_moveit.launch.py \
  sleigh_xyz:="0 -0.06975 0.01" sleigh_rpy:="0 0 0"

# turn the sled a quarter turn so it spans the tracks instead of fitting between
ros2 launch open_manipulator_moveit_config open_manipulator_x_moveit.launch.py \
  sleigh_xyz:="0 -0.06975 0.01" sleigh_rpy:="0 0 1.5708"

# hide the sled entirely
ros2 launch open_manipulator_moveit_config open_manipulator_x_moveit.launch.py \
  add_sleigh:=false
```

The same arguments work for `make bringup` via
`open_manipulator_bringup/launch/open_manipulator_x.launch.py`.

### Gift boxes

`open_manipulator_demos christmas_gifts` publishes the three gifts into the
planning scene as plain box collision objects, one per sled slot. Because they
are ordinary MoveIt world objects rather than URDF links, the arm plans around
them, they can be attached to the gripper while carried, and they can be put
down again anywhere. `make run` spawns them ~12 s after MoveIt starts.

```bash
# put the gifts back into the sled slots (also re-centres them if moved)
ros2 run open_manipulator_demos christmas_gifts --ros-args -p action:=spawn

# grasp: attach a gift to the gripper so it travels with the arm
ros2 run open_manipulator_demos christmas_gifts --ros-args \
  -p action:=grab -p object_id:=gift1

# place: detach and put it down at a new pose (position/quat in `frame_id`)
ros2 run open_manipulator_demos christmas_gifts --ros-args \
  -p action:=release -p object_id:=gift1 \
  -p position:="[0.0, -0.2, 0.045]" -p quat_xyzw:="[0.0, 0.0, 0.0, 1.0]"

# reposition an already-free gift without attaching it
ros2 run open_manipulator_demos christmas_gifts --ros-args \
  -p action:=move -p object_id:=gift2 -p position:="[0.0, -0.2, 0.033]"

# remove them from the scene
ros2 run open_manipulator_demos christmas_gifts --ros-args -p action:=clear
```

Leave `object_id` empty to act on all three. The gift sizes and starting slot
positions live in `GIFTS` at the top of
`open_manipulator_demos/open_manipulator_demos/examples/christmas_gifts.py`;
the slot poses are measured from `sleigh.stl` and are resolved through the
`sleigh_link` transform, so they follow `sleigh_xyz`/`sleigh_rpy`.

## Repository layout

```text
open_manipulator_bringup/        OpenManipulator-X launch and configuration
open_manipulator_description/    OpenManipulator-X URDF, meshes, RViz config
open_manipulator_moveit_config/  MoveIt 2 configuration
open_manipulator_demos/          Small MoveIt examples and validation helpers
open_manipulator_teleop/         Keyboard teleoperation
docker/                          Minimal Docker environment
docs/                            Docker and project notes
```

Future additions:

```text
open_manipulator_perception/     Camera, image_proc, AprilTag detection
project_apps/                    Target tracking and grasp application
```

## What was removed

- All non-OpenManipulator-X robots: OMX-F, OMX-L, OMY-3M, OMY-F3M, OMY-L100,
  and the leader/follower AI packages.
- Gazebo launch files, worlds, and Gazebo-specific URDF extensions.
- RealSense support.
- The Qt GUI, playground, self-collision package, and leader/follower
  controllers.
- The old course Docker setup and course documentation.

## Docker quick start

The primary environment is a single persistent ROS 2 Jazzy container. It uses
a mounted source tree and named build/install/log volumes. The image contains
dependencies only; it does not copy or build the repository.

Prerequisites: Linux, Docker Engine, the Compose plugin, and your user in the
`docker` group.

```bash
cp .env.example .env
# edit device paths and USE_FAKE_HARDWARE in .env
make init
make doctor
make pull       # or: make build
make up
make shell
```

The first `make up` builds the workspace inside the container. After source
changes, use `make build-ws` for new files or CMake/package metadata changes.

For day-to-day use, one command starts the container, the arm bringup, and
MoveIt with RViz:

```bash
make run
```

`make run` waits for the workspace build on the first run, grants the container
access to your X display (best effort, so it still works headless), then starts
bringup and MoveIt together. Ctrl-C is a safe stop: it moves the arm to the
folded rest position, disables motor torque, and stops both launches. The
container stays up, so the next `make run` is quick.

To run the pieces in separate terminals instead:

```bash
# terminal 1
make bringup

# terminal 2 (local desktop)
make moveit
```

`make moveit` opens MoveIt with RViz. `make moveit-headless` runs MoveIt
without RViz, and `make moveit-gui` is an alias for `make moveit`.

`USE_FAKE_HARDWARE=true` uses mock hardware. Set it to `false` and point
`ROBOT_DEVICE` at the U2D2 device for the real arm.

Stop everything with `make down`. It first moves the arm to the folded rest
position and disables motor torque, then removes the container. The arm is
limp afterwards, so support it if it is not resting on the platform.

See [docs/docker.md](docs/docker.md) for device paths, GUI setup, and
troubleshooting.

## Native build (alternative)

The packages target **ROS 2 Jazzy** and can also be built in a normal workspace:

```bash
mkdir -p ~/ros2_ws/src
cd ~/ros2_ws/src
git clone git@github.com:minihic/open_manipulator-RMinS.git open_manipulator
cd ~/ros2_ws
rosdep install --from-paths src --ignore-src -y
colcon build --symlink-install
source install/setup.bash
```

## Provenance and license

This repository is a fork of
[`snt-spacer/open_manipulator-RMinS`](https://github.com/snt-spacer/open_manipulator-RMinS),
which is derived from the ROBOTIS OpenManipulator project.

The upstream code and this fork are distributed under the Apache License 2.0.
See `LICENSE` and `NOTICE`.
