class_name TakeScriptPlayer
extends Node

## Makes the capybara follow a take's script (TakeScript), step by step, and only while it
## plays. Meanwhile nothing else moves her: Capybara.is_scripted tells the brain's errands,
## her home (night, rain), listening and strolling to stand aside. When the script ends or
## is stopped, she is handed back as she was: strolling by day, back home at night.

signal step_started(index: int)
## completed is false when the script was stopped before its end.
signal finished(completed: bool)

## A walk that takes longer (something in the way) moves on to the next step.
const ARRIVAL_TIMEOUT_SECONDS: float = 40.0
const EMOTE_SECONDS: float = 1.5
const RESEARCH_SECONDS: float = 5.0
const RESEARCH_TEMPLATE: String = "Pesquisando sobre %s…"
## A determined walk, like the brain's errands.
const WALK_SPEED_SCALE: float = 1.3
const RUN_SPEED_SCALE: float = 2.8
const LIE_DOWN_SECONDS: float = 1.6
const GET_UP_SECONDS: float = 1.0

var _capybara: Capybara
var _wander: CapybaraWander
var _home: CapybaraHome
var _emote: CapybaraEmote
var _body_animation: CapybaraBodyAnimation
var _bucket_carrier: BucketCarrier
var _balloon: CapybaraSpeechBalloon
var _screen_cut: ReelsScreenCut
var _paper_cut: ReelsPaperCut
var _sad_pose: CapybaraSadPose
var _is_playing: bool = false
## Each play gets a number: the steps of a stopped play see it changed and quit.
var _play_number: int = 0


func setup(home: CapybaraHome, balloon: CapybaraSpeechBalloon, screen_cut: ReelsScreenCut, paper_cut: ReelsPaperCut) -> void:
	_screen_cut = screen_cut
	_paper_cut = paper_cut
	_home = home
	_capybara = home.get_parent() as Capybara
	_wander = _capybara.get_node("Wander") as CapybaraWander
	_body_animation = _capybara.get_node("Body") as CapybaraBodyAnimation
	_sad_pose = _capybara.get_node("Body/SadPose") as CapybaraSadPose
	_bucket_carrier = _capybara.get_node("BucketCarrier") as BucketCarrier
	_emote = _child_of_type(_capybara)
	_balloon = balloon


func is_playing() -> bool:
	return _is_playing


## Plays every step in order; finished comes at the end (or on stop()).
func play(take_script: TakeScript) -> void:
	_play_number += 1
	var play_number: int = _play_number
	_take_control()
	if _has_screen_step(take_script):
		_screen_cut.prepare()
	for index: int in take_script.steps.size():
		if play_number != _play_number:
			return
		step_started.emit(index)
		await _perform(take_script.steps[index], play_number)
	if play_number != _play_number:
		return
	_give_back_control()
	finished.emit(true)


func stop() -> void:
	if not _is_playing:
		return
	_play_number += 1
	_screen_cut.cut_back()
	_paper_cut.cut_back()
	_body_animation.ease_lying(0.0, GET_UP_SECONDS)
	_sad_pose.leave()
	_give_back_control()
	finished.emit(false)


func _perform(step: TakeScript.Step, play_number: int) -> void:
	match step.command:
		"ir":
			await _walk_to(step.place_id, play_number)
		"correr":
			await _walk_to(step.place_id, play_number, RUN_SPEED_SCALE)
		"esperar":
			await _wait(step.seconds, play_number)
		"passear":
			await _stroll(step.seconds, play_number)
		"emote":
			_emote.show_symbol(CapybaraEmote.SYMBOLS.get(step.text, "?"))
			await _wait(EMOTE_SECONDS, play_number)
		"falar":
			await _wait(_balloon.say(step.text), play_number)
		"tela":
			await _walk_to(step.place_id, play_number)
			if play_number != _play_number:
				return
			_screen_cut.show_tab(step.tab_index, step.seconds)
			await _wait(step.seconds, play_number)
			_screen_cut.cut_back()
		"pesquisar":
			await _walk_to(step.place_id, play_number)
			_balloon.say(RESEARCH_TEMPLATE % step.text)
			await _wait(RESEARCH_SECONDS, play_number)
		"girar":
			await _wait(_capybara.spin(step.turns), play_number)
		"fogo":
			_light_or_reset_fire(step.text)
		"balde":
			await _run_bucket_errand(step.text)
		"deitar":
			await _lie_down(step.seconds, play_number)
		"chorar":
			await _cry(step.seconds, play_number)
		"anotar":
			await _walk_to(step.place_id, play_number)
			if play_number != _play_number:
				return
			await _wait(_paper_cut.show_note(step.text), play_number)
			_paper_cut.cut_back()
		"dia":
			get_tree().call_group(DayCounter.GROUP_NAME, "show_day", step.turns)


