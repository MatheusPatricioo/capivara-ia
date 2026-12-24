class_name BucketCarrier
extends Node

## The capybara's bucket errands: pick the bucket up, fill it at the pond, throw the water
## on the burning flowers (one flower at a time, walking to each) and put it back. Each
## action walks her where it happens and returns true once done, false when it could not (wrong bucket state, already busy,
## the walk got stuck). From picking the bucket up until putting it back, nothing else moves
## her: Capybara.is_scripted tells the brain's errands, her home, listening and strolling to
## stand aside, as TakeScriptPlayer does while a take's script plays.

## A walk that takes longer (something in the way) gives up.
const ARRIVAL_TIMEOUT_SECONDS: float = 40.0
## After arriving she still turns to face the place: actions wait for that.
const SETTLE_SECONDS: float = 0.35
## Closer than this to where she must stand, she does not walk, in meters.
const ALREADY_THERE_DISTANCE: float = 0.1

@export var bucket: Bucket
@export var flower_fire: FlowerFire
@export var bucket_point_id: StringName = &"bucket"
## Right at the water, closer than the pond's own point, so the bucket reaches it.
@export var pond_point_id: StringName = &"pond_bank"
## Where the bucket handle sits, in her body's space (forward is -Z): her mouth.
@export var grip_position: Vector3 = Vector3(0.0, 0.3, -0.46)
## A determined walk, like the brain's errands.
@export var walk_speed_scale: float = 1.3
@export var dip_seconds: float = 0.5
## How far she lowers her head to dip the bucket, in degrees.
@export var dip_head_degrees: float = 22.0
@export var tip_seconds: float = 0.3
## How long she pours on each flower.
@export var pour_seconds: float = 0.6

var _capybara: Capybara
var _wander: CapybaraWander
var _home: CapybaraHome
var _body_animation: CapybaraBodyAnimation
var _grip: Marker3D
var _is_acting: bool = false
## False when someone else (a take's script) already held her before the bucket came.
var _holds_control: bool = false


func _ready() -> void:
	_capybara = get_parent() as Capybara
	_wander = _capybara.get_node("Wander") as CapybaraWander
	_home = _capybara.get_node("Home") as CapybaraHome
	_body_animation = _capybara.get_node("Body") as CapybaraBodyAnimation
	_grip = Marker3D.new()
	_grip.name = "BucketGrip"
	_grip.position = grip_position
	# On her body, so the bucket turns, bobs and leans with her.
	_body_animation.add_child.call_deferred(_grip)


func is_busy() -> bool:
	return _is_acting


func pick_up_bucket() -> bool:
	if _is_acting or bucket.is_carried():
		return false
	_is_acting = true
	_take_control()
	var has_arrived: bool = await _walk_to(bucket_point_id)
	if has_arrived:
		bucket.pick_up(_grip)
	else:
		_give_back_control()
	_is_acting = false
	return has_arrived


func fill_bucket() -> bool:
	if _is_acting or bucket.state() != Bucket.State.CARRIED_EMPTY:
		return false
	_is_acting = true
	var has_arrived: bool = await _walk_to(pond_point_id)
	if has_arrived:
		await _dip(1.0)
		bucket.fill()
		await _dip(0.0)
	_is_acting = false
	return has_arrived


## Waters burning flowers one by one, always the closest one next, until the pail is empty
## or nothing burns. Returns true when she watered at least one flower.
func throw_water() -> bool:
	if _is_acting or bucket.state() != Bucket.State.CARRIED_FULL:
		return false
	_is_acting = true
	var has_watered: bool = false
	while bucket.state() == Bucket.State.CARRIED_FULL:
		var flower_index: int = _closest_burning_flower()
		if flower_index == FlowerFire.NO_FLOWER:
			break
		var stand_position: Vector3 = flower_fire.stand_position(flower_index)
		if not await _walk_to_position(stand_position, flower_fire.flower_global_position(flower_index)):
			break
		# It may have burned out while she walked: then the closest one left is next.
		if flower_fire.is_flower_burning(flower_index):
			await _pour_on(flower_index)
			has_watered = true
	_is_acting = false
	return has_watered


## Waters the flower bed with no fire: the closest flower first, one pour each, until the
## pail is empty. Returns true when she watered at least one flower.
func water_flowers() -> bool:
	if _is_acting or bucket.state() != Bucket.State.CARRIED_FULL:
		return false
	_is_acting = true
	var watered_indices: Array[int] = []
	while bucket.state() == Bucket.State.CARRIED_FULL and watered_indices.size() < flower_fire.flower_count():
		var flower_index: int = _closest_flower_except(watered_indices)
		var stand_position: Vector3 = flower_fire.stand_position(flower_index)
		if not await _walk_to_position(stand_position, flower_fire.flower_global_position(flower_index)):
			break
		await _pour_on(flower_index)
		watered_indices.append(flower_index)
	_is_acting = false
	return not watered_indices.is_empty()


