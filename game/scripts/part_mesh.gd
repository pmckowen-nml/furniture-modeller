extends RefCounted
## Generates the mesh of a part from its export record: box (bevelled), mitred, tube. Centred on the origin.
## Nothing here knows a furniture rule; sizes, shape and mitre angles all come from the export.
##
## The mesh has up to three surfaces, named by `kinds(mesh)`:
##   "face"  long-grain faces (and everything, for parts with no grain)
##   "end"   end grain of lumber
##   "edge"  the four narrow sides of a sheet, where the plies show
## UVs are in tile units: metres along the grain (U) and across it (V), divided by the look's tile size, so
## a texture with a known real size is drawn at real size. `look` comes from looks.gd.

const Units = preload("res://scripts/units.gd")

const KINDS: Array[String] = ["face", "end", "edge"]
const EDGE_TILE := 0.25  # metres of sheet edge per repeat of the ply texture, along the edge


static func build(part: Dictionary, look: Dictionary = {}) -> ArrayMesh:
	var size: Vector3 = Units.size(part["size_mm"])
	var shape: Dictionary = part["shape"]
	var kind: String = str(shape["kind"])
	var ctx: Dictionary = _context(part, size, look)
	var mesh: ArrayMesh
	if kind == "tube":
		ctx["grain"] = Units.world_axis(str(shape["axis"]))
		mesh = _tube(size, int(ctx["grain"]), float(shape["wall_mm"]) * Units.MM, ctx)
	elif kind == "mitred":
		var mitre: Dictionary = shape["mitre_deg"]
		ctx["grain"] = _longest(size)
		mesh = _prism(size, int(ctx["grain"]), float(mitre["a"]), float(mitre["b"]), ctx)
	else:
		mesh = _bevel_box(size, ctx)
	return mesh


## Surface kinds of a mesh built here, in surface order.
static func kinds(mesh: ArrayMesh) -> Array:
	var out: Array = []
	for i in mesh.get_surface_count():
		out.append(mesh.surface_get_name(i))
	return out


static func _context(part: Dictionary, size: Vector3, look: Dictionary) -> Dictionary:
	var cls: String = str(part.get("class", ""))
	var order: Array = [0, 1, 2]
	order.sort_custom(func(a, b): return size[a] > size[b])
	var grain: int = int(order[0])
	if cls == "sheet" and str(part.get("grain", "l")) == "w":
		grain = int(order[1])
	var tile: float = float(look.get("tile_mm", 1000.0)) * Units.MM
	var seed_value: int = str(part.get("id", "")).hash()
	return {
		"class": cls,
		"grain": grain,
		"thin": int(order[2]),
		"tile": tile,
		"end_tile": tile * float(look.get("end_scale", 0.25)),
		"swap": str(look.get("grain", "u")) == "v",
		"bevel": float(look.get("bevel_mm", 0.0)) * Units.MM,
		"has_end": bool(look.get("end_grain", false)),
		"has_edge": bool(look.get("ply_edge", false)),
		# Each part starts somewhere else in the texture, so two boards never show the same figure.
		"offset": Vector2(float(seed_value % 997) / 997.0, float((seed_value / 997) % 991) / 991.0),
		"thickness": size[int(order[2])],
	}


static func _longest(size: Vector3) -> int:
	var best: int = 0
	for k in range(1, 3):
		if size[k] > size[best]:
			best = k
	return best


## Which surface a face with this normal axis belongs to.
static func _kind_of(axis: int, ctx: Dictionary) -> String:
	if ctx["has_edge"] and axis != int(ctx["thin"]):
		return "edge"
	if ctx["has_end"] and axis == int(ctx["grain"]):
		return "end"
	return "face"


## UV of point p on a surface whose face normal runs along `axis`.
static func _uv(p: Vector3, axis: int, kind: String, ctx: Dictionary) -> Vector2:
	var grain: int = int(ctx["grain"])
	var uv: Vector2
	if kind == "edge":
		var thin: int = int(ctx["thin"])
		var along: int = 3 - axis - thin
		return Vector2(p[along] / EDGE_TILE + ctx["offset"].x, p[thin] / float(ctx["thickness"]) + 0.5)
	if kind == "end" or axis == grain:
		var t: float = float(ctx["end_tile"]) if kind == "end" else float(ctx["tile"])
		uv = Vector2(p[(axis + 1) % 3], p[(axis + 2) % 3]) / t
	else:
		uv = Vector2(p[grain], p[3 - axis - grain]) / float(ctx["tile"])
	uv += ctx["offset"]
	return Vector2(uv.y, uv.x) if ctx["swap"] else uv


