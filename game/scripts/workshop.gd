extends Node3D
## A generic workshop: a room, the stations, a first-person player, and the Guided piece on the plan plinth.
## Stations are parameters (name, place, size); the export's step `station` names which one a step uses.

signal back_requested

const Units = preload("res://scripts/units.gd")
const Actions = preload("res://scripts/actions.gd")
const Guided = preload("res://scripts/guided.gd")
const Hud = preload("res://scripts/hud.gd")
const Player = preload("res://scripts/player.gd")

const Looks = preload("res://scripts/looks.gd")
const HDRI := "res://assets/hdri/carpentry_shop_02/carpentry_shop_02_1k.hdr"

const ROOM := Vector2(12.0, 10.0)
const CEILING := 3.4
const DADO := 1.0
## Pendant lamps: x, z.
const LAMPS := [[-3.6, -2.6], [0.0, -2.6], [3.6, -2.6], [-3.6, 2.2], [0.0, 1.2], [3.6, 2.2]]
const REACH := 2.4
const LAYOUT_PATH := "res://assets/workshop.json"
const MODELS := "res://assets/models/"
const PartMesh = preload("res://scripts/part_mesh.gd")

var layout: Dictionary = {}
var _worn: Dictionary = {}
var guided: Node3D
var hud: CanvasLayer
var player: Node3D
var stations: Dictionary = {}  # name -> Node3D
var prompt: Label
var _near: String = ""


func open(export_data: Dictionary) -> void:
	Actions.ensure()
	layout = JSON.parse_string(FileAccess.get_file_as_string(LAYOUT_PATH))
	_build_room()
	_build_stations()
	guided = Guided.new()
	guided.name = "Guided"
	add_child(guided)
	guided.setup(export_data)
	var o: Array = export_data["overall_mm"]
	var top: float = float(layout["stations"]["plan-plinth"].get("top", 0.0))
	guided.position = Vector3(-float(o[0]) * Units.MM / 2.0, top, float(o[1]) * Units.MM / 2.0)
	player = Player.new()
	player.name = "Player"
	add_child(player)
	hud = Hud.new()
	hud.name = "Hud"
	add_child(hud)
	hud.setup(guided)
	hud.back_requested.connect(func(): back_requested.emit())
	prompt = Label.new()
	prompt.name = "Prompt"
	prompt.position = Vector2(560, 380)
	hud.add_child(prompt)
	guided.step_changed.connect(_highlight)
	_highlight(guided.step)


## Where the camera orbits at a station.
func focus_of(station_name: String) -> Vector3:
	if station_name == "plan-plinth":
		return guided.global_position + Units.vec([float(guided.data["overall_mm"][0]) / 2.0,
				float(guided.data["overall_mm"][1]) / 2.0, float(guided.data["overall_mm"][2]) / 2.0])
	var node: Node3D = stations[station_name]
	return node.global_position + Vector3(0.0, 0.5, 0.0)


func go_to(station_name: String) -> void:
	if stations.has(station_name):
		var d: float = 3.2 if station_name != "plan-plinth" else maxf(3.0, 1.8 * Units.size(guided.data["overall_mm"]).y + 1.5)
		player.enter_station(station_name, focus_of(station_name), d)


func _process(_delta: float) -> void:
	if player == null:
		return
	if player.mode == "orbit":
		prompt.text = "At %s. Mouse or arrows rotate, wheel zooms, E or Esc to walk away." % player.station
		return
	var best: String = ""
	var best_d: float = REACH
	for sname in stations:
		var node: Node3D = stations[sname]
		var d: float = Vector2(node.global_position.x - player.position.x, node.global_position.z - player.position.z).length()
		if d < best_d:
			best_d = d
			best = sname
	_near = best
	prompt.text = "" if best == "" else "E: use %s" % str(layout["stations"][best]["label"])


func _unhandled_input(event: InputEvent) -> void:
	if event.is_action_pressed("interact"):
		if player.mode == "orbit":
			player.leave_station()
		elif _near != "":
			go_to(_near)


func _highlight(_n: int) -> void:
	var current: String = ""
	if guided.step > 0:
		current = str(guided.current_step()["station"])
	for sname in stations:
		var node: Node3D = stations[sname]
		node.get_node("Marker").visible = sname == current
		(node.get_node("Label") as Label3D).modulate = Color(1.0, 0.82, 0.45) if sname == current else Color(1, 1, 1, 0.75)


