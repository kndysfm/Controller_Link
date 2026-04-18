"""Custom property write policy.

Responsibility:
- Store live sensor values in memory every tick.
- Guard writes to Blender custom properties based on playback/record state.
- Apply mask initialization and mask-aware value updates.
"""

import bpy


def write_prop(cl_reader, sensor_values, prop_id, value):
    """Store live value and update driver property if it is writable now."""
    sensor_values[prop_id] = value

    # While timeline playback is running, do not push sensor values into
    # animated custom props unless recording is explicitly active.
    scene = bpy.context.scene
    is_recording = bool(getattr(scene, "cl_record_modal_running", False)) if scene else False
    screen = bpy.context.screen
    is_playing = bool(screen and screen.is_animation_playing)
    if is_playing and not is_recording:
        return

    mask_key = "mask_" + prop_id
    # Initialize mask property on first encounter
    if mask_key not in cl_reader:
        cl_reader[mask_key] = False

    if not cl_reader.get(mask_key, False):
        cl_reader[prop_id] = value
