extends RefCounted
## Unit and axis helpers. The export is in millimetres with x width, y depth (front 0), z height.
## World space is metres, Y up, and the front of a piece faces +Z: world = (x, z, -y).

const MM := 0.001


static func vec(a: Array) -> Vector3:
	return Vector3(float(a[0]), float(a[2]), -float(a[1])) * MM


static func size(a: Array) -> Vector3:
	return Vector3(absf(float(a[0])), absf(float(a[2])), absf(float(a[1]))) * MM


## Centre of a part box in world space.
static func centre(part: Dictionary) -> Vector3:
	var pos: Array = part["pos_mm"]
	var sz: Array = part["size_mm"]
	return vec([float(pos[0]) + float(sz[0]) / 2.0, float(pos[1]) + float(sz[1]) / 2.0, float(pos[2]) + float(sz[2]) / 2.0])


## World axis index (0 x, 1 y, 2 z) of a design axis letter.
static func world_axis(letter: String) -> int:
	match letter:
		"x":
			return 0
		"z":
			return 1
	return 2


## Inches with sixteenth fractions, e.g. 762 mm -> "30 in", 285.75 mm -> "11 1/4 in".
static func inches(mm: float) -> String:
	var sixteenths: int = int(round(mm / 25.4 * 16.0))
	var whole: int = sixteenths >> 4
	var rem: int = sixteenths & 15
	if rem == 0:
		return "%d in" % whole
	var a: int = rem
	var b: int = 16
	while b != 0:
		var t: int = a % b
		a = b
		b = t
	var frac: String = "%d/%d" % [rem / a, 16 / a]
	if whole == 0:
		return "%s in" % frac
	return "%d %s in" % [whole, frac]
