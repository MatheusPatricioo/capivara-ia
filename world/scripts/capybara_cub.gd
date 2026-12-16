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
##   her head low or lifted by her mood, lowered to drink) a moment later, as a child
##   copies, and follows her walks.
## - She is a baby: while her mother stands still she plays her own antics
##   (CapybaraCubAntics), which move her through antic_spot, faces_mother and spin_radians.
##
## Besides following her (follow), she can swim in the pond (swim), play, running
## around her mother with little hops (play), or drink beside her (drink).
##
## The C key puts her away (she walks into the house and stays there) or lets her out
## again, at the house's door; the choice is kept for the next start.

enum Activity { FOLLOW, SWIM, PLAY, DRINK, HOME }

const GROUP_NAME: StringName = &"capybara_cub"
const TOGGLE_ACTION: StringName = &"toggle_cub"
const SETTINGS_PATH: String = "user://capybara_cub.cfg"
const HOME_POINT_ID: StringName = &"dog_house"
## Her spot moves onto the walkable map by at most this, in meters.
const MAX_SPOT_SHIFT_METERS: float = 1.0

@export var mother: Capybara
## Where she likes to stand, in her mother's space: a little to the side and behind.
@export var spot_beside_mother: Vector3 = Vector3(0.65, 0.0, 0.15)
## Where she drinks, in her mother's space: at her side and a little ahead, so her
## short neck reaches the water as far as her mother's does.
@export var drink_spot_beside_mother: Vector3 = Vector3(0.6, 0.0, -0.3)
@export var max_speed: float = 4.0
## How quickly she speeds up and slows down, in m/s².
@export var acceleration: float = 9.0
@export var turn_speed: float = 6.0
## Close enough to her spot to stop walking, in meters. She sets off again only past
## start_distance, so she does not shuffle on the spot.
@export var arrival_tolerance: float = 0.12
@export var start_distance: float = 0.35
## Extra speed per meter behind her spot, on top of her mother's speed, in m/s.
@export var catch_up_per_meter: float = 2.5
## Farther than this from her spot, in meters, she walks the navigation path around trees
## and fences; closer, straight to it.
@export var path_distance: float = 1.2
## Center to center, in meters: their bodies never overlap.
@export var mother_keep_away_meters: float = 0.62
## During an antic with a spot by her mother, they may touch: only this far apart.
@export var antic_keep_away_meters: float = 0.3
## Within this distance of her mother, in meters, she walks around her, not into her.
@export var mother_avoid_meters: float = 1.2
## How much lighter her fur is than her mother's: 0 the same, 1 twice as bright.
@export_range(0.0, 1.0) var fur_lightness: float = 0.65
## She never comes closer to the computer than this, in meters.
@export var computer_keep_away_meters: float = 1.5
## How quickly she copies her mother's pose: lower is a longer delay.
@export var copy_sharpness: float = 3.0
## Standing, her head turns toward her mother, at most this far, in degrees, and now and
## then glances somewhere else for a moment.
@export var max_head_turn_degrees: float = 60.0
@export var head_turn_sharpness: float = 4.0
@export var glance_degrees: float = 45.0
@export_group("Swim")
## How far below the water her feet go while she swims, so only her back shows.
@export var swim_depth: float = 0.16
## The circle she paddles around, near the middle of the pond, and how long one takes.
@export var swim_circle_radius: float = 0.4
@export var swim_circle_seconds: float = 10.0
## How close to the bank the circle's middle is: 0 the pond's middle, 1 the bank.
@export_range(0.0, 1.0) var swim_toward_bank: float = 0.6
## Closer than this to the pond's middle, she is in the water, in meters.
@export var pond_radius: float = 1.6
@export_group("Play")
@export var play_circle_radius: float = 1.0
@export var play_circle_seconds: float = 4.0
@export var play_hop_every_seconds: float = 1.3
@export var play_hops: int = 2

var activity: Activity = Activity.FOLLOW
var _activity_seconds: float = 0.0
var _seconds_to_next_hop: float = 0.0
var _computer: InteractionPoint
var _pond: InteractionPoint
var _home: InteractionPoint
var _is_walking: bool = false
## An antic's spot in her mother's space, used instead of her usual one while following.
var antic_spot: Vector3 = Vector3.ZERO
var has_antic_spot: bool = false
## Standing, she faces her mother instead of the way her mother faces.
var faces_mother: bool = false
## Extra turn on top of where she faces, in radians (chasing her tail).
var spin_radians: float = 0.0
var _facing_angle: float = 0.0
## Where a glance takes her eyes off her mother, in degrees (0 looks at her), and until when.
var _glance_offset: float = 0.0
var _seconds_to_next_glance: float = 2.0

