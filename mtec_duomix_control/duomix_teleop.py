#!/usr/bin/env python3
import sys
import select
import termios
import tty
import threading
import rclpy
from rclpy.node import Node
from std_msgs.msg import Float32, Bool
from std_srvs.srv import SetBool
from mtec_duomix_interfaces.srv import Connect, SetSpeed

class DuomixTeleop(Node):
    def __init__(self):
        super().__init__('duomix_teleop')
        
        # Parameters
        self.declare_parameter('ip', '10.129.4.73')
        self.ip = self.get_parameter('ip').get_parameter_value().string_value

        # State Variables
        self.target_speed = 20.0
        self.actual_speed = 0.0
        self.run_status = False
        self.ready_status = "Unknown"
        self.error_status = "Unknown"
        self.conn_status = "Disconnected"
        self.msg_log = "Press 'c' to connect to the pump"

        # Service Clients
        self.connect_client = self.create_client(Connect, 'connect_pump')
        self.set_power_client = self.create_client(SetBool, 'set_power')
        self.set_speed_client = self.create_client(SetSpeed, 'set_speed')

        # Subscriptions to visualize actual states
        self.speed_sub = self.create_subscription(Float32, 'actual_speed', self.actual_speed_callback, 10)
        self.run_sub = self.create_subscription(Bool, 'is_running', self.running_callback, 10)
        self.ready_sub = self.create_subscription(Bool, 'is_ready', self.ready_callback, 10)
        self.error_sub = self.create_subscription(Bool, 'has_error', self.error_callback, 10)

        # Terminal settings backup
        self.old_settings = termios.tcgetattr(sys.stdin.fileno())

    def actual_speed_callback(self, msg):
        self.actual_speed = msg.data

    def running_callback(self, msg):
        self.run_status = msg.data

    def ready_callback(self, msg):
        self.ready_status = "READY" if msg.data else "NOT READY"

    def error_callback(self, msg):
        self.error_status = "ERROR" if msg.data else "OK"

    def update_display(self):
        """Draws the control dashboard in the terminal."""
        sys.stdout.write("\033[H\033[J") # Clear screen & home cursor
        sys.stdout.write("==================================================\n")
        sys.stdout.write("        m-tec duo-mix 3DCP+ Keyboard Controller   \n")
        sys.stdout.write("==================================================\n")
        sys.stdout.write("Commands:\n")
        sys.stdout.write("  [c]          : Send Connect request to pump\n")
        sys.stdout.write("  [o] / [Space]: Turn pump motor ON\n")
        sys.stdout.write("  [f]          : Turn pump motor OFF\n")
        sys.stdout.write("  [w] / [Up]   : Increase target speed (+1.0 Hz)\n")
        sys.stdout.write("  [s] / [Down] : Decrease target speed (-1.0 Hz)\n")
        sys.stdout.write("  [q]          : Exit keyboard controller\n")
        sys.stdout.write("--------------------------------------------------\n")
        sys.stdout.write(f" Target Speed  : {self.target_speed:.1f} Hz  [Limits: 20.0 - 50.0 Hz]\n")
        sys.stdout.write(f" Run Status    : {'ON' if self.run_status else 'OFF'}\n")
        sys.stdout.write(f" Connection    : {self.conn_status}\n")
        sys.stdout.write("--------------------------------------------------\n")
        sys.stdout.write(" Feedback from Pump:\n")
        sys.stdout.write(f"  Actual Speed : {self.actual_speed:.1f} Hz\n")
        sys.stdout.write(f"  Ready        : {self.ready_status}\n")
        sys.stdout.write(f"  Error State  : {self.error_status}\n")
        sys.stdout.write("==================================================\n")
        sys.stdout.write(f"Last Action Log: {self.msg_log}\n")
        sys.stdout.write("==================================================\n")
        sys.stdout.flush()

    def getKey(self):
        """Polls terminal for key inputs without blocking indefinitely."""
        try:
            tty.setraw(sys.stdin.fileno())
            rlist, _, _ = select.select([sys.stdin], [], [], 0.1)
            if rlist:
                key = sys.stdin.read(1)
                if key == '\x1b':
                    rlist2, _, _ = select.select([sys.stdin], [], [], 0.05)
                    if rlist2:
                        key += sys.stdin.read(1)
                        rlist3, _, _ = select.select([sys.stdin], [], [], 0.05)
                        if rlist3:
                            key += sys.stdin.read(1)
                return key
            return ''
        finally:
            termios.tcsetattr(sys.stdin.fileno(), termios.TCSADRAIN, self.old_settings)

    def call_connect(self):
        if not self.connect_client.service_is_ready():
            self.msg_log = "Error: Connection service not available."
            return
        
        req = Connect.Request()
        req.ip = self.ip
        self.conn_status = "Connecting..."
        self.msg_log = f"Connecting to {self.ip}..."
        
        future = self.connect_client.call_async(req)
        future.add_done_callback(self.connect_response_callback)

    def connect_response_callback(self, future):
        try:
            res = future.result()
            if res.success:
                self.conn_status = f"Connected ({self.ip})"
                self.msg_log = res.message
            else:
                self.conn_status = "Disconnected"
                self.msg_log = f"Failed to connect: {res.message}"
        except Exception as e:
            self.conn_status = "Disconnected"
            self.msg_log = f"Service call exception: {str(e)}"

    def call_set_power(self, state):
        if not self.set_power_client.service_is_ready():
            self.msg_log = "Error: Power service not available."
            return

        req = SetBool.Request()
        req.data = state
        self.msg_log = f"Sending motor {'ON' if state else 'OFF'} request..."
        
        future = self.set_power_client.call_async(req)
        future.add_done_callback(self.set_power_response_callback)

    def set_power_response_callback(self, future):
        try:
            res = future.result()
            self.msg_log = res.message
        except Exception as e:
            self.msg_log = f"Service call exception: {str(e)}"

    def call_set_speed(self, speed):
        if not self.set_speed_client.service_is_ready():
            self.msg_log = "Error: Speed service not available."
            return

        req = SetSpeed.Request()
        req.speed = float(speed)
        self.msg_log = f"Sending speed change to {speed:.1f} Hz..."
        
        future = self.set_speed_client.call_async(req)
        future.add_done_callback(self.set_speed_response_callback)

    def set_speed_response_callback(self, future):
        try:
            res = future.result()
            self.msg_log = res.message
        except Exception as e:
            self.msg_log = f"Service call exception: {str(e)}"

    def run_keyboard_loop(self):
        import time
        self.update_display()
        last_refresh = time.time()
        refresh_interval = 0.2  # 5 Hz refresh rate is plenty for terminal feedback
        
        while rclpy.ok():
            key = self.getKey()
            
            action_taken = False
            if key:
                action_taken = True
                if key == 'q':
                    self.msg_log = "Exiting Keyboard Controller..."
                    self.update_display()
                    break
                elif key == 'c':
                    self.call_connect()
                elif key == 'o' or key == ' ' or key == '1':
                    self.call_set_power(True)
                elif key == 'f' or key == '0':
                    self.call_set_power(False)
                elif key == '\x1b[A' or key == 'w': # Up Arrow or 'w'
                    new_speed = self.target_speed + 1.0
                    if new_speed > 50.0:
                        new_speed = 50.0
                        self.msg_log = "Target Speed clamped to Maximum (50.0 Hz)"
                    else:
                        self.msg_log = "Increasing Target Speed"
                    self.target_speed = new_speed
                    self.call_set_speed(self.target_speed)
                elif key == '\x1b[B' or key == 's': # Down Arrow or 's'
                    new_speed = self.target_speed - 1.0
                    if new_speed < 20.0:
                        new_speed = 20.0
                        self.msg_log = "Target Speed clamped to Minimum (20.0 Hz)"
                    else:
                        self.msg_log = "Decreasing Target Speed"
                    self.target_speed = new_speed
                    self.call_set_speed(self.target_speed)

            now = time.time()
            if action_taken or (now - last_refresh > refresh_interval):
                self.update_display()
                last_refresh = now

def main(args=None):
    rclpy.init(args=args)
    node = DuomixTeleop()
    
    # Spin the node in a background thread so the keyboard loop is non-blocking
    spin_thread = threading.Thread(target=rclpy.spin, args=(node,))
    spin_thread.daemon = True
    spin_thread.start()

    try:
        node.run_keyboard_loop()
    except KeyboardInterrupt:
        pass
    finally:
        # Restore terminal settings
        termios.tcsetattr(sys.stdin.fileno(), termios.TCSADRAIN, node.old_settings)
        node.destroy_node()
        rclpy.shutdown()

if __name__ == '__main__':
    main()
