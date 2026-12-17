extends Control
## Job board: lists the designs. Bundled exports always; the API too when a base URL is set
## (env FURNITURE_API or the user arg --api=URL). The API serves GET {base}/designs (a list of
## {slug, name}) and GET {base}/designs/{slug}/export.game (a furniture-game/2 document).

signal chosen(export_data: Dictionary)

const ExportLoader = preload("res://scripts/export_loader.gd")

var entries: Array = []  # [{slug, name, source, parts, steps}]
var base_url: String = ""
var list_box: VBoxContainer
var status: Label


static func api_base() -> String:
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--api="):
			return arg.substr(6).rstrip("/")
	return OS.get_environment("FURNITURE_API").rstrip("/")


## Rows from the bundled index.
static func bundled_rows() -> Array:
	var rows: Array = []
	for e in ExportLoader.bundled_entries():
		rows.append({"slug": str(e["slug"]), "name": str(e["name"]), "source": "bundled", "parts": int(e["parts"]),
				"steps": int(e["steps"])})
	return rows


func _ready() -> void:
	set_anchors_preset(Control.PRESET_FULL_RECT)
	var bg := ColorRect.new()
	bg.color = Color(0.12, 0.13, 0.16)
	bg.set_anchors_preset(Control.PRESET_FULL_RECT)
	add_child(bg)
	var col := VBoxContainer.new()
	col.position = Vector2(60, 40)
	col.custom_minimum_size = Vector2(900, 0)
	add_child(col)
	var title := Label.new()
	title.text = "Job board"
	title.add_theme_font_size_override("font_size", 36)
	col.add_child(title)
	status = Label.new()
	status.name = "Status"
	col.add_child(status)
	list_box = VBoxContainer.new()
	list_box.name = "List"
	col.add_child(list_box)
	base_url = api_base()
	refresh()


func refresh() -> void:
	entries = bundled_rows()
	status.text = "Bundled designs" if base_url == "" else "Bundled designs; asking %s" % base_url
	_rebuild()
	if base_url != "":
		var req := HTTPRequest.new()
		add_child(req)
		req.request_completed.connect(_on_list.bind(req))
		if req.request(base_url + "/designs") != OK:
			status.text = "API request failed; showing bundled designs"


func _on_list(result: int, code: int, _headers: PackedStringArray, body: PackedByteArray, req: HTTPRequest) -> void:
	req.queue_free()
	if result != HTTPRequest.RESULT_SUCCESS or code != 200:
		status.text = "API unreachable (%d); showing bundled designs" % code
		return
	var parsed: Variant = JSON.parse_string(body.get_string_from_utf8())
	if typeof(parsed) != TYPE_ARRAY:
		status.text = "API reply not understood; showing bundled designs"
		return
	var known := {}
	for e in entries:
		known[e["slug"]] = true
	for item in parsed:
		if typeof(item) == TYPE_DICTIONARY and item.has("slug") and not known.has(str(item["slug"])):
			entries.append({"slug": str(item["slug"]), "name": str(item.get("name", item["slug"])), "source": "api",
					"parts": 0, "steps": 0})
	status.text = "Bundled designs and %s" % base_url
	_rebuild()


func _rebuild() -> void:
	for c in list_box.get_children():
		c.queue_free()
	for e in entries:
		var b := Button.new()
		b.name = "Job_" + str(e["slug"])
		var detail: String = "%d parts, %d steps" % [int(e["parts"]), int(e["steps"])] if int(e["parts"]) > 0 else "from the API"
		b.text = "%s   (%s)" % [str(e["name"]), detail]
		b.alignment = HORIZONTAL_ALIGNMENT_LEFT
		b.custom_minimum_size = Vector2(0, 44)
		b.pressed.connect(_choose.bind(e))
		list_box.add_child(b)


func _choose(entry: Dictionary) -> void:
	if entry["source"] == "bundled":
		chosen.emit(ExportLoader.load_bundled(str(entry["slug"])))
		return
	var req := HTTPRequest.new()
	add_child(req)
	req.request_completed.connect(_on_export.bind(req))
	if req.request("%s/designs/%s/export.game" % [base_url, str(entry["slug"])]) != OK:
		status.text = "Could not request the export"


func _on_export(result: int, code: int, _headers: PackedStringArray, body: PackedByteArray, req: HTTPRequest) -> void:
	req.queue_free()
	var data: Dictionary = ExportLoader.parse(body.get_string_from_utf8()) if result == HTTPRequest.RESULT_SUCCESS and code == 200 else {}
	var problems: Array[String] = ExportLoader.problems(data)
	if problems.is_empty():
		chosen.emit(data)
	else:
		status.text = "Export refused: " + "; ".join(problems) if not data.is_empty() else "Export request failed (%d)" % code