@onready var _body: CapybaraBodyAnimation = $Body
@onready var _navigation: NavigationAgent3D = $NavigationAgent3D
@onready var _mother_body: CapybaraBodyAnimation = mother.get_node("Body") as CapybaraBodyAnimation
@onready var _antics: CapybaraCubAntics = $Antics


func _ready() -> void:
	add_to_group(GROUP_NAME)
	_lighten_fur()
	global_position = _spot()
	# Deferred: the house is further down the world scene and may not be in the tree yet.
	_start_where_she_was_left.call_deferred()


func _unhandled_input(event: InputEvent) -> void:
	if event.is_action_pressed(TOGGLE_ACTION):
		set_out(not is_out())
		get_viewport().set_input_as_handled()


## False while she is put away, in the house or walking to it.
func is_out() -> bool:
	return activity != Activity.HOME


## Lets her out (she follows her mother from the house's door) or puts her away in the
## house, and keeps the choice for the next start.
func set_out(out: bool) -> void:
	if out:
		follow()
	else:
		_start(Activity.HOME)
	var settings: ConfigFile = ConfigFile.new()
	settings.set_value("cub", "out", out)
	settings.save(SETTINGS_PATH)


## True while she walks to her spot: she is not there yet.
func is_walking() -> bool:
	return _is_walking


## Where the camera should look from to see her face, flat on the ground (as Capybara).
func facing_direction() -> Vector3:
	var front: Vector3 = -_body.global_basis.z
	return Vector3(front.x, 0.0, front.z).normalized()


func _start_where_she_was_left() -> void:
	var settings: ConfigFile = ConfigFile.new()
	settings.load(SETTINGS_PATH)
	if settings.get_value("cub", "out", true):
		return
	_start(Activity.HOME)
	visible = false
	if _home_point() != null:
		global_position = _home_point().global_position


## shortcut: no physics body; small props with no navigation hole (flowers, stones) she
## walks through, as her mother does.
func _physics_process(delta: float) -> void:
	var spot: Vector3 = _walkable(_spot())
	var to_spot: Vector3 = spot - global_position
	to_spot.y = 0.0
	var mother_velocity: Vector3 = Vector3(mother.velocity.x, 0.0, mother.velocity.z)
	var mother_walks: bool = activity == Activity.FOLLOW and mother_velocity.length() > 0.1
	_is_walking = mother_walks or to_spot.length() > (arrival_tolerance if _is_walking else start_distance)
	var desired_velocity: Vector3 = Vector3.ZERO
	if _is_walking:
		desired_velocity = _velocity_toward(spot, to_spot, mother_velocity if mother_walks else Vector3.ZERO)
	# Going into the house she may pass her mother, who sleeps there.
	# An antic's spot may be right against her: then she walks straight to it.
	if activity != Activity.HOME and not has_antic_spot:
		desired_velocity = _around_mother(desired_velocity)
	velocity = velocity.move_toward(desired_velocity, acceleration * delta)
	global_position += velocity * delta
	if activity != Activity.HOME:
		_stay_out_of_mother()
	global_position.y = move_toward(global_position.y, _height(), delta)
	_activity_seconds += delta
	if activity == Activity.HOME and visible and to_spot.length() <= start_distance:
		visible = false
	_hop_while_playing(delta)
	_turn(delta)
	_look_around(delta)
	_copy_mother(delta)


## Her mother's speed (kept alongside her), plus more the farther she is behind; far away,
## along the navigation path.
func _velocity_toward(spot: Vector3, to_spot: Vector3, mother_velocity: Vector3) -> Vector3:
	if to_spot.length() > path_distance:
		_navigation.target_position = spot
		var to_next: Vector3 = _navigation.get_next_path_position() - global_position
		to_next.y = 0.0
		# No path (she stands off the map, or it is not built yet): straight to the spot.
		if to_next.length() < 0.05:
			to_next = to_spot
		var speed: float = minf(max_speed, mother_velocity.length() + to_spot.length() * catch_up_per_meter)
		return to_next.normalized() * speed
	return (mother_velocity + to_spot * catch_up_per_meter).limit_length(max_speed)


