extends Node
## A scripted walk for a silent demo clip. Run in movie mode so every frame is drawn at a fixed rate:
##   godot --rendering-driver opengl3 --rendering-method gl_compatibility --resolution 1280x720 \
##         --write-movie OUT.avi --fixed-fps 30 --path game res://scenes/walk.tscn -- [--design=SLUG]
## Walks the shop past the machines, then orbits the piece while the steps play from the first to the last.

const ExportLoader = preload("res://scripts/export_loader.gd")
const Workshop = preload("res://scripts/workshop.gd")
const Actions = preload("res://scripts/actions.gd")

const FPS := 30.0
## Walk keys: [seconds, x, z, yaw, pitch]. The camera moves on a smooth curve through them.
const KEYS := [
	[0.0, 0.0, 4.4, 0.0, -0.08],
	[3.0, -1.5, 2.6, 0.55, -0.10],
	[6.0, -2.8, -1.2, 0.35, -0.16],
	[9.0, -1.0, -2.2, -0.15, -0.20],
	[12.0, 1.6, -1.6, -0.25, -0.22],
	[15.0, 2.8, -0.6, -1.25, -0.16],
	[18.0, 2.4, 2.0, -2.2, -0.14],
	[21.0, 0.6, 3.2, -3.6, -0.14],
	[24.0, -1.8, 2.8, -4.3, -0.14],
	[27.0, -0.4, 3.0, -6.2, -0.12],
]
const ORBIT_SECONDS := 16.0

var ws: Node3D
var frame: int = 0
var total_steps: int = 0


func _ready() -> void:
	Actions.ensure()
	var slug: String = "steel-bench"
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--design="):
			slug = arg.substr(9)
	ws = Workshop.new()
	add_child(ws)
	ws.open(ExportLoader.load_bundled(slug))
	ws.hud.visible = false
	ws.guided.set_dimensions_visible(false)
	for sname in ws.stations:
		ws.stations[sname].get_node("Label").visible = false
		ws.stations[sname].get_node("Marker").visible = false
	ws.set_process(false)
	ws.set_process_unhandled_input(false)
	total_steps = ws.guided.step_count()
	ws.guided.set_step(total_steps)


func _smooth(t: float) -> float:
	return t * t * (3.0 - 2.0 * t)


func _process(_delta: float) -> void:
	for sname in ws.stations:
		ws.stations[sname].get_node("Marker").visible = false
	var t: float = float(frame) / FPS
	frame += 1
	var walk_end: float = float(KEYS[KEYS.size() - 1][0])
	if t <= walk_end:
		var i: int = 0
		while i < KEYS.size() - 2 and t > float(KEYS[i + 1][0]):
			i += 1
		var a: Array = KEYS[i]
		var b: Array = KEYS[i + 1]
		var k: float = _smooth(clampf((t - float(a[0])) / (float(b[0]) - float(a[0])), 0.0, 1.0))
		ws.player.position = Vector3(lerpf(float(a[1]), float(b[1]), k), 0.0, lerpf(float(a[2]), float(b[2]), k))
		ws.player.yaw = lerpf(float(a[3]), float(b[3]), k)
		ws.player.pitch = lerpf(float(a[4]), float(b[4]), k)
		ws.player._apply()
		return
	var u: float = (t - walk_end) / ORBIT_SECONDS
	if u >= 1.0:
		get_tree().quit(0)
		return
	if ws.player.mode != "orbit":
		ws.go_to("plan-plinth")
		ws.guided.set_step(1)
	# First 70 %: the piece goes together step by step. Last 30 %: it comes apart in the exploded view.
	var build: float = clampf(u / 0.7, 0.0, 1.0)
	ws.guided.set_step(clampi(1 + int(build * float(total_steps)), 1, total_steps))
	if u > 0.78 and not ws.guided.exploded:
		ws.guided.set_exploded(true, true)
	ws.player.yaw = 0.5 + u * TAU * 0.85
	ws.player.pitch = -0.28
	ws.player._apply()
