extends RefCounted
## Input actions, registered in code so project.godot carries no serialised events.
## Keyboard and mouse (trackpad) work everywhere; Tab layers, X exploded, E use a station, arrows look and step.

static func ensure() -> void:
	_key("move_forward", [KEY_W])
	_key("move_back", [KEY_S])
	_key("move_left", [KEY_A])
	_key("move_right", [KEY_D])
	_key("look_left", [KEY_LEFT])
	_key("look_right", [KEY_RIGHT])
	_key("look_up", [KEY_UP])
	_key("look_down", [KEY_DOWN])
	_key("interact", [KEY_E])
	_key("toggle_layers", [KEY_TAB])
	_key("toggle_exploded", [KEY_X])
	_key("step_next", [KEY_PERIOD, KEY_BRACKETRIGHT])
	_key("step_prev", [KEY_COMMA, KEY_BRACKETLEFT])
	_key("step_first", [KEY_HOME])
	_key("step_last", [KEY_END])
	_key("toggle_dimensions", [KEY_V])
	_key("back_to_board", [KEY_BACKSPACE])
	_key("release_mouse", [KEY_ESCAPE])


static func _key(action: String, keys: Array) -> void:
	if not InputMap.has_action(action):
		InputMap.add_action(action)
	if not InputMap.action_get_events(action).is_empty():
		return
	for k in keys:
		var ev := InputEventKey.new()
		ev.physical_keycode = k
		InputMap.action_add_event(action, ev)
