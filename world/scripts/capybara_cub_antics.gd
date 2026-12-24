class_name CapybaraCubAntics
extends Node

## The cub's own antics, like a kitten's: while her mother stands still, every few
## seconds she picks one at random (never the same twice in a row) and plays it. Some of
## them her mother answers, turning her head to look at her. When her mother walks off,
## the antic stops and the cub follows again; riding on her back goes on until it ends.
## Not every pause brings one (antic_chance), in script mode too; a script step can still ask.
##
## Each antic is one Tween over the cub's body channels (CapybaraBodyAnimation) and her
## spot near her mother (CapybaraCub.antic_spot): stopping one kills its Tween and eases
## every channel back. A script step can ask for one by name (play_now).
##
## So they never look the same twice, every play varies its timings and sizes a little
## (_vary), and moves start with a wind-up and land with a small overshoot (TRANS_BACK).

## belly_up (_belly_up) is left out for now: rolling the rigid model over does not look good yet.
const ANTICS: Array[StringName] = [
	&"pounce", &"nuzzle", &"zoomies", &"tail_chase",
	&"head_tilt", &"nap", &"ride", &"stretch", &"shake",
]
## Seconds to ease every channel back after an antic, or when one is stopped.
const SETTLE_SECONDS: float = 0.5
## Below this speed, in m/s, her mother stands still.
const STANDING_SPEED: float = 0.1
## The body channels an antic moves; all go back to 0 when it ends.
const BODY_CHANNELS: Array[String] = [
	"roll_degrees", "pitch_degrees", "head_tilt_degrees", "paddle_strength",
	"front_legs_tucked", "back_legs_tucked",
]
const OWN_CHANNELS: Array[String] = ["lying_amount", "head_droop_degrees", "head_turn_degrees", "ride_amount"]
## The farthest her mother turns her head toward the cub, in degrees.
const MOTHER_MAX_TURN_DEGREES: float = 50.0

## Seconds her mother must stand still before the first antic, and the pause between two.
@export var first_antic_after_seconds: float = 2.0
@export var min_pause_seconds: float = 3.0
@export var max_pause_seconds: float = 8.0
## Chance, from 0 to 1, that she plays an antic when a pause ends; otherwise she waits
## another pause, so they come now and then rather than like clockwork.
@export_range(0.0, 1.0) var antic_chance: float = 0.5
## Spots in her mother's space (her front is -z, her right +x), close enough to touch.
@export var pounce_spot: Vector3 = Vector3(0.34, 0.0, -0.15)
@export var nuzzle_spot: Vector3 = Vector3(0.33, 0.0, -0.32)
@export var nap_spot: Vector3 = Vector3(0.27, 0.0, 0.08)
## The top of her mother's back, in her mother's space: where she rides.
@export var mother_back_spot: Vector3 = Vector3(0.0, 0.42, 0.05)
## How high she jumps on the way up to her mother's back and down again, in meters.
@export var ride_jump_height: float = 0.2

## Her own lying down, head droop (negative lifts it) and head turn: the cub adds them to
## her mother's pose, which she copies, and to where she looks.
var lying_amount: float = 0.0
var head_droop_degrees: float = 0.0
var head_turn_degrees: float = 0.0
## 0 on the ground to 1 on her mother's back.
var ride_amount: float = 0.0

var _seconds_to_next: float = 0.0
var _playing: StringName = &""
var _last: StringName = &""
var _tween: Tween
var _settle_tween: Tween
var _mother_tween: Tween
## True while zoomies put the cub in PLAY: only then does stopping send her back.
var _started_play: bool = false

@onready var _cub: CapybaraCub = get_parent() as CapybaraCub
@onready var _body: CapybaraBodyAnimation = _cub.get_node("Body") as CapybaraBodyAnimation
@onready var _mother_body: CapybaraBodyAnimation = _cub.mother.get_node("Body") as CapybaraBodyAnimation


func _ready() -> void:
	_seconds_to_next = first_antic_after_seconds


