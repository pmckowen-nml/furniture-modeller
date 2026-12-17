extends Node
## Headless smoke: godot --headless --path game res://scenes/smoke.tscn [-- --design=SLUG | --export=FILE]
## For every design (all bundled seeds by default) it asserts what the Guided demo promises and exits 0 or 1.

const Units = preload("res://scripts/units.gd")
const ExportLoader = preload("res://scripts/export_loader.gd")
const JobBoard = preload("res://scripts/job_board.gd")
const Guided = preload("res://scripts/guided.gd")
const Workshop = preload("res://scripts/workshop.gd")
const Actions = preload("res://scripts/actions.gd")
const Looks = preload("res://scripts/looks.gd")
const PartMesh = preload("res://scripts/part_mesh.gd")

var failures: Array[String] = []
var _tag: String = ""


func _ready() -> void:
	Actions.ensure()
	var only: String = ""
	var file: String = ""
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--design="):
			only = arg.substr(9)
		elif arg.begins_with("--export="):
			file = arg.substr(9)
	var jobs: Array = []  # [{label, data}]
	if file != "":
		jobs.append({"label": file, "data": ExportLoader.load_file(file)})
	else:
		_check_job_board()
		for row in JobBoard.bundled_rows():
			if only == "" or only == row["slug"]:
				jobs.append({"label": str(row["slug"]), "data": ExportLoader.load_bundled(str(row["slug"]))})
		if jobs.is_empty():
			_fail("no designs to check (design %s)" % only)
	for job in jobs:
		_tag = str(job["label"])
		await _check_design(job["data"])
	for f in failures:
		printerr("SMOKE FAIL ", f)
	print("SMOKE %s: %d designs, %d failures" % ["FAILED" if not failures.is_empty() else "OK", jobs.size(), failures.size()])
	await get_tree().process_frame
	get_tree().quit(1 if not failures.is_empty() else 0)


func _fail(msg: String) -> void:
	failures.append("[%s] %s" % [_tag, msg])


func _expect(cond: bool, msg: String) -> bool:
	if not cond:
		_fail(msg)
	return cond


## The job board lists every bundled seed design.
func _check_job_board() -> void:
	_tag = "job-board"
	var rows: Array = JobBoard.bundled_rows()
	var listed := {}
	for r in rows:
		listed[r["slug"]] = true
	var dir := DirAccess.open(ExportLoader.DATA_DIR)
	if not _expect(dir != null, "cannot open " + ExportLoader.DATA_DIR):
		return
	var files: int = 0
	for f in dir.get_files():
		if f.ends_with(".json") and f != "index.json":
			files += 1
			_expect(listed.has(f.get_basename()), "%s is bundled but not on the job board" % f)
	_expect(files == rows.size() and files > 0, "job board lists %d designs, %d bundled files" % [rows.size(), files])
	var board: Control = JobBoard.new()
	add_child(board)
	var buttons: int = 0
	for c in board.list_box.get_children():
		if c is Button:
			buttons += 1
	_expect(buttons == rows.size(), "job board shows %d buttons for %d designs" % [buttons, rows.size()])
	board.queue_free()
	print("SMOKE job board lists: ", ", ".join(listed.keys()))


func _check_design(data: Dictionary) -> void:
	if not _expect(not data.is_empty(), "export did not load"):
		return
	var problems: Array[String] = ExportLoader.problems(data)
	for p in problems:
		_fail("export: " + p)
	if not problems.is_empty():
		return
	var g: Node3D = Guided.new()
	add_child(g)
	g.setup(data)
	_check_layers(g, data)
	_check_size(g, data)
	_check_scrubber(g, data)
	_check_explode(g)
	_check_dimensions_and_figure(g, data)
	var size_text: String = str(g.assembled_size_mm().map(func(v): return snappedf(v, 0.1)))
	g.queue_free()
	await _check_workshop(data)
	print("SMOKE %s: %d parts, %d steps, assembled %s mm" % [_tag, data["parts"].size(), data["steps"].size(), size_text])


