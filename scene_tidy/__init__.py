# Scene Tidy - one-click scene cleanup for Blender
# SPDX-License-Identifier: GPL-3.0-or-later
#
# 1) Rename : Cube.001 -> GEO_Rock_01 (type prefix + base name + number)
# 2) Organize: move objects into collections by type (Geometry, Lights, ...)
# 3) Purge  : delete materials no object uses

import re

import bpy
from bpy.props import BoolProperty, EnumProperty, IntProperty, PointerProperty, StringProperty
from bpy.types import Operator, Panel, PropertyGroup

bl_info = {
    "name": "Scene Tidy",
    "author": "Jinsol",
    "version": (1, 0, 0),
    "blender": (4, 2, 0),
    "location": "3D Viewport > Sidebar (N) > Tidy",
    "description": "One-click rename, organize by type, and purge unused materials",
    "category": "Object",
}

# ---------------------------------------------------------------------------
# Rules
# ---------------------------------------------------------------------------

# object type -> (name prefix, collection name)
TYPE_RULES = {
    "MESH": ("GEO", "Geometry"),
    "CURVE": ("CRV", "Curves"),
    "SURFACE": ("CRV", "Curves"),
    "FONT": ("TXT", "Text"),
    "LIGHT": ("LGT", "Lights"),
    "LIGHT_PROBE": ("LGT", "Lights"),
    "CAMERA": ("CAM", "Cameras"),
    "EMPTY": ("EMP", "Empties"),
    "ARMATURE": ("RIG", "Rigs"),
    "LATTICE": ("RIG", "Rigs"),
    "CURVES": ("HAIR", "Hair"),
    "VOLUME": ("VOL", "Volumes"),
    "POINTCLOUD": ("PTS", "Points"),
}
OTHER_RULE = ("OBJ", "Other")

ALL_PREFIXES = sorted({r[0] for r in TYPE_RULES.values()} | {OTHER_RULE[0]}, key=len, reverse=True)

# Names Blender gives new objects, optionally with .001 style suffix
DEFAULT_NAME_RE = re.compile(
    r"^(Cube|Plane|Circle|UV ?Sphere|Sphere|Ico ?Sphere|Icosphere|Cylinder|Cone|Torus|Grid|"
    r"Monkey|Suzanne|Empty|Light|Point|Sun|Spot|Area|Camera|Bezier ?Curve|Bezier ?Circle|"
    r"Nurbs ?Curve|Nurbs ?Circle|Nurbs ?Path|Text|Armature|Lattice|Volume|Curves|"
    r"PointCloud|Surface ?\w*|Mesh|Object)(\.\d{3,})?$"
)
NUM_SUFFIX_RE = re.compile(r"(\.\d{3,}|_\d+)$")


def rule_for(obj):
    return TYPE_RULES.get(obj.type, OTHER_RULE)


def is_default_name(name):
    return bool(DEFAULT_NAME_RE.match(name))


def clean_base(name):
    """'GEO_Rock_03.001' -> 'Rock'. Strips our prefix and trailing numbers."""
    base = name
    for _ in range(3):
        base = NUM_SUFFIX_RE.sub("", base)
    for p in ALL_PREFIXES:
        if base.startswith(p + "_"):
            base = base[len(p) + 1:]
            break
    base = base.strip(" _.").replace(" ", "")
    return base or "Object"


def target_objects(context, scope):
    if scope == "SELECTED":
        return list(context.selected_objects)
    return list(context.scene.objects)


# ---------------------------------------------------------------------------
# Core actions (return counts so "Run All" can reuse them)
# ---------------------------------------------------------------------------

