"""Addon class registry.

Responsibility:
- Collect all operator and panel classes in one ordered tuple.
- Provide a single source of truth for register/unregister order.
"""

from . import main
from . import mask_ops
from . import ui

CLASSES = (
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
