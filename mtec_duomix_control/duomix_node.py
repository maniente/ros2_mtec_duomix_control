#!/usr/bin/env python3
import sys
import threading
import time
import rclpy
from rclpy.node import Node
from std_msgs.msg import Float32, Bool, Int32
from std_srvs.srv import SetBool
from mtec_duomix_interfaces.srv import Connect, SetSpeed

# Try importing the real client library
try:
    from mtecconnect3dcp import DuomixPlus
    HAS_LIBRARY = True
except ImportError:
    HAS_LIBRARY = False

class MockDuomixPlus:
    """
    Mock class for duo-mix 3DCP+ simulation.
    Mimics all OPC-UA attributes and subscriptions for testing.
    """
    def __init__(self):
        self._connected = False
        self._run = False
        self._speed = 20.0
        self._m_speed = 0.0
        self._m_pressure = 0.0
        self._m_water = 0.0
        self._m_water_temp = 18.5
        self._m_mat_temp = 20.0
        self._m_valve = 50.0
        
        self._callbacks = {}
        self._sim_thread = None
        self._stop_sim = False

    def connect(self, ip):
        self._connected = True
        self._stop_sim = False
        self._sim_thread = threading.Thread(target=self._run_sim)
        self._sim_thread.daemon = True
        self._sim_thread.start()
        print(f"[Mock] Connected to {ip}")
        self._trigger_all()
        return True

    def disconnect(self):
        self._connected = False
        self._stop_sim = True
        if self._sim_thread:
            self._sim_thread.join()

    def _trigger_all(self):
        self._trigger('Ready_for_operation', True)
        self._trigger('state_machine_on', True)
        self._trigger('emergency_stop_ok', True)
        self._trigger('state_safety_mp', True)
        self._trigger('state_safety_mixer', True)
        self._trigger('state_circuit_breaker_ok', True)
        self._trigger('state_circuit_breaker_fc_ok', True)
        self._trigger('state_fc_error', False)
        self._trigger('state_water_pressure_ok', True)
        self._trigger('state_wetmaterialprobe', True)
        self._trigger('state_drymaterialprobe', False)
        self._trigger('state_remote_start_local', True)
        self._trigger('state_relay_rotary_switch', False)
        self._trigger('Remote_start', self._run)
        self._trigger('state_fc_fwd', self._run)
        self._trigger('state_fc_rwd', False)
        self._trigger('actual_value_mixingpump', self._m_speed * 65535 / 50)
        self._trigger('actual_value_water_flow', self._m_water)
        self._trigger('actual_value_water_temp', self._m_water_temp)
        self._trigger('actual_value_mat_temp', self._m_mat_temp)
        self._trigger('actual_value_pressure', self._m_pressure)
        self._trigger('actual_value_water_valve', self._m_valve)

    def _trigger(self, parameter, value):
        if parameter in self._callbacks:
            # Run callback in new thread to match asyncua behavior
            threading.Thread(target=self._callbacks[parameter], args=(value, parameter)).start()

    def _run_sim(self):
        import random
        while not self._stop_sim:
            time.sleep(1.0)
            if not self._connected:
                continue
            
            if self._run:
                self._m_speed = self._speed + random.uniform(-0.1, 0.1)
                self._m_pressure = 10.0 + (self._speed - 20.0) * 0.5 + random.uniform(-0.2, 0.2)
                self._m_water = 200.0 + (self._speed - 20.0) * 10.0 + random.uniform(-2.0, 2.0)
            else:
                self._m_speed = 0.0
                self._m_pressure = 0.0
                self._m_water = 0.0
            
            self._trigger('actual_value_mixingpump', self._m_speed * 65535 / 50)
            self._trigger('actual_value_pressure', self._m_pressure)
            self._trigger('actual_value_water_flow', self._m_water)

    @property
    def run(self):
        return self._run

    @run.setter
    def run(self, value):
        self._run = bool(value)
        self._trigger('Remote_start', self._run)
        self._trigger('state_fc_fwd', self._run)
        if not self._run:
            self._m_speed = 0.0
            self._m_pressure = 0.0
            self._m_water = 0.0
            self._trigger('actual_value_mixingpump', 0.0)
            self._trigger('actual_value_pressure', 0.0)
            self._trigger('actual_value_water_flow', 0.0)

    @property
    def speed(self):
        return self._speed

    @speed.setter
    def speed(self, value):
        if value < 20 or value > 50:
            raise ValueError("Speed out of range [20, 50]")
        self._speed = float(value)
        if self._run:
            self._m_speed = self._speed
            self._trigger('actual_value_mixingpump', self._m_speed * 65535 / 50)

    # Subscription setters
    @property
    def m_speed(self):
        return self._m_speed
    @m_speed.setter
    def m_speed(self, callback):
        def mock_cb(value, parameter):
            scaled_value = value * 50 / 65535
            callback(scaled_value, parameter)
        self._callbacks['actual_value_mixingpump'] = mock_cb

    @property
    def m_water(self):
        return self._m_water
    @m_water.setter
    def m_water(self, callback):
        self._callbacks['actual_value_water_flow'] = callback

    @property
    def m_water_temperature(self):
        return self._m_water_temp
    @m_water_temperature.setter
    def m_water_temperature(self, callback):
        self._callbacks['actual_value_water_temp'] = callback

    @property
    def m_temperature(self):
        return self._m_mat_temp
    @m_temperature.setter
    def m_temperature(self, callback):
        self._callbacks['actual_value_mat_temp'] = callback

    @property
    def m_pressure(self):
        return self._m_pressure
    @m_pressure.setter
    def m_pressure(self, callback):
        self._callbacks['actual_value_pressure'] = callback

    @property
    def m_valve(self):
        return self._m_valve
    @m_valve.setter
    def m_valve(self, callback):
        self._callbacks['actual_value_water_valve'] = callback

    # Status subscriptions
    @property
    def s_ready(self):
        return True
    @s_ready.setter
    def s_ready(self, callback):
        self._callbacks['Ready_for_operation'] = callback

    @property
    def s_on(self):
        return True
    @s_on.setter
    def s_on(self, callback):
        self._callbacks['state_machine_on'] = callback

    @property
    def s_emergency_stop(self):
        return True
    @s_emergency_stop.setter
    def s_emergency_stop(self, callback):
        self._callbacks['emergency_stop_ok'] = callback

    @property
    def s_safety_mp(self):
        return True
    @s_safety_mp.setter
    def s_safety_mp(self, callback):
        self._callbacks['state_safety_mp'] = callback

    @property
    def s_safety_mixer(self):
        return True
    @s_safety_mixer.setter
    def s_safety_mixer(self, callback):
        self._callbacks['state_safety_mixer'] = callback

    @property
    def s_circuitbreaker(self):
        return True
    @s_circuitbreaker.setter
    def s_circuitbreaker(self, callback):
        self._callbacks['state_circuit_breaker_ok'] = callback

    @property
    def s_circuitbreaker_fc(self):
        return True
    @s_circuitbreaker_fc.setter
    def s_circuitbreaker_fc(self, callback):
        self._callbacks['state_circuit_breaker_fc_ok'] = callback

    @property
    def s_fc(self):
        return True
    @s_fc.setter
    def s_fc(self, callback):
        def mock_cb(value, parameter):
            callback(not value, parameter)
        self._callbacks['state_fc_error'] = mock_cb

    @property
    def s_water_pressure(self):
        return True
    @s_water_pressure.setter
    def s_water_pressure(self, callback):
        self._callbacks['state_water_pressure_ok'] = callback

    @property
    def s_hopper_wet(self):
        return True
    @s_hopper_wet.setter
    def s_hopper_wet(self, callback):
        self._callbacks['state_wetmaterialprobe'] = callback

    @property
    def s_hopper_dry(self):
        return False
    @s_hopper_dry.setter
    def s_hopper_dry(self, callback):
        def mock_cb(value, parameter):
            callback(not value, parameter)
        self._callbacks['state_drymaterialprobe'] = mock_cb

    @property
    def s_airpressure(self):
        return True
    @s_airpressure.setter
    def s_airpressure(self, callback):
        self._callbacks['state_remote_start_local'] = callback

    @property
    def s_phase_reversed(self):
        return False
    @s_phase_reversed.setter
    def s_phase_reversed(self, callback):
        self._callbacks['state_relay_rotary_switch'] = callback

    @property
    def s_pumping_forward(self):
        return self._run
    @s_pumping_forward.setter
    def s_pumping_forward(self, callback):
        self._callbacks['state_fc_fwd'] = callback

    @property
    def s_pumping_reverse(self):
        return False
    @s_pumping_reverse.setter
    def s_pumping_reverse(self, callback):
        self._callbacks['state_fc_rwd'] = callback

    @property
    def s_error(self):
        return False
    @s_error.setter
    def s_error(self, callback):
        self._callbacks['error'] = callback

    @property
    def s_error_no(self):
        return 0
    @s_error_no.setter
    def s_error_no(self, callback):
        self._callbacks['error_no'] = callback


