class_name FireDrillKeys
extends Node

## Test keys for the flower fire, with or without Reels mode: light it, bring the flowers
## back, and a whole bucket run (pick the bucket up, fill and throw until the fire is out,
## put it back), to try the flow before writing a take's script.

const IGNITE_ACTION: StringName = &"ignite_flowers"
const RESET_ACTION: StringName = &"reset_flowers"
const BUCKET_RUN_ACTION: StringName = &"debug_bucket_run"

@export var flower_fire: FlowerFire
@export var bucket_carrier: BucketCarrier


func _unhandled_input(event: InputEvent) -> void:
	if event.is_action_pressed(IGNITE_ACTION):
		flower_fire.ignite()
	elif event.is_action_pressed(RESET_ACTION):
		flower_fire.reset()
	elif event.is_action_pressed(BUCKET_RUN_ACTION):
		_run_bucket_drill()


func _run_bucket_drill() -> void:
	if bucket_carrier.is_busy():
		return
	if not await bucket_carrier.pick_up_bucket():
		return
	while flower_fire.is_burning():
		if not await bucket_carrier.fill_bucket():
			break
		if not await bucket_carrier.throw_water():
			break
	await bucket_carrier.put_bucket_back()
