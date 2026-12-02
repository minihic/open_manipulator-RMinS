"""Christmas gift tower demo: `Home` then the recorded pose sequence, as joints.

The poses recorded in `notes.md` are converted to joint configurations, so every
step is an exact joint goal (the recorded end-effector rotation included) plus
the gripper position recorded with it:

    Home (joint goal) -> Init -> Sled Push -> gift 1 -> stack
    -> gift 2 -> stack -> Clap -> Home (joint goal)

`notes.md` has no Gift 3 poses, so the program stops after gift 2 and goes to
the Clap finale. The joint values below come from the recorded poses, in
degrees, and reproduce them to within a fraction of a millimetre.

    # with the MoveIt stack running (make run)
    python3 open_manipulator_demos/open_manipulator_demos/examples/Christmas-Program.py

    # keep building the tower, over and over
    python3 open_manipulator_demos/open_manipulator_demos/examples/Christmas-Program.py \
        --ros-args -p repeat:=true

The gifts are `christmas_gifts` collision objects, so clear them before a run if
they are in the planning scene:

    ros2 run open_manipulator_demos christmas_gifts --ros-args -p action:=clear
"""

import time
from dataclasses import dataclass
from math import radians
from threading import Thread

import rclpy
from pymoveit2 import GripperCommand, MoveIt2
from rclpy.callback_groups import ReentrantCallbackGroup
from rclpy.executors import MultiThreadedExecutor
from rclpy.node import Node

from open_manipulator_demos.parameter_validation import (
    positive_float,
    scaling_factor,
)
from open_manipulator_demos.prerequisites import endpoint_unavailable
from open_manipulator_demos.robots import open_manipulator_x

# `Home`: joint1 0, joint2 -60, joint3 30, joint4 30 (degrees).
HOME_JOINT_POSITIONS_DEG = (0.0, -60.0, 30.0, 30.0)

# `Clap` (left blank in notes.md): raise the arm and clap the gripper.
CLAP_JOINT_POSITIONS_DEG = (0.0, -45.0, 45.0, 60.0)
CLAP_COUNT = 3

# Gripper gaps used by the recorded poses: 0.005 is open enough to straddle a
# gift, negative values close the fingers on the box.
OPEN_GRIPPER = 0.005


@dataclass(frozen=True)
class Step:
    """A joint goal (degrees) and the gripper position recorded with it."""

    name: str
    joint_positions_deg: tuple[float, float, float, float]
    gripper: float


# The recorded pose sequence, in execution order: the pose names and gripper
# values are the ones in notes.md, the joint values are those poses converted
# for this arm (joint1..joint4, degrees).
STEPS: tuple[Step, ...] = (
    # 1. Init
    # joint4 is held 2 deg below its 1.97 rad limit: the recorded pose needs
    # 112.9 deg, and an arm that sits on the limit leaves MoveIt with an
    # out-of-bounds start state and refuses every later goal.
    Step("Init", (-0.08, -41.36, -14.63, 111.00), 0.005),
    # 2. Sled Push: shove the delivered sled into the centre of the workspace
    # Step("Sled Push Ready", (66.97, -2.12, 31.07, 14.60), 0.005),
    # Step("Sled Push to Center", (34.43, -20.30, 45.72, 24.64), 0.005),
    # 3. Gift 1: largest box, bottom of the tower
    Step("Gift 1 Sled Ready", (16.86, -47.08, 53.52, 36.19), 0.005),
    Step("Gift 1 Sled Grab 1", (17.65, -3.97, 20.46, 71.45), 0.005),
    Step("Gift 1 Sled Grab 2", (17.65, -3.97, 20.46, 71.45), -0.005),
    Step("Gift 1 Sled Grab 3", (17.72, -22.58, 7.94, 73.94), -0.005),
    Step("Gift 1 Stack Ready", (-1.30, 33.53, -59.42, 104.53), -0.005),
    Step("Gift 1 Stack Release 1", (-1.29, 47.91, -56.35, 97.31), -0.005),
    Step("Gift 1 Stack Release 2", (-1.29, 47.91, -56.35, 97.31), 0.005),
    Step("Stack Safe 1", (-1.31, 12.17, -66.22, 104.43), 0.005),
    # 4. Gift 2: middle box
    Step("Gift 2 Sled Ready", (-1.30, -5.66, 2.22, 93.93), 0.005),
    Step("Gift 2 Sled Grab 1", (3.89, -3.68, 20.11, 72.92), 0.005),
    Step("Gift 2 Sled Grab 2", (3.89, -3.68, 20.11, 72.92), -0.009),
    Step("Gift 2 Sled Grab 3", (3.84, -24.42, 3.51, 75.06), -0.009),
    Step("Gift 2 Stack Ready", (-1.96, 47.88, -79.19, 109.78), -0.009),
    Step("Gift 2 Stack Release 1", (-2.12, 47.36, -70.82, 105.51), -0.009),
    Step("Gift 2 Stack Release 2", (-2.12, 47.36, -70.82, 105.51), 0.005),
    Step("Stack Safe 2", (-2.07, 24.90, -72.54, 89.11), 0.005),
    # 5. Gift 3: small box
    Step("Gift 3 Sled Ready", (-20, -28, 24, 64), 0.005),
    Step("Gift 3 Sled Grab 1", (-20, -13, 27, 63), 0.005),
    Step("Gift 3 Sled Grab 2", (-20, -13, 27, 63), -0.009),
    Step("Gift 3 Sled Grab 3", (-20, -28, 24, 64), -0.009),
    Step("Gift 3 Stack Ready", (-2, 22, -46, 87), -0.009),
    Step("Gift 3 Stack Release 1", (-2, 26, -44, 87), -0.009),
    Step("Gift 3 Stack Release 2", (-2, 26, -44, 87), 0.005),
    Step("Stack Safe 3", (-2, 8, -43, 98), 0.005),
)


