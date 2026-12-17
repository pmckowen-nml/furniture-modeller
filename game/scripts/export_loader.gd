extends RefCounted
## Loads `furniture-game/2` exports: bundled under res://data/, or over HTTP (see job_board.gd).

const FORMAT := "furniture-game/2"
const DATA_DIR := "res://data/"


## Entries of the bundled index: [{slug, name, file, parts, steps}].
static func bundled_entries() -> Array:
	var index: Variant = _read_json(DATA_DIR + "index.json")
	if typeof(index) != TYPE_DICTIONARY:
		return []
	return index.get("designs", [])


static func load_bundled(slug: String) -> Dictionary:
	var data: Variant = _read_json(DATA_DIR + slug + ".json")
	return data if typeof(data) == TYPE_DICTIONARY else {}


static func load_file(path: String) -> Dictionary:
	var data: Variant = _read_json(path)
	return data if typeof(data) == TYPE_DICTIONARY else {}


static func parse(text: String) -> Dictionary:
	var data: Variant = JSON.parse_string(text)
	return data if typeof(data) == TYPE_DICTIONARY else {}


static func _read_json(path: String) -> Variant:
	var file := FileAccess.open(path, FileAccess.READ)
	if file == null:
		return null
	return JSON.parse_string(file.get_as_text())


## Problems that stop the game from using an export; empty when it is usable.
static func problems(data: Dictionary) -> Array[String]:
	var out: Array[String] = []
	if data.get("format", "") != FORMAT:
		out.append("format is %s, expected %s" % [str(data.get("format", "")), FORMAT])
		return out
	for key in ["overall_mm", "layers", "parts", "steps"]:
		if not data.has(key):
			out.append("missing " + key)
	if not out.is_empty():
		return out
	var ids := {}
	for part in data["parts"]:
		ids[part["id"]] = true
	for step in data["steps"]:
		for pid in step["parts"]:
			if not ids.has(pid):
				out.append("step %s lists part %s that is not in parts" % [str(step["id"]), str(pid)])
	return out
