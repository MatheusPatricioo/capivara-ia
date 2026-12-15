class_name ClipDuoFraming
extends Node

## Decides who the clip camera frames while the cub is out: mostly both together, with short
## moments on one of them: the cub while she swims or plays, otherwise each in turn. When they are far apart a two-shot would make both tiny, so it alternates
## between them instead, as it does when something in the way keeps the camera too close
## for both. With the cub put away, only the mother.
## It only chooses; ClipCamera pans between the framings slowly.

## Seconds on both together, and on one of them alone.
const TWO_SHOT_SECONDS: float = 9.0
const SOLO_SECONDS: float = 4.5
## Past this many meters between them, the two-shot gives way to alternating.
const FAR_APART_METERS: float = 4.0
const MOTHER_SHARE: float = 0.0
const BOTH_SHARE: float = 0.5
const CUB_SHARE: float = 1.0

@export var clip_camera: ClipCamera
@export var mother: Capybara
@export var cub: CapybaraCub

var _share: float = BOTH_SHARE
var _seconds_left: float = TWO_SHOT_SECONDS
var _last_solo_share: float = MOTHER_SHARE


func _ready() -> void:
	clip_camera.film_with(cub)
	clip_camera.set_companion_share(_share)


func _process(delta: float) -> void:
	_seconds_left -= delta
	if _share == BOTH_SHARE and clip_camera.is_two_shot_blocked():
		_seconds_left = 0.0
	if _seconds_left > 0.0:
		return
	_share = _next_share()
	_seconds_left = TWO_SHOT_SECONDS if _share == BOTH_SHARE else SOLO_SECONDS
	if _share != BOTH_SHARE:
		_last_solo_share = _share
	clip_camera.set_companion_share(_share)


func _next_share() -> float:
	var apart: float = mother.global_position.distance_to(cub.global_position)
	if apart > FAR_APART_METERS:
		return CUB_SHARE if _share == MOTHER_SHARE else MOTHER_SHARE
	if _share != BOTH_SHARE:
		return BOTH_SHARE
	if cub.activity == CapybaraCub.Activity.SWIM or cub.activity == CapybaraCub.Activity.PLAY:
		return CUB_SHARE
	return CUB_SHARE if _last_solo_share == MOTHER_SHARE else MOTHER_SHARE