func _build_room() -> void:
	var env := Environment.new()
	var sky_tex: Texture2D = load(HDRI) if ResourceLoader.exists(HDRI) else null
	if sky_tex != null:
		var sky_mat := PanoramaSkyMaterial.new()
		sky_mat.panorama = sky_tex
		var sky := Sky.new()
		sky.sky_material = sky_mat
		env.sky = sky
		env.background_mode = Environment.BG_SKY
		env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
		env.reflected_light_source = Environment.REFLECTION_SOURCE_SKY
		env.ambient_light_energy = 0.55
		env.background_energy_multiplier = 0.8
	else:
		env.background_mode = Environment.BG_COLOR
		env.background_color = Color(0.16, 0.17, 0.2)
		env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
		env.ambient_light_color = Color(0.7, 0.72, 0.78)
		env.ambient_light_energy = 0.7
	env.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	env.tonemap_white = 6.0
	env.ssao_enabled = true
	env.ssao_radius = 0.6
	env.ssao_intensity = 2.2
	env.ssil_enabled = true
	env.glow_enabled = true
	env.glow_intensity = 0.25
	env.glow_bloom = 0.02
	var we := WorldEnvironment.new()
	we.name = "Environment"
	we.environment = env
	add_child(we)
	# Daylight through the (implied) high windows on the left, plus pendant lamps over the work areas.
	var sun := DirectionalLight3D.new()
	sun.name = "Sun"
	sun.rotation_degrees = Vector3(-48.0, 62.0, 0.0)
	sun.light_energy = 0.0
	add_child(sun)
	var h: float = CEILING
	for spot in LAMPS:
		var lamp := OmniLight3D.new()
		lamp.name = "Lamp%d" % get_child_count()
		lamp.position = Vector3(float(spot[0]), h - 0.75, float(spot[1]))
		lamp.light_color = Color(1.0, 0.93, 0.82)
		lamp.light_energy = 2.6
		lamp.omni_range = 9.0
		lamp.omni_attenuation = 1.3
		lamp.shadow_enabled = true
		lamp.shadow_bias = 0.04
		lamp.shadow_blur = 1.5
		add_child(lamp)
		var lamp_model: String = str(layout.get("lamp", {}).get("model", ""))
		var lamp_path: String = "%s%s/%s.gltf" % [MODELS, lamp_model, lamp_model]
		if lamp_model != "" and ResourceLoader.exists(lamp_path):
			var fitting: Node3D = (load(lamp_path) as PackedScene).instantiate()
			fitting.position = Vector3(lamp.position.x, h, lamp.position.z)
			add_child(fitting)
			lamp.position.y = h - float(layout["lamp"]["drop"]) - 0.12
		else:
			_lamp_shade(lamp.position)
	var floor_mat: StandardMaterial3D = Looks.room_material("floor")
	var wall_mat: StandardMaterial3D = Looks.room_material("wall", Color(0.93, 0.92, 0.88))
	var dado_mat: StandardMaterial3D = Looks.room_material("wall", Color(0.42, 0.50, 0.47))
	var ceil_mat: StandardMaterial3D = Looks.room_material("wall", Color(0.97, 0.97, 0.95))
	var beam_look: Dictionary = Looks.look_for("trim")
	_slab("Floor", Vector3(ROOM.x, 0.1, ROOM.y), Vector3(0.0, -0.05, 0.0), floor_mat)
	_slab("Ceiling", Vector3(ROOM.x, 0.1, ROOM.y), Vector3(0.0, h + 0.05, 0.0), ceil_mat)
	var walls: Array = [
		["WallBack", Vector3(ROOM.x, h, 0.15), Vector3(0.0, h / 2.0, -ROOM.y / 2.0 - 0.075)],
		["WallFront", Vector3(ROOM.x, h, 0.15), Vector3(0.0, h / 2.0, ROOM.y / 2.0 + 0.075)],
		["WallLeft", Vector3(0.15, h, ROOM.y), Vector3(-ROOM.x / 2.0 - 0.075, h / 2.0, 0.0)],
		["WallRight", Vector3(0.15, h, ROOM.y), Vector3(ROOM.x / 2.0 + 0.075, h / 2.0, 0.0)],
	]
	for w in walls:
		var size: Vector3 = w[1]
		var at: Vector3 = w[2]
		_slab(str(w[0]), size, at, wall_mat)
		# Painted dado up to bench height, and a skirting board: the things that make a wall read as a wall.
		var inward: Vector3 = -at
		inward.y = 0.0
		inward = inward.normalized() * 0.08
		_slab(str(w[0]) + "Dado", Vector3(size.x, DADO, size.z), Vector3(at.x, DADO / 2.0, at.z) + inward * 0.1, dado_mat)
		_slab(str(w[0]) + "Skirting", Vector3(size.x if size.x > 1.0 else 0.03, 0.12, size.z if size.z > 1.0 else 0.03),
				Vector3(at.x, 0.06, at.z) + inward, Looks.materials_for(beam_look, ["face"])[0])
	# Exposed joists.
	var n: int = 5
	for i in n:
		var x: float = -ROOM.x / 2.0 + ROOM.x * (float(i) + 0.5) / float(n)
		_slab("Joist%d" % i, Vector3(0.09, 0.24, ROOM.y), Vector3(x, h - 0.12, 0.0), Looks.materials_for(beam_look, ["face"])[0])


