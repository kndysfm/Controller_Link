import bpy
import time

from .imu_adapter import IMUOutputAdapter
from .reader import get_reader, create_reader
from .processing import (
    apply_axis_inversion,
    reset_integrated_axes,
    update_delayed_buttons,
    update_integrated_axes,
)
from .prop_writer import write_prop
from .sdl_device import (
    has_input_device,
    initialize_device,
    iter_axis_values,
    iter_button_values,
    pump_events,
    read_motion_sensors,
)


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
        self.device = initialize_device()
        self.controller = self.device.controller
        self.joystick = self.device.joystick
        self.controller_name = self.device.controller_name
        self.is_gamecontroller = self.device.is_gamecontroller
        # Live sensor values — always current regardless of mask state
        self.sensor_values = {}
        self.delayed_button_values = {}
        self.integrated_axis_values = {}
        self.last_scene_frame = None
        self.last_integrated_start_frame = None
        self.imu_adapter = IMUOutputAdapter()
        self.imu = self.imu_adapter.imu
        self.last_ts = time.perf_counter()

        self.enable_imu_debug_print = False
        self.last_debug_print_ts = 0.0
        self.has_accel = self.device.has_accel
        self.has_gyro = self.device.has_gyro

    def poll(self):
        pump_events()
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

        if not has_input_device(self.device):
            return

        for axis_name, value in iter_axis_values(self.device):
            prop_id = f"controller_axis_{axis_name}"
            value = apply_axis_inversion(axis_name, value, invert_x, invert_y)
            write_prop(cl_reader, self.sensor_values, prop_id, value)

        for button_name, pressed in iter_button_values(self.device):
            prop_id = f"controller_button_{button_name}"
            write_prop(cl_reader, self.sensor_values, prop_id, bool(pressed))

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
        accel, gyro = read_motion_sensors(self.device)
        if accel is not None:
            write_prop(cl_reader, self.sensor_values, "controller_accel_x", accel[0])
            write_prop(cl_reader, self.sensor_values, "controller_accel_y", accel[1])
            write_prop(cl_reader, self.sensor_values, "controller_accel_z", accel[2])

        if gyro is not None:
            write_prop(cl_reader, self.sensor_values, "controller_gyro_x", gyro[0])
            write_prop(cl_reader, self.sensor_values, "controller_gyro_y", gyro[1])
            write_prop(cl_reader, self.sensor_values, "controller_gyro_z", gyro[2])

        self.imu_adapter.enable_debug_print = self.enable_imu_debug_print
        self.imu_adapter.last_debug_print_ts = self.last_debug_print_ts
        self.imu_adapter.process(
            now,
            dt,
            accel,
            gyro,
            lambda prop_id, value: write_prop(cl_reader, self.sensor_values, prop_id, value),
        )
        self.last_debug_print_ts = self.imu_adapter.last_debug_print_ts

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