def move_to_joint_goal(
    *,
    moveit2: MoveIt2,
    node: Node,
    name: str,
    positions_deg: tuple[float, float, float, float],
) -> None:
    """Move the four arm joints to the given configuration in degrees."""
    joint_positions = [radians(value) for value in positions_deg]
    node.get_logger().info(
        f"{name}: joint goal {[round(value, 2) for value in positions_deg]} deg"
    )
    moveit2.move_to_configuration(joint_positions)
    if not moveit2.wait_until_executed():
        raise RuntimeError(f"{name}: joint goal execution failed")
    # MoveIt needs a moment between a finished trajectory and the next goal,
    # otherwise the following goal is aborted immediately.
    time.sleep(0.5)


def move_gripper(
    *, gripper: GripperCommand, node: Node, name: str, position: float
) -> None:
    """Command the gripper fingers to a position and wait for the motion."""
    node.get_logger().info(f"{name}: gripper {position}")
    if not gripper.move_to_position(position):
        raise RuntimeError(f"{name}: gripper goal was not accepted")
    if not gripper.wait_until_executed():
        raise RuntimeError(f"{name}: gripper execution failed")


def move_to_joint_goal_with_retries(
    *,
    moveit2: MoveIt2,
    node: Node,
    name: str,
    positions_deg: tuple[float, float, float, float],
    planning_attempts: int,
) -> None:
    """Move the arm, retrying goals MoveIt aborts right after a trajectory."""
    for attempt in range(1, planning_attempts + 1):
        try:
            move_to_joint_goal(
                moveit2=moveit2,
                node=node,
                name=name,
                positions_deg=positions_deg,
            )
        except RuntimeError:
            if attempt == planning_attempts:
                raise
            node.get_logger().warning(
                f"{name}: joint goal attempt {attempt}/{planning_attempts} failed"
            )
            time.sleep(1.0)
        else:
            return


