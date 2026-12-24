class_name ModelAnimator
extends Node3D

## On an imported animal model (its root): plays "walk" while the body carrying it moves and
## "idle" while it stands, both looping, and turns the model toward where it walks (front -z).

@export var walk_animation: StringName = &"walk"
@export var idle_animation: StringName = &"idle"
## Faster than this, in m/s, the animal is walking.
@export var walk_speed: float = 0.15
@export var turn_speed: float = 6.0

var _animations: AnimationPlayer
var _last_position: Vector3


func _ready() -> void:
	var players: Array[Node] = find_children("*", "AnimationPlayer", true, false)
	_animations = players[0] as AnimationPlayer if players.size() > 0 else null
	if _animations != null:
		for name: StringName in [walk_animation, idle_animation]:
			if _animations.has_animation(name):
				_animations.get_animation(name).loop_mode = Animation.LOOP_LINEAR
	_last_position = global_position


func _process(delta: float) -> void:
	if delta <= 0.0:
		return
	var moved: Vector3 = global_position - _last_position
	moved.y = 0.0
	_last_position = global_position
	var walking: bool = moved.length() / delta > walk_speed
	if walking:
		var target: float = atan2(-moved.x, -moved.z)
		global_rotation.y = lerp_angle(global_rotation.y, target, clampf(turn_speed * delta, 0.0, 1.0))
	_play(walk_animation if walking else idle_animation)


func _play(animation: StringName) -> void:
	if _animations == null or not _animations.has_animation(animation):
		return
	if _animations.current_animation != animation:
		_animations.play(animation, 0.25)
