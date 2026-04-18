import bpy
import sdl2
import ctypes
import time

from .imu import IMUFusion
from .reader import get_reader, create_reader
from .processing import (
    apply_axis_inversion,
    reset_integrated_axes,
    update_delayed_buttons,
    update_integrated_axes,
)
from .prop_writer import write_prop


def keyframe_inputs(scene):
    # Safety guard: only keyframe while recording is explicitly active.
    if not getattr(scene, "cl_record_modal_running", False):
        return

    reader = get_reader()
    if not reader:
        return

    frame = scene.frame_current
    for prop_name, prop_value in reader.items():
        if not (prop_name.startswith("controller_") or prop_name.startswith("computed_")):
            continue
        # Skip masked properties — preserve existing keyframes
        if reader.get("mask_" + prop_name, False):
            continue
        try:
            reader.keyframe_insert(data_path='["{}"]'.format(prop_name), frame=frame)
        except Exception as e:
            print(f"Failed to keyframe {prop_name}: {e}")


def _stop_recording(context):
    """Stop recording without disconnecting the controller.
    If recording started playback, stop playback as well."""
    # Stop playback only if we started it ourselves
    if context.scene.get("cl_record_started_playback", False):
        if bpy.context.screen.is_animation_playing:
            bpy.ops.screen.animation_play()
        context.scene["cl_record_started_playback"] = False

    if keyframe_inputs in bpy.app.handlers.frame_change_pre:
        bpy.app.handlers.frame_change_pre.remove(keyframe_inputs)
    context.scene.cl_record_modal_running = False


