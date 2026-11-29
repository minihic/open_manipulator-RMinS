"""Christmas gift boxes as interactive MoveIt collision objects.

The sled in the URDF has three locating slots. Each gift is published as an
ordinary world collision object sitting in its slot, so the arm plans around
them, can attach one to the gripper while carrying it, and can put it down
somewhere else.

    # drop the three gifts into the sled slots (what the stack script does)
    ros2 run open_manipulator_demos christmas_gifts

    # pick gift1 up and carry it with the gripper
    ros2 run open_manipulator_demos christmas_gifts \\
        --ros-args -p action:=grab -p object_id:=gift1

    # put it down again at a new pose
    ros2 run open_manipulator_demos christmas_gifts --ros-args \\
        -p action:=release -p object_id:=gift1 \\
        -p position:="[0.0, -0.2, 0.045]" -p quat_xyzw:="[0.0, 0.0, 0.0, 1.0]"

    # remove all of them from the planning scene
    ros2 run open_manipulator_demos christmas_gifts --ros-args -p action:=clear
"""

import time
from dataclasses import dataclass
from threading import Thread

from moveit_msgs.srv import GetPlanningScene
from open_manipulator_demos.parameter_validation import (
    finite_sequence,
    normalized_quaternion,
    positive_float,
)
from open_manipulator_demos.planning_scene_validation import wait_for_scene_object
from open_manipulator_demos.prerequisites import endpoint_unavailable
from open_manipulator_demos.robots import open_manipulator_x
from pymoveit2 import MoveIt2
import rclpy
from rclpy.callback_groups import ReentrantCallbackGroup
from rclpy.executors import MultiThreadedExecutor
from rclpy.node import Node
from tf2_ros import Buffer, TransformListener

FRAME_ID = 'world'
SLED_FRAME_ID = 'sleigh_link'

# Slot geometry measured from meshes/platform/sleigh.stl, in the sled frame.
# The URDF re-centres the sled mesh, so the sled frame origin is the footprint
# centre on the sled's underside. Each slot is the gift footprint + 0.5 mm, and
# its floor sits 1 mm below the surrounding tray floor.
SLOT_FLOOR_Z = 0.0130

# Collisions the gripper is allowed to make with a gift it is holding.
TOUCH_LINKS = ['gripper_left_link', 'gripper_right_link', 'link5', 'end_effector_link']

ACTIONS = ('spawn', 'clear', 'grab', 'release', 'move')


@dataclass(frozen=True)
class Gift:
    """A gift box and the sled slot it starts in."""

    name: str
    size: tuple[float, float, float]
    slot_xy: tuple[float, float]

    @property
    def slot_pose(self) -> tuple[float, float, float]:
        """Box centre in the sled frame, resting on the slot floor."""
        return (self.slot_xy[0], self.slot_xy[1], SLOT_FLOOR_Z + self.size[2] / 2.0)


GIFTS: tuple[Gift, ...] = (
    Gift('gift1', (0.030, 0.050, 0.030), (-0.04975, 0.00025)),
    Gift('gift2', (0.025, 0.035, 0.025), (-0.00225, 0.00025)),
    Gift('gift3', (0.020, 0.020, 0.020), (0.03525, 0.00025)),
)


def _double_array_parameter(node: Node, name: str, expected_length: int) -> list[float]:
    values = list(node.get_parameter(name).get_parameter_value().double_array_value)
    return finite_sequence(name, values, expected_length)


def _rotate(quaternion: list[float], vector: tuple[float, float, float]) -> list[float]:
    x, y, z, w = quaternion
    matrix = (
        (1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)),
        (2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)),
        (2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)),
    )
    return [
        matrix[row][0] * vector[0]
        + matrix[row][1] * vector[1]
        + matrix[row][2] * vector[2]
        for row in range(3)
    ]


def _sled_transform(buffer: Buffer, frame_id: str, timeout_sec: float):
    """Look up `frame_id` <- sled, waiting for robot_state_publisher."""
    deadline = time.monotonic() + timeout_sec
    while rclpy.ok() and time.monotonic() < deadline:
        try:
            return buffer.lookup_transform(frame_id, SLED_FRAME_ID, rclpy.time.Time())
        except Exception:  # tf2 raises Lookup/Connectivity/Extrapolation errors
            time.sleep(0.1)
    raise RuntimeError(
        f'no transform {frame_id} <- {SLED_FRAME_ID}: is the sled enabled '
        '(add_sleigh:=true) and robot_state_publisher running?'
    )


def _slot_pose_in(frame, gift: Gift) -> tuple[list[float], list[float]]:
    """Sled-frame slot pose expressed in the transform's parent frame."""
    quaternion = [
        frame.transform.rotation.x,
        frame.transform.rotation.y,
        frame.transform.rotation.z,
        frame.transform.rotation.w,
    ]
    rotated = _rotate(quaternion, gift.slot_pose)
    translation = frame.transform.translation
    position = [
        rotated[0] + translation.x,
        rotated[1] + translation.y,
        rotated[2] + translation.z,
    ]
    return position, quaternion


def _selected_gifts(object_id: str) -> list[Gift]:
    if not object_id:
        return list(GIFTS)
    gifts = [gift for gift in GIFTS if gift.name == object_id]
    if not gifts:
        raise ValueError(
            f'unknown object_id {object_id!r}; expected one of '
            f'{[gift.name for gift in GIFTS]}'
        )
    return gifts


def _describe(gift: Gift, position, frame_id: str) -> str:
    size = '{:.0f}x{:.0f}x{:.0f} mm'.format(*(value * 1000 for value in gift.size))
    return (
        f'{gift.name} ({size}) at '
        f'{[round(value, 4) for value in position]} ({frame_id})'
    )


