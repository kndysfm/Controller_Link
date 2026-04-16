import bpy

from . import main


def _fmt_sensor(value) -> str:
    """Format a float sensor value for display as a label."""
    if value is None:
        return "—"
    try:
        return f"{float(value):+.3f}"
    except (TypeError, ValueError):
        return str(value)


def _draw_prop_group(layout, cl_reader, handler, keys, prefix, section_label=""):
    """Draw one section (Axes / Buttons / IMU).

    Each row:
      [Mask toggle]  Name  │  Sensor (label)  │  Driver (prop or label)

    - Mask   : checkbox in cl_reader["mask_<prop>"]
    - Sensor : live value from handler.sensor_values — always current, label only
    - Driver : cl_reader[prop]
                 float props → emboss=False prop widget (RNA right-click works)
                 bool props  → emboss=False prop widget (checkbox icon, RNA right-click works)
    Both Sensor and Driver columns for button props use CHECKBOX_HLT/DEHLT icons.
    """
    if not keys:
        return

    is_boolean = prefix == "controller_button_"

    if section_label:
        layout.label(text=section_label)

    # Column header row
    header = layout.row(align=True)
    header.enabled = False
    header.label(text="", icon="BLANK1")  # mask column placeholder
    split = header.split(factor=0.40)
    split.label(text="Name")
    right = split.split(factor=0.50)
    right.label(text="Sensor")
    right.label(text="Driver")

    for prop_name in keys:
        mask_key = "mask_" + prop_name
        is_masked = bool(cl_reader.get(mask_key, False))

        sensor_val = handler.sensor_values.get(prop_name) if handler else None

        row = layout.row(align=True)

        # ── Mask toggle ──────────────────────────────────────────
        icon = "DECORATE_LOCKED" if is_masked else "DECORATE_UNLOCKED"
        if mask_key in cl_reader:
            row.prop(cl_reader, f'["{mask_key}"]', text="", icon=icon, emboss=False)
        else:
            row.label(text="", icon=icon)

        # ── Name (greyed when masked) ─────────────────────────────
        split = row.split(factor=0.40)
        name_sub = split.row()
        name_sub.enabled = not is_masked
        display = prop_name.replace(prefix, "").upper()
        name_sub.label(text=display)

        # ── Sensor | Driver ───────────────────────────────────────
        val_split = split.split(factor=0.50)
        val_split.enabled = not is_masked

        if is_boolean:
            # Sensor: icon-only label (no RNA possible for Python dict values)
            if sensor_val is not None:
                sensor_icon = "CHECKBOX_HLT" if sensor_val else "CHECKBOX_DEHLT"
                val_split.label(text="", icon=sensor_icon)
            else:
                val_split.label(text="—")

            # Driver: emboss=False prop — boolean custom prop renders as checkbox
            # icon; right-click RNA access is preserved
            if prop_name in cl_reader:
                driver_icon = "CHECKBOX_HLT" if cl_reader[prop_name] else "CHECKBOX_DEHLT"
                val_split.prop(cl_reader, f'["{prop_name}"]', text="", icon=driver_icon, emboss=False)
            else:
                val_split.label(text="—")
        else:
            # Sensor: formatted number label (no RNA)
            val_split.label(text=_fmt_sensor(sensor_val))

            # Driver: emboss=False prop — shows value, right-click RNA works
            if prop_name in cl_reader:
                val_split.prop(cl_reader, f'["{prop_name}"]', text="", emboss=False)
            else:
                val_split.label(text="—")


def _get_context_data(context):
    handler = getattr(main.CL_OT_LiveControllerInputs, "sdl2_controller_handler", None)
    cl_reader = main.get_reader()
    return handler, cl_reader


def _draw_category_lock_controls(layout, prefixes):
    row = layout.row(align=True)
    op_lock = row.operator("wm.cl_set_category_mask", text="Lock All", icon="LOCKED")
    op_lock.prefixes = ";".join(prefixes)
    op_lock.lock = True

    op_unlock = row.operator("wm.cl_set_category_mask", text="Unlock All", icon="UNLOCKED")
    op_unlock.prefixes = ";".join(prefixes)
    op_unlock.lock = False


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
        handler, _ = _get_context_data(context)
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
        handler, cl_reader = _get_context_data(context)
        if not cl_reader:
            return

        inv_row = layout.row(align=True)
        inv_row.prop(context.scene, "cl_inverse_axis_x", text="Inverse X")
        inv_row.prop(context.scene, "cl_inverse_axis_y", text="Inverse Y")

        _draw_category_lock_controls(layout, ["controller_axis_"])
        _draw_prop_group(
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
        handler, cl_reader = _get_context_data(context)
        if not cl_reader:
            return

        cfg_row = layout.row(align=True)
        cfg_row.prop(context.scene, "cl_integrated_axes_speed", text="Speed")
        cfg_row.prop(context.scene, "cl_integrated_axes_start_frame", text="Start Frame")

        _draw_category_lock_controls(layout, ["computed_integrated_axis_"])

        _draw_prop_group(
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
        handler, cl_reader = _get_context_data(context)
        if not cl_reader:
            return
        _draw_category_lock_controls(self.layout, ["controller_button_"])
        _draw_prop_group(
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
        handler, cl_reader = _get_context_data(context)
        if not cl_reader:
            return

        layout.prop(context.scene, "cl_delayed_buttons_time", text="Delay T (s)")
        _draw_category_lock_controls(layout, ["computed_button_delayed_"])

        _draw_prop_group(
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
        handler, cl_reader = _get_context_data(context)
        if not cl_reader:
            return

        _draw_category_lock_controls(layout, ["computed_rot_euler_", "computed_rot_quat_", "computed_yaw_rate_"])

        euler_keys = sorted(k for k in cl_reader.keys() if k.startswith("computed_rot_euler_"))
        quat_keys = sorted(k for k in cl_reader.keys() if k.startswith("computed_rot_quat_"))
        rate_keys = sorted(k for k in cl_reader.keys() if k.startswith("computed_yaw_rate_"))

        _draw_prop_group(layout, cl_reader, handler, euler_keys, "computed_rot_euler_", "Euler (rad):")

        if euler_keys and quat_keys:
            layout.separator()
        _draw_prop_group(layout, cl_reader, handler, quat_keys, "computed_rot_quat_", "Quaternion:")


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
        handler, cl_reader = _get_context_data(context)
        if not cl_reader:
            return

        _draw_category_lock_controls(layout, ["controller_accel_", "controller_gyro_"])

        accel_keys = sorted(k for k in cl_reader.keys() if k.startswith("controller_accel_"))
        gyro_keys = sorted(k for k in cl_reader.keys() if k.startswith("controller_gyro_"))

        _draw_prop_group(layout, cl_reader, handler, accel_keys, "controller_accel_", "Accelerometer (m/s²):")

        if accel_keys and gyro_keys:
            layout.separator()
        _draw_prop_group(layout, cl_reader, handler, gyro_keys, "controller_gyro_", "Gyroscope (rad/s):")