class SDL2_Controller_Handler:
    def __init__(self):
        self.controller = None
        self.joystick = None
        self.controller_name = ""
        self.is_gamecontroller = False
        # Live sensor values — always current regardless of mask state
        self.sensor_values = {}
        self.delayed_button_values = {}
        self.integrated_axis_values = {}
        self.last_scene_frame = None
        self.last_integrated_start_frame = None
        self.imu = IMUFusion()
        self.last_ts = time.perf_counter()

        self.enable_imu_debug_print = False
        self.last_debug_print_ts = 0.0

        sdl2.SDL_Init(sdl2.SDL_INIT_GAMECONTROLLER | sdl2.SDL_INIT_JOYSTICK)

        for i in range(sdl2.SDL_NumJoysticks()):
            if sdl2.SDL_IsGameController(i):
                self.controller = sdl2.SDL_GameControllerOpen(i)
                if self.controller:
                    name_ptr = sdl2.SDL_GameControllerName(self.controller)
                    self.controller_name = name_ptr.decode("utf-8") if name_ptr else "Unknown"
                    self.is_gamecontroller = True
                break

        # Enable motion sensors if supported (e.g. DualSense accelerometer / gyro)
        self.has_accel = False
        self.has_gyro = False
        if self.is_gamecontroller and self.controller:
            if sdl2.SDL_GameControllerHasSensor(self.controller, sdl2.SDL_SENSOR_ACCEL):
                sdl2.SDL_GameControllerSetSensorEnabled(self.controller, sdl2.SDL_SENSOR_ACCEL, True)
                self.has_accel = True
                print("[Controller Link] Accelerometer enabled.")
            if sdl2.SDL_GameControllerHasSensor(self.controller, sdl2.SDL_SENSOR_GYRO):
                sdl2.SDL_GameControllerSetSensorEnabled(self.controller, sdl2.SDL_SENSOR_GYRO, True)
                self.has_gyro = True
                print("[Controller Link] Gyroscope enabled.")

        if not self.controller:
            # Fallback to raw joystick if no recognized gamecontroller found
            if sdl2.SDL_NumJoysticks() > 0:
                self.joystick = sdl2.SDL_JoystickOpen(0)
                if self.joystick:
                    name_ptr = sdl2.SDL_JoystickName(self.joystick)
                    self.controller_name = name_ptr.decode("utf-8") if name_ptr else "Unknown"
                else:
                    print("No joystick found.")
            else:
                print("No game controller or joystick found.")

    def _print_imu_debug(self):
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

    def poll(self):
        sdl2.SDL_PumpEvents()
        cl_reader = get_reader()
        if not cl_reader:
            return

        now = time.perf_counter()
        dt = now - self.last_ts
        self.last_ts = now
        if dt <= 0.0:
            dt = 1.0 / 60.0
        elif dt > 0.1:
            dt = 0.1

        scene = bpy.context.scene
        delay_seconds = 0.2
        invert_x = False
        invert_y = False
        integrated_speed = 1.0
        integrated_start_frame = 1
        if scene:
            delay_seconds = max(0.0, float(getattr(scene, "cl_delayed_buttons_time", 0.2)))
            invert_x = bool(getattr(scene, "cl_inverse_axis_x", False))
            invert_y = bool(getattr(scene, "cl_inverse_axis_y", False))
            integrated_speed = float(getattr(scene, "cl_integrated_axes_speed", 1.0))
            integrated_start_frame = int(getattr(scene, "cl_integrated_axes_start_frame", 1))

        if self.is_gamecontroller and self.controller:
            # Poll GameController axes and buttons (standardized)
            for axis in range(sdl2.SDL_CONTROLLER_AXIS_MAX):
                if sdl2.SDL_GameControllerHasAxis(self.controller, axis):
                    name = sdl2.SDL_GameControllerGetStringForAxis(axis).decode("utf-8")
                    prop_id = f"controller_axis_{name}"
                    raw = sdl2.SDL_GameControllerGetAxis(self.controller, axis)
                    value = max(-1.0, min(1.0, raw / 32767.0))
                    value = apply_axis_inversion(name, value, invert_x, invert_y)
                    write_prop(cl_reader, self.sensor_values, prop_id, value)

            for button in range(sdl2.SDL_CONTROLLER_BUTTON_MAX):
                if sdl2.SDL_GameControllerHasButton(self.controller, button):
                    name = sdl2.SDL_GameControllerGetStringForButton(button).decode("utf-8")
                    prop_id = f"controller_button_{name}"
                    pressed = bool(sdl2.SDL_GameControllerGetButton(self.controller, button))
                    write_prop(cl_reader, self.sensor_values, prop_id, pressed)

        elif self.joystick:
            # Poll raw joystick axes and buttons (fallback)
            num_axes = sdl2.SDL_JoystickNumAxes(self.joystick)
            for axis in range(num_axes):
                raw = sdl2.SDL_JoystickGetAxis(self.joystick, axis)
                value = max(-1.0, min(1.0, raw / 32767.0))
                prop_id = f"controller_axis_{axis}"
                write_prop(cl_reader, self.sensor_values, prop_id, value)

            num_buttons = sdl2.SDL_JoystickNumButtons(self.joystick)
            for button in range(num_buttons):
                pressed = bool(sdl2.SDL_JoystickGetButton(self.joystick, button))
                prop_id = f"controller_button_{button}"
                write_prop(cl_reader, self.sensor_values, prop_id, pressed)

        else:
            # No controller or joystick
            return

        if scene:
            current_frame = int(scene.frame_current)
            should_reset = False

            if self.last_integrated_start_frame != integrated_start_frame:
                should_reset = True
            elif current_frame == integrated_start_frame and self.last_scene_frame != integrated_start_frame:
                should_reset = True

            if should_reset:
                reset_integrated_axes(
                    cl_reader,
                    self.integrated_axis_values,
                    lambda reader, prop_id, value: write_prop(reader, self.sensor_values, prop_id, value),
                )

            self.last_scene_frame = current_frame
            self.last_integrated_start_frame = integrated_start_frame

        update_delayed_buttons(
            cl_reader,
            self.sensor_values,
            self.delayed_button_values,
            dt,
            delay_seconds,
            lambda reader, prop_id, value: write_prop(reader, self.sensor_values, prop_id, value),
        )
        update_integrated_axes(
            cl_reader,
            self.sensor_values,
            self.integrated_axis_values,
            dt,
            integrated_speed,
            lambda reader, prop_id, value: write_prop(reader, self.sensor_values, prop_id, value),
        )

        # Poll motion sensors (accelerometer / gyroscope) — GameController API only
        if self.is_gamecontroller and self.controller:
            sensor_data = (ctypes.c_float * 3)()
            accel = None
            gyro = None

            if self.has_accel:
                ret = sdl2.SDL_GameControllerGetSensorData(
                    self.controller, sdl2.SDL_SENSOR_ACCEL, sensor_data, 3
                )
                if ret == 0:
                    accel = (float(sensor_data[0]), float(sensor_data[1]), float(sensor_data[2]))
                    write_prop(cl_reader, self.sensor_values, "controller_accel_x", accel[0])
                    write_prop(cl_reader, self.sensor_values, "controller_accel_y", accel[1])
                    write_prop(cl_reader, self.sensor_values, "controller_accel_z", accel[2])

            if self.has_gyro:
                ret = sdl2.SDL_GameControllerGetSensorData(
                    self.controller, sdl2.SDL_SENSOR_GYRO, sensor_data, 3
                )
                if ret == 0:
                    gyro = (float(sensor_data[0]), float(sensor_data[1]), float(sensor_data[2]))
                    write_prop(cl_reader, self.sensor_values, "controller_gyro_x", gyro[0])
                    write_prop(cl_reader, self.sensor_values, "controller_gyro_y", gyro[1])
                    write_prop(cl_reader, self.sensor_values, "controller_gyro_z", gyro[2])

            if gyro is not None:
                self.imu.update(gyro_xyz=gyro, accel_xyz=accel, dt=dt)

                if self.enable_imu_debug_print and now - self.last_debug_print_ts >= 0.5:
                    self._print_imu_debug()
                    self.last_debug_print_ts = now

                qw, qx, qy, qz = self.imu.get_quaternion_wxyz()
                ex, ey, ez = self.imu.get_euler_xyz()

                write_prop(cl_reader, self.sensor_values, "computed_rot_quat_w", qw)
                write_prop(cl_reader, self.sensor_values, "computed_rot_quat_x", qx)
                write_prop(cl_reader, self.sensor_values, "computed_rot_quat_y", qy)
                write_prop(cl_reader, self.sensor_values, "computed_rot_quat_z", qz)

                write_prop(cl_reader, self.sensor_values, "computed_rot_euler_x", ex)
                write_prop(cl_reader, self.sensor_values, "computed_rot_euler_y", ey)
                write_prop(cl_reader, self.sensor_values, "computed_rot_euler_z", ez)

        # Trigger update on the empty to force driver updates
        cl_reader.location = cl_reader.location