func _process(delta: float) -> void:
	_carry_on_mother_back()
	if _playing != &"":
		if _should_stop():
			stop()
		return
	if not _can_start():
		_seconds_to_next = maxf(_seconds_to_next, first_antic_after_seconds)
		return
	_seconds_to_next -= delta
	if _seconds_to_next <= 0.0:
		if randf() < antic_chance:
			play_now(_pick())
		else:
			_seconds_to_next = randf_range(min_pause_seconds, max_pause_seconds)


## The antic she plays now, or empty.
func playing_antic() -> StringName:
	return _playing


## Plays this antic now, stopping the one in progress.
func play_now(antic: StringName) -> void:
	stop()
	if _settle_tween != null:
		_settle_tween.kill()
	_playing = antic
	_last = antic
	_tween = create_tween()
	call("_" + antic)
	_tween.tween_callback(_finish)


## Stops the antic in progress and eases her back to standing beside her mother.
func stop() -> void:
	if _playing == &"":
		return
	if _tween != null:
		_tween.kill()
	_finish()


func _finish() -> void:
	_playing = &""
	_seconds_to_next = randf_range(min_pause_seconds, max_pause_seconds)
	_cub.has_antic_spot = false
	_cub.faces_mother = false
	_cub.spin_radians = 0.0
	if _started_play and _cub.activity == CapybaraCub.Activity.PLAY:
		_cub.follow()
	_started_play = false
	_settle_tween = create_tween().set_parallel().set_trans(Tween.TRANS_SINE)
	for channel: String in BODY_CHANNELS:
		_settle_tween.tween_property(_body, channel, 0.0, SETTLE_SECONDS)
	for own_channel: String in OWN_CHANNELS:
		_settle_tween.tween_property(self, own_channel, 0.0, SETTLE_SECONDS)
	_mother_looks_back(false, SETTLE_SECONDS)


## True while she dozes in a nap, lying down: CubSleepZ shows her "z z z" then.
func is_napping() -> bool:
	return _playing == &"nap" and lying_amount > 0.7


func _can_start() -> bool:
	return (
		_cub.activity == CapybaraCub.Activity.FOLLOW
		and _cub.visible
		and not _cub.is_walking()
		and not _mother_walks()
	)


## Her mother walks off (riding goes on) or lies down (no back to ride on), or something
## else takes the cub (a drink, a swim, the house).
func _should_stop() -> bool:
	var taken: bool = _cub.activity != CapybaraCub.Activity.FOLLOW and not (_started_play and _cub.activity == CapybaraCub.Activity.PLAY)
	var mother_lies_down: bool = _playing == &"ride" and _mother_body.lying_amount > 0.1
	return taken or mother_lies_down or (_mother_walks() and _playing != &"ride")


func _mother_walks() -> bool:
	return Vector2(_cub.mother.velocity.x, _cub.mother.velocity.z).length() > STANDING_SPEED


func _pick() -> StringName:
	var choices: Array[StringName] = ANTICS.duplicate()
	choices.erase(_last)
	# Lying down, her mother has no back to climb on.
	if _mother_body.lying_amount > 0.1:
		choices.erase(&"ride")
	return choices.pick_random()


## Her body moves from her feet up to her mother's back by ride_amount, with a little
## jump halfway.
func _carry_on_mother_back() -> void:
	if ride_amount <= 0.0:
		_body.carried_offset = Vector3.ZERO
		return
	var back: Vector3 = _cub.mother.global_position + Basis(Vector3.UP, _mother_body.rotation.y) * mother_back_spot
	var jump: Vector3 = Vector3.UP * sin(PI * ride_amount) * ride_jump_height
	_body.carried_offset = (back - _cub.global_position) * ride_amount + jump