## Near her mother, the part of the walk that goes into her is taken out: she walks around.
func _around_mother(desired_velocity: Vector3) -> Vector3:
	var to_mother: Vector3 = mother.global_position - global_position
	to_mother.y = 0.0
	if to_mother.length() > mother_avoid_meters or to_mother.length() < 0.01:
		return desired_velocity
	var inward: float = desired_velocity.dot(to_mother.normalized())
	if inward <= 0.0:
		return desired_velocity
	var around: Vector3 = desired_velocity - to_mother.normalized() * inward
	return around.normalized() * desired_velocity.length() if around.length() > 0.01 else around


## Their bodies never overlap: when her mother walks into her, she is nudged aside.
func _stay_out_of_mother() -> void:
	var from_mother: Vector3 = global_position - mother.global_position
	from_mother.y = 0.0
	var keep_away: float = antic_keep_away_meters if has_antic_spot else mother_keep_away_meters
	if from_mother.length() >= keep_away:
		return
	if from_mother.length() < 0.01:
		from_mother = -mother.facing_direction().cross(Vector3.UP)
	var pushed: Vector3 = mother.global_position + from_mother.normalized() * keep_away
	global_position = Vector3(pushed.x, global_position.y, pushed.z)


## The nearest point she can walk to; in the water (swimming) any point is fine. A map
## with no regions yet answers with the origin: a "nearest" point that far is ignored.
func _walkable(spot: Vector3) -> Vector3:
	var navigation_map: RID = get_world_3d().navigation_map
	# The map keeps half a meter off the pond: drinking, she goes up to the bank.
	if activity == Activity.SWIM or activity == Activity.DRINK or NavigationServer3D.map_get_iteration_id(navigation_map) == 0:
		return spot
	var walkable: Vector3 = NavigationServer3D.map_get_closest_point(navigation_map, spot)
	if Vector2(walkable.x - spot.x, walkable.z - spot.z).length() > MAX_SPOT_SHIFT_METERS:
		return spot
	return Vector3(walkable.x, spot.y, walkable.z)


## When her mother appears somewhere else at once (a cut), she is beside her too.
func appear_beside_mother() -> void:
	if is_out():
		global_position = _walkable(_spot())
		velocity = Vector3.ZERO


func follow() -> void:
	_start(Activity.FOLLOW)


func swim() -> void:
	_start(Activity.SWIM)


func play() -> void:
	_start(Activity.PLAY)


func drink() -> void:
	_start(Activity.DRINK)


## Follows her mother and plays this antic (CapybaraCubAntics.ANTICS) at once.
func play_antic(antic: StringName) -> void:
	follow()
	_antics.play_now(antic)


## The antic she plays now (CapybaraCubAntics.ANTICS), or empty.
func playing_antic() -> StringName:
	return _antics.playing_antic()


## Out of the house, she shows up at its door first.
func _start(new_activity: Activity) -> void:
	if new_activity != Activity.HOME and not visible:
		if _home_point() != null:
			global_position = _home_point().global_position
		visible = true
	activity = new_activity
	_activity_seconds = 0.0
	_seconds_to_next_hop = 0.0


func _spot() -> Vector3:
	match activity:
		Activity.SWIM when _pond_point() != null:
			var pond_middle: Vector3 = _pond_middle()
			var circle_middle: Vector3 = pond_middle.lerp(_pond_point().global_position, swim_toward_bank)
			return circle_middle + _on_circle(swim_circle_radius, swim_circle_seconds)
		Activity.PLAY:
			return mother.global_position + _on_circle(play_circle_radius, play_circle_seconds)
		Activity.DRINK:
			return mother.global_position + Basis(Vector3.UP, _mother_body.rotation.y) * drink_spot_beside_mother
		Activity.HOME when _home_point() != null:
			return _home_point().global_position
		Activity.FOLLOW when has_antic_spot:
			return mother.global_position + Basis(Vector3.UP, _mother_body.rotation.y) * antic_spot
	return _spot_beside_mother()


## Where she is after _activity_seconds going round a circle of that radius.
func _on_circle(radius: float, seconds_per_turn: float) -> Vector3:
	var angle: float = _activity_seconds / seconds_per_turn * TAU
	return Vector3(cos(angle), 0.0, sin(angle)) * radius


## In the pond her feet sink below the water; elsewhere she walks where her mother does.
func _height() -> float:
	var pond: InteractionPoint = _pond_point()
	if pond == null:
		return mother.global_position.y
	var from_middle: Vector3 = global_position - _pond_middle()
	from_middle.y = 0.0
	if from_middle.length() > pond_radius:
		return mother.global_position.y
	var water: Node3D = pond.get_parent().get_node("WaterSurface") as Node3D
	return water.global_position.y - swim_depth


