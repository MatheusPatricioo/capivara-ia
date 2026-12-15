class_name ClipDuoFraming
extends Node

## Sets the rhythm of the clip camera's two-shot while the cub is out: both alike for a
## while, then a slow lean toward one of them (the cub while she swims or plays, otherwise
## each in turn), and back. Both always stay in the picture: ClipCamera keeps them in and
## pans between the leans slowly. With the cub put away, the camera frames the mother alone.

## Seconds on both alike, and leaning toward one of them.
const BOTH_SECONDS: float = 7.0
const LEAN_SECONDS: float = 6.0
const MOTHER_LEAN: float = 0.2
const BOTH_ALIKE: float = 0.5
const CUB_LEAN: float = 0.8

@export var clip_camera: ClipCamera
@export var cub: CapybaraCub

var _lean: float = BOTH_ALIKE
var _seconds_left: float = BOTH_SECONDS
var _last_lean: float = MOTHER_LEAN


func _ready() -> void:
	clip_camera.film_with(cub)
	clip_camera.favor(_lean)


func _process(delta: float) -> void:
	_seconds_left -= delta
	if _seconds_left > 0.0:
		return
	_lean = _next_lean()
	_seconds_left = BOTH_SECONDS if _lean == BOTH_ALIKE else LEAN_SECONDS
	if _lean != BOTH_ALIKE:
		_last_lean = _lean
	clip_camera.favor(_lean)


func _next_lean() -> float:
	if _lean != BOTH_ALIKE:
		return BOTH_ALIKE
	if cub.activity == CapybaraCub.Activity.SWIM or cub.activity == CapybaraCub.Activity.PLAY:
		return CUB_LEAN
	return CUB_LEAN if _last_lean == MOTHER_LEAN else MOTHER_LEAN
