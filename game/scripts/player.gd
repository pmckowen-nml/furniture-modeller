extends Node3D
## First person on foot; orbit only while at a station. Keyboard and mouse or trackpad.
## Walk: WASD, mouse or arrow keys look. Orbit: mouse or arrow keys rotate, wheel or W/S zoom, E or Esc to step away.

signal mode_changed(mode: String)

const EYE := 1.65
const SPEED := 3.0
const LOOK := 0.0025
const KEY_LOOK := 1.8

var camera: Camera3D
var mode: String = "walk"  # "walk" or "orbit"
var station: String = ""
var yaw: float = 0.0
var pitch: float = 0.0
var pivot: Vector3 = Vector3.ZERO
var distance: float = 3.0
var bounds: Rect2 = Rect2(-5.5, -4.5, 11.0, 9.0)  # walkable floor, x and z
var _stand: Vector3 = Vector3.ZERO
var _dragging: bool = false


func _ready() -> void:
	camera = Camera3D.new()
	camera.name = "Camera"
	camera.fov = 70.0
	camera.near = 0.05
	camera.far = 80.0
	add_child(camera)
	camera.current = true
	position = Vector3(0.0, 0.0, 4.0)
	_apply()


func enter_station(station_name: String, focus: Vector3, view_distance: float) -> void:
	_stand = position
	station = station_name
	pivot = focus
	distance = view_distance
	pitch = -0.35
	yaw = 0.0
	mode = "orbit"
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	_apply()
	mode_changed.emit(mode)


func leave_station() -> void:
	if mode != "orbit":
		return
	position = _stand
	station = ""
	mode = "walk"
	pitch = 0.0
	_apply()
	mode_changed.emit(mode)


func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventMouseMotion:
		var motion := event as InputEventMouseMotion
		if mode == "walk" and Input.mouse_mode == Input.MOUSE_MODE_CAPTURED:
			_look(motion.relative * LOOK)
		elif mode == "orbit" and (_dragging or Input.mouse_mode == Input.MOUSE_MODE_CAPTURED):
			_look(motion.relative * LOOK)
	elif event is InputEventMouseButton:
		var button := event as InputEventMouseButton
		if button.button_index == MOUSE_BUTTON_LEFT:
			_dragging = button.pressed
			if mode == "walk" and button.pressed:
				Input.mouse_mode = Input.MOUSE_MODE_CAPTURED
		elif mode == "orbit" and button.pressed:
			if button.button_index == MOUSE_BUTTON_WHEEL_UP:
				distance = maxf(0.6, distance * 0.92)
			elif button.button_index == MOUSE_BUTTON_WHEEL_DOWN:
				distance = minf(12.0, distance * 1.08)
	elif event is InputEventMagnifyGesture:
		var pinch := event as InputEventMagnifyGesture
		distance = clampf(distance / pinch.factor, 0.6, 12.0)
	elif event is InputEventPanGesture:
		var pan := event as InputEventPanGesture
		_look(pan.delta * 0.02)
	elif event.is_action_pressed("release_mouse"):
		if Input.mouse_mode == Input.MOUSE_MODE_CAPTURED:
			Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
		elif mode == "orbit":
			leave_station()


func _look(d: Vector2) -> void:
	yaw -= d.x
	pitch = clampf(pitch - d.y, -1.45, 1.45)
	_apply()


func _process(delta: float) -> void:
	var look := Vector2(Input.get_axis("look_left", "look_right"), Input.get_axis("look_up", "look_down"))
	if look != Vector2.ZERO:
		_look(look * KEY_LOOK * delta)
	var move := Input.get_vector("move_left", "move_right", "move_forward", "move_back")
	if mode == "walk" and move != Vector2.ZERO:
		var dir: Vector3 = Basis(Vector3.UP, yaw) * Vector3(move.x, 0.0, move.y)
		position += dir * SPEED * delta
		position.x = clampf(position.x, bounds.position.x, bounds.end.x)
		position.z = clampf(position.z, bounds.position.y, bounds.end.y)
		_apply()
	elif mode == "orbit" and move.y != 0.0:
		distance = clampf(distance + move.y * 2.0 * delta, 0.6, 12.0)
		_apply()


func _apply() -> void:
	if camera == null:
		return
	if mode == "walk":
		camera.position = Vector3(0.0, EYE, 0.0)
		camera.rotation = Vector3(pitch, yaw, 0.0)
	else:
		var offset := Vector3(0.0, 0.0, distance)
		offset = Basis(Vector3.RIGHT, pitch) * offset
		offset = Basis(Vector3.UP, yaw) * offset
		# Camera is a child of this node, which stays where the player stood: place it in local space.
		camera.global_position = pivot + offset
		camera.look_at(pivot, Vector3.UP)
