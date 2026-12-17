extends RefCounted
## Material look per catalog material, from assets/materials/map.json. Display only: nothing here changes a size.
## look_for(material) gives the look record part_mesh.gd needs; materials_for(look, kinds) the materials per surface.

const MAP_PATH := "res://assets/materials/map.json"
const DIR := "res://assets/materials/"
const MISSING := Color(1.0, 0.0, 1.0)

static var _map: Dictionary = {}
static var _cache: Dictionary = {}
static var _tex: Dictionary = {}
static var _ply: Dictionary = {}


static func map() -> Dictionary:
	if _map.is_empty():
		var parsed: Variant = JSON.parse_string(FileAccess.get_file_as_string(MAP_PATH))
		_map = parsed if parsed is Dictionary else {"looks": {}, "room": {}}
	return _map


## The look of a catalog material: the longest key the name starts with. Empty when there is none.
static func look_for(material_name: String) -> Dictionary:
	var best: String = ""
	for key in map()["looks"]:
		if material_name.begins_with(str(key)) and str(key).length() > best.length():
			best = str(key)
	if best == "":
		return {}
	var look: Dictionary = map()["looks"][best].duplicate()
	look["key"] = best
	return look


static func is_mapped(material_name: String) -> bool:
	return not look_for(material_name).is_empty()


static func texture(set_name: String, map_name: String) -> Texture2D:
	var key: String = set_name + "/" + map_name
	if not _tex.has(key):
		var found: Texture2D = null
		for ext in ["jpg", "png"]:
			var path: String = "%s%s/%s.%s" % [DIR, set_name, map_name, ext]
			if ResourceLoader.exists(path):
				found = load(path)
				break
		_tex[key] = found
	return _tex[key]


## One material per surface kind of a part mesh ("face", "end", "edge").
static func materials_for(look: Dictionary, kinds: Array) -> Array:
	var out: Array = []
	for kind in kinds:
		out.append(_material(look, str(kind)))
	return out


static func _material(look: Dictionary, kind: String) -> StandardMaterial3D:
	if look.is_empty():
		return _flat("missing", MISSING, 0.8, 0.0)
	var key: String = str(look["key"]) + "/" + kind
	if _cache.has(key):
		return _cache[key]
	var m := StandardMaterial3D.new()
	m.resource_name = key
	var tint: Array = look.get("tint", [1.0, 1.0, 1.0])
	m.albedo_color = Color(float(tint[0]), float(tint[1]), float(tint[2]))
	m.roughness = float(look.get("roughness", 0.7))
	m.metallic = float(look.get("metallic", 0.0))
	m.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC
	var set_name: String = str(look.get("texture", ""))
	if kind == "edge":
		m.albedo_texture = ply_texture(int(look.get("plies", 9)))
		m.albedo_color = Color.WHITE
		m.roughness = 0.75
	elif set_name != "":
		m.albedo_texture = texture(set_name, "albedo")
		m.normal_enabled = true
		m.normal_texture = texture(set_name, "normal")
		m.normal_scale = 0.8
		if kind == "end":
			# End grain drinks light: darker and rougher, drawn from the same wood at a finer scale.
			m.albedo_color = m.albedo_color.darkened(0.28)
			m.roughness = minf(1.0, m.roughness + 0.25)
	else:
		var c: Array = look.get("color", [0.5, 0.5, 0.5])
		m.albedo_color = Color(float(c[0]), float(c[1]), float(c[2]))
		var detail: String = str(look.get("detail", ""))
		if detail != "":
			# Bare metal: no colour map, but the scuffs of a real surface in the normal and roughness.
			m.normal_enabled = true
			m.normal_texture = texture(detail, "normal")
			m.normal_scale = 0.35
			m.roughness_texture = texture(detail, "roughness")
			m.roughness_texture_channel = BaseMaterial3D.TEXTURE_CHANNEL_GREEN
			m.roughness = float(look.get("roughness", 0.45)) * 1.6
	_cache[key] = m
	return m


## Room surfaces (floor, wall, ...) from the "room" table, drawn at real size by world triplanar mapping.
static func room_material(slot: String, tint: Color = Color.WHITE) -> StandardMaterial3D:
	var entry: Dictionary = map()["room"].get(slot, {})
	var m := StandardMaterial3D.new()
	m.albedo_color = tint
	m.roughness = 1.0
	if entry.is_empty():
		m.albedo_color = MISSING
		return m
	var set_name: String = str(entry["texture"])
	m.albedo_texture = texture(set_name, "albedo")
	m.normal_enabled = true
	m.normal_texture = texture(set_name, "normal")
	m.roughness_texture = texture(set_name, "roughness")
	m.roughness_texture_channel = BaseMaterial3D.TEXTURE_CHANNEL_GREEN
	m.uv1_triplanar = true
	m.uv1_world_triplanar = true
	m.uv1_scale = Vector3.ONE / room_tile(slot)
	m.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC
	return m


static func room_tile(slot: String) -> float:
	return float(map()["room"].get(slot, {}).get("tile_mm", 1000.0)) * 0.001


static func _flat(key: String, color: Color, rough: float, metal: float) -> StandardMaterial3D:
	if not _cache.has(key):
		var m := StandardMaterial3D.new()
		m.albedo_color = color
		m.roughness = rough
		m.metallic = metal
		_cache[key] = m
	return _cache[key]


## The edge of a plywood sheet: alternating long-grain and end-grain plies with thin glue lines.
## Generated, so the ply count is the sheet's own. V runs across the thickness.
static func ply_texture(plies: int) -> Texture2D:
	if _ply.has(plies):
		return _ply[plies]
	var w: int = 256
	var h: int = maxi(64, plies * 16)
	var img := Image.create(w, h, true, Image.FORMAT_RGB8)
	var rng := RandomNumberGenerator.new()
	rng.seed = 1000 + plies
	var light := Color(0.86, 0.74, 0.55)
	var dark := Color(0.62, 0.47, 0.30)
	var glue := Color(0.30, 0.21, 0.13)
	var streak: PackedFloat32Array = []
	for x in w:
		streak.append(rng.randf_range(-0.05, 0.05))
	for y in h:
		var f: float = float(y) / float(h) * float(plies)
		var ply: int = int(f)
		var within: float = f - float(ply)
		var base: Color = light if ply % 2 == 0 else dark
		for x in w:
			var c: Color = base
			if within < 0.07 and ply > 0:
				c = glue
			else:
				# Long-grain plies are streaked along the edge, end-grain plies speckled.
				var n: float = streak[x] if ply % 2 == 0 else rng.randf_range(-0.07, 0.07)
				c = Color(base.r + n, base.g + n, base.b + n)
			img.set_pixel(x, y, c)
	img.generate_mipmaps()
	var tex := ImageTexture.create_from_image(img)
	_ply[plies] = tex
	return tex
