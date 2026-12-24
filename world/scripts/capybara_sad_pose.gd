class_name CapybaraSadPose
extends Node3D

## Her sad pose: she lies down slowly on her side (CapybaraBodyAnimation.ease_lying(), the
## same as a script's "deitar") and a small tear runs from her eye and falls, again every
## few seconds. Only the pose: CapybaraFeelings turns it on for a strong sadness, and a
## take's script ("chorar") turns it on for some seconds.
##
## Standing (enter(true)) she stays on her feet with her head low instead.
##
## Lives on her body, so the eye moves with her head while she lies down.

@export var lie_down_seconds: float = 2.0
@export var get_up_seconds: float = 1.4
## Seconds between two tears: three run down each second.
@export var tear_interval_seconds: float = 0.33
## Seconds between two tears when she only tears up (tear_up()): just a few.
@export var light_tear_interval_seconds: float = 1.2
## The first tear waits for her to be almost down (or, standing, her head low).
@export var first_tear_delay_seconds: float = 1.6
@export var standing_first_tear_delay_seconds: float = 0.8
## How low her head goes while she cries standing, in degrees.
@export var standing_droop_degrees: float = 14.0
@export var standing_droop_seconds: float = 0.8
## Her upper eye while lying on her side, in her body's space (forward is -Z).
@export var eye_position: Vector3 = Vector3(0.095, 0.435, -0.22)
@export var tear_color: Color = Color(0.62, 0.84, 1.0, 0.9)
@export var tear_radius: float = 0.012
## Where the tear runs from the eye along her cheek before it drops, in her body's space:
## down the face while she stands, across it to its edge while she lies on her side.
@export var run_offset: Vector3 = Vector3(-0.012, -0.12, -0.02)
## The same while she cries standing: down her cheek.
@export var standing_run_offset: Vector3 = Vector3(0.005, -0.08, -0.02)
## How long a tear swells at the eye, runs down and falls, in seconds.
@export var swell_seconds: float = 0.15
@export var run_seconds: float = 0.6
@export var fall_seconds: float = 0.3

var _is_active: bool = false
## True while a few tears run with no pose (tear_up()).
var _is_tearing_up: bool = false
## Grows on every tear_up(), so the end of an older one is ignored.
var _tear_up_count: int = 0
var _is_standing: bool = false
var _droop_tween: Tween
var _tear_timer: Timer
var _tear_mesh: SphereMesh
var _over_face_tear_mesh: SphereMesh

@onready var _capybara: Capybara = owner as Capybara
@onready var _body_animation: CapybaraBodyAnimation = get_parent() as CapybaraBodyAnimation


func _ready() -> void:
	position = eye_position
	_tear_mesh = _build_tear_mesh()
	_over_face_tear_mesh = _tear_mesh.duplicate(true) as SphereMesh
	(_over_face_tear_mesh.material as StandardMaterial3D).no_depth_test = true
	_tear_timer = Timer.new()
	_tear_timer.timeout.connect(_drop_tear)
	add_child(_tear_timer)


## The eye follows her head when it bends (CapybaraBodyAnimation.bent_by_head()).
func _process(_delta: float) -> void:
	if _is_active or _is_tearing_up:
		position = _body_animation.bent_by_head(eye_position)


func is_active() -> bool:
	return _is_active


## A few tears run from her eye for seconds while she goes on with what she does (no
## pose). They run along her face and fade at her chin, so they follow her as she
## moves. enter() turns them into her full crying.
func tear_up(seconds: float) -> void:
	if _is_active:
		return
	_tear_up_count += 1
	var this_tear_up: int = _tear_up_count
	_is_tearing_up = true
	_tear_timer.start(0.05)
	get_tree().create_timer(seconds).timeout.connect(
		func() -> void:
			if this_tear_up == _tear_up_count:
				stop_tearing_up()
	)


func stop_tearing_up() -> void:
	if not _is_tearing_up:
		return
	_is_tearing_up = false
	if not _is_active:
		_tear_timer.stop()


