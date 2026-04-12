import mathutils


class IMUFusion:
    """Simple 6-axis IMU fusion (gyro integration + accel gravity correction)."""

    def __init__(self, kp=2.0, ki=0.05, accel_alpha=0.2):
        self.kp = float(kp)
        self.ki = float(ki)
        self.accel_alpha = float(accel_alpha)

        # Orientation quaternion (world <- controller/body)
        self.q = mathutils.Quaternion((1.0, 0.0, 0.0, 0.0))
        self.gyro_bias = mathutils.Vector((0.0, 0.0, 0.0))
        self.accel_lp = None

        # Sensor axis mapping to Blender axes.
        self.map_ax = mathutils.Vector((-1.0, 0.0, 0.0))
        self.map_ay = mathutils.Vector((0.0, 1.0, 0.0))
        self.map_az = mathutils.Vector((0.0, 0.0, 1.0))

        self.map_gx = mathutils.Vector((1.0, 0.0, 0.0))
        self.map_gy = mathutils.Vector((0.0, -1.0, 0.0))
        self.map_gz = mathutils.Vector((0.0, 0.0, -1.0))

        # Trust accel only when its magnitude is close to 1g.
        self.accel_mag_min = 6.8 # 1g - 3.0
        self.accel_mag_max = 12.8 # 1g + 3.0
        self.debug_state = {}

    def set_axis_map_accel(self, x_axis, y_axis, z_axis):
        self.map_ax = mathutils.Vector(x_axis)
        self.map_ay = mathutils.Vector(y_axis)
        self.map_az = mathutils.Vector(z_axis)

    def set_axis_map_gyro(self, x_axis, y_axis, z_axis):
        self.map_gx = mathutils.Vector(x_axis)
        self.map_gy = mathutils.Vector(y_axis)
        self.map_gz = mathutils.Vector(z_axis)

    def _map_sensor_vec_accel(self, value):
        v = mathutils.Vector(value)
        return self.map_ax * v.x + self.map_ay * v.y + self.map_az * v.z

    def _map_sensor_vec_gyro(self, value):
        v = mathutils.Vector(value)
        return self.map_gx * v.x + self.map_gy * v.y + self.map_gz * v.z

    def reset(self):
        self.q = mathutils.Quaternion((1.0, 0.0, 0.0, 0.0))
        self.gyro_bias = mathutils.Vector((0.0, 0.0, 0.0))
        self.accel_lp = None
        self.debug_state = {}

    def update(self, gyro_xyz, accel_xyz=None, dt=1.0 / 60.0):
        dt = float(dt)
        if dt <= 0.0:
            return

        gyro_raw = self._map_sensor_vec_gyro(gyro_xyz)
        gyro = gyro_raw - self.gyro_bias
        accel_raw = None
        accel_norm = None
        accel_trusted = False
        err = mathutils.Vector((0.0, 0.0, 0.0))

        if accel_xyz is not None:
            accel_raw = self._map_sensor_vec_accel(accel_xyz)

            if self.accel_lp is None:
                self.accel_lp = accel_raw.copy()
            else:
                self.accel_lp = (1.0 - self.accel_alpha) * self.accel_lp + self.accel_alpha * accel_raw

            accel_norm = self.accel_lp.length
            accel_trusted = self.accel_mag_min <= accel_norm <= self.accel_mag_max
            if accel_norm > 1e-6 and accel_trusted:
                a_hat = self.accel_lp / accel_norm

                # Predicted gravity direction in controller/body frame.
                g_pred = self.q.conjugated() @ mathutils.Vector((0.0, 0.0, -1.0))
                err = g_pred.cross(-a_hat)

                # Bias estimate is subtracted from measured gyro, so the
                # integral update uses the opposite sign of the correction term.
                self.gyro_bias -= self.ki * err * dt
                gyro = gyro_raw - self.gyro_bias + self.kp * err

        half_dt = 0.5 * dt
        dq = mathutils.Quaternion((1.0, gyro.x * half_dt, gyro.y * half_dt, gyro.z * half_dt))
        self.q = (self.q @ dq).normalized()

        euler = self.q.to_euler("XYZ")
        self.debug_state = {
            "dt": dt,
            "gyro_raw": (gyro_raw.x, gyro_raw.y, gyro_raw.z),
            "gyro_corrected": (gyro.x, gyro.y, gyro.z),
            "gyro_bias": (self.gyro_bias.x, self.gyro_bias.y, self.gyro_bias.z),
            "accel_raw": None if accel_raw is None else (accel_raw.x, accel_raw.y, accel_raw.z),
            "accel_lp": None if self.accel_lp is None else (self.accel_lp.x, self.accel_lp.y, self.accel_lp.z),
            "accel_norm": accel_norm,
            "accel_trusted": accel_trusted,
            "gravity_error": (err.x, err.y, err.z),
            "quat": (self.q.w, self.q.x, self.q.y, self.q.z),
            "euler": (euler.x, euler.y, euler.z),
        }

    def get_quaternion_wxyz(self):
        return (self.q.w, self.q.x, self.q.y, self.q.z)

    def get_euler_xyz(self):
        e = self.q.to_euler("XYZ")
        return (e.x, e.y, e.z)

    def get_global_yaw_rate(self, gyro_xyz):
        # Angular rate around world/global Z axis.
        gyro_world = self.q @ self._map_sensor_vec_gyro(gyro_xyz)
        return float(gyro_world.z)

    def get_debug_state(self):
        return dict(self.debug_state)