func _lamp_shade(at: Vector3) -> void:
	var shade := MeshInstance3D.new()
	shade.name = "Shade"
	var cone := CylinderMesh.new()
	cone.top_radius = 0.05
	cone.bottom_radius = 0.24
	cone.height = 0.2
	cone.radial_segments = 24
	shade.mesh = cone
	var m := StandardMaterial3D.new()
	m.albedo_color = Color(0.12, 0.2, 0.17)
	m.metallic = 0.6
	m.roughness = 0.35
	m.cull_mode = BaseMaterial3D.CULL_DISABLED
	shade.material_override = m
	shade.position = at + Vector3(0.0, 0.14, 0.0)
	shade.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(shade)
	var cord := MeshInstance3D.new()
	var cyl := CylinderMesh.new()
	cyl.top_radius = 0.006
	cyl.bottom_radius = 0.006
	cyl.height = CEILING - at.y - 0.24
	cord.mesh = cyl
	cord.material_override = m
	cord.position = Vector3(at.x, (CEILING + at.y + 0.24) / 2.0, at.z)
	cord.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(cord)
	var bulb := MeshInstance3D.new()
	var sph := SphereMesh.new()
	sph.radius = 0.045
	sph.height = 0.09
	bulb.mesh = sph
	var glow := StandardMaterial3D.new()
	glow.emission_enabled = true
	glow.emission = Color(1.0, 0.9, 0.7)
	glow.emission_energy_multiplier = 6.0
	bulb.material_override = glow
	bulb.position = at + Vector3(0.0, 0.06, 0.0)
	bulb.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(bulb)


func _slab(node_name: String, size: Vector3, at: Vector3, material: Material) -> MeshInstance3D:
	var node := MeshInstance3D.new()
	node.name = node_name
	var mesh := BoxMesh.new()
	mesh.size = size
	node.mesh = mesh
	node.material_override = material
	node.position = at
	add_child(node)
	return node


func _build_stations() -> void:
	for sname in layout["stations"]:
		var spec: Dictionary = layout["stations"][sname]
		var root := Node3D.new()
		root.name = str(sname)
		root.position = Vector3(float(spec["at"][0]), 0.0, float(spec["at"][1]))
		add_child(root)
		for item in spec.get("items", []):
			_place(item, root)
		var foot: Array = spec["footprint"]
		root.add_child(_marker(float(foot[0]), float(foot[1])))
		var label := Label3D.new()
		label.name = "Label"
		label.text = str(spec["label"])
		label.billboard = BaseMaterial3D.BILLBOARD_ENABLED
		label.pixel_size = 0.0022
		label.font_size = 48
		label.outline_size = 10
		label.position = Vector3(0.0, 2.05, 0.0)
		root.add_child(label)
		stations[sname] = root
	for item in layout.get("props", []):
		_place(item, self)


## The floor outline of the station the current step uses.
func _marker(w: float, d: float) -> Node3D:
	var root := Node3D.new()
	root.name = "Marker"
	var m := StandardMaterial3D.new()
	m.albedo_color = Color(1.0, 0.72, 0.2)
	m.emission_enabled = true
	m.emission = Color(1.0, 0.62, 0.12)
	m.emission_energy_multiplier = 2.5
	var t: float = 0.05
	for edge in [[0.0, -d / 2.0, w, t], [0.0, d / 2.0, w, t], [-w / 2.0, 0.0, t, d], [w / 2.0, 0.0, t, d]]:
		var bar := MeshInstance3D.new()
		var mesh := BoxMesh.new()
		mesh.size = Vector3(float(edge[2]), 0.006, float(edge[3]))
		bar.mesh = mesh
		bar.material_override = m
		bar.position = Vector3(float(edge[0]), 0.004, float(edge[1]))
		bar.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		root.add_child(bar)
	return root


## Downloaded models are .gltf in assets/models/<id>; our Blender builds are .glb in assets/models/own/<id>.
static func model_path(id: String) -> String:
	for path in ["%s%s/%s.gltf" % [MODELS, id, id], "%sown/%s/%s.glb" % [MODELS, id, id]]:
		if ResourceLoader.exists(path):
			return path
	return ""


