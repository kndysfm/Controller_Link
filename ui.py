import bpy

from .ui_common import draw_category_lock_controls, draw_prop_group, get_context_data


# ── Main panel ────────────────────────────────────────────────────────────────

class CL_PT_Main(bpy.types.Panel):
    bl_label = "Controller Inputs"
    bl_idname = "CL_PT_Main"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "CL"

    def draw(self, context):
        layout = self.layout
        scene = context.scene

        # ── Connect / Disconnect ──────────────────────────────────
        # Disabled while recording to prevent accidental disconnection
        row = layout.row()
        row.scale_y = 1.5
        row.enabled = not scene.cl_record_modal_running
        if scene.cl_live_modal_running:
            row.operator(
                "wm.cl_live_controller_inputs",
                text="Unlink Controller Inputs",
                icon="UNLINKED",
            )
        else:
            row.operator(
                "wm.cl_live_controller_inputs",
                text="Link Controller Inputs",
                icon="LINKED",
            )

        if not scene.cl_live_modal_running:
            return

        # ── Record / Stop Recording ───────────────────────────────
        row = layout.row()
        row.scale_y = 1.5
        if scene.cl_record_modal_running:
            row.operator(
                "wm.cl_record_controller_inputs", text="Stop Recording", icon="PAUSE"
            )
        else:
            row.operator("wm.cl_record_controller_inputs", text="Record", icon="REC")

        layout.separator()

        delay_row = layout.row(align=True)
        delay_row.prop(scene, "cl_delayed_buttons_time", text="Delayed Buttons T (s)")

        # ── Controller name ───────────────────────────────────────
        handler, _ = get_context_data()
        if handler and handler.controller:
            layout.label(text=f"Controller: {handler.controller_name}")
        else:
            layout.label(text="No controller detected.")


# ── Sub-panels ────────────────────────────────────────────────────────────────

class CL_PT_Axes(bpy.types.Panel):
    bl_label = "Axes"
    bl_idname = "CL_PT_Axes"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "CL"
    bl_parent_id = "CL_PT_Main"

    @classmethod
    def poll(cls, context):
        return context.scene.cl_live_modal_running

    def draw(self, context):
        layout = self.layout
        handler, cl_reader = get_context_data()
        if not cl_reader:
            return

        inv_row = layout.row(align=True)
        inv_row.prop(context.scene, "cl_inverse_axis_x", text="Inverse X")
        inv_row.prop(context.scene, "cl_inverse_axis_y", text="Inverse Y")

        draw_category_lock_controls(layout, ["controller_axis_"])
        draw_prop_group(
            layout, cl_reader, handler,
            keys=sorted(k for k in cl_reader.keys() if k.startswith("controller_axis_")),
            prefix="controller_axis_",
        )


class CL_PT_IntegratedAxes(bpy.types.Panel):
    bl_label = "Integrated Axes"
    bl_idname = "CL_PT_IntegratedAxes"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "CL"
    bl_parent_id = "CL_PT_Main"
    bl_options = {'DEFAULT_CLOSED'}

    @classmethod
    def poll(cls, context):
        return context.scene.cl_live_modal_running

    def draw(self, context):
        layout = self.layout
        handler, cl_reader = get_context_data()
        if not cl_reader:
            return

        cfg_row = layout.row(align=True)
        cfg_row.prop(context.scene, "cl_integrated_axes_speed", text="Speed")
        cfg_row.prop(context.scene, "cl_integrated_axes_start_frame", text="Start Frame")

        draw_category_lock_controls(layout, ["computed_integrated_axis_"])

        draw_prop_group(
            layout,
            cl_reader,
            handler,
            keys=sorted(k for k in cl_reader.keys() if k.startswith("computed_integrated_axis_")),
            prefix="computed_integrated_axis_",
        )


class CL_PT_Buttons(bpy.types.Panel):
    bl_label = "Buttons"
    bl_idname = "CL_PT_Buttons"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "CL"
    bl_parent_id = "CL_PT_Main"
    bl_options = {'DEFAULT_CLOSED'}

    @classmethod
    def poll(cls, context):
        return context.scene.cl_live_modal_running

    def draw(self, context):
        handler, cl_reader = get_context_data()
        if not cl_reader:
            return
        draw_category_lock_controls(self.layout, ["controller_button_"])
        draw_prop_group(
            self.layout, cl_reader, handler,
            keys=sorted(k for k in cl_reader.keys() if k.startswith("controller_button_")),
            prefix="controller_button_",
        )


class CL_PT_DelayedButtons(bpy.types.Panel):
    bl_label = "Delayed Buttons"
    bl_idname = "CL_PT_DelayedButtons"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "CL"
    bl_parent_id = "CL_PT_Main"
    bl_options = {'DEFAULT_CLOSED'}

    @classmethod
    def poll(cls, context):
        return context.scene.cl_live_modal_running

    def draw(self, context):
        layout = self.layout
        handler, cl_reader = get_context_data()
        if not cl_reader:
            return

        layout.prop(context.scene, "cl_delayed_buttons_time", text="Delay T (s)")
        draw_category_lock_controls(layout, ["computed_button_delayed_"])

        draw_prop_group(
            layout,
            cl_reader,
            handler,
            keys=sorted(k for k in cl_reader.keys() if k.startswith("computed_button_delayed_")),
            prefix="computed_button_delayed_",
        )


class CL_PT_IMU(bpy.types.Panel):
    bl_label = "IMU"
    bl_idname = "CL_PT_IMU"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "CL"
    bl_parent_id = "CL_PT_Main"

    @classmethod
    def poll(cls, context):
        return context.scene.cl_live_modal_running

    def draw(self, context):
        layout = self.layout
        handler, cl_reader = get_context_data()
        if not cl_reader:
            return

        draw_category_lock_controls(layout, ["computed_rot_euler_", "computed_rot_quat_", "computed_yaw_rate_"])

        euler_keys = sorted(k for k in cl_reader.keys() if k.startswith("computed_rot_euler_"))
        quat_keys = sorted(k for k in cl_reader.keys() if k.startswith("computed_rot_quat_"))
        rate_keys = sorted(k for k in cl_reader.keys() if k.startswith("computed_yaw_rate_"))

        draw_prop_group(layout, cl_reader, handler, euler_keys, "computed_rot_euler_", "Euler (rad):")

        if euler_keys and quat_keys:
            layout.separator()
        draw_prop_group(layout, cl_reader, handler, quat_keys, "computed_rot_quat_", "Quaternion:")


class CL_PT_Sensors(bpy.types.Panel):
    bl_label = "Raw Sensors"
    bl_idname = "CL_PT_Sensors"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "CL"
    bl_parent_id = "CL_PT_IMU"
    bl_options = {'DEFAULT_CLOSED'}

    @classmethod
    def poll(cls, context):
        return context.scene.cl_live_modal_running

    def draw(self, context):
        layout = self.layout
        handler, cl_reader = get_context_data()
        if not cl_reader:
            return

        draw_category_lock_controls(layout, ["controller_accel_", "controller_gyro_"])

        accel_keys = sorted(k for k in cl_reader.keys() if k.startswith("controller_accel_"))
        gyro_keys = sorted(k for k in cl_reader.keys() if k.startswith("controller_gyro_"))

        draw_prop_group(layout, cl_reader, handler, accel_keys, "controller_accel_", "Accelerometer (m/s²):")

        if accel_keys and gyro_keys:
            layout.separator()
        draw_prop_group(layout, cl_reader, handler, gyro_keys, "controller_gyro_", "Gyroscope (rad/s):")