class CL_OT_LiveControllerInputs(bpy.types.Operator):
    """Connect or disconnect gamepad input (polling runs continuously while connected)"""
    bl_idname = "wm.cl_live_controller_inputs"
    bl_label = "Get Controller Inputs"

    _timer = None
    sdl2_controller_handler = None

    def modal(self, context, event):
        if event.type == 'TIMER':
            CL_OT_LiveControllerInputs.sdl2_controller_handler.poll()
        if not context.scene.cl_live_modal_running or event.type in {'ESC'}:
            self.cancel(context)
            return {'CANCELLED'}
        return {'PASS_THROUGH'}

    def execute(self, context):
        # Toggle: if already connected, disconnect everything
        if context.scene.cl_live_modal_running:
            if context.scene.cl_record_modal_running:
                _stop_recording(context)
            context.scene.cl_live_modal_running = False
            return {'CANCELLED'}

        create_reader()
        CL_OT_LiveControllerInputs.sdl2_controller_handler = SDL2_Controller_Handler()

        wm = context.window_manager
        self._timer = wm.event_timer_add(time_step=1/60, window=context.window)
        wm.modal_handler_add(self)

        context.scene.cl_live_modal_running = True
        bpy.ops.wm.cl_create_nodegroup()

        return {'RUNNING_MODAL'}

    def cancel(self, context):
        wm = context.window_manager
        if self._timer:
            wm.event_timer_remove(self._timer)
        if context.scene.cl_record_modal_running:

            _stop_recording(context)
        context.scene.cl_live_modal_running = False
        self.report({'INFO'}, "Controller disconnected.")