## One item of the layout file under `parent`: a model, a stack of stock, or a slab.
func _place(item: Dictionary, parent: Node3D) -> Node3D:
	var node: Node3D
	if item.has("model"):
		var path: String = model_path(str(item["model"]))
		if path == "":
			push_error("workshop model missing: " + str(item["model"]))
			return null
		node = (load(path) as PackedScene).instantiate()
		node.set_meta("model", str(item["model"]))
		if path.contains("/own/"):
			_weather(node)
	elif item.has("stock"):
		node = _stock(item)
	else:
		node = _slab_part(str(item["slab"]), item["size_mm"])
	var at: Array = item.get("at", [0, 0, 0])
	node.position = Vector3(float(at[0]), float(at[1]), float(at[2]))
	node.rotation_degrees = Vector3(float(item.get("tilt", 0.0)), float(item.get("yaw", 0.0)), float(item.get("roll", 0.0)))
	var k: float = float(item.get("scale", 1.0))
	node.scale = Vector3(k, k, k)
	parent.add_child(node)
	return node


## Our Blender builds come out factory clean. Give every surface the scuffs of a used shop (roughness variation and
## a faint surface normal from a real texture set, mapped in world space) so they sit with the scanned props.
func _weather(root: Node) -> void:
	var wear: String = str(Looks.map().get("room", {}).get("wear", {}).get("texture", ""))
	if wear == "":
		return
	for mi in root.find_children("*", "MeshInstance3D", true, false):
		var mesh: Mesh = (mi as MeshInstance3D).mesh
		for i in mesh.get_surface_count():
			var src: Material = mesh.surface_get_material(i)
			if not (src is StandardMaterial3D) or (src as StandardMaterial3D).emission_enabled:
				continue
			var key: String = "wear/" + src.resource_name
			if not _worn.has(key):
				var m: StandardMaterial3D = src.duplicate()
				m.uv1_triplanar = true
				m.uv1_world_triplanar = true
				m.uv1_scale = Vector3.ONE / Looks.room_tile("wear")
				m.roughness_texture = Looks.texture(wear, "roughness")
				m.roughness_texture_channel = BaseMaterial3D.TEXTURE_CHANNEL_GREEN
				m.roughness = clampf(m.roughness * 1.9, 0.0, 1.0)
				m.normal_enabled = true
				m.normal_texture = Looks.texture(wear, "normal")
				m.normal_scale = 0.5
				m.albedo_texture = Looks.texture(wear, "albedo")
				# The colour map only modulates: mix the paint colour toward the texture's grey by a third.
				m.albedo_color = m.albedo_color.lerp(m.albedo_color * 1.9, 0.75)
				_worn[key] = m
			(mi as MeshInstance3D).set_surface_override_material(i, _worn[key])


## A board or sheet drawn by the same generator as the furniture parts. size_mm is [x, y, z] in metres-space axes.
func _slab_part(look_key: String, size_mm: Array, id: String = "slab") -> MeshInstance3D:
	var look: Dictionary = Looks.look_for(look_key)
	# part_mesh takes design axes (x, depth, height): world (x, y, z) = design (x, z, y).
	var part: Dictionary = {"id": id, "class": "sheet" if look.get("ply_edge", false) else "lumber", "grain": "l",
			"size_mm": [float(size_mm[0]), float(size_mm[2]), float(size_mm[1])], "shape": {"kind": "box"}}
	var mesh: ArrayMesh = PartMesh.build(part, look)
	var mats: Array = Looks.materials_for(look, PartMesh.kinds(mesh))
	for i in mats.size():
		mesh.surface_set_material(i, mats[i])
	var node := MeshInstance3D.new()
	node.mesh = mesh
	return node


## A stack of boards [thickness, width, length] lying along x: `count` boards in `columns` side by side.
func _stock(item: Dictionary) -> Node3D:
	var root := Node3D.new()
	var s: Array = item["size_mm"]
	var t: float = float(s[0])
	var w: float = float(s[1])
	var lay: String = str(item.get("lay", "wide"))
	var sx: float = float(s[2])
	var sy: float = t if lay == "wide" else w
	var sz: float = w if lay == "wide" else t
	var cols: int = int(item.get("columns", 1))
	var gap: float = float(item.get("gap_mm", 4.0))
	var rng := RandomNumberGenerator.new()
	rng.seed = str(item).hash()
	for i in int(item["count"]):
		var col: int = i % cols
		var row: int = i / cols
		var board: MeshInstance3D = _slab_part(str(item["stock"]), [sx, sy, sz], "stock%d" % i)
		board.position = Vector3(rng.randf_range(-0.015, 0.015) if cols > 1 or row > 0 else 0.0,
				(float(row) + 0.5) * sy * 0.001,
				(float(col) - float(cols - 1) / 2.0) * (sz + gap) * 0.001)
		root.add_child(board)
	return root


func _box(node_name: String, size: Vector3, at: Vector3, color: Color, parent: Node) -> MeshInstance3D:
	var node := MeshInstance3D.new()
	node.name = node_name
	var mesh := BoxMesh.new()
	mesh.size = size
	node.mesh = mesh
	var m := StandardMaterial3D.new()
	m.albedo_color = color
	m.roughness = 0.9
	node.material_override = m
	node.position = at
	parent.add_child(node)
	return node
