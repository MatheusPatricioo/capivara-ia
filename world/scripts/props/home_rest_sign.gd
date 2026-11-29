extends Label3D

## A small sign floating over the house while the capybara is inside: "z z z" while she
## sleeps (at night, or while the brain is off or still waking up) and "…" while she
## shelters from the rain, pensive. It bobs and breathes softly. It only shows the state
## of CapybaraHome and the brain: no AI logic lives here.

const SLEEPING_TEXT: String = "z z z"
const PENSIVE_TEXT: String = "…"
## The ellipsis is a thin glyph: it needs a bigger size to read like the "z z z".
const SLEEPING_FONT_SIZE: int = 64
const PENSIVE_FONT_SIZE: int = 140
## Its dots sit on the baseline, low over the roof: lifted to float where the "z z z" does.
const PENSIVE_LIFT: float = 0.3
## Up and down, in meters, and how long one breath takes, in seconds.
const BOB_HEIGHT: float = 0.08
const BREATH_SECONDS: float = 2.6
const MIN_ALPHA: float = 0.45

var _home: CapybaraHome = null
var _rest_position: Vector3
var _seconds: float = 0.0
var _lift: float = 0.0


func _ready() -> void:
	_rest_position = position
	billboard = BaseMaterial3D.BILLBOARD_ENABLED
	no_depth_test = false
	hide()
	Brain.rest_changed.connect(func(_rest: StringName) -> void: _update_text())
	Brain.awake_changed.connect(func(_is_awake: bool) -> void: _update_text())
	# Deferred: the capybara and her home may come later in the world scene.
	_find_home.call_deferred()


func _find_home() -> void:
	_home = get_tree().get_first_node_in_group(CapybaraHome.GROUP) as CapybaraHome
	if _home == null:
		return
	_home.inside_changed.connect(_on_inside_changed)
	_on_inside_changed(_home.is_inside())


func _on_inside_changed(is_inside: bool) -> void:
	visible = is_inside
	_update_text()


func _update_text() -> void:
	var is_pensive: bool = Brain.is_awake() and Brain.rest() == Brain.REST_SHELTERING
	text = PENSIVE_TEXT if is_pensive else SLEEPING_TEXT
	font_size = PENSIVE_FONT_SIZE if is_pensive else SLEEPING_FONT_SIZE
	_lift = PENSIVE_LIFT if is_pensive else 0.0


func _process(delta: float) -> void:
	if not visible:
		return
	_seconds += delta
	var breath: float = (sin(_seconds * TAU / BREATH_SECONDS) + 1.0) / 2.0
	position = _rest_position + Vector3.UP * (_lift + BOB_HEIGHT * breath)
	modulate.a = lerpf(MIN_ALPHA, 1.0, breath)
