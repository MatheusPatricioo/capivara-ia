class_name PetFollower
extends Node3D

## A four-legged friend loose in the yard (Emily the cat, the wolf): trots after a friend (the
## capybara mother) and stays beside her when she stops. With no friend it lives on its own:
## it walks to one of its favorite spots (on a prop: it hops up), stays there a long while,
## and now and then takes a stroll somewhere in the yard. chase() sends it after another
## animal for a few seconds. No brain, no physics.
## Its model's AnimationPlayer plays "walk" while it moves, sped up with its speed so the paws
## keep up with the ground, and "idle" while it stands; standing a while, it does one of its
## own actions (idle_actions) now and then. QuadrupedGait widens the steps and sways the tail.
## shortcut: walks straight (no navigation, through props), until it gets its own brain.

## One standing action: the animation, and the one that ends it (empty: it ends by itself).
const ACTION_EXIT: Dictionary[StringName, StringName] = {&"sit": &"stand", &"lie_down": &"get_up"}

@export var friend: Node3D
## Where it likes to be, in its friend's space (turns with her), in meters.
@export var offset: Vector3 = Vector3(-0.9, 0.0, 0.2)
@export var max_speed: float = 3.0
@export var catch_up_per_meter: float = 2.0
@export var arrival_tolerance: float = 0.15
@export var turn_speed: float = 6.0
## Ground one loop of "walk" covers at its size, in meters.
@export var walk_cycle_meters: float = 0.4
## Standing actions it picks from, the ones its model has; the first that exist are used.
@export var idle_actions: Array[StringName] = [&"sit", &"lick_paw", &"stretch", &"lie_down", &"ear_twitch"]
## Seconds standing before an action, at random in this range.
@export var idle_seconds_min: float = 3.0
@export var idle_seconds_max: float = 7.0
## How long a held action (sitting, lying) lasts before it gets up again.
@export var hold_seconds: float = 6.0
@export var walk_animation: StringName = &"walk"
@export var idle_animation: StringName = &"idle"
## Seconds walk and idle blend into each other (Eva the snake uncoils over this time).
@export var blend_seconds: float = 0.25
## Its tail's length in its model's own meters (QuadrupedGait keeps the tip above the ground).
@export var tail_length: float = 0.35
## Without a friend: the Marker3Ds it likes to be at, and how long it stays at one.
@export var favorite_spots: Array[NodePath] = []
@export var stay_seconds_min: float = 40.0
@export var stay_seconds_max: float = 90.0
## Chance that the next outing is a stroll to a random point within stroll_radius of the
## yard's middle instead of another favorite spot.
@export var stroll_chance: float = 0.25
@export var stroll_radius: float = 5.0
## Within this distance of a spot up on a prop it hops up (or down, leaving it).
const HOP_DISTANCE: float = 0.5
const HOP_SPEED: float = 2.0
const CHASE_SPEED_GAIN: float = 2.0
## A chase stops this close to its prey: it only tries.
const CHASE_REACH: float = 0.45

var _velocity: Vector3 = Vector3.ZERO
var _target: Vector3 = Vector3.ZERO
var _stay_left: float = 0.0
var _prey: Node3D
var _chase_left: float = 0.0
var _animations: AnimationPlayer
var _gait: QuadrupedGait
var _seconds_to_action: float = 0.0
var _action: StringName = &""
var _action_seconds: float = 0.0
var _exiting: bool = false


func _ready() -> void:
	if friend != null:
		global_position = _spot()
	else:
		_next_outing()
	var players: Array[Node] = find_children("*", "AnimationPlayer", true, false)
	_animations = players[0] as AnimationPlayer if players.size() > 0 else null
	if _animations != null:
		for name: StringName in [walk_animation, idle_animation]:
			if _animations.has_animation(name):
				_animations.get_animation(name).loop_mode = Animation.LOOP_LINEAR
	var skeletons: Array[Node] = find_children("*", "Skeleton3D", true, false)
	if skeletons.size() > 0 and _animations != null and _animations.has_animation(walk_animation):
		var skeleton: Skeleton3D = skeletons[0] as Skeleton3D
		_gait = QuadrupedGait.new()
		_gait.tail_length = tail_length
		skeleton.add_child(_gait)
		var root: Node = _animations.get_node(_animations.root_node)
		_gait.learn_walk(_animations.get_animation(walk_animation), str(root.get_path_to(skeleton)))
	_seconds_to_action = randf_range(idle_seconds_min, idle_seconds_max)


