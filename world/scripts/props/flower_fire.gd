class_name FlowerFire
extends Node3D

## A fire in the FlowerBed it belongs to (its parent), flower by flower. It starts in one
## flower and spreads to a neighbor every few seconds. A burning flower that gets no water
## within seconds_to_char turns to charcoal: all black, smaller and drooping, until reset().
## A flower that gets water (throw_water_on) is saved and does not catch fire again. The fire
## is out when no flower burns anymore. FlowerBed only builds the bed: this node draws the
## flames and the charred copies next to its flowers.

signal fire_started
signal flower_burned(burned_count: int)
signal flower_saved(flower_index: int)
signal fire_put_out(saved_count: int, burned_count: int)
## reset() put out a fire that was still burning, bringing every flower back.
signal fire_reset

enum State { HEALTHY, BURNING, PUT_OUT }
enum FlowerState { HEALTHY, BURNING, SAVED, CHARRED }

const NO_FLOWER: int = -1
const CHARRED_COLOR: Color = Color(0.06, 0.05, 0.045)
## A zero basis draws nothing: how a flower hides from one drawer to show in the other.
const HIDDEN_BASIS: Basis = Basis(Vector3.ZERO, Vector3.ZERO, Vector3.ZERO)
const FIRE_LIGHT_COLOR: Color = Color(1.0, 0.55, 0.2)
## Flames on a flower grow from this fraction of their size while it burns.
const NEW_FLAME_SIZE: float = 0.6
## With this many flowers burning, the light and the smoke are at full strength.
const FLOWERS_FOR_FULL_FIRE: int = 4

## How long a burning flower lasts without water before it turns to charcoal.
@export var seconds_to_char: float = 20.0
## Every this many seconds, the fire jumps from a burning flower to a neighbor.
@export var seconds_per_spread: float = 12.0
## Flowers closer than this are neighbors: the next one in the row or in the next row.
@export var spread_reach: float = 0.45
## Where she stands to water a flower: this far out from the bed's long side, in meters.
@export var stand_distance: float = 0.5
## She never stands closer than this to the bed's ends, in meters: the sign, the lamp post
## and the pot stand there. She waters the end flowers at a slant.
@export var stand_end_margin: float = 0.45
## Size of a charred flower, as a fraction of its healthy size.
@export_range(0.2, 1.0) var charred_scale: float = 0.6
## A charred flower droops by a random angle up to this, in degrees.
@export var max_droop_degrees: float = 35.0
@export var light_energy: float = 2.5
@export var light_range: float = 3.0
## How strongly the light flickers, as a fraction of its energy.
@export_range(0.0, 1.0) var light_flicker: float = 0.35

var _state: State = State.HEALTHY
var _flowers: Array[Flower] = []
var _burned_count: int = 0
var _seconds_until_spread: float = 0.0
var _flicker_seconds: float = 0.0
var _random: RandomNumberGenerator = RandomNumberGenerator.new()
var _smoke: GPUParticles3D
var _put_out_puff: GPUParticles3D
var _light: OmniLight3D

@onready var _bed: FlowerBed = get_parent() as FlowerBed


## One flower of the bed: its instance in every drawer of its model and in their charred
## twins, its own flames and steam, and how long it still lasts while burning.
class Flower:
	var drawers: Array[MultiMeshInstance3D] = []
	var charred_drawers: Array[MultiMeshInstance3D] = []
	var index: int = 0
	var healthy_transforms: Array[Transform3D] = []
	## In this node's space, at the foot of the flower.
	var base_position: Vector3 = Vector3.ZERO
	var state: FlowerState = FlowerState.HEALTHY
	var burn_seconds_left: float = 0.0
	var flames: GPUParticles3D
	var steam: GPUParticles3D


func _ready() -> void:
	_random.randomize()
	_build_bed_effects()
	# Children are ready before their parent: the bed plants its flowers in its own _ready.
	if _bed.is_node_ready():
		_collect_flowers()
	else:
		_bed.ready.connect(_collect_flowers, CONNECT_ONE_SHOT)


func is_burning() -> bool:
	return _state == State.BURNING


func state() -> State:
	return _state


func flower_count() -> int:
	return _flowers.size()


func flower_state(flower_index: int) -> FlowerState:
	return _flowers[flower_index].state


func is_flower_burning(flower_index: int) -> bool:
	return _flowers[flower_index].state == FlowerState.BURNING


func burning_flower_indices() -> Array[int]:
	var indices: Array[int] = []
	for flower_index: int in _flowers.size():
		if is_flower_burning(flower_index):
			indices.append(flower_index)
	return indices


