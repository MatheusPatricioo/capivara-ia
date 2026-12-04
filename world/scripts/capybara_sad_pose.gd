class_name CapybaraSadPose
extends Node3D

## Her sad pose: she lies down slowly on her side (CapybaraBodyAnimation.ease_lying(), the
## same as a script's "deitar") and a small tear runs from her eye and falls, again every
## few seconds. Only the pose: CapybaraFeelings turns it on for a strong sadness, and a
## take's script ("chorar") turns it on for some seconds.
##
## Lives on her body, so the eye moves with her head while she lies down.

@export var lie_down_seconds: float = 2.0
@export var get_up_seconds: float = 1.4
## Seconds between two tears.
@export var tear_interval_seconds: float = 3.5
## The first tear waits for her to be almost down.
@export var first_tear_delay_seconds: float = 1.6
## Her upper eye while lying on her side, in her body's space (forward is -Z).
@export var eye_position: Vector3 = Vector3(0.095, 0.435, -0.22)
@export var tear_color: Color = Color(0.62, 0.84, 1.0, 0.9)
@export var tear_radius: float = 0.012
## Where the tear runs from the eye along her cheek before it drops, in her body's space:
## down the face while she stands, across it to its edge while she lies on her side.
@export var run_offset: Vector3 = Vector3(-0.015, -0.18, -0.03)
@export var run_seconds: float = 1.3
@export var fall_seconds: float = 0.35

var _is_active: bool = false
var _tear_timer: Timer
var _tear_mesh: SphereMesh

@onready var _capybara: Capybara = owner as Capybara
@onready var _body_animation: CapybaraBodyAnimation = get_parent() as CapybaraBodyAnimation


func _ready() -> void:
	position = eye_position
	_tear_mesh = _build_tear_mesh()
	_tear_timer = Timer.new()
	_tear_timer.timeout.connect(_drop_tear)
	add_child(_tear_timer)


func is_active() -> bool:
	return _is_active


func enter() -> void:
	if _is_active:
		return
	_is_active = true
	_body_animation.ease_lying(1.0, lie_down_seconds)
	_tear_timer.start(first_tear_delay_seconds)


## She gets up slowly; a walk asked meanwhile waits until she is standing.
func leave() -> void:
	if not _is_active:
		return
	_is_active = false
	_tear_timer.stop()
	_body_animation.ease_lying(0.0, get_up_seconds)
	_capybara.hold_movement(get_up_seconds)


## One tear: it swells at the eye, runs along her cheek, then drops to the ground and
## fades. In world space (top_level), so the drop falls straight down even while she lies.
func _drop_tear() -> void:
	_tear_timer.start(tear_interval_seconds)
	var tear: MeshInstance3D = MeshInstance3D.new()
	tear.mesh = _tear_mesh
	tear.top_level = true
	tear.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(tear)
	tear.global_position = global_position
	tear.scale = Vector3.ZERO
	var run_end: Vector3 = _body_animation.to_global(eye_position + run_offset)
	var ground: Vector3 = Vector3(run_end.x, _capybara.global_position.y + tear_radius, run_end.z)
	var tween: Tween = tear.create_tween()
	tween.tween_property(tear, "scale", Vector3(1.0, 1.3, 1.0), 0.25)
	tween.tween_property(tear, "global_position", run_end, run_seconds).set_trans(Tween.TRANS_SINE)
	tween.tween_property(tear, "global_position", ground, fall_seconds).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
	tween.tween_property(tear, "scale", Vector3.ZERO, 0.2)
	tween.tween_callback(tear.queue_free)


## A low-poly drop, unshaded like the world's water drops, so it shows at night too.
func _build_tear_mesh() -> SphereMesh:
	var sphere: SphereMesh = SphereMesh.new()
	sphere.radius = tear_radius
	sphere.height = tear_radius * 2.0
	sphere.radial_segments = 6
	sphere.rings = 3
	var material: StandardMaterial3D = StandardMaterial3D.new()
	material.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	material.albedo_color = tear_color
	material.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	sphere.material = material
	return sphere
