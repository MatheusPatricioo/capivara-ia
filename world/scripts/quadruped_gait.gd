class_name QuadrupedGait
extends SkeletonModifier3D

## Runs after a four-legged model's AnimationPlayer (Emily, the wolf): makes its walk easier
## to see (legs swing wider around the walk's own middle pose, the body bobs twice a stride)
## and keeps the tail swaying, walking or standing. PetFollower sets walk_amount (0 standing,
## 1 walking) and phase. The bone names are those of the rig in the "modelo e ref" files.

@export var leg_bones: PackedStringArray = ["leg_front_right", "leg_front_left", "leg_back_right", "leg_back_left"]
@export var body_bone: StringName = &"body"
@export var tail_bone: StringName = &"tail"
## How much wider her legs swing than in the file's walk.
@export var leg_gain: float = 2.6
## Up and down per step, in the model's own meters (the model is 1 m tall).
@export var bob_height: float = 0.035
@export var tail_sway_degrees: float = 16.0
@export var tail_sway_seconds: float = 1.6
## From the tail bone's head to the tip of the tail, in the model's own meters (measured on
## the skin: Emily 0.35, the wolf 0.59).
@export var tail_length: float = 0.35

## The tail's tip never goes lower than this above the ground (world meters).
const TAIL_CLEARANCE: float = 0.02
## Tail spring (adapted from wigglebone, MIT, licenses/wigglebone-MIT.txt): the tail lags
## when the body turns and swings back after; standing, it flicks now and then.
const SPRING_HZ: float = 3.0
const SPRING_DAMP: float = 4.0
const SPRING_SPAN: float = 0.61  # 35 degrees
## How hard the body's turning (rad/s) pushes the tail the other way.
const TURN_PUSH: float = 15.0
const FLICK_SPEED: float = 5.0
const FLICK_SECONDS_MIN: float = 4.0
const FLICK_SECONDS_MAX: float = 9.0

var walk_amount: float = 0.0
## World height of the ground under the animal's feet; PetFollower sets it every frame.
var ground_y: float = 0.0
## Where she is in one walk loop, 0 to 1.
var phase: float = 0.0
## The walk's middle pose of each leg: its swing is widened around it, not around the rest.
var middle_poses: Dictionary[int, Quaternion] = {}
var _time: float = 0.0
var _spring_angle: float = 0.0
var _spring_speed: float = 0.0
var _last_yaw: float = NAN
var _flick_in: float = FLICK_SECONDS_MAX


func _process_modification_with_delta(delta: float) -> void:
	var skeleton: Skeleton3D = get_skeleton()
	if skeleton == null:
		return
	_time += delta
	var gain: float = lerpf(1.0, leg_gain, walk_amount)
	for bone: int in middle_poses:
		var middle: Quaternion = middle_poses[bone]
		var swing: Quaternion = middle.inverse() * skeleton.get_bone_pose_rotation(bone)
		var angle: float = swing.get_angle()
		var axis: Vector3 = swing.get_axis()
		if angle > 0.001 and axis.length() > 0.001:
			skeleton.set_bone_pose_rotation(bone, middle * Quaternion(axis.normalized(), wrapf(angle, -PI, PI) * gain))
	var body: int = skeleton.find_bone(body_bone)
	if body >= 0:
		var lift: float = absf(sin(phase * TAU)) * bob_height * walk_amount
		skeleton.set_bone_pose_position(body, skeleton.get_bone_pose_position(body) + _up_in_parent(skeleton, body) * lift)
	var tail: int = skeleton.find_bone(tail_bone)
	if tail >= 0:
		# Walking, the sway follows her steps; standing, its own slow beat.
		var beat: float = lerpf(_time / tail_sway_seconds, phase, walk_amount) * TAU
		var axis: Vector3 = (skeleton.get_bone_global_pose(tail).basis.inverse() * Vector3.UP).normalized()
		var sway: Quaternion = Quaternion(axis, deg_to_rad(tail_sway_degrees) * sin(beat) + _spring_tail(skeleton, delta))
		skeleton.set_bone_pose_rotation(tail, skeleton.get_bone_pose_rotation(tail) * sway)
		_keep_tail_above_ground(skeleton, tail)


