extends Node
## Entry point: the job board, then the workshop for the chosen design. Backspace returns to the board.
## User args: --design=SLUG opens a bundled design directly; --api=URL sets the API base.

const Actions = preload("res://scripts/actions.gd")
const JobBoard = preload("res://scripts/job_board.gd")
const Workshop = preload("res://scripts/workshop.gd")
const ExportLoader = preload("res://scripts/export_loader.gd")

var _current: Node


func _ready() -> void:
	Actions.ensure()
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--design="):
			var data: Dictionary = ExportLoader.load_bundled(arg.substr(9))
			if not data.is_empty():
				_open(data)
				return
	_show_board()


func _swap(node: Node) -> void:
	if _current != null:
		_current.queue_free()
	_current = node
	add_child(node)


func _show_board() -> void:
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	var board: Control = JobBoard.new()
	board.name = "JobBoard"
	board.chosen.connect(_open)
	_swap(board)


func _open(data: Dictionary) -> void:
	var ws: Node3D = Workshop.new()
	ws.name = "Workshop"
	ws.back_requested.connect(_show_board)
	_swap(ws)
	ws.open(data)