class DuomixNode(Node):
    def __init__(self):
        super().__init__('duomix_node')
        
        # Declare parameters
        self.declare_parameter('ip', '10.129.4.73')
        self.declare_parameter('use_sim', False)

        self.ip_param = self.get_parameter('ip').get_parameter_value().string_value
        self.use_sim = self.get_parameter('use_sim').get_parameter_value().bool_value

        self.get_logger().info(f"Starting duo-mix 3DCP+ node. Configured IP: {self.ip_param}")
        
        if self.use_sim:
            self.get_logger().info("Running in SIMULATION mode.")
            self.mp = MockDuomixPlus()
        else:
            if not HAS_LIBRARY:
                self.get_logger().error("mtecconnect3dcp library not found! Forcing simulation mode.")
                self.use_sim = True
                self.mp = MockDuomixPlus()
            else:
                self.get_logger().info("Running in PHYSICAL mode.")
                self.mp = DuomixPlus()

        # Initialize ROS 2 publishers for OPC-UA values
        self.publishers_map = {
            'actual_value_mixingpump': (self.create_publisher(Float32, 'actual_speed', 10), Float32, 'Actual Speed (Hz)'),
            'actual_value_water_flow': (self.create_publisher(Float32, 'water_flow', 10), Float32, 'Water Flow (l/h)'),
            'actual_value_water_temp': (self.create_publisher(Float32, 'water_temperature', 10), Float32, 'Water Temperature (°C)'),
            'actual_value_mat_temp': (self.create_publisher(Float32, 'mortar_temperature', 10), Float32, 'Mortar Temperature (°C)'),
            'actual_value_pressure': (self.create_publisher(Float32, 'mortar_pressure', 10), Float32, 'Mortar Pressure (bar)'),
            'actual_value_water_valve': (self.create_publisher(Float32, 'valve_position', 10), Float32, 'Valve Position (%)'),
            
            'Ready_for_operation': (self.create_publisher(Bool, 'is_ready', 10), Bool, 'Ready for Operation'),
            'Remote_start': (self.create_publisher(Bool, 'is_running', 10), Bool, 'Running State'),
            'error': (self.create_publisher(Bool, 'has_error', 10), Bool, 'Error State'),
            'error_no': (self.create_publisher(Int32, 'error_code', 10), Int32, 'Error Number'),
            'emergency_stop_ok': (self.create_publisher(Bool, 'emergency_stop_ok', 10), Bool, 'Emergency Stop OK'),
            'state_machine_on': (self.create_publisher(Bool, 'machine_on', 10), Bool, 'Machine Powered On'),
            'state_safety_mp': (self.create_publisher(Bool, 'safety_mp_ok', 10), Bool, 'Safety Mixingpump OK'),
            'state_safety_mixer': (self.create_publisher(Bool, 'safety_mixer_ok', 10), Bool, 'Safety Mixer OK'),
            'state_circuit_breaker_ok': (self.create_publisher(Bool, 'circuit_breaker_ok', 10), Bool, 'Circuit Breaker OK'),
            'state_circuit_breaker_fc_ok': (self.create_publisher(Bool, 'circuit_breaker_fc_ok', 10), Bool, 'Circuit Breaker FC OK'),
            'state_fc_error': (self.create_publisher(Bool, 'fc_error', 10), Bool, 'FC Error State'),
            'state_water_pressure_ok': (self.create_publisher(Bool, 'water_pressure_ok', 10), Bool, 'Water Pressure OK'),
            'state_wetmaterialprobe': (self.create_publisher(Bool, 'hopper_wet_ok', 10), Bool, 'Wet Hopper Level OK'),
            'state_drymaterialprobe': (self.create_publisher(Bool, 'hopper_dry_ok', 10), Bool, 'Dry Hopper Level OK'),
            'state_remote_start_local': (self.create_publisher(Bool, 'air_pressure_ok', 10), Bool, 'Air Pressure OK'),
            'state_relay_rotary_switch': (self.create_publisher(Bool, 'phase_reversed', 10), Bool, 'Phase Reversed'),
            'state_fc_fwd': (self.create_publisher(Bool, 'pumping_forward', 10), Bool, 'Pumping Forward'),
            'state_fc_rwd': (self.create_publisher(Bool, 'pumping_reverse', 10), Bool, 'Pumping Reverse')
        }

        # Initialize Services
        self.connect_srv = self.create_service(Connect, 'connect_pump', self.connect_callback)
        self.set_power_srv = self.create_service(SetBool, 'set_power', self.set_power_callback)
        self.set_speed_srv = self.create_service(SetSpeed, 'set_speed', self.set_speed_callback)

    def on_variable_change(self, value, parameter):
        """Callback for OPC-UA variable updates."""
        if parameter in self.publishers_map:
            pub, msg_type, description = self.publishers_map[parameter]
            msg = msg_type()
            msg.data = value
            pub.publish(msg)
            
            # Format logs for terminal visualization
            self.get_logger().info(f"[LOG] {description:<35} : {value}")
        else:
            self.get_logger().info(f"[LOG] Unknown parameter ({parameter}) changed to: {value}")

    def setup_subscriptions(self):
        """Registers callbacks to all pump monitoring variables."""
        variables = [
            'm_speed', 'm_water', 'm_water_temperature', 'm_temperature', 'm_pressure', 'm_valve',
            's_error', 's_error_no', 's_ready', 's_pumping_forward',
            's_pumping_reverse', 's_emergency_stop', 's_on', 's_safety_mp', 's_safety_mixer',
            's_circuitbreaker', 's_circuitbreaker_fc', 's_fc', 's_water_pressure',
            's_hopper_wet', 's_hopper_dry', 's_airpressure', 's_phase_reversed'
        ]
        self.get_logger().info("Subscribing to all OPC-UA variables...")
        for var in variables:
            try:
                setattr(self.mp, var, self.on_variable_change)
                self.get_logger().info(f"Successfully subscribed to: {var}")
            except Exception as e:
                self.get_logger().warn(f"Could not subscribe to {var}: {str(e)}")

    def connect_callback(self, request, response):
        """Handles requests to connect/reconnect to a specific pump IP."""
        ip = request.ip if request.ip else self.ip_param
        
        # Disconnect first if already connected
        if hasattr(self.mp, '_connected') and self.mp._connected:
            self.get_logger().info("Disconnecting from current pump connection...")
            try:
                self.mp.disconnect()
            except Exception:
                pass

        self.get_logger().info(f"Connecting to pump at {ip}...")
        try:
            self.mp.connect(ip)
            response.success = True
            response.message = f"Connected to pump at {ip} successfully."
            self.get_logger().info(response.message)
            self.setup_subscriptions()
        except Exception as e:
            response.success = False
            response.message = f"Failed to connect to pump at {ip}: {str(e)}"
            self.get_logger().error(response.message)
        return response

    def set_power_callback(self, request, response):
        """Turns the pump motor ON (True) or OFF (False)."""
        if not (hasattr(self.mp, '_connected') and self.mp._connected):
            response.success = False
            response.message = "Cannot set power: Not connected to the pump."
            self.get_logger().warn(response.message)
            return response

        state = request.data
        self.get_logger().info(f"Setting pump running state to: {state}")
        try:
            self.mp.run = state
            response.success = True
            response.message = f"Pump motor {'ON' if state else 'OFF'} command executed."
            self.get_logger().info(response.message)
        except Exception as e:
            response.success = False
            response.message = f"Failed to set pump running state: {str(e)}"
            self.get_logger().error(response.message)
        return response

    def set_speed_callback(self, request, response):
        """Sets the pump motor speed. Limits speed strictly between 20 Hz and 50 Hz."""
        if not (hasattr(self.mp, '_connected') and self.mp._connected):
            response.success = False
            response.message = "Cannot set speed: Not connected to the pump."
            self.get_logger().warn(response.message)
            return response

        speed = request.speed
        
        # Enforce range limits: 20 Hz to 50 Hz
        if speed < 20.0 or speed > 50.0:
            clamped = max(20.0, min(50.0, speed))
            self.get_logger().warn(f"Speed command {speed} Hz is out of limits [20, 50] Hz. Clamping to {clamped} Hz.")
            speed = clamped

        self.get_logger().info(f"Setting pump speed to: {speed} Hz")
        try:
            self.mp.speed = speed
            response.success = True
            response.message = f"Pump speed set to {speed} Hz."
            self.get_logger().info(response.message)
        except Exception as e:
            response.success = False
            response.message = f"Failed to set pump speed: {str(e)}"
            self.get_logger().error(response.message)
        return response

    def destroy_node(self):
        """Cleanup on shutdown."""
        self.get_logger().info("Shutting down node. Disconnecting pump...")
        try:
            self.mp.disconnect()
        except Exception:
            pass
        super().destroy_node()

def main(args=None):
    rclpy.init(args=args)
    node = DuomixNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()

if __name__ == '__main__':
    main()
