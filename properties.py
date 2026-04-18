"""Scene property registration layer.

Responsibility:
- Define and register all addon Scene properties.
- Remove registered properties during addon teardown.
"""

import bpy


def register_scene_properties():
    bpy.types.Scene.cl_record_modal_running = bpy.props.BoolProperty(default=False)
    bpy.types.Scene.cl_live_modal_running = bpy.props.BoolProperty(default=False)
    bpy.types.Scene.cl_delayed_buttons_time = bpy.props.FloatProperty(
        name="Delayed Buttons Time",
        description="Time in seconds for button value to reach target 0..1",
        default=0.2,
        min=0.0,
        soft_max=2.0,
    )
    bpy.types.Scene.cl_inverse_axis_x = bpy.props.BoolProperty(
        name="Inverse X",
        description="Invert controller stick X axes",
        default=False,
    )
    bpy.types.Scene.cl_inverse_axis_y = bpy.props.BoolProperty(
        name="Inverse Y",
        description="Invert controller stick Y axes",
        default=False,
    )
    bpy.types.Scene.cl_integrated_axes_speed = bpy.props.FloatProperty(
        name="Integrated Axes Speed",
        description="Multiplier used when integrating axis values",
        default=1.0,
    )
    bpy.types.Scene.cl_integrated_axes_start_frame = bpy.props.IntProperty(
        name="Integrated Axes Start Frame",
        description="Frame on which integrated axis values are reset",
        default=1,
    )


def unregister_scene_properties():
    if hasattr(bpy.types.Scene, "cl_integrated_axes_start_frame"):
        del bpy.types.Scene.cl_integrated_axes_start_frame
    if hasattr(bpy.types.Scene, "cl_integrated_axes_speed"):
        del bpy.types.Scene.cl_integrated_axes_speed
    if hasattr(bpy.types.Scene, "cl_inverse_axis_y"):
        del bpy.types.Scene.cl_inverse_axis_y
    if hasattr(bpy.types.Scene, "cl_inverse_axis_x"):
        del bpy.types.Scene.cl_inverse_axis_x
    if hasattr(bpy.types.Scene, "cl_delayed_buttons_time"):
        del bpy.types.Scene.cl_delayed_buttons_time
    if hasattr(bpy.types.Scene, "cl_live_modal_running"):
        del bpy.types.Scene.cl_live_modal_running
    if hasattr(bpy.types.Scene, "cl_record_modal_running"):
        del bpy.types.Scene.cl_record_modal_running
