# mtec_duomix_control

A ROS 2 Humble package to control the **m-tec duo-mix 3DCP+** mortar pump via OPC-UA. 

This package interfaces with the pump using the `mtecconnect3dcp` Python library. It provides custom ROS 2 services to manage connections, toggle the pump state, and adjust pump speed within safe physical thresholds. It also features a visual terminal logger and an interactive keyboard controller script designed to prevent UI print conflicts.

---

## Repository Structure

1.  **`mtec_duomix_interfaces`**: A ROS 2 interface package defining custom services:
    *   `srv/Connect.srv`: Requests connection/reconnection to a target IP.
    *   `srv/SetSpeed.srv`: Requests a target frequency speed command.
2.  **`mtec_duomix_control`**: The primary Python package containing:
    *   `duomix_node.py`: Main service provider node. Handles OPC-UA subscriptions and logs status changes. It includes a built-in simulation mode (`use_sim`) for offline development.
    *   `duomix_teleop.py`: A keyboard-controlled CLI tool to interactively adjust speed and toggle pump running states asynchronously.

---

## Dependencies & Setup

The package requires a ROS 2 Humble installation and the python package `mtecconnect3dcp` installed inside the environment.

### 1. Install OPC-UA Library
Clone the library and install it in editable mode inside your Python environment:
```bash
pip3 install -e /path/to/mtecconnect3dcp/Python
```

### 2. Build the ROS 2 Workspace
Build these packages specifically inside your ROS 2 workspace:
```bash
cd /your_ros2_ws
colcon build --packages-select mtec_duomix_interfaces mtec_duomix_control --symlink-install
```

---

## Running the Package

The control system operates via a **two-console structure**: one running the node as a background logger/service provider, and another for sending CLI keyboard commands.

### Step 1: Launch the Main Node (Console 1)
Source the workspace and launch the control node:

*   **For physical hardware control:**
    ```bash
    source install/setup.bash
    ros2 run mtec_duomix_control duomix_node --ros-args -p ip:="10.129.4.73"
    ```
*   **For simulation testing (without physical pump connected):**
    ```bash
    source install/setup.bash
    ros2 run mtec_duomix_control duomix_node --ros-args -p use_sim:=true
    ```

### Step 2: Launch the Keyboard Controller (Console 2)
In a separate terminal, source the workspace and run the keyboard teleop:
```bash
source install/setup.bash
ros2 run mtec_duomix_control duomix_teleop
```

---

## Controls & Keyboard Map

When using the `duomix_teleop` keyboard controller, the following keys are mapped:

| Key | Action |
|---|---|
| **`c`** | Request connection to the pump's IP address. |
| **`o`** or **`Space`** or **`1`** | Turn the pump motor **ON** (`run = True`). |
| **`f`** or **`0`** | Turn the pump motor **OFF** (`run = False`). |
| **`w`** or **`Up Arrow`** | Increase target speed by **`+1.0 Hz`**. |
| **`s`** or **`Down Arrow`** | Decrease target speed by **`-1.0 Hz`**. |
| **`q`** | Safely exit the controller and restore terminal settings. |

---

## Safe Limits & Clamping

Due to motor frequency converter constraints:
*   The valid pump speed range is strictly **`20.0 Hz` to `50.0 Hz`**.
*   Commanding speeds outside this range will output a warning in Console 1 and automatically clamp to the boundaries.
*   To halt pumping, command power off using the **`f`** key (which sets `run = False` and outputs `0.0 Hz`).

---

## ROS 2 Topics & Services

### Services
*   `/connect_pump` (`mtec_duomix_interfaces/srv/Connect`): Re-connects pump connection to provided IP.
*   `/set_power` (`std_srvs/srv/SetBool`): Controls motor start state (`True` = Run, `False` = Stop).
*   `/set_speed` (`mtec_duomix_interfaces/srv/SetSpeed`): Sets frequency speed in Hz.

### Key Telemetry Topics
Telemetry values are published on changes:
*   `/actual_speed` (`std_msgs/msg/Float32`): Real-time frequency (Hz).
*   `/water_flow` (`std_msgs/msg/Float32`): Water flow measurement (l/h).
*   `/mortar_pressure` (`std_msgs/msg/Float32`): Core pressure (bar).
*   `/is_ready` (`std_msgs/msg/Bool`): Ready status of OPC-UA machine.
*   `/is_running` (`std_msgs/msg/Bool`): Running state.
*   `/has_error` (`std_msgs/msg/Bool`): Error status flag.
