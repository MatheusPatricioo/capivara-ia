class_name CapybaraCub
extends CharacterBody3D

## Her cub: a copy of her model, much smaller and with lighter fur, that walks beside her
## wherever she goes and stops when she stops.
##
## Rules of the cub:
## - She stays this small however many days pass: nothing here ever grows her.
## - She has no brain of her own and never uses the computer: she keeps away from it
##   while her mother is there, and waits for her.
## - She only learns from her mother: she copies what her mother's body does (lying down,
##   her head low or lifted by her mood) and follows her walks.

@export var mother: Capybara
## Where she likes to stand, in her mother's space: a little to the side and behind.
@export var spot_beside_mother: Vector3 = Vector3(0.65, 0.0, 0.15)
@export var max_speed: float = 4.0
## How quickly she speeds up and slows down, in m/s².
@export var acceleration: float = 9.0
@export var turn_speed: float = 6.0
## Close enough to her spot to stop walking, in meters.
@export var arrival_tolerance: float = 0.2
## How much lighter her fur is than her mother's: 0 the same, 1 twice as bright.
@export_range(0.0, 1.0) var fur_lightness: float = 0.65
## She never comes closer to the computer than this, in meters.
@export var computer_keep_away_meters: float = 1.5

var _computer: InteractionPoint

@onready var _body: CapybaraBodyAnimation = $Body
@onready var _mother_body: CapybaraBodyAnimation = mother.get_node("Body") as CapybaraBodyAnimation


func _ready() -> void:
	_lighten_fur()
	global_position = _spot()


## shortcut: she moves straight to her spot without a navigation path or collisions, so
## she may cross a prop; her spot stays next to her mother, who walks around them.
func _physics_process(delta: float) -> void:
	var to_spot: Vector3 = _spot() - global_position
	to_spot.y = 0.0
	var desired_velocity: Vector3 = Vector3.ZERO
	if to_spot.length() > arrival_tolerance:
		desired_velocity = to_spot.normalized() * minf(max_speed, to_spot.length() * 3.0)
	velocity = velocity.move_toward(desired_velocity, acceleration * delta)
	global_position += velocity * delta
	global_position.y = mother.global_position.y
	_turn(delta)
	_copy_mother()


## Her spot beside her mother, pushed out of the circle around the computer.
func _spot() -> Vector3:
	var spot: Vector3 = mother.global_position + Basis(Vector3.UP, _mother_body.rotation.y) * spot_beside_mother
	if _computer == null:
		# Looked up here: the computer's point may join its group after she is ready.
		_computer = mother.find_interaction_point(&"computer")
	if _computer == null:
		return spot
	var from_computer: Vector3 = spot - _computer.global_position
	from_computer.y = 0.0
	if from_computer.length() >= computer_keep_away_meters:
		return spot
	if from_computer.is_zero_approx():
		from_computer = Vector3.BACK
	return _computer.global_position + from_computer.normalized() * computer_keep_away_meters


## Faces where she walks; standing, faces the way her mother faces.
func _turn(delta: float) -> void:
	var target_angle: float = _mother_body.rotation.y
	var flat_velocity: Vector2 = Vector2(velocity.x, velocity.z)
	if flat_velocity.length() > 0.2:
		# The body's front is -z, as in Capybara.
		target_angle = atan2(-velocity.x, -velocity.z)
	_body.rotation.y = lerp_angle(_body.rotation.y, target_angle, clampf(turn_speed * delta, 0.0, 1.0))


func _copy_mother() -> void:
	_body.lying_amount = _mother_body.lying_amount
	_body.mood_droop_degrees = _mother_body.mood_droop_degrees


## Brightens the walking material the Body made from the model (its albedo_color
## multiplies the fur texture).
func _lighten_fur() -> void:
	var mesh_instance: MeshInstance3D = _body.find_children("*", "MeshInstance3D", true, false)[0]
	var material: ShaderMaterial = mesh_instance.material_override as ShaderMaterial
	var fur_color: Color = material.get_shader_parameter("albedo_color")
	material.set_shader_parameter("albedo_color", Color(fur_color * (1.0 + fur_lightness), fur_color.a))