## One step of an exact undamped spring, then damping (wigglebone's step, MIT): pushed by
## the body's turning, and standing by a flick now and then. Returns the tail's extra swing.
func _spring_tail(skeleton: Skeleton3D, delta: float) -> float:
	var yaw: float = skeleton.global_basis.get_euler().y
	var turning: float = 0.0 if is_nan(_last_yaw) or delta <= 0.0 else wrapf(yaw - _last_yaw, -PI, PI) / delta
	_last_yaw = yaw
	_spring_speed -= turning * TURN_PUSH * delta
	_flick_in -= delta
	if _flick_in <= 0.0:
		_flick_in = randf_range(FLICK_SECONDS_MIN, FLICK_SECONDS_MAX)
		if walk_amount < 0.1:
			_spring_speed += randf_range(-1.0, 1.0) * FLICK_SPEED
	var omega: float = SPRING_HZ * TAU
	var step: float = omega * delta
	var angle: float = _spring_angle * cos(step) + (_spring_speed / omega) * sin(step)
	_spring_speed = ((_spring_speed / omega) * cos(step) - _spring_angle * sin(step)) * omega
	_spring_angle = clampf(angle, -SPRING_SPAN, SPRING_SPAN)
	_spring_speed *= exp(-SPRING_DAMP * delta)
	return _spring_angle


## Sitting or lying, the file's pose (plus the sway) can push the tail into the ground: then
## the tail turns up around its root just enough for its tip to rest on the ground.
func _keep_tail_above_ground(skeleton: Skeleton3D, tail: int) -> void:
	var to_world: Transform3D = skeleton.global_transform
	var pose: Transform3D = skeleton.get_bone_global_pose(tail)
	var root: Vector3 = to_world * pose.origin
	# The rig's bones point along their +Y, the tail's toward its tip.
	var along: Vector3 = to_world * (pose.origin + pose.basis.y.normalized() * tail_length) - root
	var lowest: float = ground_y + TAIL_CLEARANCE
	var length: float = along.length()
	var axis: Vector3 = along.cross(Vector3.UP)
	if root.y + along.y >= lowest or length < 0.001 or axis.length() < 0.001:
		return
	var lift: float = asin(clampf((lowest - root.y) / length, -1.0, 1.0)) - asin(clampf(along.y / length, -1.0, 1.0))
	var turn: Quaternion = Quaternion((to_world.basis.inverse() * axis).normalized(), lift)
	var parent: int = skeleton.get_bone_parent(tail)
	var parent_rotation: Quaternion = skeleton.get_bone_global_pose(parent).basis.get_rotation_quaternion() if parent >= 0 else Quaternion.IDENTITY
	skeleton.set_bone_pose_rotation(tail, parent_rotation.inverse() * turn * parent_rotation * skeleton.get_bone_pose_rotation(tail))


## Learns each leg's middle pose from the walk's own keys (their normalized average).
func learn_walk(animation: Animation, skeleton_path: String) -> void:
	var skeleton: Skeleton3D = get_skeleton()
	for leg: String in leg_bones:
		var bone: int = skeleton.find_bone(leg)
		var track: int = animation.find_track(NodePath("%s:%s" % [skeleton_path, leg]), Animation.TYPE_ROTATION_3D)
		if bone < 0 or track < 0 or animation.track_get_key_count(track) == 0:
			continue
		var first: Quaternion = animation.track_get_key_value(track, 0)
		var sum: Quaternion = Quaternion(0, 0, 0, 0)
		for key in animation.track_get_key_count(track):
			var q: Quaternion = animation.track_get_key_value(track, key)
			sum += q if q.dot(first) >= 0.0 else -q
		middle_poses[bone] = sum.normalized()


func _up_in_parent(skeleton: Skeleton3D, bone: int) -> Vector3:
	var parent: int = skeleton.get_bone_parent(bone)
	if parent < 0:
		return Vector3.UP
	return (skeleton.get_bone_global_pose(parent).basis.inverse() * Vector3.UP).normalized()