## Point with `a` along the axis and (u, v) across it.
static func _p(axis: int, a: float, u: float, v: float) -> Vector3:
	var out := Vector3.ZERO
	out[axis] = a
	out[(axis + 1) % 3] = u
	out[(axis + 2) % 3] = v
	return out


static func _tools() -> Dictionary:
	var tools: Dictionary = {}
	for k in KINDS:
		var st := SurfaceTool.new()
		st.begin(Mesh.PRIMITIVE_TRIANGLES)
		tools[k] = {"st": st, "n": 0}
	return tools


static func _commit(tools: Dictionary) -> ArrayMesh:
	var mesh := ArrayMesh.new()
	for k in KINDS:
		if int(tools[k]["n"]) == 0:
			continue
		var st: SurfaceTool = tools[k]["st"]
		st.generate_tangents()
		st.commit(mesh)
		mesh.surface_set_name(mesh.get_surface_count() - 1, k)
	return mesh


## A flat polygon (3 or 4 points) lit towards `normal`. Godot's front face is clockwise.
## `uv_axis` is the face normal axis the UVs are projected along.
static func _poly(tools: Dictionary, pts: Array, normal: Vector3, uv_axis: int, kind: String, ctx: Dictionary) -> void:
	var p: Array = pts.duplicate()
	if (p[1] - p[0]).cross(p[2] - p[0]).dot(normal) > 0.0:
		p.reverse()
	var st: SurfaceTool = tools[kind]["st"]
	var order: Array = [0, 1, 2] if p.size() == 3 else [0, 1, 2, 0, 2, 3]
	for idx in order:
		st.set_normal(normal)
		st.set_uv(_uv(p[idx], uv_axis, kind, ctx))
		st.add_vertex(p[idx])
	tools[kind]["n"] = int(tools[kind]["n"]) + 1


## Box with a small bevel (arris) on all twelve edges: 6 faces, 12 edge strips, 8 corner triangles.
static func _bevel_box(size: Vector3, ctx: Dictionary) -> ArrayMesh:
	var h: Vector3 = size / 2.0
	var c: float = minf(float(ctx["bevel"]), minf(h.x, minf(h.y, h.z)) * 0.45)
	var tools: Dictionary = _tools()
	var signs: Array[float] = [-1.0, 1.0]
	# Faces, inset by the bevel.
	for a in 3:
		var b: int = (a + 1) % 3
		var d: int = (a + 2) % 3
		for s in signs:
			var pts: Array = []
			for corner in [[-1.0, -1.0], [1.0, -1.0], [1.0, 1.0], [-1.0, 1.0]]:
				pts.append(_p(a, s * h[a], corner[0] * (h[b] - c), corner[1] * (h[d] - c)))
			_poly(tools, pts, _p(a, s, 0.0, 0.0), a, _kind_of(a, ctx), ctx)
	if c <= 0.0:
		return _commit(tools)
	# Edge strips between the faces of axes a and b, running along k.
	for k in 3:
		var a: int = (k + 1) % 3
		var b: int = (k + 2) % 3
		# The strip takes the look of the long-grain face beside it, so a bevel never shows end grain.
		var owner: int = a if _kind_of(a, ctx) == "face" else b
		var kind: String = _kind_of(owner, ctx)
		for sa in signs:
			for sb in signs:
				var pts: Array = []
				for along in [-1.0, 1.0]:
					var p1 := Vector3.ZERO
					p1[k] = along * (h[k] - c)
					p1[a] = sa * h[a]
					p1[b] = sb * (h[b] - c)
					var p2 := Vector3.ZERO
					p2[k] = along * (h[k] - c)
					p2[a] = sa * (h[a] - c)
					p2[b] = sb * h[b]
					if along < 0.0:
						pts.append(p1)
						pts.append(p2)
					else:
						pts.append(p2)
						pts.append(p1)
				var n := Vector3.ZERO
				n[a] = sa
				n[b] = sb
				_poly(tools, pts, n.normalized(), owner, kind, ctx)
	# Corner triangles.
	var corner_owner: int = int(ctx["thin"]) if ctx["has_edge"] else (int(ctx["grain"]) + 1) % 3
	var corner_kind: String = _kind_of(corner_owner, ctx)
	for sx in signs:
		for sy in signs:
			for sz in signs:
				var s := Vector3(sx, sy, sz)
				var pts: Array = []
				for a in 3:
					var p := Vector3(sx * (h.x - c), sy * (h.y - c), sz * (h.z - c))
					p[a] = s[a] * h[a]
					pts.append(p)
				_poly(tools, pts, s.normalized(), corner_owner, corner_kind, ctx)
	return _commit(tools)