def do_rename(context, s):
    objs = target_objects(context, s.scope)
    if s.only_default:
        objs = [o for o in objs if is_default_name(o.name)]
    objs = [o for o in objs if o.library is None]  # linked objects can't be renamed
    if not objs:
        return 0

    # Group by final (prefix, base) so numbering is per group
    groups = {}
    for o in sorted(objs, key=lambda o: o.name):
        prefix = rule_for(o)[0] if s.use_prefix else ""
        if s.base_name.strip():
            base = s.base_name.strip().replace(" ", "")
        elif is_default_name(o.name):
            base = clean_base(o.data.name) if o.data and not is_default_name(o.data.name) else clean_base(o.name)
        else:
            base = clean_base(o.name)
        groups.setdefault((prefix, base), []).append(o)

    # Pass 1: temporary unique names, so final names never collide with each other
    for i, o in enumerate(objs):
        o.name = f"__tidy_tmp_{i}__"

    # Pass 2: final names
    count = 0
    pad = s.padding
    for (prefix, base), members in groups.items():
        n = s.start_number
        for o in members:
            stem = f"{prefix}_{base}" if prefix else base
            # skip numbers already taken by objects outside this batch
            while bpy.data.objects.get(f"{stem}_{n:0{pad}d}") is not None:
                n += 1
            o.name = f"{stem}_{n:0{pad}d}"
            if s.rename_data and o.data and o.data.users == 1 and o.data.library is None:
                o.data.name = o.name
            n += 1
            count += 1
    return count


def get_or_make_collection(scene, name):
    col = bpy.data.collections.get(name)
    if col is None or col.library is not None:
        col = bpy.data.collections.new(name)
    if col.name not in scene.collection.children.keys():
        scene.collection.children.link(col)
    return col


def remove_empty_collections(scene):
    removed = 0
    changed = True
    while changed:  # repeat so nested empty collections also go
        changed = False
        for col in list(scene.collection.children_recursive):
            if col.library is None and not col.objects and not col.children:
                bpy.data.collections.remove(col)
                removed += 1
                changed = True
    return removed


def do_organize(context, s):
    scene = context.scene
    moved = 0
    for o in target_objects(context, s.scope):
        if o.library is not None:
            continue
        col_name = rule_for(o)[1]
        # keep children with their parent (e.g. a rig and its meshes)
        if s.keep_hierarchy and o.parent is not None:
            col_name = rule_for(o.parent)[1]
        target = get_or_make_collection(scene, col_name)
        if target.objects.get(o.name) is None:
            target.objects.link(o)
        for c in list(o.users_collection):
            if c != target:
                c.objects.unlink(o)
        moved += 1
    removed = remove_empty_collections(scene) if s.remove_empty else 0
    return moved, removed


def do_purge_materials(s):
    removed = 0
    if s.clear_empty_slots:
        for o in bpy.data.objects:
            if o.library is not None or o.type not in {"MESH", "CURVE", "SURFACE", "FONT", "META"}:
                continue
            if o.data is None or o.data.library is not None:
                continue
            # drop slots that have no material assigned
            for i in reversed(range(len(o.material_slots))):
                if o.material_slots[i].material is None:
                    o.active_material_index = i
                    with bpy.context.temp_override(object=o, active_object=o):
                        try:
                            bpy.ops.object.material_slot_remove()
                        except RuntimeError:
                            pass
    for mat in list(bpy.data.materials):
        if mat.users == 0 and mat.library is None:  # fake-user materials are kept
            bpy.data.materials.remove(mat)
            removed += 1
    return removed


# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------

class SCENETIDY_Settings(PropertyGroup):
    scope: EnumProperty(
        name="Target",
        items=[
            ("SELECTED", "Selected", "Only selected objects"),
            ("ALL", "Whole Scene", "Every object in the scene"),
        ],
        default="ALL",
    )
    # rename
    base_name: StringProperty(
        name="Base Name",
        description="Leave empty to keep each object's own name (Rock.003 -> GEO_Rock_01)",
        default="",
    )
    only_default: BoolProperty(
        name="Only Default Names",
        description="Rename only objects still called Cube, Plane.001, Empty...",
        default=True,
    )
    use_prefix: BoolProperty(name="Type Prefix", description="Add GEO_, LGT_, CAM_ ...", default=True)
    padding: IntProperty(name="Digits", min=1, max=5, default=2)
    start_number: IntProperty(name="Start", min=0, default=1)
    rename_data: BoolProperty(
        name="Rename Mesh Data",
        description="Also rename the mesh/light/camera data (only if not shared)",
        default=True,
    )
    # organize
    keep_hierarchy: BoolProperty(
        name="Keep Children with Parent",
        description="Children go to their parent's collection",
        default=True,
    )
    remove_empty: BoolProperty(name="Remove Empty Collections", default=True)
    # purge
    clear_empty_slots: BoolProperty(
        name="Remove Empty Slots",
        description="Also remove material slots that have no material",
        default=False,
    )


# ---------------------------------------------------------------------------
# Operators
# ---------------------------------------------------------------------------

