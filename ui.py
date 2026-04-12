import bpy

from . import main


def _fmt_sensor(value) -> str:
    """Format a raw sensor value for display as a label."""
    if value is None:
        return "—"
    if isinstance(value, bool):
        return "●" if value else "○"
    try:
        return f"{float(value):+.3f}"
    except (TypeError, ValueError):
        return str(value)


def _draw_prop_group(layout, cl_reader, handler, keys, prefix, section_label):
    """Draw one section (Axes / Buttons / Accelerometer / Gyroscope).

    Each row:
      [Mask toggle]  Name  │  Sensor (label)  │  Driver (prop, RNA-accessible)

    - Mask   : checkbox in cl_reader["mask_<prop>"]
    - Sensor : live value from handler.sensor_values — always current, label only
    - Driver : cl_reader[prop] as emboss=False prop widget → right-click RNA works
    """
    if not keys:
        return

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

        # Sensor: Python dict value — label only (no RNA)
        val_split.label(text=_fmt_sensor(sensor_val))

        # Driver: cl_reader custom property — emboss=False keeps RNA right-click
        if prop_name in cl_reader:
            val_split.prop(cl_reader, f'["{prop_name}"]', text="", emboss=False)
        else:
            val_split.label(text="—")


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
        row = layout.row()
        row.scale_y = 1.5
        if scene.cl_live_modal_running:
            row.operator("wm.cl_live_controller_inputs", text="Stop", icon="PAUSE")
        else:
            row.operator(
                "wm.cl_live_controller_inputs",
                text="Get Controller Inputs",
                icon="PLAY",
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

        # ── Controller name ───────────────────────────────────────
        handler = getattr(
            main.CL_OT_LiveControllerInputs, "sdl2_controller_handler", None
        )
        if handler and handler.controller:
            layout.label(text=f"Controller: {handler.controller_name}")
        else:
            layout.label(text="No controller detected.")

        cl_reader = main.get_reader()
        if not cl_reader:
            layout.label(text="No reader object found.")
            return

        layout.separator()

        # ── Axes ──────────────────────────────────────────────────
        _draw_prop_group(
            layout,
            cl_reader,
            handler,
            keys=sorted(
                k for k in cl_reader.keys() if k.startswith("controller_axis_")
            ),
            prefix="controller_axis_",
            section_label="Axes:",
        )

        layout.separator()

        # ── Buttons ───────────────────────────────────────────────
        _draw_prop_group(
            layout,
            cl_reader,
            handler,
            keys=sorted(
                k for k in cl_reader.keys() if k.startswith("controller_button_")
            ),
            prefix="controller_button_",
            section_label="Buttons:",
        )

        # ── Accelerometer (m/s²) ──────────────────────────────────
        accel_keys = sorted(
            k for k in cl_reader.keys() if k.startswith("controller_accel_")
        )
        if accel_keys:
            layout.separator()
            _draw_prop_group(
                layout,
                cl_reader,
                handler,
                keys=accel_keys,
                prefix="controller_accel_",
                section_label="Accelerometer (m/s²):",
            )

        # ── Gyroscope (rad/s) ─────────────────────────────────────
        gyro_keys = sorted(
            k for k in cl_reader.keys() if k.startswith("controller_gyro_")
        )
        if gyro_keys:
            layout.separator()
            _draw_prop_group(
                layout,
                cl_reader,
                handler,
                keys=gyro_keys,
                prefix="controller_gyro_",
                section_label="Gyroscope (rad/s):",
            )