func _check_layers(g: Node3D, data: Dictionary) -> void:
	var count := {}
	for p in data["parts"]:
		count[p["layer"]] = int(count.get(p["layer"], 0)) + 1
	for layer in data["layers"]:
		var want: int = int(count.get(layer, 0))
		if want > 0:
			_expect(g.nodes_in_layer(str(layer)).size() == want, "layer %s has %d nodes, export has %d parts" % [
					str(layer), g.nodes_in_layer(str(layer)).size(), want])
	# Hiding a layer hides its parts.
	g.set_step(g.step_count())
	for layer in count:
		var before: int = g.visible_part_count()
		g.set_layer_visible(str(layer), false)
		_expect(g.visible_part_count() == before - int(count[layer]), "hiding layer %s did not hide its parts" % str(layer))
		g.set_layer_visible(str(layer), true)
		_expect(g.visible_part_count() == before, "showing layer %s did not restore its parts" % str(layer))


func _check_size(g: Node3D, data: Dictionary) -> void:
	var got: Array = g.assembled_size_mm()
	var want: Array = data["overall_mm"]
	for k in 3:
		_expect(absf(float(got[k]) - float(want[k])) <= 1.0, "assembled size axis %d is %.2f mm, design overall is %.2f mm" % [
				k, float(got[k]), float(want[k])])


func _check_scrubber(g: Node3D, data: Dictionary) -> void:
	var steps: Array = data["steps"]
	g.set_step(0)
	_expect(g.visible_part_count() == 0, "step 0 shows %d parts" % g.visible_part_count())
	var previous: int = 0
	for n in range(1, steps.size() + 1):
		g.set_step(n)
		var shown: int = g.visible_part_count()
		_expect(shown == int(steps[n - 1]["visible_parts"]), "step %d shows %d parts, export says %d" % [
				n, shown, int(steps[n - 1]["visible_parts"])])
		_expect(shown >= previous, "step %d shows fewer parts than step %d" % [n, n - 1])
		previous = shown
	_expect(g.step == steps.size(), "scrubber stopped at step %d of %d" % [g.step, steps.size()])
	_expect(g.visible_part_count() == data["parts"].size(), "last step shows %d of %d parts" % [
			g.visible_part_count(), data["parts"].size()])
	for n in range(steps.size() - 1, -1, -1):
		g.set_step(n)
		var back: int = 0 if n == 0 else int(steps[n - 1]["visible_parts"])
		_expect(g.visible_part_count() == back, "scrubbing back to step %d shows %d parts, expected %d" % [
				n, g.visible_part_count(), back])
	g.set_step(steps.size())


func _check_explode(g: Node3D) -> void:
	var moved: int = 0
	var home := {}
	for id in g.part_nodes:
		home[id] = g.part_nodes[id].position
	g.set_exploded(true, true)
	for id in g.part_nodes:
		if not g.part_nodes[id].position.is_equal_approx(home[id]):
			moved += 1
	_expect(moved > 0, "exploded view moved no part")
	g.set_exploded(false, true)
	for id in g.part_nodes:
		_expect(g.part_nodes[id].position.is_equal_approx(home[id]), "part %s did not return from the exploded view" % id)


func _check_dimensions_and_figure(g: Node3D, data: Dictionary) -> void:
	var dims: Node3D = g.get_node("Dimensions")
	var labels: Array = dims.get_children().filter(func(c): return c is Label3D)
	_expect(labels.size() == 3, "expected 3 dimension labels, found %d" % labels.size())
	var width_text: String = Units.inches(float(data["overall_mm"][0]))
	_expect(labels.any(func(l): return str(l.text).contains(width_text)), "no dimension label shows the width %s" % width_text)
	var fig: Node3D = g.get_node("Figure")
	var top: float = _top_of(fig, Transform3D.IDENTITY)
	_expect(absf(top - 1.8) <= 0.005, "figure is %.3f m tall, expected 1.8 m" % top)


