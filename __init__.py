# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation; either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful, but
# WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTIBILITY or FITNESS FOR A PARTICULAR PURPOSE. See the GNU
# General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program. If not, see <http://www.gnu.org/licenses/>.

import bpy
from . import main
from . import mask_ops
from . import ui

classes = (
    main.CL_OT_LiveControllerInputs,
    main.CL_OT_RecordControllerInputs,
    mask_ops.CL_OT_SetCategoryMask,
    main.CL_OT_CreateNodegroup,
    ui.CL_PT_Main,
    ui.CL_PT_Axes,
    ui.CL_PT_IntegratedAxes,
    ui.CL_PT_Buttons,
    ui.CL_PT_DelayedButtons,
    ui.CL_PT_IMU,
    ui.CL_PT_Sensors,
)

def register():
    for cls in classes:
        bpy.utils.register_class(cls)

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

def unregister():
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

    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