## A mitred board: the end faces are sheared along the axis by tan(angle) times the thickness. No bevel.
static func _prism(size: Vector3, axis: int, mitre_a: float, mitre_b: float, ctx: Dictionary) -> ArrayMesh:
	var h: Vector3 = size / 2.0
	var hl: float = h[axis]
	var hu: float = h[(axis + 1) % 3]
	var hv: float = h[(axis + 2) % 3]
	var shear_a: float = tan(deg_to_rad(mitre_a)) * hv * 2.0
	var shear_b: float = tan(deg_to_rad(mitre_b)) * hv * 2.0
	var corner := func(end: int, su: int, sv: int) -> Vector3:
		var a: float = -hl if end == 0 else hl
		if sv > 0:
			a += shear_a if end == 0 else -shear_b
		return _p(axis, a, hu * su, hv * sv)
	var tools: Dictionary = _tools()
	var u_axis: int = (axis + 1) % 3
	var v_axis: int = (axis + 2) % 3
	for end in [0, 1]:
		var n: Vector3 = _p(axis, -1.0 if end == 0 else 1.0, 0.0, 0.0)
		_poly(tools, [corner.call(end, -1, -1), corner.call(end, 1, -1), corner.call(end, 1, 1), corner.call(end, -1, 1)],
				n, axis, _kind_of(axis, ctx), ctx)
	for s in [-1, 1]:
		_poly(tools, [corner.call(0, s, -1), corner.call(1, s, -1), corner.call(1, s, 1), corner.call(0, s, 1)],
				_p(axis, 0.0, float(s), 0.0), u_axis, _kind_of(u_axis, ctx), ctx)
		_poly(tools, [corner.call(0, -1, s), corner.call(1, -1, s), corner.call(1, 1, s), corner.call(0, 1, s)],
				_p(axis, 0.0, 0.0, float(s)), v_axis, _kind_of(v_axis, ctx), ctx)
	return _commit(tools)


## Hollow rectangular tube: four outer walls, four inner walls, two end rings.
static func _tube(size: Vector3, axis: int, wall: float, ctx: Dictionary) -> ArrayMesh:
	var h: Vector3 = size / 2.0
	var hl: float = h[axis]
	var hu: float = h[(axis + 1) % 3]
	var hv: float = h[(axis + 2) % 3]
	var iu: float = hu - wall
	var iv: float = hv - wall
	if iu <= 0.0 or iv <= 0.0:
		return _prism(size, axis, 0.0, 0.0, ctx)
	var tools: Dictionary = _tools()
	var u_axis: int = (axis + 1) % 3
	var v_axis: int = (axis + 2) % 3
	for s in [-1.0, 1.0]:
		# Outer walls and inner walls (inner normals point at the axis).
		_poly(tools, [_p(axis, -hl, hu * s, -hv), _p(axis, hl, hu * s, -hv), _p(axis, hl, hu * s, hv),
				_p(axis, -hl, hu * s, hv)], _p(axis, 0.0, s, 0.0), u_axis, "face", ctx)
		_poly(tools, [_p(axis, -hl, -hu, hv * s), _p(axis, hl, -hu, hv * s), _p(axis, hl, hu, hv * s),
				_p(axis, -hl, hu, hv * s)], _p(axis, 0.0, 0.0, s), v_axis, "face", ctx)
		_poly(tools, [_p(axis, -hl, iu * s, -iv), _p(axis, hl, iu * s, -iv), _p(axis, hl, iu * s, iv),
				_p(axis, -hl, iu * s, iv)], _p(axis, 0.0, -s, 0.0), u_axis, "face", ctx)
		_poly(tools, [_p(axis, -hl, -iu, iv * s), _p(axis, hl, -iu, iv * s), _p(axis, hl, iu, iv * s),
				_p(axis, -hl, iu, iv * s)], _p(axis, 0.0, 0.0, -s), v_axis, "face", ctx)
		# End rings: two strips along u and two along v at each end.
		var a: float = hl * s
		var n: Vector3 = _p(axis, s, 0.0, 0.0)
		for t in [-1.0, 1.0]:
			_poly(tools, [_p(axis, a, -hu, hv * t), _p(axis, a, hu, hv * t), _p(axis, a, iu, iv * t),
					_p(axis, a, -iu, iv * t)], n, axis, "face", ctx)
			_poly(tools, [_p(axis, a, hu * t, -hv), _p(axis, a, hu * t, hv), _p(axis, a, iu * t, iv),
					_p(axis, a, iu * t, -iv)], n, axis, "face", ctx)
	return _commit(tools)
