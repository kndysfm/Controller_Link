"""IMU output adapter.

Responsibility:
- Bridge raw gyro/accel samples to IMUFusion updates.
- Emit computed rotation outputs for custom properties.
- Own optional IMU debug print formatting and timing.
"""

from .imu import IMUFusion


class IMUOutputAdapter:
    def __init__(self):
        self.imu = IMUFusion()
        self.enable_debug_print = False
        self.last_debug_print_ts = 0.0

    def _print_debug(self):
        state = self.imu.get_debug_state()
        if not state:
            return

        def fmt_vec(name, value):
            if value is None:
                return f"{name}=None"
            return f"{name}=({value[0]:+.4f}, {value[1]:+.4f}, {value[2]:+.4f})"

        quat = state.get("quat")
        euler = state.get("euler")
        accel_norm = state.get("accel_norm")
        accel_norm_text = "None" if accel_norm is None else f"{accel_norm:.4f}"
        accel_trusted = state.get("accel_trusted", False)

        print(
            "[Controller Link][IMU] "
            f"dt={state.get('dt', 0.0):.4f} "
            f"{fmt_vec('gyro_raw', state.get('gyro_raw'))} "
            f"{fmt_vec('gyro_corrected', state.get('gyro_corrected'))} "
            f"{fmt_vec('gyro_bias', state.get('gyro_bias'))} "
            f"{fmt_vec('accel_raw', state.get('accel_raw'))} "
            f"{fmt_vec('accel_lp', state.get('accel_lp'))} "
            f"accel_norm={accel_norm_text} "
            f"accel_trusted={accel_trusted} "
            f"{fmt_vec('gravity_error', state.get('gravity_error'))} "
            f"quat=({quat[0]:+.4f}, {quat[1]:+.4f}, {quat[2]:+.4f}, {quat[3]:+.4f}) "
            f"euler=({euler[0]:+.4f}, {euler[1]:+.4f}, {euler[2]:+.4f})"
        )

    def process(self, now, dt, accel, gyro, write_value):
        if gyro is None:
            return

        self.imu.update(gyro_xyz=gyro, accel_xyz=accel, dt=dt)

        if self.enable_debug_print and now - self.last_debug_print_ts >= 0.5:
            self._print_debug()
            self.last_debug_print_ts = now

        qw, qx, qy, qz = self.imu.get_quaternion_wxyz()
        ex, ey, ez = self.imu.get_euler_xyz()

        write_value("computed_rot_quat_w", qw)
        write_value("computed_rot_quat_x", qx)
        write_value("computed_rot_quat_y", qy)
        write_value("computed_rot_quat_z", qz)

        write_value("computed_rot_euler_x", ex)
        write_value("computed_rot_euler_y", ey)
        write_value("computed_rot_euler_z", ez)
