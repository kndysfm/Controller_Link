"""Shared UI drawing helpers.

Responsibility:
- Provide reusable drawing helpers for panel rows and category controls.
- Resolve runtime context data used by multiple UI panels.
- Keep panel classes focused on layout composition.
"""

from . import main


def fmt_sensor(value) -> str:
    """Format a float sensor value for display as a label."""
    if value is None:
        return "—"
    try:
        return f"{float(value):+.3f}"
    except (TypeError, ValueError):
        return str(value)


def draw_prop_group(layout, cl_reader, handler, keys, prefix, section_label=""):
    """Draw one section (Axes / Buttons / IMU)."""
    if not keys:
        return

    is_boolean = prefix == "controller_button_"

    if section_label:
        layout.label(text=section_label)

    header = layout.row(align=True)
    header.enabled = False
    header.label(text="", icon="BLANK1")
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

        icon = "DECORATE_LOCKED" if is_masked else "DECORATE_UNLOCKED"
        if mask_key in cl_reader:
            row.prop(cl_reader, f'["{mask_key}"]', text="", icon=icon, emboss=False)
        else:
            row.label(text="", icon=icon)

        split = row.split(factor=0.40)
        name_sub = split.row()
        name_sub.enabled = not is_masked
        display = prop_name.replace(prefix, "").upper()
        name_sub.label(text=display)

        val_split = split.split(factor=0.50)
        val_split.enabled = not is_masked

        if is_boolean:
            if sensor_val is not None:
                sensor_icon = "CHECKBOX_HLT" if sensor_val else "CHECKBOX_DEHLT"
                val_split.label(text="", icon=sensor_icon)
            else:
                val_split.label(text="—")

            if prop_name in cl_reader:
                driver_icon = "CHECKBOX_HLT" if cl_reader[prop_name] else "CHECKBOX_DEHLT"
                val_split.prop(cl_reader, f'["{prop_name}"]', text="", icon=driver_icon, emboss=False)
            else:
                val_split.label(text="—")
        else:
            val_split.label(text=fmt_sensor(sensor_val))

            if prop_name in cl_reader:
                val_split.prop(cl_reader, f'["{prop_name}"]', text="", emboss=False)
            else:
                val_split.label(text="—")


def get_context_data():
    handler = getattr(main.CL_OT_LiveControllerInputs, "sdl2_controller_handler", None)
    cl_reader = main.get_reader()
    return handler, cl_reader


def draw_category_lock_controls(layout, prefixes):
    row = layout.row(align=True)
    op_lock = row.operator("wm.cl_set_category_mask", text="Lock All", icon="LOCKED")
    op_lock.prefixes = ";".join(prefixes)
    op_lock.lock = True

    op_unlock = row.operator("wm.cl_set_category_mask", text="Unlock All", icon="UNLOCKED")
    op_unlock.prefixes = ";".join(prefixes)
    op_unlock.lock = False