## Highest point of every mesh under `node`, in the node's own space (the figure is a model with nested nodes).
func _top_of(node: Node, xf: Transform3D) -> float:
	var top: float = 0.0
	for c in node.get_children():
		var cx: Transform3D = xf * (c as Node3D).transform if c is Node3D else xf
		if c is MeshInstance3D:
			top = maxf(top, (cx * (c as MeshInstance3D).mesh.get_aabb()).end.y)
		top = maxf(top, _top_of(c, cx))
	return top


func _check_workshop(data: Dictionary) -> void:
	var ws: Node3D = Workshop.new()
	add_child(ws)
	ws.open(data)
	await get_tree().process_frame
	_expect(ws.player != null and ws.player.mode == "walk", "player should start on foot")
	for s in data["steps"]:
		_expect(ws.stations.has(str(s["station"])), "workshop has no station %s used by step %s" % [str(s["station"]), str(s["id"])])
	ws.go_to("plan-plinth")
	_expect(ws.player.mode == "orbit" and ws.player.station == "plan-plinth", "player did not orbit at the plan plinth")
	_check_art(ws, data)
	ws.player.leave_station()
	_expect(ws.player.mode == "walk", "player did not return to walking")
	ws.queue_free()


## Art: every part has a mapped, textured look and UVs at the look's real scale; every station carries its models.
func _check_art(ws: Node3D, data: Dictionary) -> void:
	for part in data["parts"]:
		var id: String = str(part["id"])
		var look: Dictionary = Looks.look_for(str(part["material"]))
		_expect(not look.is_empty(), "part %s: material %s has no look in map.json" % [id, str(part["material"])])
		if look.is_empty():
			continue
		var node: MeshInstance3D = ws.guided.part_nodes[id]
		var mesh: ArrayMesh = node.mesh
		var face: int = PartMesh.kinds(mesh).find("face")
		_expect(face >= 0, "part %s has no face surface" % id)
		if face < 0:
			continue
		var mat: StandardMaterial3D = mesh.surface_get_material(face)
		_expect(mat != null and (mat.albedo_texture != null or mat.normal_texture != null), "part %s is not textured" % id)
		# UV scale: one metre of mesh spans 1 / tile repeats. Measured on the longest triangle edge of the faces.
		var arrays: Array = mesh.surface_get_arrays(face)
		var verts: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
		var uvs: PackedVector2Array = arrays[Mesh.ARRAY_TEX_UV]
		var idx: PackedInt32Array = arrays[Mesh.ARRAY_INDEX] if arrays[Mesh.ARRAY_INDEX] != null else PackedInt32Array()
		var best: float = 0.0
		var ratio: float = 0.0
		var count: int = idx.size() if idx.size() > 0 else verts.size()
		for i in range(0, count - 1, 3):
			var a: int = idx[i] if idx.size() > 0 else i
			var b: int = idx[i + 1] if idx.size() > 0 else i + 1
			var d: float = verts[a].distance_to(verts[b])
			if d > best:
				best = d
				ratio = uvs[a].distance_to(uvs[b]) / d
		var want: float = 1000.0 / float(look["tile_mm"])
		_expect(best > 0.0 and absf(ratio - want) <= want * 0.02, "part %s: UV scale %.3f per m, expected %.3f" % [id, ratio, want])
	for sname in ws.layout["stations"]:
		var spec: Dictionary = ws.layout["stations"][sname]
		_expect(ws.stations[sname].find_children("*", "MeshInstance3D", true, false).size() > 4,
				"station %s has nothing standing on it" % sname)
		for item in spec.get("items", []):
			if item.has("model"):
				_expect(Workshop.model_path(str(item["model"])) != "", "station %s: model %s is missing" % [sname, str(item["model"])])
