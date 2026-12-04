class_name FlowerFireReporter
extends Node

## Tells the brain when the flower bed catches fire and when the fire is over, with how
## many flowers burned. Only reports: what she does about it is up to the brain.

const EMERGENCY_KIND: StringName = &"flower_fire"
const DESCRIPTION: String = "o canteiro de flores vermelhas, perto do lago, está pegando fogo"

@export var flower_fire: FlowerFire


func _ready() -> void:
	flower_fire.fire_started.connect(_on_fire_started)
	flower_fire.fire_put_out.connect(_on_fire_put_out)
	flower_fire.fire_reset.connect(_on_fire_reset)


func _on_fire_started() -> void:
	Brain.report_emergency_started(EMERGENCY_KIND, DESCRIPTION)


func _on_fire_put_out(_saved_count: int, burned_count: int) -> void:
	Brain.report_emergency_ended(EMERGENCY_KIND, burned_count, flower_fire.flower_count())


## The flowers are all back: nothing was lost.
func _on_fire_reset() -> void:
	Brain.report_emergency_ended(EMERGENCY_KIND, 0, flower_fire.flower_count())