## Her mother turns her head to look at the cub, tilting it a little (false: straight again).
func _mother_looks_back(looks: bool, seconds: float) -> void:
	if _mother_tween != null:
		_mother_tween.kill()
	var turn: float = 0.0
	if looks:
		var to_cub: Vector3 = _cub.global_position - _cub.mother.global_position
		var toward_cub: float = wrapf(atan2(-to_cub.x, -to_cub.z) - _mother_body.rotation.y, -PI, PI)
		turn = clampf(rad_to_deg(toward_cub), -MOTHER_MAX_TURN_DEGREES, MOTHER_MAX_TURN_DEGREES)
	_mother_tween = create_tween().set_parallel().set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN_OUT)
	_mother_tween.tween_property(_mother_body, "head_turn_degrees", turn, seconds)
	_mother_tween.tween_property(_mother_body, "head_tilt_degrees", signf(turn) * 12.0, seconds)


## A number a little different every time, so no antic plays the same twice.
static func _vary(value: float) -> float:
	return value * randf_range(0.8, 1.25)


func _body_to(channel: String, value: float, seconds: float, transition: Tween.TransitionType = Tween.TRANS_SINE) -> PropertyTweener:
	return _tween.tween_property(_body, channel, value, seconds).set_trans(transition).set_ease(Tween.EASE_OUT if transition == Tween.TRANS_BACK else Tween.EASE_IN_OUT)


func _with_body(channel: String, value: float, seconds: float) -> PropertyTweener:
	return _tween.parallel().tween_property(_body, channel, value, seconds).set_trans(Tween.TRANS_SINE)


func _own_to(channel: String, value: float, seconds: float) -> PropertyTweener:
	return _tween.tween_property(self, channel, value, seconds).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN_OUT)


## A channel swinging around its value for some seconds, fading out: amplitude * sin.
func _wobble(target: Object, channel: String, around: float, amplitude: float, swings_per_second: float, seconds: float) -> MethodTweener:
	var swing: Callable = func(progress: float) -> void:
		var angle: float = progress * seconds * swings_per_second * TAU
		target.set(channel, around + amplitude * sin(angle) * (1.0 - progress))
	return _tween.tween_method(swing, 0.0, 1.0, seconds)


func _go_to_mother(spot: Vector3, faces_her: bool) -> void:
	_tween.tween_callback(func() -> void:
		_cub.antic_spot = spot
		_cub.has_antic_spot = true
		_cub.faces_mother = faces_her
	)


## Crouches, flops onto her side, rolls onto her back with a bounce and squirms there,
## kicking her paws in bursts and looking at her mother upside down; then rolls back up
## and shakes herself.
func _belly_up() -> void:
	_tween.tween_callback(_mother_looks_back.bind(true, 1.0))
	_body_to("front_legs_tucked", 0.5, 0.25)
	_with_body("back_legs_tucked", 0.5, 0.25)
	_body_to("roll_degrees", 80.0, _vary(0.35), Tween.TRANS_BACK)
	_wobble(_body, "roll_degrees", 80.0, 6.0, 2.5, _vary(0.5))
	_body_to("roll_degrees", 165.0, _vary(0.45), Tween.TRANS_BACK)
	_with_body("front_legs_tucked", 0.0, 0.3)
	_with_body("back_legs_tucked", 0.0, 0.3)
	_with_body("head_tilt_degrees", 28.0, 0.5)
	var squirm_seconds: float = _vary(3.2)
	var squirm: Callable = func(progress: float) -> void:
		var seconds: float = progress * squirm_seconds
		_body.roll_degrees = 165.0 + 16.0 * sin(seconds * 1.3 * TAU) + 5.0 * sin(seconds * 3.1 * TAU)
		_body.paddle_strength = clampf(sin(seconds * 0.9 * TAU) * 1.6, 0.0, 1.0)
		_body.head_tilt_degrees = 28.0 - 10.0 * sin(seconds * 1.3 * TAU)
	_tween.tween_method(squirm, 0.0, 1.0, squirm_seconds)
	_body_to("paddle_strength", 0.0, 0.2)
	_body_to("roll_degrees", 80.0, _vary(0.4))
	_with_body("front_legs_tucked", 0.6, 0.3)
	_with_body("back_legs_tucked", 0.6, 0.3)
	_with_body("head_tilt_degrees", 0.0, 0.4)
	_body_to("roll_degrees", 0.0, _vary(0.45), Tween.TRANS_BACK)
	_with_body("front_legs_tucked", 0.0, 0.4)
	_with_body("back_legs_tucked", 0.0, 0.4)
	_tween.tween_callback(_mother_looks_back.bind(false, 1.0))
	_wobble(_body, "roll_degrees", 0.0, 12.0, 4.5, 0.6)


