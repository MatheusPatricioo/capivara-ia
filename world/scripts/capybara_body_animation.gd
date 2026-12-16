class_name CapybaraBodyAnimation
extends Node3D

## Procedural animation for the capybara body, driven by its walking speed.
## The model is a single mesh with no skeleton: the whole body bobs, shifts its weight and
## leans here, and the legs swing in the capybara_walk shader, which this script feeds with
## the step phase. Standing: slow breathing.
##
## Her feet never leave the ground: after tilting the body, it is raised or lowered so the
## lowest foot touches the floor, and breathing grows her body from the feet up.
##
## A low head (her mood, a pose) bends only the head, at the neck, in the shader: tilting
## the whole rigid body forward would keep the front feet down and lift the back ones
## into the air (8 cm at 14 degrees, with legs 6 cm long).
## Lying on her side, the shader folds her legs against her belly (lying_amount).
##
## The cub's antics (CapybaraCubAntics) pose her through more channels: a roll and a
## pitch of the whole body, the front or back legs folded, legs paddling in the air, a
## sideways head tilt and an offset that carries the body somewhere else (her mother's back).

const WALK_SHADER: Shader = preload("res://shaders/capybara_walk.gdshader")
## The middle of each sole, in the model's own space (measured in the .glb).
const FEET_IN_MODEL: Array[Vector3] = [
	Vector3(0.184, -0.352, 0.1),
	Vector3(0.184, -0.352, -0.103),
	Vector3(-0.255, -0.352, 0.102),
	Vector3(-0.255, -0.352, -0.104),
]

## The neck the head bends around, in the model's space (forward is +x), and the length
## over which the bend grows; given to the shader, so both use the same numbers.
const NECK_X: float = 0.0
const NECK_Y: float = -0.1
const NECK_BLEND: float = 0.15
## Below LEG_BOTTOM_Y all leg, above LEG_TOP_Y all body (the shader's leg_bottom_y/leg_top_y).
const LEG_BOTTOM_Y: float = -0.29
const LEG_TOP_Y: float = -0.25
## Along her spine, in the model's space (measured in the .glb): what touches the floor
## when she rolls onto her back.
const BACK_IN_MODEL: Array[Vector3] = [
	Vector3(-0.2, 0.18, 0.0),
	Vector3(0.0, 0.178, 0.0),
]
## The widest points of her belly's sides: what touches the floor halfway through a roll.
const SIDES_IN_MODEL: Array[Vector3] = [
	Vector3(-0.12, -0.075, 0.225),
	Vector3(-0.12, -0.075, -0.225),
	Vector3(0.05, -0.06, 0.225),
	Vector3(0.05, -0.06, -0.225),
]

@export_group("Walk")
## Distance covered by one full step cycle, in meters.
@export var stride_length: float = 0.45
## Speed at which the walk animation reaches full strength, in m/s.
@export var full_gait_speed: float = 3.0
## How high the body rises on each step, in meters. Small: her legs are only 6 cm long.
@export var step_bob_height: float = 0.012
## Side-to-side roll as the weight moves from one side to the other.
@export var weight_shift_degrees: float = 4.0
## Forward tilt at full speed.
@export var forward_lean_degrees: float = 4.0

@export_group("Idle")
## Breaths per second times TAU; around 2 feels calm.
@export var breathing_speed: float = 2.2
## How much the body grows on each breath, as a fraction of its size.
@export var breathing_amount: float = 0.02

@export_group("Lying")
## How far she rolls onto her side when fully lying down, in degrees.
@export var lying_roll_degrees: float = 78.0
## Multiplies the breathing speed when fully lying down: slower, like resting.
@export var lying_breathing_scale: float = 0.45
## Extra height when fully lying down, so her round side rests on the floor instead of
## sinking into it, in meters.
@export var lying_lift: float = 0.03
## The first hop of a series: how high it goes, in meters, how long it takes to get
## there (the fall takes as long) and the rest on the ground after it.
@export var hop_peak: float = 0.3
@export var hop_rise_seconds: float = 0.18
@export var hop_rest_seconds: float = 0.06
## The last hop of a series: each hop in between is a step closer to it, so the hops
## speed up, lower and quicker, like someone trying harder and harder to get out.
@export var fastest_hop_peak: float = 0.16
@export var fastest_hop_rise_seconds: float = 0.06
@export var fastest_hop_rest_seconds: float = 0.01

