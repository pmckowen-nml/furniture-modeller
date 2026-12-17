extends RefCounted
## A 1.8 m figure for scale, from primitives. Feet at y = 0; the total height is HEIGHT.

const HEIGHT := 1.8
const MODEL := "res://assets/models/own/figure/figure.glb"


static func build() -> Node3D:
	var root := Node3D.new()
	root.name = "Figure"
	root.set_meta("height_m", HEIGHT)
	if ResourceLoader.exists(MODEL):
		# The manikin built in Blender (game/tools/blender/build_tools.py), 1.8 m, feet at y = 0.
		var body: Node3D = (load(MODEL) as PackedScene).instantiate()
		body.name = "Body"
		root.add_child(body)
		return root
	var skin := StandardMaterial3D.new()
	skin.albedo_color = Color(0.85, 0.7, 0.58)
	var cloth := StandardMaterial3D.new()
	cloth.albedo_color = Color(0.25, 0.35, 0.55)
	var legs: float = 0.85
	var torso: float = 0.65
	var head: float = HEIGHT - legs - torso  # 0.30
	_add(root, "Legs", Vector3(0.3, legs, 0.18), Vector3(0.0, legs / 2.0, 0.0), cloth)
	_add(root, "Torso", Vector3(0.42, torso, 0.22), Vector3(0.0, legs + torso / 2.0, 0.0), cloth)
	_add(root, "Arms", Vector3(0.58, 0.1, 0.1), Vector3(0.0, legs + torso - 0.1, 0.0), skin)
	var h := MeshInstance3D.new()
	h.name = "Head"
	var sphere := SphereMesh.new()
	sphere.radius = head / 2.0
	sphere.height = head
	h.mesh = sphere
	h.material_override = skin
	h.position = Vector3(0.0, legs + torso + head / 2.0, 0.0)
	root.add_child(h)
	return root


static func _add(root: Node3D, node_name: String, size: Vector3, at: Vector3, mat: Material) -> void:
	var node := MeshInstance3D.new()
	node.name = node_name
	var box := BoxMesh.new()
	box.size = size
	node.mesh = box
	node.material_override = mat
	node.position = at
	root.add_child(node)