## Crouches facing her mother, wiggles her bottom, jumps against her and lands soft.
func _pounce() -> void:
	_tween.tween_callback(func() -> void: _cub.faces_mother = true)
	_tween.tween_interval(_vary(0.5))
	_body_to("front_legs_tucked", 0.85, 0.3, Tween.TRANS_BACK)
	_with_body("back_legs_tucked", 0.35, 0.3)
	_with_body("pitch_degrees", 6.0, 0.3)
	_wobble(_body, "roll_degrees", 0.0, 8.0, 4.0, _vary(0.9))
	_tween.tween_interval(_vary(0.3))
	_tween.tween_callback(_pounce_jump)
	_body_to("front_legs_tucked", 0.0, 0.15)
	_with_body("back_legs_tucked", 0.0, 0.15)
	_with_body("pitch_degrees", -8.0, 0.15)
	_tween.tween_interval(0.25)
	_body_to("front_legs_tucked", 0.5, 0.12)
	_with_body("pitch_degrees", 4.0, 0.12)
	_body_to("front_legs_tucked", 0.0, 0.35, Tween.TRANS_BACK)
	_with_body("pitch_degrees", 0.0, 0.35)
	_wobble(_body, "head_tilt_degrees", 0.0, 18.0, 1.5, _vary(1.4))


func _pounce_jump() -> void:
	_cub.antic_spot = pounce_spot
	_cub.has_antic_spot = true
	_body.hop(1)
	_mother_looks_back(true, 0.5)


## Goes up to her mother's face and rubs her head on it, leaning in; her mother looks
## down at her.
func _nuzzle() -> void:
	_go_to_mother(nuzzle_spot, true)
	_tween.tween_interval(1.0)
	_tween.tween_callback(_mother_looks_back.bind(true, 0.7))
	_own_to("head_droop_degrees", 8.0, 0.4)
	_with_body("roll_degrees", 8.0, 0.4)
	var rub_seconds: float = _vary(2.6)
	var rub: Callable = func(progress: float) -> void:
		var seconds: float = progress * rub_seconds
		_body.head_tilt_degrees = 24.0 * sin(seconds * 1.2 * TAU)
		head_droop_degrees = 8.0 + 5.0 * sin(seconds * 2.4 * TAU)
		_body.roll_degrees = 8.0 + 4.0 * sin(seconds * 1.2 * TAU)
	_tween.tween_method(rub, 0.0, 1.0, rub_seconds)
	_own_to("head_droop_degrees", -6.0, 0.4)
	_with_body("head_tilt_degrees", 15.0, 0.4)
	_with_body("roll_degrees", 0.0, 0.4)
	_tween.tween_interval(_vary(0.8))


## Runs round her mother with little hops (CapybaraCub.play) for a while.
func _zoomies() -> void:
	_tween.tween_callback(func() -> void:
		_started_play = true
		_cub.play()
	)
	_tween.tween_interval(_vary(4.5))


## Looks back at her tail, then spins after it, hopping, and stops a little dizzy.
func _tail_chase() -> void:
	_own_to("head_turn_degrees", -55.0, 0.4)
	_tween.tween_interval(_vary(0.5))
	_tween.tween_callback(_body.hop.bind(3))
	var turns: float = 2.0 if randf() < 0.6 else 3.0
	_tween.tween_property(_cub, "spin_radians", TAU * turns, _vary(0.9) * turns).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN_OUT)
	_tween.tween_callback(func() -> void: _cub.spin_radians = 0.0)
	_own_to("head_turn_degrees", 0.0, 0.3)
	_wobble(_body, "head_tilt_degrees", 0.0, 14.0, 1.2, 1.2)


