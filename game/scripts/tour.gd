extends Node
## Screenshot tour (needs a real renderer, not --headless):
##   godot --path game res://scenes/tour.tscn -- --out=DIR [--design=SLUG]
## The scene is drawn into an off-screen viewport of SIZE, so the shots do not depend on the window. On macOS a
## window hidden behind other windows gets no frames and the tour stalls: keep the window small and uncovered
## (`--resolution 280x170 --position X,Y` in a free corner).
## Writes DIR/<slug>-NN-<what>.png for each bundled design, then exits 0, or 1 if a frame could not be read.

const ExportLoader = preload("res://scripts/export_loader.gd")
const JobBoard = preload("res://scripts/job_board.gd")
const Workshop = preload("res://scripts/workshop.gd")
const Actions = preload("res://scripts/actions.gd")

var out_dir: String = "user://tour"
var failed: bool = false
var _shop_done: bool = false
var clean: bool = false  # --clean: no HUD, labels or dimension lines (pictures for a web page)
var stage: SubViewport

const SIZE := Vector2i(1280, 800)


func _ready() -> void:
	Actions.ensure()
	var only: String = ""
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--out="):
			out_dir = arg.substr(6)
		elif arg == "--clean":
			clean = true
		elif arg.begins_with("--design="):
			only = arg.substr(9)
	DirAccess.make_dir_recursive_absolute(out_dir)
	stage = SubViewport.new()
	stage.name = "Stage"
	stage.size = SIZE
	stage.own_world_3d = true
	stage.msaa_3d = Viewport.MSAA_4X
	stage.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	add_child(stage)
	for row in JobBoard.bundled_rows():
		if only == "" or only == row["slug"]:
			await _tour(ExportLoader.load_bundled(str(row["slug"])))
	get_tree().quit(1 if failed else 0)


func _shot(slug: String, n: int, what: String) -> void:
	for i in 4:
		await get_tree().process_frame
	# Read the frame back only after it has been drawn; reading mid-frame can block for good on Metal.
	await RenderingServer.frame_post_draw
	var img: Image = stage.get_texture().get_image()
	if img == null or img.is_empty():
		printerr("TOUR no frame for ", slug, " ", what)
		failed = true
		return
	var path: String = "%s/%s-%02d-%s.png" % [out_dir, slug, n, what]
	if img.save_png(path) != OK:
		printerr("TOUR could not write ", path)
		failed = true
	else:
		print("TOUR ", path)


func _tour(data: Dictionary) -> void:
	var slug: String = str(data["slug"])
	var ws: Node3D = Workshop.new()
	stage.add_child(ws)
	ws.open(data)
	if clean:
		ws.hud.visible = false
		ws.guided.set_dimensions_visible(false)
		for sname in ws.stations:
			ws.stations[sname].get_node("Label").visible = false
			ws.stations[sname].get_node("Marker").visible = false
	var total: int = ws.guided.step_count()
	await _shot(slug, 1, "workshop-walk")
	# Walk-around views of the shop itself: [x, z, yaw, pitch].
	var views: Array = [[4.5, 4.0, 0.9, -0.12], [-4.5, 4.2, -0.8, -0.12], [0.0, -1.5, 3.14, -0.1], [-2.0, 0.5, 1.45, -0.25], [2.5, -1.0, -0.6, -0.2]]
	# The shop is the same for every design: its views and the machine close-ups are taken once.
	if _shop_done:
		views = []
	for i in views.size():
		ws.player.position = Vector3(float(views[i][0]), 0.0, float(views[i][1]))
		ws.player.yaw = float(views[i][2])
		ws.player.pitch = float(views[i][3])
		ws.player._apply()
		await _shot(slug, 10 + i, "shop")
	# Each machine up close: [station, distance, yaw, pitch].
	var machines: Array = [["mitre-saw", 1.5, 0.5, -0.35], ["chop-saw", 1.4, -0.5, -0.35], ["table-saw", 2.2, 0.6, -0.35],
			["foam-cutter", 1.6, 0.4, -0.3], ["sewing-machine", 1.3, 2.6, -0.3], ["weld-table", 2.4, 1.1, -0.4],
			["finish-booth", 3.0, -1.9, -0.2], ["assembly-bench", 2.4, 1.2, -0.4], ["rack", 3.0, 1.1, -0.2]]
	if _shop_done:
		machines = []
	_shop_done = true
	for i in machines.size():
		ws.go_to(str(machines[i][0]))
		ws.player.distance = float(machines[i][1])
		ws.player.yaw = float(machines[i][2])
		ws.player.pitch = float(machines[i][3])
		ws.player._apply()
		await _shot(slug, 20 + i, str(machines[i][0]))
	ws.go_to("plan-plinth")
	ws.player.yaw = 0.6
	ws.player._apply()
	await _shot(slug, 2, "assembled")
	ws.player.distance = 1.1
	ws.player.pitch = -0.25
	ws.player.yaw = 0.9
	ws.player.pivot += Vector3(0.0, 0.25, 0.0)
	ws.player._apply()
	await _shot(slug, 7, "closeup")
	ws.go_to("plan-plinth")
	ws.player.yaw = 0.6
	ws.player._apply()
	ws.guided.set_step(maxi(1, total / 3))
	await _shot(slug, 3, "step-early")
	ws.guided.set_step(maxi(1, total * 2 / 3))
	await _shot(slug, 4, "step-late")
	ws.guided.set_step(total)
	ws.guided.set_exploded(true, true)
	await _shot(slug, 5, "exploded")
	ws.guided.set_exploded(false, true)
	ws.hud.layer_panel.visible = not clean
	var layer_names: Array = ws.guided.layer_names()
	for layer in layer_names:
		if ws.guided.nodes_in_layer(str(layer)).size() > 0 and str(layer) != "frame":
			ws.guided.set_layer_visible(str(layer), false)
			break
	await _shot(slug, 6, "layers")
	ws.queue_free()
	await get_tree().process_frame