class SCENETIDY_OT_rename(Operator):
    bl_idname = "scene_tidy.rename"
    bl_label = "Rename"
    bl_description = "Rename objects with a type prefix and numbering"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        n = do_rename(context, context.scene.scene_tidy)
        self.report({"INFO"}, f"Renamed {n} object(s)")
        return {"FINISHED"}


class SCENETIDY_OT_organize(Operator):
    bl_idname = "scene_tidy.organize"
    bl_label = "Organize by Type"
    bl_description = "Move objects into collections by type"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        moved, removed = do_organize(context, context.scene.scene_tidy)
        self.report({"INFO"}, f"Organized {moved} object(s), removed {removed} empty collection(s)")
        return {"FINISHED"}


class SCENETIDY_OT_purge(Operator):
    bl_idname = "scene_tidy.purge_materials"
    bl_label = "Purge Unused Materials"
    bl_description = "Delete materials that no object uses (fake-user materials are kept)"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        n = do_purge_materials(context.scene.scene_tidy)
        self.report({"INFO"}, f"Removed {n} unused material(s)")
        return {"FINISHED"}


class SCENETIDY_OT_run_all(Operator):
    bl_idname = "scene_tidy.run_all"
    bl_label = "Tidy Everything"
    bl_description = "Rename, organize and purge in one step (one undo)"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        s = context.scene.scene_tidy
        r = do_rename(context, s)
        moved, cols = do_organize(context, s)
        m = do_purge_materials(s)
        self.report({"INFO"}, f"Renamed {r}, organized {moved}, removed {m} material(s)")
        return {"FINISHED"}


# ---------------------------------------------------------------------------
# UI
# ---------------------------------------------------------------------------

class SCENETIDY_PT_main(Panel):
    bl_label = "Scene Tidy"
    bl_idname = "SCENETIDY_PT_main"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Tidy"

    def draw(self, context):
        s = context.scene.scene_tidy
        layout = self.layout
        layout.prop(s, "scope", expand=True)
        row = layout.row()
        row.scale_y = 1.6
        row.operator("scene_tidy.run_all", icon="BRUSH_DATA")


class SCENETIDY_PT_rename(Panel):
    bl_label = "Rename"
    bl_parent_id = "SCENETIDY_PT_main"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Tidy"

    def draw(self, context):
        s = context.scene.scene_tidy
        col = self.layout.column()
        col.prop(s, "base_name")
        col.prop(s, "only_default")
        col.prop(s, "use_prefix")
        col.prop(s, "rename_data")
        row = col.row(align=True)
        row.prop(s, "start_number")
        row.prop(s, "padding")
        col.operator("scene_tidy.rename", icon="SORTALPHA")


class SCENETIDY_PT_organize(Panel):
    bl_label = "Organize"
    bl_parent_id = "SCENETIDY_PT_main"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Tidy"

    def draw(self, context):
        s = context.scene.scene_tidy
        col = self.layout.column()
        col.prop(s, "keep_hierarchy")
        col.prop(s, "remove_empty")
        col.operator("scene_tidy.organize", icon="OUTLINER_COLLECTION")


class SCENETIDY_PT_purge(Panel):
    bl_label = "Materials"
    bl_parent_id = "SCENETIDY_PT_main"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Tidy"

    def draw(self, context):
        s = context.scene.scene_tidy
        col = self.layout.column()
        unused = sum(1 for m in bpy.data.materials if m.users == 0)
        col.label(text=f"Unused now: {unused}", icon="MATERIAL")
        col.prop(s, "clear_empty_slots")
        col.operator("scene_tidy.purge_materials", icon="TRASH")


classes = (
    SCENETIDY_Settings,
    SCENETIDY_OT_rename,
    SCENETIDY_OT_organize,
    SCENETIDY_OT_purge,
    SCENETIDY_OT_run_all,
    SCENETIDY_PT_main,
    SCENETIDY_PT_rename,
    SCENETIDY_PT_organize,
    SCENETIDY_PT_purge,
)


def register():
    for c in classes:
        bpy.utils.register_class(c)
    bpy.types.Scene.scene_tidy = PointerProperty(type=SCENETIDY_Settings)


def unregister():
    del bpy.types.Scene.scene_tidy
    for c in reversed(classes):
        bpy.utils.unregister_class(c)


if __name__ == "__main__":
    register()