class CL_OT_RecordControllerInputs(bpy.types.Operator):
    """Toggle keyframe recording — controller must be connected first"""
    bl_idname = "wm.cl_record_controller_inputs"
    bl_label = "Record Controller Inputs"

    def execute(self, context):
        if not context.scene.cl_live_modal_running:
            self.report({'WARNING'}, "Connect the controller first.")
            return {'CANCELLED'}

        if context.scene.cl_record_modal_running:
            # Stop recording, keep controller connected
            _stop_recording(context)
            self.report({'INFO'}, "Stopped recording.")
        else:
            if keyframe_inputs not in bpy.app.handlers.frame_change_pre:
                bpy.app.handlers.frame_change_pre.append(keyframe_inputs)
            # Start playback only if not already playing and track that we started it
            if not bpy.context.screen.is_animation_playing:
                bpy.ops.screen.animation_play()
                context.scene["cl_record_started_playback"] = True
            else:
                context.scene["cl_record_started_playback"] = False
            context.scene.cl_record_modal_running = True
            bpy.ops.wm.cl_create_nodegroup()
            self.report({'INFO'}, "Recording started.")

        return {'FINISHED'}


class CL_OT_CreateNodegroup(bpy.types.Operator):
    """Create a Node Group for Controller Inputs"""
    bl_idname = "wm.cl_create_nodegroup"
    bl_label = "Create Controller Nodegroup"

    def execute(self, context):
        reader = get_reader()
        group_name = "CL_ControllerInputs"
        nodegroup = bpy.data.node_groups.get(group_name)

        # Create nodegroup if missing — never destroy an existing one
        if nodegroup is None:
            nodegroup = bpy.data.node_groups.new(group_name, 'GeometryNodeTree')

        output_node = next((n for n in nodegroup.nodes if n.type == 'GROUP_OUTPUT'), None)
        if not output_node:
            output_node = nodegroup.nodes.new('NodeGroupOutput')
            output_node.location = (0, 0)

        for prop_name, value in reader.items():
            if not (prop_name.startswith("controller_") or prop_name.startswith("computed_")):
                continue
            if not isinstance(value, (float, int, bool)):
                continue

            # Add socket only if absent — existing sockets (and their drivers) are untouched
            if not nodegroup.interface.items_tree.get(prop_name):
                nodegroup.interface.new_socket(
                    prop_name, in_out="OUTPUT", socket_type="NodeSocketFloat"
                )

            output_socket = output_node.inputs.get(prop_name)
            if not output_socket:
                continue

            # driver_add() returns the existing FCurve when a driver is already present.
            # NodeSocketFloat has no .animation_data — drivers are owned by the nodegroup.
            # We detect an existing driver by checking whether variables are already set up.
            try:
                fcurve = output_socket.driver_add('default_value')
            except RuntimeError:
                continue

            if fcurve.driver.variables:
                # Driver was configured in a previous session — leave it untouched
                continue

            fcurve.driver.type = 'SCRIPTED'
            driver = fcurve.driver
            var = driver.variables.new()
            var.name = 'var'
            var.type = 'SINGLE_PROP'
            var.targets[0].id_type = 'OBJECT'
            var.targets[0].id = reader
            var.targets[0].data_path = f'["{prop_name}"]'
            driver.expression = 'var'

        self.report({'INFO'}, f"Node group '{group_name}' ready with controller outputs.")
        return {'FINISHED'}
