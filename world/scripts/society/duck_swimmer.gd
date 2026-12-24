class_name DuckSwimmer
extends Node3D

## Antônio, the duckling: he swims about the pond and now and then waddles out onto its bank
## for a little while, then back into the water. His territory is the pond and its bank.
## The society never walks him (he is driven_elsewhere); his model's ModelAnimator turns him
## and plays walk or idle as he moves.

enum State { SWIM, TO_BANK, ON_BANK, TO_WATER }

@export var pond: Node3D
## He swims within this distance of the pond's middle, in meters (the water is 3.6 m wide).
@export var swim_radius: float = 1.0
## Inside this distance of the middle, along either side, he is in the water.
@export var water_half_size: float = 1.35
@export var swim_speed: float = 0.35
@export var walk_speed: float = 0.45
## How far below the water his feet go, so he floats with his body above it.
@export var float_depth: float = 0.08
@export var swim_seconds_min: float = 20.0
@export var swim_seconds_max: float = 45.0
@export var bank_seconds_min: float = 4.0
@export var bank_seconds_max: float = 9.0

## His body's origin stands this far above his feet (the society's bodies are 1.2 m capsules).
const FEET_BELOW_ORIGIN: float = 0.6

var state: State = State.SWIM
var _target: Vector3
var _seconds_left: float = 0.0
var _water_y: float = 0.0


func _ready() -> void:
	_water_y = (pond.get_node("WaterSurface") as Node3D).global_position.y
	global_position = _middle() + Vector3(0, _water_y - float_depth + FEET_BELOW_ORIGIN, 0)
	_start(State.SWIM)


func _physics_process(delta: float) -> void:
	var to_target: Vector3 = _target - global_position
	to_target.y = 0.0
	var speed: float = swim_speed if state == State.SWIM or state == State.TO_WATER else walk_speed
	if state == State.ON_BANK:
		speed = 0.0
	if to_target.length() > 0.05:
		global_position += to_target.normalized() * minf(speed * delta, to_target.length())
	elif state == State.SWIM:
		_target = _swim_point()
	elif state == State.TO_BANK:
		_start(State.ON_BANK)
	elif state == State.TO_WATER:
		_start(State.SWIM)
	_seconds_left -= delta
	if _seconds_left <= 0.0 and state == State.SWIM:
		_start(State.TO_BANK)
	elif _seconds_left <= 0.0 and state == State.ON_BANK:
		_start(State.TO_WATER)
	var feet_y: float = _water_y - float_depth if _in_water() else 0.0
	global_position.y = move_toward(global_position.y, feet_y + FEET_BELOW_ORIGIN, delta * 0.6)


func _start(new_state: State) -> void:
	state = new_state
	match state:
		State.SWIM:
			_target = _swim_point()
			_seconds_left = randf_range(swim_seconds_min, swim_seconds_max)
		State.TO_BANK:
			_target = _bank_point()
		State.ON_BANK:
			_seconds_left = randf_range(bank_seconds_min, bank_seconds_max)
		State.TO_WATER:
			_target = _swim_point()


func _middle() -> Vector3:
	return Vector3(pond.global_position.x, 0.0, pond.global_position.z)


func _swim_point() -> Vector3:
	var angle: float = randf() * TAU
	return _middle() + Vector3(cos(angle), 0.0, sin(angle)) * randf_range(0.2, swim_radius)


## The pond's arrival point (where the capybara drinks), a little to either side.
func _bank_point() -> Vector3:
	var arrival: Node3D = pond.get_node("ArrivalPoint") as Node3D
	var out: Vector3 = arrival.global_position - _middle()
	out.y = 0.0
	var side: Vector3 = out.normalized().cross(Vector3.UP)
	return Vector3(arrival.global_position.x, 0.0, arrival.global_position.z) + side * randf_range(-0.6, 0.6)


func _in_water() -> bool:
	var from_middle: Vector3 = global_position - _middle()
	return absf(from_middle.x) < water_half_size and absf(from_middle.z) < water_half_size
