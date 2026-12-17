extends CanvasLayer
## Guided mode UI: step scrubber along the bottom, layer panel (Tab), key hints, the step's station and tool.

signal back_requested

const Units = preload("res://scripts/units.gd")

var guided: Node3D
var title: Label
var step_label: Label
var detail: Label
var slider: HSlider
var layer_panel: PanelContainer
var layer_boxes: Dictionary = {}  # layer -> CheckBox
var hint: Label
var _updating: bool = false


func setup(g: Node3D) -> void:
	guided = g
	var root := Control.new()
	root.set_anchors_preset(Control.PRESET_FULL_RECT)
	root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(root)

	title = Label.new()
	title.name = "Title"
	title.position = Vector2(16, 10)
	title.add_theme_font_size_override("font_size", 22)
	root.add_child(title)

	var bar := PanelContainer.new()
	bar.name = "Scrubber"
	bar.set_anchors_preset(Control.PRESET_BOTTOM_WIDE)
	bar.offset_top = -92
	root.add_child(bar)
	var col := VBoxContainer.new()
	bar.add_child(col)
	step_label = Label.new()
	step_label.name = "StepLabel"
	col.add_child(step_label)
	detail = Label.new()
	detail.name = "StepDetail"
	col.add_child(detail)
	var row := HBoxContainer.new()
	col.add_child(row)
	row.add_child(_button("|<", "step_first_btn", func(): guided.set_step(0)))
	row.add_child(_button("<", "step_prev_btn", func(): guided.set_step(guided.step - 1)))
	slider = HSlider.new()
	slider.name = "StepSlider"
	slider.min_value = 0
	slider.max_value = guided.step_count()
	slider.step = 1
	slider.focus_mode = Control.FOCUS_NONE
	slider.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	slider.value_changed.connect(_on_slider)
	row.add_child(slider)
	row.add_child(_button(">", "step_next_btn", func(): guided.set_step(guided.step + 1)))
	row.add_child(_button(">|", "step_last_btn", func(): guided.set_step(guided.step_count())))

	layer_panel = PanelContainer.new()
	layer_panel.name = "LayerPanel"
	layer_panel.position = Vector2(16, 56)
	layer_panel.visible = false
	root.add_child(layer_panel)
	var lcol := VBoxContainer.new()
	layer_panel.add_child(lcol)
	var head := Label.new()
	head.text = "Layers"
	lcol.add_child(head)
	for lname in guided.layer_names():
		var n: int = guided.nodes_in_layer(str(lname)).size()
		if n == 0:
			continue
		var box := CheckBox.new()
		box.name = "Layer_" + str(lname)
		box.text = "%s (%d)" % [str(lname), n]
		box.button_pressed = true
		box.focus_mode = Control.FOCUS_NONE
		box.toggled.connect(func(on: bool): guided.set_layer_visible(str(lname), on))
		lcol.add_child(box)
		layer_boxes[str(lname)] = box

	hint = Label.new()
	hint.name = "Hints"
	hint.position = Vector2(16, 0)
	hint.set_anchors_preset(Control.PRESET_BOTTOM_LEFT)
	hint.offset_top = -124
	hint.text = "WASD walk, mouse look, E use station, Tab layers, X exploded, V dimensions, , . step, Backspace job board"
	root.add_child(hint)

	guided.step_changed.connect(_on_step)
	title.text = str(guided.data["name"])
	_on_step(guided.step)


func _button(text: String, node_name: String, cb: Callable) -> Button:
	var b := Button.new()
	b.text = text
	b.name = node_name
	b.focus_mode = Control.FOCUS_NONE
	b.pressed.connect(cb)
	return b


func _on_slider(v: float) -> void:
	if not _updating:
		guided.set_step(int(v))


func _on_step(n: int) -> void:
	_updating = true
	slider.value = n
	_updating = false
	var total: int = guided.step_count()
	if n == 0:
		step_label.text = "Step 0 / %d: nothing built yet" % total
		detail.text = ""
		return
	var s: Dictionary = guided.current_step()
	step_label.text = "Step %d / %d: %s" % [n, total, str(s["title"])]
	var tool_name: String = "" if s["tool"] == null else str(s["tool"])
	detail.text = "Station: %s   Tool: %s   About %d min   Parts shown: %d" % [
		str(s["station"]), tool_name, int(s["est_minutes"]), int(s["visible_parts"])]


func _unhandled_input(event: InputEvent) -> void:
	if event.is_action_pressed("toggle_layers"):
		layer_panel.visible = not layer_panel.visible
	elif event.is_action_pressed("toggle_exploded"):
		guided.set_exploded(not guided.exploded)
	elif event.is_action_pressed("toggle_dimensions"):
		guided.set_dimensions_visible(not guided.dimensions_visible())
	elif event.is_action_pressed("step_next"):
		guided.set_step(guided.step + 1)
	elif event.is_action_pressed("step_prev"):
		guided.set_step(guided.step - 1)
	elif event.is_action_pressed("step_first"):
		guided.set_step(0)
	elif event.is_action_pressed("step_last"):
		guided.set_step(guided.step_count())
	elif event.is_action_pressed("back_to_board"):
		back_requested.emit()
