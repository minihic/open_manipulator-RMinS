# Project Christmas Program

## Prompt

“Build the Christmas Gift Tower” – Santa wants a beautiful tower of presents! The robot must stack
three boxes, largest at the bottom and smallest at the top.

## Story

In order to decrease chances of the robot uprising, `Crab Dynamics` CEO Carol Martinez, has designated the department of Future Uprising Neutralization (F.U.N.) to teach the robots to be jolly! Its up to the two scientists of F.U.N. to teach the `crab nebula V` robot the jolly ways of stacking Presents.

## Program

### Requirements
*Tasks:*
1. Write a python script to continuously execute the task, using both type of motion pose goals and joint commands.
   - The robot needs to execute the whole task without human intervention
   - Be creative and add additional touch to your challenge
2. Extra points for choosing a nice “Finale”
    
3. Next class, show the robot executing the task.

### Basic Flow

1. A sled with 3 presents of various shapes and sizes will be delived to the workspace.
2. `crab nebula V` will grab each box in order and stack them in the center of the workspace.
3. The sled will be removed.

### Poses Program

1. `Home`
2. `Init` Translation: [-0.000, 0.231, -0.067] / Rotation: in Quaternion (xyzw) [-0.201, -0.202, -0.678, 0.678] / Gripper 0.005
1. `Gift 1 Sled Ready`
2. `Gift 1 Sled Grab`
3. `Gift 1 Stack Ready`
4. `Gift 1 Stack Release`
5. `Stack Safe`
6. `Gift 2 Sled Ready`
7.  `Gift 2 Sled Grab`
8.  `Gift 2 Stack Ready`
9.  `Gift 2 Stack Release`
10. `Stack Safe`
11. `Gift 3 Sled Ready`
12. `Gift 3 Sled Grab`
13. `Gift 3 Stack Ready`
14. `Gift 3 Stack Release`
15. `Stack Safe`
16. `Clap`
17. `Home`

| Pose Name | Pose |
| --- | --- |
| 1. `Home` | joint1 : 0, joint2: -60, joint3: 30, joint4: 30 |
| `Init` | - Translation: [-0.000, 0.231, -0.067] - Rotation: in Quaternion (xyzw) [-0.201, -0.202, -0.678, 0.678] - Gripper 0.005 |
| `Sled Push Ready` | - Translation: [0.172, 0.097, -0.041] - Rotation: in Quaternion (xyzw) [-0.591, 0.126, -0.388, 0.696] - Gripper 0.005 |
| `Sled Push to Center` | - Translation: [0.081, 0.097, 0.003] - Rotation: in Quaternion (xyzw) [-0.427, -0.034, -0.563, 0.706] - Gripper 0.005 |
| `Gift 1 Sled Ready` | - Translation: [0.031, 0.120, -0.013] - Rotation: in Quaternion (xyzw) [-0.376, -0.186, -0.599, 0.682] - Gripper 0.005 |
| `Gift 1 Sled Grab 1` | - Translation: [0.042, 0.097, 0.016] - Rotation: in Quaternion (xyzw) [-0.121, 0.096, -0.697, 0.701] - Gripper 0.005 |
| `Gift 1 Sled Grab 2` | - Translation: [0.042, 0.097, 0.016] - Rotation: in Quaternion (xyzw) [-0.121, 0.096, -0.697, 0.701] - Gripper -0.005 |
| `Gift 1 Sled Grab 3` | - Translation: [0.041, 0.173, 0.014] - Rotation: in Quaternion (xyzw) [-0.290, -0.080, -0.645, 0.703] - Gripper -0.005 |
| `Gift 1 Stack Ready` | - Translation: [-0.005, 0.152, 0.104] - Rotation: in Quaternion (xyzw) [-0.062, -0.078, -0.704, 0.703] - Gripper -0.005 |
| `Gift 1 Stack Release 1` | - Translation: [-0.005, 0.089, 0.121] - Rotation: in Quaternion (xyzw) [0.001, -0.015, -0.707, 0.707] - Gripper -0.005 |
| `Gift 1 Stack Release 2` | - Translation: [-0.005, 0.089, 0.121] - Rotation: in Quaternion (xyzw) [0.001, -0.015, -0.707, 0.707] - Gripper 0.005 |
| `Stack Safe` | - Translation: [-0.004, 0.242, 0.061] - Rotation: in Quaternion (xyzw) [-0.232, -0.247, -0.668, 0.662] - Gripper 0.005 |
| `Gift 2 Sled Ready` | - Translation: [-0.003, 0.140, 0.020] - Rotation: in Quaternion (xyzw) [0.011, -0.005, -0.707, 0.707] - Gripper 0.005 |
|  `Gift 2 Sled Grab 1` | - Translation: [0.009, 0.097, 0.021] - Rotation: in Quaternion (xyzw) [-0.028, 0.020, -0.707, 0.707] - Gripper 0.005 |
|  `Gift 2 Sled Grab 2` | - Translation: [0.009, 0.097, 0.021] - Rotation: in Quaternion (xyzw) [-0.028, 0.020, -0.707, 0.707] - Gripper -0.009 |
|  `Gift 2 Sled Grab 3` | - Translation: [0.009, 0.189, 0.018] - Rotation: in Quaternion (xyzw) [-0.240, -0.195, -0.665, 0.680] - Gripper -0.009 |
|  `Gift 2 Stack Ready` | - Translation: [-0.008, 0.137, 0.119] - Rotation: in Quaternion (xyzw) [-0.059, -0.083, -0.705, 0.702] - Gripper -0.009 |
|  `Gift 2 Stack Release 1` | - Translation: [-0.009, 0.122, 0.121] - Rotation: in Quaternion (xyzw) [-0.036, -0.062, -0.706, 0.704] - Gripper -0.009 |
|  `Gift 2 Stack Release 2` | - Translation: [-0.009, 0.122, 0.121] - Rotation: in Quaternion (xyzw) [-0.036, -0.062, -0.706, 0.704] - Gripper 0.005 |
|. `Stack Safe` | - Translation: [-0.008, 0.228, 0.106] - Rotation: in Quaternion (xyzw) [-0.279, -0.302, -0.650, 0.639] - Gripper 0.005 |
|. `Gift 3 Sled Ready` | |
|. `Gift 3 Sled Grab` | |
|. `Gift 3 Stack Ready` | |
|. `Gift 3 Stack Release` | |
|. `Stack Safe` | |
|. `Clap` | |
|. `Home`| | 

### Helper

`ros2 run tf2_ros tf2_echo base_link end_effector_link`