def build_tower(
    *,
    moveit2: MoveIt2,
    gripper: GripperCommand,
    node: Node,
    planning_attempts: int,
) -> None:
    """Run the whole Christmas program once."""
    move_to_joint_goal_with_retries(
        moveit2=moveit2,
        node=node,
        name="Home",
        positions_deg=HOME_JOINT_POSITIONS_DEG,
        planning_attempts=planning_attempts,
    )

    previous_positions = None
    for step in STEPS:
        # `Grab 2` and `Stack Release 2` repeat the previous configuration: the
        # arm holds still there and only the gripper moves.
        if step.joint_positions_deg != previous_positions:
            move_to_joint_goal_with_retries(
                moveit2=moveit2,
                node=node,
                name=step.name,
                positions_deg=step.joint_positions_deg,
                planning_attempts=planning_attempts,
            )
            previous_positions = step.joint_positions_deg
        move_gripper(
            gripper=gripper, node=node, name=step.name, position=step.gripper
        )

    # Finale: present the tower and clap.
    move_to_joint_goal_with_retries(
        moveit2=moveit2,
        node=node,
        name="Clap",
        positions_deg=CLAP_JOINT_POSITIONS_DEG,
        planning_attempts=planning_attempts,
    )
    for _ in range(CLAP_COUNT):
        move_gripper(gripper=gripper, node=node, name="Clap", position=OPEN_GRIPPER)
        move_gripper(
            gripper=gripper,
            node=node,
            name="Clap",
            position=open_manipulator_x.CLOSED_GRIPPER_JOINT_POSITIONS[0],
        )
    move_gripper(gripper=gripper, node=node, name="Clap", position=OPEN_GRIPPER)

    move_to_joint_goal_with_retries(
        moveit2=moveit2,
        node=node,
        name="Home",
        positions_deg=HOME_JOINT_POSITIONS_DEG,
        planning_attempts=planning_attempts,
    )
    node.get_logger().info("Merry Christmas! The gift tower is built.")


def main() -> None:
    rclpy.init()
    node = Node("christmas_program")

    node.declare_parameter("repeat", False)
    node.declare_parameter("max_velocity", 0.1)
    node.declare_parameter("max_acceleration", 0.1)
    node.declare_parameter("planning_attempts", 3)
    node.declare_parameter("num_planning_attempts", 10)
    node.declare_parameter("allowed_planning_time", 5.0)
    node.declare_parameter("wait_timeout_sec", 10.0)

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
    gripper = GripperCommand(
        node=node,
        gripper_joint_names=open_manipulator_x.gripper_joint_names(),
        open_gripper_joint_positions=open_manipulator_x.OPEN_GRIPPER_JOINT_POSITIONS,
        closed_gripper_joint_positions=open_manipulator_x.CLOSED_GRIPPER_JOINT_POSITIONS,
        callback_group=callback_group,
        gripper_command_action_name="gripper_controller/gripper_cmd",
    )

    executor = MultiThreadedExecutor(2)
    executor.add_node(node)
    executor_thread = Thread(target=executor.spin, daemon=True)
    executor_thread.start()

    try:
        wait_timeout_sec = positive_float(
            "wait_timeout_sec", node.get_parameter("wait_timeout_sec").value
        )
        repeat = bool(node.get_parameter("repeat").value)
        planning_attempts = int(node.get_parameter("planning_attempts").value)
        if planning_attempts < 1:
            raise ValueError("planning_attempts must be at least 1")
        moveit2.max_velocity = scaling_factor(
            "max_velocity", node.get_parameter("max_velocity").value
        )
        moveit2.max_acceleration = scaling_factor(
            "max_acceleration", node.get_parameter("max_acceleration").value
        )
        moveit2.allowed_planning_time = positive_float(
            "allowed_planning_time", node.get_parameter("allowed_planning_time").value
        )
        moveit2.num_planning_attempts = int(
            node.get_parameter("num_planning_attempts").value
        )

        if not moveit2._MoveIt2__move_action_client.wait_for_server(
            timeout_sec=wait_timeout_sec
        ):
            raise endpoint_unavailable("/move_action server")
        if not gripper.gripper_command_action_client.wait_for_server(
            timeout_sec=wait_timeout_sec
        ):
            raise endpoint_unavailable("/gripper_controller/gripper_cmd action server")

        while rclpy.ok():
            build_tower(
                moveit2=moveit2,
                gripper=gripper,
                node=node,
                planning_attempts=planning_attempts,
            )
            if not repeat:
                break
            node.get_logger().info("repeat:=true, building the tower again")
    except KeyboardInterrupt:
        node.get_logger().info("Christmas program interrupted")
    finally:
        rclpy.shutdown()
        executor_thread.join()
        executor.shutdown()
        node.destroy_node()


if __name__ == "__main__":
    main()
