extends Node3D
## Guided mode: the piece built from an export, by layer, with exploded view and a step scrubber.
## Which parts show at a step is the export's `appear_step`; nothing is derived here beyond display offsets.

signal step_changed(step: int)
signal layers_changed

const Units = preload("res://scripts/units.gd")
const PartMesh = preload("res://scripts/part_mesh.gd")
const Looks = preload("res://scripts/looks.gd")
const Figure = preload("res://scripts/figure.gd")

var data: Dictionary = {}
var step: int = 0
var exploded: bool = false
var part_nodes: Dictionary = {}  # part id -> MeshInstance3D
var layer_roots: Dictionary = {}  # layer name -> Node3D
var _home: Dictionary = {}  # part id -> assembled position
var _explode_amount: float = 0.0
var _centre: Vector3 = Vector3.ZERO
var _dims: Node3D
var _figure: Node3D


## Builds the nodes. The piece's min corner sits at the origin of this node (x right, front toward +Z).
func setup(export_data: Dictionary) -> void:
	data = export_data
	var overall: Array = data["overall_mm"]
	_centre = Units.vec([float(overall[0]) / 2.0, float(overall[1]) / 2.0, float(overall[2]) / 2.0])
	for layer in data["layers"]:
		var root := Node3D.new()
		root.name = str(layer)
		add_child(root)
		layer_roots[str(layer)] = root
	for part in data["parts"]:
		var node := MeshInstance3D.new()
		node.name = str(part["id"])
		var look: Dictionary = Looks.look_for(str(part["material"]))
		var mesh: ArrayMesh = PartMesh.build(part, look)
		node.mesh = mesh
		var mats: Array = Looks.materials_for(look, PartMesh.kinds(mesh))
		for i in mats.size():
			mesh.surface_set_material(i, mats[i])
		node.position = Units.centre(part)
		node.set_meta("part", part)
		var root: Node3D = layer_roots.get(str(part["layer"]))
		if root == null:
			root = Node3D.new()
			root.name = str(part["layer"])
			add_child(root)
			layer_roots[str(part["layer"])] = root
		root.add_child(node)
		part_nodes[str(part["id"])] = node
		_home[str(part["id"])] = node.position
	_build_dimensions()
	_figure = Figure.build()
	_figure.position = Vector3(float(overall[0]) * Units.MM + 0.6, 0.0, -float(overall[1]) * Units.MM * 0.5)
	add_child(_figure)
	set_step(step_count())


func step_count() -> int:
	return data["steps"].size()


func layer_names() -> Array:
	return data["layers"]


func nodes_in_layer(layer: String) -> Array:
	var root: Node3D = layer_roots.get(layer)
	return root.get_children() if root != null else []


## Number of parts shown at the current step and layer visibility (a part in a hidden layer does not count).
func visible_part_count() -> int:
	var n: int = 0
	for node in part_nodes.values():
		if node.visible and node.get_parent().visible:
			n += 1
	return n


func set_step(n: int) -> void:
	step = clampi(n, 0, step_count())
	for id in part_nodes:
		var node: MeshInstance3D = part_nodes[id]
		var part: Dictionary = node.get_meta("part")
		node.visible = int(part["appear_step"]) <= step
	step_changed.emit(step)


func current_step() -> Dictionary:
	return data["steps"][step - 1] if step > 0 else {}


func set_layer_visible(layer: String, on: bool) -> void:
	var root: Node3D = layer_roots.get(layer)
	if root != null:
		root.visible = on
		layers_changed.emit()


func is_layer_visible(layer: String) -> bool:
	var root: Node3D = layer_roots.get(layer)
	return root != null and root.visible


func set_exploded(on: bool, instant: bool = false) -> void:
	exploded = on
	if instant:
		_explode_amount = 1.0 if on else 0.0
		_apply_explode()


func _process(delta: float) -> void:
	var target: float = 1.0 if exploded else 0.0
	if not is_equal_approx(_explode_amount, target):
		_explode_amount = move_toward(_explode_amount, target, delta * 2.0)
		_apply_explode()


## Display only: each part moves away from the piece centre, and each layer lifts a little more.
func _apply_explode() -> void:
	var layers: Array = data["layers"]
	for id in part_nodes:
		var node: MeshInstance3D = part_nodes[id]
		var part: Dictionary = node.get_meta("part")
		var home: Vector3 = _home[id]
		var away: Vector3 = (home - _centre) * 0.5
		var lift := Vector3(0.0, 0.12 * float(layers.find(part["layer"])), 0.0)
		node.position = home + (away + lift) * _explode_amount


## Assembled bounding box in design axes and millimetres: [width, depth, height], from the part nodes.
func assembled_size_mm() -> Array:
	var lo := Vector3(INF, INF, INF)
	var hi := Vector3(-INF, -INF, -INF)
	for id in part_nodes:
		var node: MeshInstance3D = part_nodes[id]
		var box: AABB = node.mesh.get_aabb()
		var c: Vector3 = _home[id] + box.position
		lo = lo.min(c)
		hi = hi.max(c + box.size)
	var d: Vector3 = (hi - lo) / Units.MM
	return [d.x, d.z, d.y]


func _build_dimensions() -> void:
	_dims = Node3D.new()
	_dims.name = "Dimensions"
	add_child(_dims)
	var o: Array = data["overall_mm"]
	var w: float = float(o[0]) * Units.MM
	var d: float = float(o[1]) * Units.MM
	var h: float = float(o[2]) * Units.MM
	var off: float = 0.08
	_dim_line("Width", Vector3(w / 2.0, 0.0, off), Vector3(w, 0.004, 0.004), Units.inches(float(o[0])))
	_dim_line("Depth", Vector3(w + off, 0.0, -d / 2.0), Vector3(0.004, 0.004, d), Units.inches(float(o[1])))
	_dim_line("Height", Vector3(-off, h / 2.0, 0.0), Vector3(0.004, h, 0.004), Units.inches(float(o[2])))


func _dim_line(label: String, at: Vector3, bar: Vector3, text: String) -> void:
	var line := MeshInstance3D.new()
	line.name = label + "Line"
	var box := BoxMesh.new()
	box.size = bar
	line.mesh = box
	var m := StandardMaterial3D.new()
	m.albedo_color = Color(0.95, 0.25, 0.2)
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	line.material_override = m
	line.position = at
	_dims.add_child(line)
	var tag := Label3D.new()
	tag.name = label + "Label"
	tag.text = "%s %s" % [label, text]
	tag.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	tag.pixel_size = 0.0015
	tag.font_size = 48
	tag.no_depth_test = true
	tag.modulate = Color(1.0, 0.9, 0.85)
	tag.outline_modulate = Color(0.1, 0.0, 0.0)
	tag.position = at + Vector3(0.0, 0.07, 0.0)
	_dims.add_child(tag)


func set_dimensions_visible(on: bool) -> void:
	_dims.visible = on


func dimensions_visible() -> bool:
	return _dims.visible
