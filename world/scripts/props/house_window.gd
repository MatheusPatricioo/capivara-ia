class_name HouseWindow
extends Node3D

## The little window on the side of her house. While she waits for the rain at the window
## (REST_AT_WINDOW) and is inside, a copy of her model peeks out of it and slowly looks
## around at the rain. The real capybara stays hidden inside, as with any rest at home;
## when she comes to the door to talk with her creator, the window empties. It only shows
## the brain's state: no AI logic lives here.

## How far she turns her head to each side while watching the rain, in degrees.
@export var look_around_degrees: float = 14.0
## Seconds for one look from one side to the other and back.
@export var look_around_seconds: float = 7.0

var _home: CapybaraHome = null
var _seconds: float = 0.0
var _resting_rotation_y: float = 0.0

@onready var _peeking_capybara: Node3D = $PeekingCapybara


func _ready() -> void:
	_resting_rotation_y = _peeking_capybara.rotation.y
	_peeking_capybara.hide()
	Brain.rest_changed.connect(func(_rest: StringName) -> void: _refresh())
	Brain.awake_changed.connect(func(_is_awake: bool) -> void: _refresh())
	# Deferred: the capybara and her home may come later in the world scene.
	_find_home.call_deferred()


func _find_home() -> void:
	_home = get_tree().get_first_node_in_group(CapybaraHome.GROUP) as CapybaraHome
	if _home == null:
		return
	_home.inside_changed.connect(func(_is_inside: bool) -> void: _refresh())
	_refresh()


func _refresh() -> void:
	var is_inside: bool = _home != null and _home.is_inside()
	var is_at_window: bool = Brain.is_awake() and Brain.rest() == Brain.REST_AT_WINDOW
	_peeking_capybara.visible = is_inside and is_at_window


func _process(delta: float) -> void:
	if not _peeking_capybara.visible:
		return
	_seconds += delta
	var swing: float = sin(_seconds * TAU / look_around_seconds)
	_peeking_capybara.rotation.y = _resting_rotation_y + deg_to_rad(look_around_degrees) * swing