func _hop_while_playing(delta: float) -> void:
	if activity != Activity.PLAY:
		return
	_seconds_to_next_hop -= delta
	if _seconds_to_next_hop <= 0.0:
		_seconds_to_next_hop = play_hop_every_seconds
		_body.hop(play_hops)


func _pond_point() -> InteractionPoint:
	if _pond == null:
		_pond = mother.find_interaction_point(&"pond")
	return _pond


func _home_point() -> InteractionPoint:
	if _home == null:
		_home = mother.find_interaction_point(HOME_POINT_ID)
	return _home


func _pond_middle() -> Vector3:
	return (_pond_point().get_parent() as Node3D).global_position


## Her spot beside her mother, pushed out of the circle around the computer.
func _spot_beside_mother() -> Vector3:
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


## Faces where she walks; standing, faces the way her mother faces (or her mother).
func _turn(delta: float) -> void:
	var target_angle: float = _mother_body.rotation.y
	var to_mother: Vector3 = mother.global_position - global_position
	if faces_mother and Vector2(to_mother.x, to_mother.z).length() > 0.05:
		target_angle = atan2(-to_mother.x, -to_mother.z)
	var flat_velocity: Vector2 = Vector2(velocity.x, velocity.z)
	if flat_velocity.length() > 0.2:
		# The body's front is -z, as in Capybara.
		target_angle = atan2(-velocity.x, -velocity.z)
	_facing_angle = lerp_angle(_facing_angle, target_angle, clampf(turn_speed * delta, 0.0, 1.0))
	_body.rotation.y = _facing_angle + spin_radians


## Standing, her head turns toward her mother, with a glance elsewhere now and then;
## walking, rolling, lying or spinning, it looks straight ahead. An antic adds its own turn.
func _look_around(delta: float) -> void:
	_seconds_to_next_glance -= delta
	if _seconds_to_next_glance <= 0.0:
		var glances: bool = _glance_offset == 0.0 and randf() < 0.4
		_glance_offset = randf_range(-glance_degrees, glance_degrees) if glances else 0.0
		_seconds_to_next_glance = randf_range(0.8, 1.6) if glances else randf_range(2.0, 5.0)
	var target: float = _antics.head_turn_degrees
	var to_mother: Vector3 = mother.global_position - global_position
	var free_to_look: bool = (
		not _is_walking
		and absf(spin_radians) < 0.01
		and absf(_body.roll_degrees) < 30.0
		and _body.lying_amount < 0.3
		and Vector2(to_mother.x, to_mother.z).length() > 0.05
	)
	if free_to_look:
		var toward_mother: float = rad_to_deg(wrapf(atan2(-to_mother.x, -to_mother.z) - _facing_angle, -PI, PI))
		target += clampf(toward_mother + _glance_offset, -max_head_turn_degrees, max_head_turn_degrees)
	var weight: float = 1.0 - exp(-head_turn_sharpness * delta)
	_body.head_turn_degrees = lerpf(_body.head_turn_degrees, target, weight)


## Her mother's pose a moment later, plus her own antic's (lying down, head low or lifted).
func _copy_mother(delta: float) -> void:
	var weight: float = 1.0 - exp(-copy_sharpness * delta)
	_body.lying_amount = lerpf(_body.lying_amount, maxf(_mother_body.lying_amount, _antics.lying_amount), weight)
	_body.mood_droop_degrees = lerpf(_body.mood_droop_degrees, _mother_body.mood_droop_degrees, weight)
	_body.errand_droop_degrees = lerpf(_body.errand_droop_degrees, _mother_body.errand_droop_degrees, weight)
	var pose_droop: float = _mother_body.pose_droop_degrees + _antics.head_droop_degrees
	_body.pose_droop_degrees = lerpf(_body.pose_droop_degrees, pose_droop, weight)


## Brightens the walking material the Body made from the model (its albedo_color
## multiplies the fur texture).
func _lighten_fur() -> void:
	var mesh_instance: MeshInstance3D = _body.find_children("*", "MeshInstance3D", true, false)[0]
	var material: ShaderMaterial = mesh_instance.material_override as ShaderMaterial
	var fur_color: Color = material.get_shader_parameter("albedo_color")
	material.set_shader_parameter("albedo_color", Color(fur_color * (1.0 + fur_lightness), fur_color.a))