func flower_global_position(flower_index: int) -> Vector3:
	return to_global(_flowers[flower_index].base_position)


## Beside the bed's long side that faces the pond (local -X), level with the flower: from
## there she reaches both rows.
func stand_position(flower_index: int) -> Vector3:
	var bed_side_x: float = -_bed.size.x / 2.0 - stand_distance
	var farthest_z: float = maxf(_bed.size.y / 2.0 - stand_end_margin, 0.0)
	var stand_z: float = clampf(_flowers[flower_index].base_position.z, -farthest_z, farthest_z)
	return to_global(Vector3(bed_side_x, 0.0, stand_z))


## Sets one healthy flower on fire, unless the bed already burns or has none left.
func ignite() -> void:
	if _state == State.BURNING:
		return
	var healthy_flowers: Array[Flower] = _flowers_in(FlowerState.HEALTHY)
	if healthy_flowers.is_empty():
		return
	_state = State.BURNING
	_seconds_until_spread = seconds_per_spread
	_set_burning(healthy_flowers[_random.randi_range(0, healthy_flowers.size() - 1)])
	_smoke.emitting = true
	_light.visible = true
	fire_started.emit()


## A splash of water on one flower: a burning one is saved, with a puff of steam.
## Returns false when that flower was not burning.
func throw_water_on(flower_index: int) -> bool:
	var flower: Flower = _flowers[flower_index]
	if flower.state != FlowerState.BURNING:
		return false
	flower.state = FlowerState.SAVED
	flower.flames.emitting = false
	flower.steam.restart()
	flower_saved.emit(flower_index)
	_go_out_when_nothing_burns()
	return true


## Puts any fire out without smoke and brings every flower back.
func reset() -> void:
	var was_burning: bool = _state == State.BURNING
	_smoke.emitting = false
	_put_out_puff.emitting = false
	_light.visible = false
	for flower: Flower in _flowers:
		flower.flames.emitting = false
		flower.steam.emitting = false
		_restore(flower)
	_burned_count = 0
	_state = State.HEALTHY
	if was_burning:
		fire_reset.emit()


func _process(delta: float) -> void:
	if _state != State.BURNING:
		return
	_burn_flowers(delta)
	if _state != State.BURNING:
		return
	_seconds_until_spread -= delta
	if _seconds_until_spread <= 0.0:
		_seconds_until_spread += seconds_per_spread
		_spread()
	_show_fire_strength(delta)


func _burn_flowers(delta: float) -> void:
	for flower: Flower in _flowers_in(FlowerState.BURNING):
		flower.burn_seconds_left -= delta
		var burned_fraction: float = 1.0 - flower.burn_seconds_left / seconds_to_char
		flower.flames.scale = Vector3.ONE * lerpf(NEW_FLAME_SIZE, 1.0, clampf(burned_fraction, 0.0, 1.0))
		if flower.burn_seconds_left <= 0.0:
			_char(flower)
			_burned_count += 1
			flower_burned.emit(_burned_count)
	_go_out_when_nothing_burns()


## The fire jumps from a random burning flower to one of its healthy neighbors.
func _spread() -> void:
	var spread_options: Array[Flower] = []
	for burning_flower: Flower in _flowers_in(FlowerState.BURNING):
		for flower: Flower in _flowers_in(FlowerState.HEALTHY):
			if flower.base_position.distance_to(burning_flower.base_position) <= spread_reach and not spread_options.has(flower):
				spread_options.append(flower)
	if not spread_options.is_empty():
		_set_burning(spread_options[_random.randi_range(0, spread_options.size() - 1)])


func _set_burning(flower: Flower) -> void:
	flower.state = FlowerState.BURNING
	flower.burn_seconds_left = seconds_to_char
	flower.flames.scale = Vector3.ONE * NEW_FLAME_SIZE
	flower.flames.emitting = true


func _go_out_when_nothing_burns() -> void:
	if _state != State.BURNING or not _flowers_in(FlowerState.BURNING).is_empty():
		return
	_state = State.PUT_OUT
	_smoke.emitting = false
	_light.visible = false
	_put_out_puff.restart()
	fire_put_out.emit(_flowers.size() - _burned_count, _burned_count)


func _flowers_in(flower_state: FlowerState) -> Array[Flower]:
	var matching_flowers: Array[Flower] = []
	for flower: Flower in _flowers:
		if flower.state == flower_state:
			matching_flowers.append(flower)
	return matching_flowers


