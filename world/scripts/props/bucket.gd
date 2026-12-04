class_name Bucket
extends Node3D

## A small tin bucket and the spot where it rests by the pond. The pail leaves the spot while
## the capybara carries it: it hangs by the handle from a grip she gives it (BucketCarrier
## puts the grip at her mouth). A full pail holds water for a few flowers: each pour tips it
## forward, throws drops and lowers the water inside, until it is empty.

## CARRIED_FULL means there is water inside, even if only for one more flower.
enum State { ON_GROUND, CARRIED_EMPTY, CARRIED_FULL }

## From the bottom of the pail to the top of its handle, where she bites it.
const GRIP_HEIGHT: float = 0.25
## The pail's inside, to draw the water level: radius at the rim and at the bottom, and depth.
const RIM_RADIUS: float = 0.12
const BOTTOM_RADIUS: float = 0.095
const PAIL_DEPTH: float = 0.17
## Water level below the rim, full and with only one pour left.
const FULL_WATER_DEPTH: float = 0.03
const LAST_POUR_WATER_DEPTH: float = 0.12

## How many flowers one full pail can put out.
@export var flowers_per_fill: int = 4

## How far the pail tips forward while pouring, in degrees.
@export var pour_tilt_degrees: float = 110.0
## How the pail moves while pouring, in meters, so it tips in front of her nose.
@export var pour_shift: Vector3 = Vector3(0.0, 0.1, -0.22)
## How the pail moves while filling, in meters, on top of her lowered head: a little further
## down and forward, into the water, which sits below the ground.
@export var dip_shift: Vector3 = Vector3(0.0, -0.08, -0.06)
@export var pour_speed_min: float = 1.6
@export var pour_speed_max: float = 2.4
@export var fill_splash_speed_min: float = 0.6
@export var fill_splash_speed_max: float = 1.1

## 0 hangs straight; 1 is fully tipped forward. Animated by BucketCarrier.
var pour_amount: float = 0.0:
	set(value):
		pour_amount = value
		_apply_pose()
## 0 hangs at the grip; 1 dips into the water. Animated by BucketCarrier.
var dip_amount: float = 0.0:
	set(value):
		dip_amount = value
		_apply_pose()

var _state: State = State.ON_GROUND
var _grip: Node3D = null
var _rest_transform: Transform3D
var _pivot_rest_position: Vector3
var _drops: GPUParticles3D
var _pours_left: int = 0

@onready var _pail: Node3D = $Pail
@onready var _pivot: Node3D = $Pail/Pivot
@onready var _water: MeshInstance3D = $Pail/Pivot/Water


func _ready() -> void:
	_rest_transform = _pail.transform
	_pivot_rest_position = _pivot.position
	_show_water_level()
	_drops = _build_drops()
	_pivot.add_child(_drops)
	set_process(false)


func state() -> State:
	return _state


func is_carried() -> bool:
	return _state != State.ON_GROUND


func pours_left() -> int:
	return _pours_left


## The pail leaves its spot and hangs from the grip until put_down().
func pick_up(grip: Node3D) -> void:
	if _state != State.ON_GROUND:
		return
	_grip = grip
	_pail.top_level = true
	_state = State.CARRIED_EMPTY
	set_process(true)
	_follow_grip()


func fill() -> void:
	if _state != State.CARRIED_EMPTY:
		return
	_state = State.CARRIED_FULL
	_pours_left = maxi(flowers_per_fill, 1)
	_show_water_level()
	_emit_drops(fill_splash_speed_min, fill_splash_speed_max, 0.25)


## Throws one flower's share of water out of the pail's mouth for a while.
func pour(seconds: float) -> void:
	if _state != State.CARRIED_FULL:
		return
	_pours_left -= 1
	if _pours_left == 0:
		_state = State.CARRIED_EMPTY
	_show_water_level()
	_emit_drops(pour_speed_min, pour_speed_max, seconds)


## Back on its spot, empty and upright.
func put_down() -> void:
	_grip = null
	_pail.top_level = false
	_pail.transform = _rest_transform
	_state = State.ON_GROUND
	_pours_left = 0
	_show_water_level()
	pour_amount = 0.0
	dip_amount = 0.0
	set_process(false)


## Lower water for fewer pours left. The pail narrows towards the bottom, so the water does too.
func _show_water_level() -> void:
	_water.visible = _pours_left > 0
	if _pours_left == 0:
		return
	var used_fraction: float = 1.0 - float(_pours_left) / maxi(flowers_per_fill, 1)
	var full_fraction_used: float = 1.0 - 1.0 / maxi(flowers_per_fill, 1)
	var depth_fraction: float = used_fraction / full_fraction_used if full_fraction_used > 0.0 else 0.0
	var depth: float = lerpf(FULL_WATER_DEPTH, LAST_POUR_WATER_DEPTH, depth_fraction)
	_water.position.y = -depth
	var width: float = _inside_radius_at(depth) / _inside_radius_at(FULL_WATER_DEPTH)
	_water.scale = Vector3(width, 1.0, width)


static func _inside_radius_at(depth: float) -> float:
	return lerpf(RIM_RADIUS, BOTTOM_RADIUS, depth / PAIL_DEPTH)


func _process(_delta: float) -> void:
	_follow_grip()


## Hangs by the handle. The grip's scale is dropped: her breathing grows her body, not the pail.
func _follow_grip() -> void:
	if _grip == null:
		return
	var grip_transform: Transform3D = Transform3D(_grip.global_basis.orthonormalized(), _grip.global_position)
	_pail.global_transform = grip_transform.translated_local(Vector3(0.0, -GRIP_HEIGHT, 0.0))


## The pivot sits at the rim: tipping it around the X axis turns the mouth forward (-Z).
func _apply_pose() -> void:
	if not is_node_ready():
		return
	_pivot.rotation.x = -deg_to_rad(pour_tilt_degrees) * pour_amount
	_pivot.position = _pivot_rest_position + pour_shift * pour_amount + dip_shift * dip_amount


func _emit_drops(speed_min: float, speed_max: float, seconds: float) -> void:
	var process: ParticleProcessMaterial = _drops.process_material as ParticleProcessMaterial
	process.initial_velocity_min = speed_min
	process.initial_velocity_max = speed_max
	_drops.emitting = true
	await get_tree().create_timer(seconds).timeout
	_drops.emitting = false


## Drops leave through the pail's mouth (the pivot's up), so they follow its tilt.
func _build_drops() -> GPUParticles3D:
	var settings: LowPolyParticles.Settings = LowPolyParticles.Settings.new()
	settings.amount = 50
	settings.lifetime = 0.7
	settings.sphere_radius = 0.035
	settings.colors = PackedColorArray([Color(0.55, 0.8, 1.0), Color(0.2, 0.5, 0.95, 0.9), Color(0.3, 0.6, 0.95, 0.0)])
	settings.emission_box_extents = Vector3(0.07, 0.01, 0.07)
	settings.spread_degrees = 18.0
	settings.min_scale = 0.8
	settings.max_scale = 1.4
	settings.shrinks = false
	return LowPolyParticles.build("Drops", settings)
