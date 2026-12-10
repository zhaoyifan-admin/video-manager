"""D07/D08 空间域：空间主数据树、教室分布检索、楼层平面图。

空间是全系统的强依赖底座 —— 排课、资产、门禁、报修、住宿、一张图
都引用这里的空间，因此本模块的树形接口是其他域的公共依赖。
"""
from __future__ import annotations

from flask import Blueprint, request

from ..auth import require_login
from ..core.security import require_perm
from ..core.responses import fail, ok
from ..core.tenant import tenant_clause
from ..db import query

bp = Blueprint("domain_space", __name__)


@bp.get("/spc/tree")
@require_login  # 豁免读权限：全系统公共底座（排课/资产/门禁/报修/住宿均依赖，见模块 docstring）
def space_tree():
    """空间树：校区 → 楼栋 → 楼层 → 房间。

    返回嵌套结构，前端 el-tree 直接消费。
    """
    where, params = tenant_clause()

    campuses = query(
        f"SELECT id, campus_name, campus_code, campus_type, sort_no "
        f"FROM sys_campus WHERE {where} ORDER BY sort_no, id", params)
    buildings = query(
        f"SELECT id, campus_id_ref, building_name, building_code, building_type, floor_count "
        f"FROM spc_building WHERE {where} ORDER BY sort_no, id", params)
    floors = query(
        f"SELECT id, building_id, floor_no, floor_name, space_count "
        f"FROM spc_floor WHERE {where} ORDER BY floor_no DESC", params)
    spaces = query(
        f"SELECT id, building_id, floor_id, space_code, space_name, space_type, capacity, "
        f"campus_id_ref, teaching_stage, is_seatable, is_bookable, status "
        f"FROM spc_space WHERE {where} ORDER BY space_code", params)

    floor_by_building: dict[int, list] = {}
    for floor in floors:
        floor_by_building.setdefault(int(floor["building_id"]), []).append(floor)

    space_by_floor: dict[int, list] = {}
    for space in spaces:
        space_by_floor.setdefault(int(space["floor_id"]), []).append(space)

    building_by_campus: dict[int, list] = {}
    for building in buildings:
        building_by_campus.setdefault(int(building["campus_id_ref"]), []).append(building)

    tree = []
    for campus in campuses:
        campus_node = {
            "id": f"campus-{campus['id']}",
            "label": campus["campus_name"],
            "type": "campus",
            "rawId": campus["id"],
            "code": campus["campus_code"],
            "children": [],
        }
        for building in building_by_campus.get(int(campus["id"]), []):
            building_node = {
                "id": f"building-{building['id']}",
                "label": building["building_name"],
                "type": "building",
                "rawId": building["id"],
                "code": building["building_code"],
                "children": [],
            }
            for floor in floor_by_building.get(int(building["id"]), []):
                floor_node = {
                    "id": f"floor-{floor['id']}",
                    "label": floor["floor_name"] or f"{floor['floor_no']}层",
                    "type": "floor",
                    "rawId": floor["id"],
                    "floorNo": floor["floor_no"],
                    "children": [],
                }
                for space in space_by_floor.get(int(floor["id"]), []):
                    floor_node["children"].append({
                        "id": f"space-{space['id']}",
                        "label": space["space_name"],
                        "type": "space",
                        "rawId": space["id"],
                        "code": space["space_code"],
                        "spaceType": space["space_type"],
                        "capacity": space["capacity"],
                    })
                building_node["children"].append(floor_node)
            campus_node["children"].append(building_node)
        tree.append(campus_node)
    return ok(tree)