## Extra forward tilt from her mood, in degrees: positive droops her head (sad),
## negative lifts it (happy). Set by CapybaraFeelings.
var mood_droop_degrees: float = 0.0
## Multiplies the breathing speed: slower when calm or sad, faster when agitated.
var mood_breathing_scale: float = 1.0
## Extra forward tilt while she works at her feet, in degrees, like lowering her head to dip
## the bucket in the pond. Apart from the mood's, so neither undoes the other. Set by BucketCarrier.
var errand_droop_degrees: float = 0.0
## Extra forward tilt of a pose, in degrees, like her head low while she cries standing.
## Apart from the mood's and the errand's. Set by CapybaraSadPose.
var pose_droop_degrees: float = 0.0
## 0 standing, 1 lying on her side. Eased between the two by ease_lying().
var lying_amount: float = 0.0
## Meters she is off the ground in a hop. Moved by hop().
var hop_height: float = 0.0
## Extra roll around her length and pitch (positive takes the nose down), in degrees.
var roll_degrees: float = 0.0
var pitch_degrees: float = 0.0
## Sideways head tilt, and head turned to her left (positive) or right, in degrees.
var head_tilt_degrees: float = 0.0
var head_turn_degrees: float = 0.0
## 0 still to 1 paddling: her legs kick in the air, lying on her back.
var paddle_strength: float = 0.0
## 0 to 1: only the front or only the back legs folded under her.
var front_legs_tucked: float = 0.0
var back_legs_tucked: float = 0.0
## Moves the body away from where her feet are, in the parent's space (riding on her mother).
var carried_offset: Vector3 = Vector3.ZERO

var _step_phase: float = 0.0
## Advanced by the current breathing speed each frame, so the breath stays smooth while
## the speed changes (mood, lying down).
var _breath_phase: float = 0.0
var _body_base_position: Vector3
var _model_base_position: Vector3
var _model_base_scale: Vector3
## The soles in this node's space, standing still.
var _feet: Array[Vector3] = []
## The soles with the legs folded up (front_legs_tucked, back_legs_tucked), and the spine.
var _tucked_feet: Array[Vector3] = []
var _back: Array[Vector3] = []
var _sides: Array[Vector3] = []
## From the model's origin down to its soles, in this node's space.
var _model_height_above_soles: float = 0.0
var _walk_material: ShaderMaterial
var _lying_tween: Tween
var _hop_tween: Tween

@onready var _capybara: CharacterBody3D = get_parent() as CharacterBody3D
@onready var _model: Node3D = $Model


func _ready() -> void:
	_body_base_position = position
	_model_base_position = _model.position
	_model_base_scale = _model.scale
	for foot_in_model: Vector3 in FEET_IN_MODEL:
		_feet.append(_model.transform * foot_in_model)
		_tucked_feet.append(_model.transform * Vector3(foot_in_model.x, LEG_TOP_Y, foot_in_model.z))
	for spine_point: Vector3 in BACK_IN_MODEL:
		_back.append(_model.transform * spine_point)
	for side_point: Vector3 in SIDES_IN_MODEL:
		_sides.append(_model.transform * side_point)
	_model_height_above_soles = _model_base_position.y - _feet[0].y
	_walk_material = _make_walk_material()


## Lies down (target 1) or gets up (target 0) slowly, over seconds. A new call takes over
## from one still going, from wherever the body is.
func ease_lying(target: float, seconds: float) -> void:
	if _lying_tween != null:
		_lying_tween.kill()
	_lying_tween = create_tween().set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN_OUT)
	_lying_tween.tween_property(self, "lying_amount", target, seconds)


## Hops in place that many times, each one quicker and lower than the one before (from
## hop_* to fastest_hop_*). Each goes up quickly, slowing at the top, then down faster,
## like a thrown ball. Returns how many seconds the hops take.
func hop(count: int) -> float:
	if _hop_tween != null:
		_hop_tween.kill()
	_hop_tween = create_tween()
	var total_seconds: float = 0.0
	for hop_index: int in count:
		var urgency: float = float(hop_index) / maxf(count - 1, 1)
		var peak: float = lerpf(hop_peak, fastest_hop_peak, urgency)
		var rise_seconds: float = lerpf(hop_rise_seconds, fastest_hop_rise_seconds, urgency)
		var rest_seconds: float = lerpf(hop_rest_seconds, fastest_hop_rest_seconds, urgency)
		_hop_tween.tween_property(self, "hop_height", peak, rise_seconds).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
		_hop_tween.tween_property(self, "hop_height", 0.0, rise_seconds).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
		_hop_tween.tween_interval(rest_seconds)
		total_seconds += 2.0 * rise_seconds + rest_seconds
	return total_seconds


func _process(delta: float) -> void:
	var speed: float = Vector2(_capybara.velocity.x, _capybara.velocity.z).length()
	var gait_strength: float = clampf(speed / full_gait_speed, 0.0, 1.0)
	_step_phase = fmod(_step_phase + speed / stride_length * TAU * delta, TAU)
	var breathing_scale: float = mood_breathing_scale * lerpf(1.0, lying_breathing_scale, lying_amount)
	_breath_phase = fmod(_breath_phase + breathing_speed * breathing_scale * delta, TAU)
	_animate_body(gait_strength)
	_animate_breathing(gait_strength)
	_walk_material.set_shader_parameter("step_phase", _step_phase)
	_walk_material.set_shader_parameter("gait_strength", gait_strength)
	_walk_material.set_shader_parameter("head_droop_degrees", head_droop_degrees())
	_walk_material.set_shader_parameter("legs_tucked", lying_amount)
	_walk_material.set_shader_parameter("front_legs_tucked", front_legs_tucked)
	_walk_material.set_shader_parameter("back_legs_tucked", back_legs_tucked)
	_walk_material.set_shader_parameter("paddle_strength", paddle_strength)
	_walk_material.set_shader_parameter("head_tilt_degrees", head_tilt_degrees)
	_walk_material.set_shader_parameter("head_turn_degrees", head_turn_degrees)


