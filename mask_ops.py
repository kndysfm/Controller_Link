"""Category mask operators.

Responsibility:
- Implement lock/unlock operations for groups of custom properties.
- Encapsulate mask_* write rules used by UI category controls.
"""

import bpy

from .reader import get_reader


class CL_OT_SetCategoryMask(bpy.types.Operator):
    """Lock or unlock all properties in one UI category via mask_ custom properties"""
    bl_idname = "wm.cl_set_category_mask"
    bl_label = "Set Category Lock"

    __annotations__ = {
        "prefixes": bpy.props.StringProperty(
            name="Prefixes",
            description="Semicolon-separated property prefixes to include",
            default="",
        ),
        "lock": bpy.props.BoolProperty(
            name="Lock",
            description="True to lock (mask), False to unlock",
            default=True,
        ),
    }

    def execute(self, context):
        reader = get_reader()
        if not reader:
            self.report({'WARNING'}, "Reader object not found.")
            return {'CANCELLED'}

        prefixes = [p.strip() for p in self.prefixes.split(";") if p.strip()]
        if not prefixes:
            self.report({'WARNING'}, "No category prefixes specified.")
            return {'CANCELLED'}

        changed = 0
        keys = list(reader.keys())
        for prop_name in keys:
            if not any(prop_name.startswith(prefix) for prefix in prefixes):
                continue

            value = reader.get(prop_name)
            if not isinstance(value, (float, int, bool)):
                continue

            mask_key = "mask_" + prop_name
            reader[mask_key] = bool(self.lock)
            changed += 1

        self.report(
            {'INFO'},
            f"{'Locked' if self.lock else 'Unlocked'} {changed} properties.",
        )
        return {'FINISHED'}
