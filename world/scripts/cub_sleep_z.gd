extends Node3D

## While the cub naps (CapybaraCubAntics.is_napping), little "z" and "Z" letters rise from
## her head one after another, drifting, growing and fading out, like in a cartoon.

const LETTERS: Array[String] = ["z", "Z"]

## Seconds between two letters, and how long one takes to rise and fade.
@export var seconds_between: float = 0.8
@export var rise_seconds: float = 2.2
## How high a letter rises, and how far it drifts sideways, in meters.
@export var rise_meters: float = 0.4
@export var drift_meters: float = 0.12
@export var font_size: int = 40
@export var pixel_size: float = 0.003

var _seconds_to_next: float = 0.0
var _letter_index: int = 0

@onready var _antics: CapybaraCubAntics = get_parent().get_node("Antics") as CapybaraCubAntics


func _process(delta: float) -> void:
	if not _antics.is_napping():
		_seconds_to_next = 0.0
		return
	_seconds_to_next -= delta
	if _seconds_to_next <= 0.0:
		_seconds_to_next = seconds_between
		_rise_letter()


func _rise_letter() -> void:
	var letter: Label3D = Label3D.new()
	letter.text = LETTERS[_letter_index % LETTERS.size()]
	_letter_index += 1
	letter.font_size = font_size
	letter.pixel_size = pixel_size
	letter.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	letter.modulate.a = 0.0
	letter.scale = Vector3.ONE * 0.6
	add_child(letter)
	var drift: Vector3 = Vector3(randf_range(-1.0, 1.0), 0.0, randf_range(-1.0, 1.0)).normalized() * drift_meters
	var tween: Tween = letter.create_tween().set_parallel()
	tween.tween_property(letter, "position", Vector3.UP * rise_meters + drift, rise_seconds).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_OUT)
	tween.tween_property(letter, "scale", Vector3.ONE * 1.2, rise_seconds)
	tween.tween_property(letter, "modulate:a", 1.0, rise_seconds * 0.25)
	tween.tween_property(letter, "modulate:a", 0.0, rise_seconds * 0.5).set_delay(rise_seconds * 0.5)
	tween.chain().tween_callback(letter.queue_free)
