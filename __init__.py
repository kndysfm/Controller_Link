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
from . import ui

classes = (
    main.CL_OT_LiveControllerInputs,
    main.CL_OT_RecordControllerInputs,
    main.CL_OT_SetCategoryMask,
    main.CL_OT_CreateNodegroup,
    ui.CL_PT_Main,
    ui.CL_PT_Axes,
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

def unregister():
    if hasattr(bpy.types.Scene, "cl_delayed_buttons_time"):
        del bpy.types.Scene.cl_delayed_buttons_time
    if hasattr(bpy.types.Scene, "cl_live_modal_running"):
        del bpy.types.Scene.cl_live_modal_running
    if hasattr(bpy.types.Scene, "cl_record_modal_running"):
        del bpy.types.Scene.cl_record_modal_running

    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
