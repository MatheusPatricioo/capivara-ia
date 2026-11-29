class_name CapybaraHome
extends Node

## Keeps the parent capybara inside her house while she is asleep: the world opened before
## the brain, or the brain is still loading her model. She waits hidden at the door and,
## when the brain says she is awake, steps out and starts her day. If the brain goes away,
## she walks back home and goes inside again. It only follows Brain.awake_changed: no AI
## logic lives here.

const HOME_POINT_ID: StringName = &"dog_house"

## How far she walks out of the door before strolling on her own, in meters.
@export var step_out_distance: float = 2.0

var _is_going_home: bool = false

@onready var _capybara: Capybara = get_parent() as Capybara
@onready var _wander: CapybaraWander = $"../Wander" as CapybaraWander


func _ready() -> void:
	Brain.awake_changed.connect(_on_awake_changed)
	_capybara.destination_reached.connect(_on_destination_reached)
	# Deferred: the house is further down the world scene and may not be in the tree yet.
	_start_inside.call_deferred()


## The brain may already be awake when the world opens (it lives without the world).
func _start_inside() -> void:
	if Brain.is_awake():
		return
	var home: InteractionPoint = _capybara.find_interaction_point(HOME_POINT_ID)
	if home == null:
		return
	_wander.hold()
	_capybara.global_position = home.global_position
	_capybara.visible = false


func _on_awake_changed(is_awake: bool) -> void:
	if is_awake:
		_step_out()
	else:
		_go_home()


## She appears at the door and walks a few steps away from the house; strolling takes
## over when she gets there.
func _step_out() -> void:
	_is_going_home = false
	_wander.release()
	if _capybara.visible:
		_wander.resume()
		return
	_capybara.visible = true
	var home: InteractionPoint = _capybara.find_interaction_point(HOME_POINT_ID)
	var outward: Vector3 = home.global_position - home.look_target()
	outward.y = 0.0
	_capybara.walk_to(home.global_position + outward.normalized() * step_out_distance)


func _go_home() -> void:
	if not _capybara.visible:
		return
	_wander.hold()
	_is_going_home = _capybara.go_to_point(HOME_POINT_ID)


func _on_destination_reached() -> void:
	if not _is_going_home:
		return
	_is_going_home = false
	_capybara.visible = false