## More flowers burning: a brighter light and thicker smoke.
func _show_fire_strength(delta: float) -> void:
	var strength: float = clampf(float(_flowers_in(FlowerState.BURNING).size()) / FLOWERS_FOR_FULL_FIRE, 0.25, 1.0)
	_smoke.amount_ratio = strength
	_flicker_seconds += delta
	# A few sine waves at unrelated speeds: a flicker that never visibly repeats.
	var wobble: float = (
		0.5 * sin(_flicker_seconds * 13.0)
		+ 0.3 * sin(_flicker_seconds * 7.3 + 1.0)
		+ 0.2 * sin(_flicker_seconds * 23.1 + 2.0)
	)
	_light.light_energy = light_energy * strength * (1.0 + light_flicker * wobble)


# --- Flowers ---------------------------------------------------------------------------


func _collect_flowers() -> void:
	var charred_material: StandardMaterial3D = StandardMaterial3D.new()
	charred_material.albedo_color = CHARRED_COLOR
	charred_material.roughness = 1.0
	for model_drawers: Array in _bed.flower_drawer_groups():
		var charred_twins: Array[MultiMeshInstance3D] = []
		for drawer: MultiMeshInstance3D in model_drawers:
			charred_twins.append(_add_charred_twin(drawer, charred_material))
		var first_drawer: MultiMeshInstance3D = model_drawers[0]
		for instance_index: int in first_drawer.multimesh.instance_count:
			_flowers.append(_flower_at(model_drawers, charred_twins, instance_index))


## Same mesh and instances as the drawer, all black and hidden until a flower burns.
func _add_charred_twin(drawer: MultiMeshInstance3D, charred_material: Material) -> MultiMeshInstance3D:
	var multimesh: MultiMesh = MultiMesh.new()
	multimesh.transform_format = MultiMesh.TRANSFORM_3D
	multimesh.mesh = drawer.multimesh.mesh
	multimesh.instance_count = drawer.multimesh.instance_count
	for instance_index: int in multimesh.instance_count:
		multimesh.set_instance_transform(instance_index, Transform3D(HIDDEN_BASIS, Vector3.ZERO))
	var twin: MultiMeshInstance3D = MultiMeshInstance3D.new()
	twin.name = "Charred" + drawer.name
	twin.multimesh = multimesh
	twin.material_override = charred_material
	twin.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(twin)
	# This node sits on the bed, but may be moved: the twin overlaps the drawer anyway.
	twin.global_transform = drawer.global_transform
	return twin


func _flower_at(model_drawers: Array, charred_twins: Array[MultiMeshInstance3D], instance_index: int) -> Flower:
	var flower: Flower = Flower.new()
	flower.index = instance_index
	flower.charred_drawers = charred_twins
	for drawer: MultiMeshInstance3D in model_drawers:
		flower.drawers.append(drawer)
		flower.healthy_transforms.append(drawer.multimesh.get_instance_transform(instance_index))
	var first_drawer: MultiMeshInstance3D = model_drawers[0]
	flower.base_position = to_local(first_drawer.to_global(flower.healthy_transforms[0].origin))
	flower.flames = _build_flower_flames()
	flower.flames.position = flower.base_position
	add_child(flower.flames)
	flower.steam = _build_flower_steam()
	flower.steam.position = flower.base_position + Vector3(0.0, 0.1, 0.0)
	add_child(flower.steam)
	return flower


func _char(flower: Flower) -> void:
	flower.state = FlowerState.CHARRED
	flower.flames.emitting = false
	var charred_shape: Transform3D = _random_charred_shape(flower.healthy_transforms[0].origin)
	for part_index: int in flower.drawers.size():
		var healthy_transform: Transform3D = flower.healthy_transforms[part_index]
		flower.drawers[part_index].multimesh.set_instance_transform(flower.index, Transform3D(HIDDEN_BASIS, healthy_transform.origin))
		flower.charred_drawers[part_index].multimesh.set_instance_transform(flower.index, charred_shape * healthy_transform)


func _restore(flower: Flower) -> void:
	for part_index: int in flower.drawers.size():
		var healthy_transform: Transform3D = flower.healthy_transforms[part_index]
		flower.drawers[part_index].multimesh.set_instance_transform(flower.index, healthy_transform)
		flower.charred_drawers[part_index].multimesh.set_instance_transform(flower.index, Transform3D(HIDDEN_BASIS, healthy_transform.origin))
	flower.state = FlowerState.HEALTHY


## Shrinks and droops the flower around its base, so it stays planted in the soil.
## The same shape goes to every part of the flower, so they stay together.
func _random_charred_shape(flower_base: Vector3) -> Transform3D:
	var droop_axis: Vector3 = Vector3.FORWARD.rotated(Vector3.UP, _random.randf_range(0.0, TAU))
	var droop_angle: float = deg_to_rad(_random.randf_range(max_droop_degrees * 0.4, max_droop_degrees))
	var shape_basis: Basis = Basis(droop_axis, droop_angle).scaled(Vector3.ONE * charred_scale)
	return Transform3D(shape_basis, flower_base - shape_basis * flower_base)