static func _has_screen_step(take_script: TakeScript) -> bool:
	for step: TakeScript.Step in take_script.steps:
		if step.command == "tela":
			return true
	return false


func _light_or_reset_fire(action: String) -> void:
	if action == "ignite":
		_bucket_carrier.flower_fire.ignite()
	else:
		_bucket_carrier.flower_fire.reset()


## The bucket's own actions walk her and cannot be cut halfway: a stop is felt after them.
func _run_bucket_errand(action: String) -> void:
	match action:
		"pick_up":
			await _bucket_carrier.pick_up_bucket()
		"fill":
			await _bucket_carrier.fill_bucket()
		"put_out":
			await _bucket_carrier.put_out_fire()
		"put_back":
			await _bucket_carrier.put_bucket_back()


## Lies down slowly on her side, stays for seconds, then gets up.
func _lie_down(seconds: float, play_number: int) -> void:
	_body_animation.ease_lying(1.0, LIE_DOWN_SECONDS)
	await _wait(LIE_DOWN_SECONDS + seconds, play_number)
	if play_number != _play_number:
		return
	_body_animation.ease_lying(0.0, GET_UP_SECONDS)
	await _wait(GET_UP_SECONDS, play_number)


## Her sad pose (lying down, with tears) for seconds, then she gets up.
func _cry(seconds: float, play_number: int) -> void:
	_sad_pose.enter()
	await _wait(_sad_pose.lie_down_seconds + seconds, play_number)
	if play_number != _play_number:
		return
	_sad_pose.leave()
	await _wait(_sad_pose.get_up_seconds, play_number)


func _walk_to(place_id: StringName, play_number: int, speed_scale: float = WALK_SPEED_SCALE) -> void:
	if not _capybara.go_to_point(place_id, speed_scale):
		return
	var arrival: Array[bool] = [false]
	var on_arrival: Callable = func() -> void: arrival[0] = true
	_capybara.destination_reached.connect(on_arrival, CONNECT_ONE_SHOT)
	var waited_seconds: float = 0.0
	while not arrival[0] and waited_seconds < ARRIVAL_TIMEOUT_SECONDS and play_number == _play_number:
		await get_tree().process_frame
		waited_seconds += get_process_delta_time()
	if _capybara.destination_reached.is_connected(on_arrival):
		_capybara.destination_reached.disconnect(on_arrival)


## Strolling on her own for a while, then she stops where she is.
func _stroll(seconds: float, play_number: int) -> void:
	_wander.release()
	_wander.resume()
	await _wait(seconds, play_number)
	if play_number != _play_number:
		return
	_wander.hold()
	_capybara.walk_to(_capybara.global_position)


## Waits in small steps, so a stop is felt at once.
func _wait(seconds: float, play_number: int) -> void:
	var waited_seconds: float = 0.0
	while waited_seconds < seconds and play_number == _play_number:
		await get_tree().process_frame
		waited_seconds += get_process_delta_time()


func _take_control() -> void:
	_is_playing = true
	_capybara.is_scripted = true
	_wander.hold()
	_home.come_out_for_script()
	# Her own sadness may have laid her down: from now on only the script decides.
	_sad_pose.leave()


func _give_back_control() -> void:
	_is_playing = false
	_capybara.is_scripted = false
	_wander.release()
	_home.refresh()


static func _child_of_type(capybara: Capybara) -> CapybaraEmote:
	for child: Node in capybara.find_children("*", "", true, false):
		if child is CapybaraEmote:
			return child as CapybaraEmote
	return null