def main() -> None:
    rclpy.init()
    node = Node('christmas_gifts')

    node.declare_parameter('action', 'spawn')
    node.declare_parameter('object_id', '')
    node.declare_parameter('frame_id', FRAME_ID)
    node.declare_parameter('position', [0.0, 0.0, 0.0])
    node.declare_parameter('quat_xyzw', [0.0, 0.0, 0.0, 1.0])
    node.declare_parameter('attach_link', open_manipulator_x.end_effector_name())
    node.declare_parameter('wait_timeout_sec', 20.0)
    node.declare_parameter('startup_delay_sec', 0.0)

    callback_group = ReentrantCallbackGroup()
    moveit2 = MoveIt2(
        node=node,
        joint_names=open_manipulator_x.joint_names(),
        base_link_name=open_manipulator_x.base_link_name(),
        end_effector_name=open_manipulator_x.end_effector_name(),
        group_name=open_manipulator_x.MOVE_GROUP_ARM,
        callback_group=callback_group,
        use_move_group_action=True,
    )
    planning_scene_client = node.create_client(GetPlanningScene, 'get_planning_scene')
    transform_buffer = Buffer()
    transform_listener = TransformListener(transform_buffer, node)

    executor = MultiThreadedExecutor(2)
    executor.add_node(node)
    executor_thread = Thread(target=executor.spin, daemon=True)
    executor_thread.start()

    try:
        wait_timeout_sec = positive_float(
            'wait_timeout_sec', node.get_parameter('wait_timeout_sec').value
        )
        startup_delay_sec = float(node.get_parameter('startup_delay_sec').value)
        if startup_delay_sec > 0.0:
            node.get_logger().info(
                f'waiting {startup_delay_sec:.1f} s for MoveIt and the sled TF'
            )
            time.sleep(startup_delay_sec)

        action = node.get_parameter('action').get_parameter_value().string_value.lower()
        if action not in ACTIONS:
            raise ValueError(f'action must be one of: {list(ACTIONS)}')
        object_id = node.get_parameter('object_id').get_parameter_value().string_value
        frame_id = node.get_parameter('frame_id').get_parameter_value().string_value
        attach_link = (
            node.get_parameter('attach_link').get_parameter_value().string_value
        )
        position = _double_array_parameter(node, 'position', 3)
        quat_xyzw = normalized_quaternion(
            'quat_xyzw',
            node.get_parameter('quat_xyzw').get_parameter_value().double_array_value,
        )
        gifts = _selected_gifts(object_id)

        if not planning_scene_client.wait_for_service(timeout_sec=wait_timeout_sec):
            raise endpoint_unavailable('get_planning_scene service')

        for gift in gifts:
            if action == 'spawn':
                frame = _sled_transform(transform_buffer, frame_id, wait_timeout_sec)
                spawn_position, spawn_quaternion = _slot_pose_in(frame, gift)
                moveit2.add_collision_box(
                    id=gift.name,
                    size=gift.size,
                    position=spawn_position,
                    quat_xyzw=spawn_quaternion,
                    frame_id=frame_id,
                )
                wait_for_scene_object(
                    node=node,
                    planning_scene_client=planning_scene_client,
                    object_id=gift.name,
                    present=True,
                    timeout_sec=wait_timeout_sec,
                )
                node.get_logger().info(f'spawned {_describe(gift, spawn_position, frame_id)}')
            elif action == 'clear':
                moveit2.remove_collision_object(id=gift.name)
                wait_for_scene_object(
                    node=node,
                    planning_scene_client=planning_scene_client,
                    object_id=gift.name,
                    present=False,
                    timeout_sec=wait_timeout_sec,
                )
                node.get_logger().info(f'removed {gift.name}')
            elif action == 'grab':
                moveit2.attach_collision_object(
                    id=gift.name, link_name=attach_link, touch_links=TOUCH_LINKS
                )
                wait_for_scene_object(
                    node=node,
                    planning_scene_client=planning_scene_client,
                    object_id=gift.name,
                    present=False,
                    timeout_sec=wait_timeout_sec,
                )
                node.get_logger().info(f'attached {gift.name} to {attach_link}')
            elif action == 'release':
                moveit2.detach_collision_object(id=gift.name)
                # Detaching and re-adding go over two different topics, so give
                # MoveIt a moment to apply the detach before re-adding the box.
                time.sleep(0.5)
                moveit2.add_collision_box(
                    id=gift.name,
                    size=gift.size,
                    position=position,
                    quat_xyzw=quat_xyzw,
                    frame_id=frame_id,
                )
                wait_for_scene_object(
                    node=node,
                    planning_scene_client=planning_scene_client,
                    object_id=gift.name,
                    present=True,
                    timeout_sec=wait_timeout_sec,
                )
                node.get_logger().info(f'released {_describe(gift, position, frame_id)}')
            else:  # move
                moveit2.add_collision_box(
                    id=gift.name,
                    size=gift.size,
                    position=position,
                    quat_xyzw=quat_xyzw,
                    frame_id=frame_id,
                )
                wait_for_scene_object(
                    node=node,
                    planning_scene_client=planning_scene_client,
                    object_id=gift.name,
                    present=True,
                    timeout_sec=wait_timeout_sec,
                )
                node.get_logger().info(f'moved {_describe(gift, position, frame_id)}')
    finally:
        transform_listener.unregister()
        rclpy.shutdown()
        executor_thread.join()
        executor.shutdown()
        node.destroy_node()


if __name__ == '__main__':
    main()
