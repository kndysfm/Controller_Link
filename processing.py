"""Controller value processing helpers.

Responsibility:
- Apply axis inversion rules.
- Update delayed button outputs.
- Update and reset integrated axis outputs.
"""

def apply_axis_inversion(axis_name, value, invert_x, invert_y):
    lowered = str(axis_name).lower()
    if invert_x and lowered.endswith("x"):
        return -value
    if invert_y and lowered.endswith("y"):
        return -value
    return value


def reset_integrated_axes(cl_reader, integrated_axis_values, write_prop):
    integrated_axis_values.clear()
    for key in list(cl_reader.keys()):
        if key.startswith("computed_integrated_axis_"):
            write_prop(cl_reader, key, 0.0)


def update_integrated_axes(cl_reader, sensor_values, integrated_axis_values, dt, speed, write_prop):
    axis_keys = sorted(
        key for key in sensor_values.keys()
        if key.startswith("controller_axis_")
    )

    for axis_key in axis_keys:
        axis_value = float(sensor_values.get(axis_key, 0.0))
        current = integrated_axis_values.get(axis_key, 0.0)
        current += axis_value * speed * dt
        integrated_axis_values[axis_key] = current

        integrated_prop = axis_key.replace("controller_axis_", "computed_integrated_axis_", 1)
        write_prop(cl_reader, integrated_prop, current)


def update_delayed_buttons(cl_reader, sensor_values, delayed_button_values, dt, delay_seconds, write_prop):
    if delay_seconds <= 0.0:
        step = 1.0
    else:
        step = min(1.0, dt / delay_seconds)

    button_keys = sorted(
        key for key in sensor_values.keys()
        if key.startswith("controller_button_")
    )

    for button_key in button_keys:
        pressed = bool(sensor_values.get(button_key, False))
        target = 1.0 if pressed else 0.0
        current = delayed_button_values.get(button_key, target)

        if target > current:
            current = min(target, current + step)
        elif target < current:
            current = max(target, current - step)

        delayed_button_values[button_key] = current
        delayed_prop = button_key.replace("controller_button_", "computed_button_delayed_", 1)
        write_prop(cl_reader, delayed_prop, current)