## Waters burning flowers until the fire is out, going back to the pond to fill the pail
## whenever it empties while flowers still burn. The bucket must already be in her mouth.
## Returns true when the fire is out.
func put_out_fire() -> bool:
	while flower_fire.is_burning():
		if bucket.state() == Bucket.State.CARRIED_EMPTY and not await fill_bucket():
			return false
		if not await throw_water():
			return false
	return true


## Back on its spot even when the walk gets stuck, so the bucket never stays in her mouth.
func put_bucket_back() -> bool:
	if _is_acting or not bucket.is_carried():
		return false
	_is_acting = true
	var has_arrived: bool = await _walk_to(bucket_point_id)
	bucket.put_down()
	_give_back_control()
	_is_acting = false
	return has_arrived


func _take_control() -> void:
	if _capybara.is_scripted:
		return
	_holds_control = true
	_capybara.is_scripted = true
	_wander.hold()
	_home.come_out_for_script()


func _give_back_control() -> void:
	if not _holds_control:
		return
	_holds_control = false
	_capybara.is_scripted = false
	_wander.release()
	_home.refresh()


func _closest_burning_flower() -> int:
	var closest_index: int = FlowerFire.NO_FLOWER
	var closest_distance: float = INF
	for flower_index: int in flower_fire.burning_flower_indices():
		var distance: float = _capybara.global_position.distance_to(flower_fire.stand_position(flower_index))
		if distance < closest_distance:
			closest_index = flower_index
			closest_distance = distance
	return closest_index


func _closest_flower_except(skipped_indices: Array[int]) -> int:
	var closest_index: int = FlowerFire.NO_FLOWER
	var closest_distance: float = INF
	for flower_index: int in flower_fire.flower_count():
		var distance: float = _capybara.global_position.distance_to(flower_fire.stand_position(flower_index))
		if flower_index not in skipped_indices and distance < closest_distance:
			closest_index = flower_index
			closest_distance = distance
	return closest_index


func _pour_on(flower_index: int) -> void:
	await _animate_bucket("pour_amount", 1.0, tip_seconds)
	bucket.pour(pour_seconds)
	# The flame goes out when the first drops land, not when the pail starts tipping.
	await get_tree().create_timer(pour_seconds * 0.5).timeout
	flower_fire.throw_water_on(flower_index)
	await get_tree().create_timer(pour_seconds * 0.5).timeout
	await _animate_bucket("pour_amount", 0.0, tip_seconds)


func _walk_to(point_id: StringName) -> bool:
	if _capybara.find_interaction_point(point_id) == null:
		push_warning("Unknown interaction point: %s" % point_id)
		return false
	_capybara.go_to_point(point_id, walk_speed_scale)
	return await _wait_for_arrival()


## Walks there and faces look_target. For the next flower in the same column she is already
## there, so she only turns to face it.
func _walk_to_position(stand_position: Vector3, look_target: Vector3) -> bool:
	var offset: Vector3 = stand_position - _capybara.global_position
	if Vector2(offset.x, offset.z).length() < ALREADY_THERE_DISTANCE:
		_capybara.stop_and_face(look_target)
		await get_tree().create_timer(SETTLE_SECONDS).timeout
		return true
	_capybara.go_to_position(stand_position, look_target, walk_speed_scale)
	return await _wait_for_arrival()


## Arrival comes as destination_reached, after the walk started by the caller.
func _wait_for_arrival() -> bool:
	var arrival: Array[bool] = [false]
	var on_arrival: Callable = func() -> void: arrival[0] = true
	_capybara.destination_reached.connect(on_arrival, CONNECT_ONE_SHOT)
	var waited_seconds: float = 0.0
	while not arrival[0] and waited_seconds < ARRIVAL_TIMEOUT_SECONDS:
		await get_tree().process_frame
		waited_seconds += get_process_delta_time()
	if _capybara.destination_reached.is_connected(on_arrival):
		_capybara.destination_reached.disconnect(on_arrival)
	if arrival[0]:
		await get_tree().create_timer(SETTLE_SECONDS).timeout
	return arrival[0]


## She lowers her head (the bucket hangs from her mouth, so it goes down too) and the bucket
## reaches a little further, into the water. amount 0 is back up.
func _dip(amount: float) -> void:
	var tween: Tween = create_tween().set_parallel().set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN_OUT)
	tween.tween_property(_body_animation, "errand_droop_degrees", dip_head_degrees * amount, dip_seconds)
	tween.tween_property(bucket, "dip_amount", amount, dip_seconds)
	await tween.finished


func _animate_bucket(property: String, target: float, seconds: float) -> void:
	var tween: Tween = create_tween().set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN_OUT)
	tween.tween_property(bucket, property, target, seconds)
	await tween.finished