# --- Effects ---------------------------------------------------------------------------


func _build_flower_flames() -> GPUParticles3D:
	var settings: LowPolyParticles.Settings = LowPolyParticles.Settings.new()
	settings.amount = 16
	settings.lifetime = 0.7
	settings.sphere_radius = 0.045
	settings.colors = PackedColorArray([
		Color(1.0, 0.78, 0.25), Color(1.0, 0.42, 0.06), Color(0.85, 0.15, 0.03, 0.85), Color(0.4, 0.06, 0.02, 0.0)
	])
	settings.emission_box_extents = Vector3(0.06, 0.04, 0.06)
	settings.spread_degrees = 10.0
	settings.min_speed = 0.4
	settings.max_speed = 0.8
	settings.gravity = Vector3(0.0, 0.8, 0.0)
	settings.min_scale = 0.7
	settings.max_scale = 1.4
	return LowPolyParticles.build("Flames", settings)


func _build_flower_steam() -> GPUParticles3D:
	var settings: LowPolyParticles.Settings = LowPolyParticles.Settings.new()
	settings.amount = 10
	settings.lifetime = 1.2
	settings.one_shot = true
	settings.explosiveness = 0.9
	settings.sphere_radius = 0.05
	settings.colors = PackedColorArray([Color(0.9, 0.9, 0.9, 0.9), Color(0.7, 0.7, 0.7, 0.0)])
	settings.emission_box_extents = Vector3(0.06, 0.02, 0.06)
	settings.spread_degrees = 30.0
	settings.min_speed = 0.3
	settings.max_speed = 0.6
	settings.gravity = Vector3(0.0, 0.2, 0.0)
	settings.min_scale = 1.0
	settings.max_scale = 1.6
	return LowPolyParticles.build("Steam", settings)


func _build_bed_effects() -> void:
	var bed_half_size: Vector3 = Vector3(_bed.size.x / 2.0, 0.02, _bed.size.y / 2.0)
	var soil_top: Vector3 = Vector3(0.0, FlowerBed.FRAME_HEIGHT, 0.0)

	var smoke_settings: LowPolyParticles.Settings = LowPolyParticles.Settings.new()
	smoke_settings.amount = 24
	smoke_settings.lifetime = 2.5
	smoke_settings.sphere_radius = 0.06
	smoke_settings.colors = PackedColorArray([Color(0.18, 0.16, 0.15, 0.0), Color(0.2, 0.18, 0.17, 0.55), Color(0.3, 0.3, 0.3, 0.0)])
	smoke_settings.emission_box_extents = bed_half_size * 0.8
	smoke_settings.spread_degrees = 20.0
	smoke_settings.min_speed = 0.3
	smoke_settings.max_speed = 0.5
	smoke_settings.gravity = Vector3(0.0, 0.15, 0.0)
	smoke_settings.min_scale = 1.0
	smoke_settings.max_scale = 1.6
	smoke_settings.shrinks = false
	_smoke = LowPolyParticles.build("Smoke", smoke_settings)
	_smoke.position = soil_top + Vector3(0.0, 0.3, 0.0)
	add_child(_smoke)

	var puff_settings: LowPolyParticles.Settings = LowPolyParticles.Settings.new()
	puff_settings.amount = 30
	puff_settings.lifetime = 1.8
	puff_settings.one_shot = true
	puff_settings.explosiveness = 0.85
	puff_settings.sphere_radius = 0.06
	puff_settings.colors = PackedColorArray([Color(0.85, 0.85, 0.85, 0.9), Color(0.6, 0.6, 0.6, 0.0)])
	puff_settings.emission_box_extents = bed_half_size * 0.9
	puff_settings.spread_degrees = 35.0
	puff_settings.min_speed = 0.4
	puff_settings.max_speed = 0.9
	puff_settings.gravity = Vector3(0.0, 0.2, 0.0)
	puff_settings.min_scale = 1.0
	puff_settings.max_scale = 1.8
	_put_out_puff = LowPolyParticles.build("PutOutPuff", puff_settings)
	_put_out_puff.position = soil_top
	add_child(_put_out_puff)

	_light = OmniLight3D.new()
	_light.name = "FireLight"
	_light.light_color = FIRE_LIGHT_COLOR
	_light.light_energy = light_energy
	_light.omni_range = light_range
	_light.position = soil_top + Vector3(0.0, 0.5, 0.0)
	_light.visible = false
	add_child(_light)