## Lies down on her side, or stays standing with her head low (is_standing).
func enter(is_standing: bool = false) -> void:
	if _is_active:
		return
	_is_tearing_up = false
	_is_active = true
	_is_standing = is_standing
	if is_standing:
		_ease_droop(standing_droop_degrees)
		_tear_timer.start(standing_first_tear_delay_seconds)
		return
	_body_animation.ease_lying(1.0, lie_down_seconds)
	_tear_timer.start(first_tear_delay_seconds)


## She gets up slowly; a walk asked meanwhile waits until she is standing.
func leave() -> void:
	if not _is_active:
		return
	_is_active = false
	_tear_timer.stop()
	if _is_standing:
		_ease_droop(0.0)
		return
	_body_animation.ease_lying(0.0, get_up_seconds)
	_capybara.hold_movement(get_up_seconds)


## Seconds until the pose is reached (lying down, or the head low).
func settle_seconds() -> float:
	return standing_droop_seconds if _is_standing else lie_down_seconds


## Seconds until she is back on her feet with her head up.
func recover_seconds() -> float:
	return standing_droop_seconds if _is_standing else get_up_seconds


func _ease_droop(degrees: float) -> void:
	if _droop_tween != null:
		_droop_tween.kill()
	_droop_tween = create_tween().set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN_OUT)
	_droop_tween.tween_property(_body_animation, "pose_droop_degrees", degrees, standing_droop_seconds)


## One tear: it swells at the eye, runs along her cheek, then drops to the ground and
## fades. In world space (top_level), so the drop falls straight down even while she lies.
func _drop_tear() -> void:
	if _is_tearing_up:
		_tear_timer.start(light_tear_interval_seconds)
		_run_light_tear()
		return
	_tear_timer.start(tear_interval_seconds)
	var tear: MeshInstance3D = MeshInstance3D.new()
	# Her eye is at the edge of her round head, so most of the run is hidden behind her
	# cheek. In a take's script she always cries turned to the camera: the tear is drawn
	# over her face there. Crying on her own, the camera may be behind her: it is not.
	tear.mesh = _tear_mesh
	tear.top_level = true
	tear.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(tear)
	tear.global_position = global_position
	tear.scale = Vector3.ZERO
	var run: Vector3 = standing_run_offset if _is_standing else run_offset
	var run_end: Vector3 = _body_animation.to_global(_body_animation.bent_by_head(eye_position + run))
	var ground: Vector3 = Vector3(run_end.x, _capybara.global_position.y + tear_radius, run_end.z)
	var tween: Tween = tear.create_tween()
	tween.tween_property(tear, "scale", Vector3(1.0, 1.3, 1.0), swell_seconds)
	tween.tween_property(tear, "global_position", run_end, run_seconds).set_trans(Tween.TRANS_SINE)
	tween.tween_property(tear, "global_position", ground, fall_seconds).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
	tween.tween_property(tear, "scale", Vector3.ZERO, 0.2)
	tween.tween_callback(tear.queue_free)


## A tear while she only tears up: it lives on her face (not in world space), so it
## runs down with her while she walks or runs, and fades at her chin.
func _run_light_tear() -> void:
	var tear: MeshInstance3D = MeshInstance3D.new()
	tear.mesh = _over_face_tear_mesh if _is_eye_toward_camera() else _tear_mesh
	tear.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(tear)
	tear.scale = Vector3.ZERO
	var tween: Tween = tear.create_tween()
	tween.tween_property(tear, "scale", Vector3(1.0, 1.3, 1.0), swell_seconds)
	tween.tween_property(tear, "position", standing_run_offset, run_seconds).set_trans(Tween.TRANS_SINE)
	tween.tween_property(tear, "scale", Vector3.ZERO, fall_seconds)
	tween.tween_callback(tear.queue_free)


## True when the side of her head with the tear's eye faces the camera: only then is
## a tear drawn over her face (from behind, it would show through her head).
func _is_eye_toward_camera() -> bool:
	var camera: Camera3D = get_viewport().get_camera_3d()
	if camera == null:
		return false
	# The eye is on her right (+x) and ahead (-z) of her head.
	var outward: Vector3 = _body_animation.global_basis * Vector3(1.0, 0.0, -1.0).normalized()
	return outward.dot(camera.global_position - global_position) > 0.0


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