## Sits facing her mother and tilts her head one way, then the other, curious.
func _head_tilt() -> void:
	_tween.tween_callback(func() -> void: _cub.faces_mother = true)
	_tween.tween_interval(0.5)
	_body_to("back_legs_tucked", 1.0, 0.5)
	_with_body("pitch_degrees", -10.0, 0.5)
	_body_to("head_tilt_degrees", 25.0, 0.6)
	_tween.tween_interval(_vary(1.2))
	_body_to("head_tilt_degrees", -18.0, 0.7)
	_tween.tween_interval(_vary(1.0))
	_body_to("head_tilt_degrees", 0.0, 0.5)
	_body_to("back_legs_tucked", 0.0, 0.5)
	_with_body("pitch_degrees", 0.0, 0.5)


## Snuggles up against her mother's side, turns round once like a kitten, lies down and
## dozes, her head nodding off.
func _nap() -> void:
	_go_to_mother(nap_spot, false)
	_tween.tween_interval(1.0)
	_tween.tween_property(_cub, "spin_radians", TAU, _vary(1.4)).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN_OUT)
	_tween.tween_callback(func() -> void: _cub.spin_radians = 0.0)
	_own_to("lying_amount", 1.0, _vary(1.0))
	var doze_seconds: float = _vary(5.0)
	var doze: Callable = func(progress: float) -> void:
		head_droop_degrees = 14.0 + 6.0 * sin(progress * doze_seconds * 0.5 * TAU)
	_tween.tween_method(doze, 0.0, 1.0, doze_seconds)
	_own_to("head_droop_degrees", 0.0, 0.6)
	_own_to("lying_amount", 0.0, 0.9)
	_wobble(_body, "roll_degrees", 0.0, 10.0, 4.0, 0.5)


## Crouches, jumps onto her mother's back, lies there for a while and jumps down.
func _ride() -> void:
	_body_to("front_legs_tucked", 0.6, 0.25)
	_with_body("back_legs_tucked", 0.6, 0.25)
	_tween.tween_property(self, "ride_amount", 1.0, 0.6).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
	_body_to("front_legs_tucked", 1.0, 0.3, Tween.TRANS_BACK)
	_with_body("back_legs_tucked", 1.0, 0.3)
	_tween.tween_callback(_mother_looks_back.bind(true, 1.0))
	_tween.tween_interval(_vary(5.0))
	_tween.tween_callback(_mother_looks_back.bind(false, 1.0))
	_body_to("front_legs_tucked", 0.4, 0.25)
	_with_body("back_legs_tucked", 0.4, 0.25)
	_tween.tween_property(self, "ride_amount", 0.0, 0.6).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)


## Stretches: chest low over her front legs, bottom up, head lifted; then a little shake.
func _stretch() -> void:
	_body_to("front_legs_tucked", 1.0, _vary(0.8))
	_with_body("pitch_degrees", 12.0, 0.8)
	_tween.parallel().tween_property(self, "head_droop_degrees", -14.0, 0.8)
	_tween.tween_interval(_vary(1.3))
	_body_to("front_legs_tucked", 0.0, 0.5, Tween.TRANS_BACK)
	_with_body("pitch_degrees", 0.0, 0.5)
	_tween.parallel().tween_property(self, "head_droop_degrees", 0.0, 0.5)
	_wobble(_body, "roll_degrees", 0.0, 9.0, 4.5, 0.5)


## Shakes her whole body, as after a swim, the head a beat behind.
func _shake() -> void:
	_wobble(_body, "roll_degrees", 0.0, _vary(14.0), 4.5, _vary(1.0))
	_tween.parallel()
	_wobble(_body, "head_tilt_degrees", 0.0, -12.0, 4.5, 1.1)
	_tween.tween_interval(0.4)
