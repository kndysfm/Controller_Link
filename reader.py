"""Reader object access helpers.

Responsibility:
- Provide a single place to fetch or create the CL_reader object.
- Keep reader naming and creation policy consistent across modules.
"""

import bpy


def get_reader():
    return bpy.data.objects.get("CL_reader")


def create_reader():
    cl_reader = get_reader()
    if cl_reader is None:
        cl_reader = bpy.data.objects.new("CL_reader", None)
        cl_reader.use_fake_user = True
    return cl_reader