## abs(sin) gives two bumps per cycle: one for each diagonal pair of legs touching the ground.
func _animate_body(gait_strength: float) -> void:
	var weight_shift: float = deg_to_rad(weight_shift_degrees) * sin(_step_phase) * gait_strength
	rotation.z = weight_shift + deg_to_rad(lying_roll_degrees * lying_amount + roll_degrees)
	# The errand still tilts the body: the bucket hangs from her mouth in the body's space.
	rotation.x = -deg_to_rad(forward_lean_degrees * gait_strength + errand_droop_degrees + pitch_degrees)
	position.x = _body_base_position.x + carried_offset.x
	position.z = _body_base_position.z + carried_offset.z
	var bob: float = absf(sin(_step_phase)) * step_bob_height * gait_strength
	position.y = _body_base_position.y + bob + _height_keeping_feet_down() + lying_lift * lying_amount + hop_height + carried_offset.y


## How far her head bends down at the neck: her mood's droop and a pose's (a negative
## mood droop lifts it).
func head_droop_degrees() -> float:
	return mood_droop_degrees + pose_droop_degrees


## Where a point on her head (in this node's space) is once the head bends, with the
## same math as the shader, so a tear stays at her eye.
func bent_by_head(point: Vector3) -> Vector3:
	var in_model: Vector3 = _model.transform.affine_inverse() * point
	var weight: float = smoothstep(NECK_X, NECK_X + NECK_BLEND, in_model.x) * smoothstep(LEG_BOTTOM_Y, LEG_TOP_Y, in_model.y)
	var angle: float = -deg_to_rad(head_droop_degrees()) * weight
	var offset: Vector2 = Vector2(in_model.x - NECK_X, in_model.y - NECK_Y).rotated(angle)
	in_model.x = NECK_X + offset.x
	in_model.y = NECK_Y + offset.y
	return _model.transform * in_model


## Tilting turns the body around its middle, so some feet sink into the floor and others
## rise. This is how much to raise the body (or lower it, when negative) so the lowest
## foot, or her back once she rolls over, stands exactly on the floor.
## Folded front or back legs lower her (crouching, sitting); lying_amount's fold does not,
## and her sides count only in a roll_degrees roll: lying_lift already sets that height.
func _height_keeping_feet_down() -> float:
	var lowest: float = INF
	for foot_index: int in _feet.size():
		var is_front: bool = foot_index < 2
		var fold: float = front_legs_tucked if is_front else back_legs_tucked
		var foot: Vector3 = _feet[foot_index].lerp(_tucked_feet[foot_index], fold)
		lowest = minf(lowest, (basis * foot).y)
	for spine_point: Vector3 in _back:
		lowest = minf(lowest, (basis * spine_point).y)
	if not is_zero_approx(roll_degrees):
		for side_point: Vector3 in _sides:
			lowest = minf(lowest, (basis * side_point).y)
	return _feet[0].y - lowest


## Scales the model, not the Body, so the scale set in the editor is kept as the base. The
## model grows from its soles: it moves up by what the growing would push the feet down.
func _animate_breathing(gait_strength: float) -> void:
	var breath: float = (
		sin(_breath_phase)
		* breathing_amount
		* (1.0 - gait_strength)
	)
	_model.scale = _model_base_scale * Vector3(1.0, 1.0 + breath, 1.0)
	_model.position.y = _model_base_position.y + _model_height_above_soles * breath


## Swaps the model's material for the walking one, with the same texture and color.
func _make_walk_material() -> ShaderMaterial:
	var mesh_instance: MeshInstance3D = _model.find_children("*", "MeshInstance3D", true, false)[0]
	var original: StandardMaterial3D = mesh_instance.get_active_material(0) as StandardMaterial3D
	var walk_material: ShaderMaterial = ShaderMaterial.new()
	walk_material.shader = WALK_SHADER
	walk_material.set_shader_parameter("albedo_texture", original.albedo_texture)
	walk_material.set_shader_parameter("albedo_color", original.albedo_color)
	walk_material.set_shader_parameter("neck_x", NECK_X)
	walk_material.set_shader_parameter("neck_y", NECK_Y)
	walk_material.set_shader_parameter("neck_blend", NECK_BLEND)
	walk_material.set_shader_parameter("leg_bottom_y", LEG_BOTTOM_Y)
	walk_material.set_shader_parameter("leg_top_y", LEG_TOP_Y)
	mesh_instance.material_override = walk_material
	return walk_material
