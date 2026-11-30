class_name CapybaraHome
extends Node

## Keeps the parent capybara inside her house while she cannot be out:
## - the brain is offline or still loading her model (Brain.awake_changed);
## - the brain says it is night and she sleeps, or it rains and she shelters (Brain.rest_changed).
##   Some nights she stays up (REST_NIGHT_OWL) and goes out like by day.
## She waits hidden at the door. When she may go out, she steps out and starts strolling;
## when she must go back, she walks home and goes inside. When she chose to watch the rain
## from the gazebo (REST_IN_GAZEBO), she walks there instead and stays, visible. If her creator talks to her
## while she is inside, she comes to the door to answer (her speech balloon needs her
## visible) and goes back in when the conversation ends. It only follows the brain's
## signals: no AI logic lives here.

## Emitted when she disappears into the house (true) or shows up again (false), like
## for the sign over the house.
signal inside_changed(is_inside: bool)

const GROUP: StringName = &"capybara_home"
const HOME_POINT_ID: StringName = &"dog_house"
const GAZEBO_POINT_ID: StringName = &"gazebo"

## How far she walks out of the door before strolling on her own, in meters.
@export var step_out_distance: float = 2.0

var _is_inside: bool = false
var _is_going_home: bool = false

@onready var _capybara: Capybara = get_parent() as Capybara
@onready var _wander: CapybaraWander = $"../Wander" as CapybaraWander
@onready var _listening: CapybaraListening = $"../Listening" as CapybaraListening


func _ready() -> void:
	add_to_group(GROUP)
	Brain.awake_changed.connect(func(_is_awake: bool) -> void: _refresh())
	Brain.rest_changed.connect(func(_rest: StringName) -> void: _refresh())
	_capybara.destination_reached.connect(_on_destination_reached)
	_listening.listening_started.connect(_on_listening_started)
	_listening.listening_finished.connect(_on_listening_finished)
	# Deferred: the house is further down the world scene and may not be in the tree yet.
	_start_inside.call_deferred()


func is_inside() -> bool:
	return _is_inside


## Out only when the brain can think and she is up on a dry day or night.
func may_go_out() -> bool:
	var rest: StringName = Brain.rest()
	return Brain.is_awake() and (rest == Brain.REST_AWAKE or rest == Brain.REST_NIGHT_OWL)


## Watching the rain from the gazebo: outside the house, but not free to stroll.
func belongs_in_gazebo() -> bool:
	return Brain.is_awake() and Brain.rest() == Brain.REST_IN_GAZEBO


## The brain may already be awake on a sunny day when the world opens.
func _start_inside() -> void:
	if may_go_out():
		return
	var home: InteractionPoint = _capybara.find_interaction_point(HOME_POINT_ID)
	if home == null:
		return
	_wander.hold()
	_capybara.global_position = home.global_position
	_set_inside(true)
	if belongs_in_gazebo():
		_go_to_gazebo()


## Where she belongs now, by the brain's last word: out, in the gazebo or at home. Also
## called when a take's script hands her back.
func refresh() -> void:
	_refresh()


## A take's script may start while she is inside (at night, in the rain): she shows up at
## the door to play it. refresh() at its end sends her back in if she must stay home.
func come_out_for_script() -> void:
	_is_going_home = false
	if _is_inside:
		_set_inside(false)


func _refresh() -> void:
	if _capybara.is_scripted:
		return
	if may_go_out():
		_step_out()
	elif belongs_in_gazebo():
		_go_to_gazebo()
	else:
		_go_home()


## She appears at the door and walks a few steps away from the house; strolling takes
## over when she gets there.
func _step_out() -> void:
	_is_going_home = false
	_wander.release()
	if not _is_inside:
		_wander.resume()
		return
	_set_inside(false)
	var home: InteractionPoint = _capybara.find_interaction_point(HOME_POINT_ID)
	var outward: Vector3 = home.global_position - home.look_target()
	outward.y = 0.0
	_capybara.walk_to(home.global_position + outward.normalized() * step_out_distance)


## She leaves the house through the door (if inside) and walks to the gazebo, where she
## stays until the rain or the night changes her plans.
func _go_to_gazebo() -> void:
	_is_going_home = false
	_wander.hold()
	if _is_inside:
		_set_inside(false)
	_capybara.go_to_point(GAZEBO_POINT_ID)


func _go_home() -> void:
	if _is_inside or _is_going_home:
		return
	_wander.hold()
	_is_going_home = _capybara.go_to_point(HOME_POINT_ID)


func _on_destination_reached() -> void:
	if not _is_going_home or _capybara.is_scripted:
		return
	_is_going_home = false
	_set_inside(true)


## At the door to answer her creator, without leaving the house for good.
func _on_listening_started() -> void:
	if _is_inside:
		_capybara.visible = true
		inside_changed.emit(false)


## Back inside if she still must stay home; listening also stopped a walk home (or to
## the gazebo) midway.
func _on_listening_finished() -> void:
	if may_go_out():
		return
	if belongs_in_gazebo():
		_capybara.go_to_point(GAZEBO_POINT_ID)
		return
	if _is_inside:
		_set_inside(true)
	elif _is_going_home:
		_capybara.go_to_point(HOME_POINT_ID)


func _set_inside(is_inside: bool) -> void:
	_is_inside = is_inside
	_capybara.visible = not is_inside
	inside_changed.emit(is_inside)