@bp.get("/spc/distribution")
@require_login
@require_perm("school:spc:space:list")
def distribution():
    """教室分布检索：按楼栋 / 楼层 / 类型 / 容量筛选可排课空间。"""
    where, params = tenant_clause("s")
    conditions = [where]
    args = list(params)

    building_id = request.args.get("buildingId")
    if building_id:
        conditions.append("AND s.building_id = %s")
        args.append(int(building_id))
    floor_id = request.args.get("floorId")
    if floor_id:
        conditions.append("AND s.floor_id = %s")
        args.append(int(floor_id))
    space_type = request.args.get("spaceType")
    if space_type:
        conditions.append("AND s.space_type = %s")
        args.append(space_type)
    min_capacity = request.args.get("minCapacity")
    if min_capacity:
        conditions.append("AND s.capacity >= %s")
        args.append(int(min_capacity))
    keyword = (request.args.get("keyword") or "").strip()
    if keyword:
        conditions.append("AND (s.space_name LIKE %s OR s.space_code LIKE %s)")
        args.extend([f"%{keyword}%", f"%{keyword}%"])
    stage = request.args.get("stage")
    if stage:
        conditions.append("AND (s.teaching_stage = '' OR s.teaching_stage LIKE %s)")
        args.append(f"%{stage}%")
    if request.args.get("seatable") == "1":
        conditions.append("AND s.is_seatable = 1")

    rows = query(
        f"SELECT s.id, s.space_code, s.space_name, s.space_type, s.capacity, s.area, "
        f"s.teaching_stage, s.is_seatable, s.is_bookable, s.status, "
        f"b.building_name, f.floor_name, f.floor_no "
        f"FROM spc_space s "
        f"LEFT JOIN spc_building b ON b.id = s.building_id "
        f"LEFT JOIN spc_floor f ON f.id = s.floor_id "
        f"WHERE {' '.join(conditions)} ORDER BY b.sort_no, f.floor_no DESC, s.space_code",
        args)
    return ok(rows)


@bp.get("/spc/flatrooms")
@require_login  # 豁免读权限：下拉选择器公共底座
def flat_rooms():
    """扁平房间列表：供下拉选择器使用。"""
    where, params = tenant_clause("s")
    keyword = (request.args.get("keyword") or "").strip()
    conditions = [where]
    args = list(params)
    if keyword:
        conditions.append("AND (s.space_name LIKE %s OR s.space_code LIKE %s)")
        args.extend([f"%{keyword}%", f"%{keyword}%"])
    space_type = request.args.get("spaceType")
    if space_type:
        conditions.append("AND space_type = %s")
        args.append(space_type)
    limit = min(500, int(request.args.get("limit") or 200))
    rows = query(
        f"SELECT s.id, s.space_code, s.space_name, s.space_type, s.capacity, "
        f"b.building_name, f.floor_name "
        f"FROM spc_space s "
        f"LEFT JOIN spc_building b ON b.id = s.building_id "
        f"LEFT JOIN spc_floor f ON f.id = s.floor_id "
        f"WHERE {' '.join(conditions)} ORDER BY s.space_code LIMIT %s",
        args + [limit])
    return ok(rows)


@bp.get("/spc/floorplan")
@require_login
@require_perm("school:spc:space:list")
def floorplan():
    """楼层平面图：返回该楼栋该层的平面图与房间标注点。"""
    building_id = int(request.args.get("buildingId") or 0)
    floor_no = int(request.args.get("floorNo") or 0)
    if not building_id:
        return fail("缺少楼栋参数")
    where, params = tenant_clause()
    plan = query(
        f"SELECT id, plan_name, plan_url, svg_content, width, height, version_no "
        f"FROM spc_floor_plan WHERE {where} AND building_id = %s AND floor_no = %s",
        params + [building_id, floor_no], one=True)
    rooms = query(
        f"SELECT id, space_code, space_name, space_type, capacity "
        f"FROM spc_space WHERE {where} AND building_id = %s AND status = 1",
        params + [building_id])
    return ok({"plan": plan, "rooms": rooms})


@bp.get("/spc/usage")
@require_login
@require_perm("school:spc:space:list")
def usage():
    """空间占用统计：按空间类型汇总数量与总容量，用于总览看板。"""
    where, params = tenant_clause()
    rows = query(
        f"SELECT space_type, COUNT(*) AS cnt, SUM(capacity) AS capacity "
        f"FROM spc_space WHERE {where} GROUP BY space_type ORDER BY cnt DESC", params)
    return ok(rows)