func _physics_process(delta: float) -> void:
	if _prey != null:
		_chase_left -= delta
		if _chase_left <= 0.0 or not is_instance_valid(_prey):
			_prey = null
	var spot: Vector3 = _spot()
	var to_spot: Vector3 = spot - global_position
	to_spot.y = 0.0
	var chasing: bool = _prey != null
	var desired: Vector3 = Vector3.ZERO
	if to_spot.length() > (CHASE_REACH if chasing else arrival_tolerance):
		desired = (to_spot * catch_up_per_meter).limit_length(max_speed * (CHASE_SPEED_GAIN if chasing else 1.0))
	elif friend == null and not chasing:
		_stay_left -= delta
		if _stay_left <= 0.0:
			_next_outing()
	_velocity = _velocity.move_toward(desired, 8.0 * delta)
	global_position += _velocity * delta
	global_position.y = _ground_height(spot, to_spot.length(), delta)
	if _gait != null:
		_gait.ground_y = global_position.y
	# Its model's front is -z, as the capybara's; standing, it faces the way its friend faces.
	var facing: Vector3 = _velocity if _velocity.length() > 0.2 else _friend_front()
	if Vector2(facing.x, facing.z).length() > 0.05:
		rotation.y = lerp_angle(rotation.y, atan2(-facing.x, -facing.z), clampf(turn_speed * delta, 0.0, 1.0))
	_animate(delta)


func _animate(delta: float) -> void:
	if _animations == null:
		return
	var speed: float = _velocity.length()
	var walking: bool = speed > 0.05
	if walking:
		_action = &""
		_seconds_to_action = randf_range(idle_seconds_min, idle_seconds_max)
		_play(walk_animation)
		# The walk plays as fast as the ground goes by: no speed where the paws slide.
		var natural_speed: float = walk_cycle_meters / _animations.get_animation(walk_animation).length
		_animations.speed_scale = clampf(speed / natural_speed, 0.15, 10.0)
	else:
		_animations.speed_scale = 1.0
		_stand(delta)
	if _gait != null:
		_gait.walk_amount = move_toward(_gait.walk_amount, 1.0 if walking else 0.0, 4.0 * delta)
		if _animations.current_animation == walk_animation:
			_gait.phase = _animations.current_animation_position / _animations.current_animation_length


## Standing: idle, and now and then one of its actions; a held one (sit, lie down) gets up
## again after hold_seconds.
func _stand(delta: float) -> void:
	if _action.is_empty():
		_play(idle_animation)
		_seconds_to_action -= delta
		if _seconds_to_action <= 0.0:
			_start_action()
		return
	_action_seconds += delta
	var exit: StringName = ACTION_EXIT.get(_action, &"")
	# A held action keeps its last pose (the player stops) until it is time to get up.
	if not _exiting and _animations.has_animation(exit) and _action_seconds > hold_seconds:
		_exiting = true
		_animations.get_animation(exit).loop_mode = Animation.LOOP_NONE
		_animations.play(exit, 0.2)
	elif not _animations.is_playing() and (_exiting or not _animations.has_animation(exit)):
		_action = &""
		_seconds_to_action = randf_range(idle_seconds_min, idle_seconds_max)


func _start_action() -> void:
	var available: Array[StringName] = idle_actions.filter(func(name: StringName) -> bool: return _animations.has_animation(name))
	if available.is_empty():
		_seconds_to_action = randf_range(idle_seconds_min, idle_seconds_max)
		return
	_action = available.pick_random()
	_action_seconds = 0.0
	_exiting = false
	_animations.get_animation(_action).loop_mode = Animation.LOOP_NONE
	_animations.play(_action, 0.3)


## Runs after another animal for a few seconds and stops just short of it.
func chase(prey: Node3D, seconds: float = 5.0) -> void:
	_prey = prey
	_chase_left = seconds


## Its next favorite spot, or now and then a short stroll to a random point in the yard.
func _next_outing() -> void:
	var spots: Array[NodePath] = favorite_spots.filter(func(path: NodePath) -> bool: return has_node(path))
	if spots.is_empty() or randf() < stroll_chance:
		var angle: float = randf() * TAU
		var distance: float = sqrt(randf()) * stroll_radius
		_target = Vector3(cos(angle) * distance, 0.0, sin(angle) * distance)
		_stay_left = randf_range(idle_seconds_min, idle_seconds_max)
		return
	_target = (get_node(spots.pick_random()) as Node3D).global_position
	_stay_left = randf_range(stay_seconds_min, stay_seconds_max)


## Beside its friend, at its friend's height; on its own, the yard's ground (y 0) or, close to
## a spot up on a prop, that spot's height.
func _ground_height(spot: Vector3, distance: float, delta: float) -> float:
	if friend != null:
		return friend.global_position.y
	var wanted: float = spot.y if distance < HOP_DISTANCE and _prey == null else 0.0
	return move_toward(global_position.y, wanted, HOP_SPEED * delta)


func _spot() -> Vector3:
	if _prey != null:
		return _prey.global_position
	if friend == null:
		return _target
	var front: Vector3 = _friend_front()
	# offset's -z is its friend's front, as the capybara's body faces -z.
	var flat: Basis = Basis(Vector3.UP, atan2(-front.x, -front.z))
	return friend.global_position + flat * offset


## The capybara turns her body, not her root: facing_direction() says where she looks.
func _friend_front() -> Vector3:
	if friend == null:
		return -global_basis.z
	return friend.facing_direction() if friend.has_method(&"facing_direction") else -friend.global_basis.z


func _play(animation: StringName) -> void:
	if not _animations.has_animation(animation):
		return
	if _animations.current_animation != animation:
		_animations.play(animation, blend_seconds)
