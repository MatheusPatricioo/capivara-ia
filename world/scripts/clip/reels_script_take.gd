class_name ReelsScriptTake
extends Node

## A take guided by a script, in Reels mode: the "Roteiro" button (or T) reads roteiro.txt
## at the project root (edited in PhpStorm, read again on every press), counts down 3, 2, 1,
## asks Reels mode to record and makes the capybara follow the steps (TakeScriptPlayer).
## A teleprompter beside the picture shows the step now and the next one, so her creator
## knows what to narrate; it is not in the video. After the last step the recording stops
## by itself and goes on as any take (captions, review, post). Pressing again stops it all.
##
## Outside a script take, nothing changes: she lives as always.

## Reels mode should start (true) or stop (false) recording.
signal recording_requested(is_wanted: bool)
## Reels mode should throw the take being recorded away (ReelsRecorder.discard()).
signal discard_requested

const SCRIPT_FILE_NAME: String = "roteiro.txt"
const EXAMPLE_FILE_NAME: String = "roteiro.exemplo.txt"
const COUNTDOWN_SECONDS: int = 3
## A breath after the recording starts and after the last step, so nothing is cut short.
const START_HOLD_SECONDS: float = 0.4
const END_HOLD_SECONDS: float = 1.0
const MESSAGE_SECONDS: float = 15.0
const DONE_SECONDS: float = 4.0
const BUTTON_TEXT: String = "Roteiro  (T)"
const RUNNING_TEXT: String = "■  Parar roteiro  (T)"
## Narrow enough to fit beside the vertical picture, even in a smaller window.
const PROMPTER_WIDTH: float = 280.0
const SCREEN_MARGIN: int = 16
const PROMPTER_FONT_SIZE: int = 18
const PROMPTER_COLOR: Color = Color(0.12, 0.09, 0.07, 0.9)
const TEXT_COLOR: Color = Color(0.98, 0.95, 0.88)

enum Phase { IDLE, COUNTDOWN, PLAYING }

var _button: Button
var _prompter: PanelContainer
var _prompter_label: Label
var _prompter_timer: Timer
var _prompter_top: float = 0.0
var _recorder: ReelsRecorder
var _balloon: CapybaraSpeechBalloon
var _screen_cut: ReelsScreenCut
var _player: TakeScriptPlayer
var _take_script: TakeScript
var _phase: Phase = Phase.IDLE
var _is_recording_take: bool = false
## Each take gets a number: a stopped take's countdown and ending see it changed and quit.
var _take_number: int = 0


## button: placed by Reels mode in its column; prompter_top: where the teleprompter goes.
func setup(button: Button, prompter_top: float, recorder: ReelsRecorder, balloon: CapybaraSpeechBalloon, screen_cut: ReelsScreenCut) -> void:
	_screen_cut = screen_cut
	_button = button
	_button.text = BUTTON_TEXT
	_button.pressed.connect(toggle)
	_button.hide()
	add_child(_button)
	_recorder = recorder
	_balloon = balloon
	_build_prompter(prompter_top)


func set_available(is_available: bool) -> void:
	_button.visible = is_available


func is_running() -> bool:
	return _phase != Phase.IDLE


func toggle() -> void:
	if is_running():
		cancel()
		return
	if _recorder.is_recording() or _recorder.is_saving():
		_show_prompter("Pare a gravação atual antes de usar o roteiro.", MESSAGE_SECONDS)
		return
	var script_text: String = _read_script()
	if script_text.is_empty():
		return
	var take_script: TakeScript = TakeScript.parse(script_text)
	if not take_script.is_valid():
		_show_prompter("O roteiro tem erro:\n" + "\n".join(take_script.errors), MESSAGE_SECONDS)
		return
	if not _ensure_player():
		_show_prompter("Não encontrei a capivara no mundo.", MESSAGE_SECONDS)
		return
	_start(take_script)


## Stops the countdown or the steps; a take already recording is saved as it is.
func cancel() -> void:
	if not is_running():
		return
	_take_number += 1
	if _phase == Phase.PLAYING:
		_player.stop()
	_finish("Roteiro interrompido.")


## Throws the take away and plays the same script again from the countdown (the file is
## not read again). She starts from wherever she is.
func restart() -> void:
	if not is_running():
		return
	_take_number += 1
	var take_number: int = _take_number
	if _phase == Phase.PLAYING:
		_player.stop()
	_phase = Phase.COUNTDOWN
	if _is_recording_take:
		_is_recording_take = false
		_show_prompter("Recomeçando…", 0.0)
		discard_requested.emit()
		await _recorder.discarded
		if take_number != _take_number:
			return
	_start(_take_script)


func _start(take_script: TakeScript) -> void:
	_take_number += 1
	var take_number: int = _take_number
	_take_script = take_script
	_phase = Phase.COUNTDOWN
	_button.text = RUNNING_TEXT
	for count: int in range(COUNTDOWN_SECONDS, 0, -1):
		_show_prompter("Gravando em %d…\nPrimeiro: %s" % [count, take_script.steps[0].written], 0.0)
		await get_tree().create_timer(1.0).timeout
		if take_number != _take_number:
			return
	_is_recording_take = true
	recording_requested.emit(true)
	await get_tree().create_timer(START_HOLD_SECONDS).timeout
	if take_number != _take_number:
		return
	_phase = Phase.PLAYING
	_player.play(take_script)


func _on_step_started(index: int) -> void:
	var steps: Array[TakeScript.Step] = _take_script.steps
	var next: String = steps[index + 1].written if index + 1 < steps.size() else "fim (a gravação para sozinha)"
	_show_prompter("● Gravando · passo %d de %d\nAgora: %s\nDepois: %s" % [index + 1, steps.size(), steps[index].written, next], 0.0)


func _on_player_finished(completed: bool) -> void:
	if not completed:
		return
	var take_number: int = _take_number
	_show_prompter("Fim do roteiro…", 0.0)
	await get_tree().create_timer(END_HOLD_SECONDS).timeout
	if take_number != _take_number:
		return
	_finish("Roteiro gravado! A legenda começa em seguida.")


func _finish(message: String) -> void:
	if _is_recording_take:
		_is_recording_take = false
		recording_requested.emit(false)
	_phase = Phase.IDLE
	_button.text = BUTTON_TEXT
	_show_prompter(message, DONE_SECONDS)


## The script's text, or "" after telling what is missing. A first press with no
## roteiro.txt copies the example there, ready to be edited.
func _read_script() -> String:
	var project_root: String = ProjectSettings.globalize_path("res://").path_join("..").simplify_path()
	var script_path: String = project_root.path_join(SCRIPT_FILE_NAME)
	if not FileAccess.file_exists(script_path):
		var example_path: String = project_root.path_join(EXAMPLE_FILE_NAME)
		if DirAccess.copy_absolute(example_path, script_path) == OK:
			_show_prompter("Criei o %s a partir do exemplo. Edite no PhpStorm e aperte T de novo." % script_path, MESSAGE_SECONDS)
		else:
			_show_prompter("Crie o arquivo %s com o roteiro." % script_path, MESSAGE_SECONDS)
		return ""
	return FileAccess.get_file_as_string(script_path)


## The capybara's home is further down the world scene: looked up on the first take.
func _ensure_player() -> bool:
	if _player != null:
		return true
	var home: CapybaraHome = get_tree().get_first_node_in_group(CapybaraHome.GROUP) as CapybaraHome
	if home == null:
		return false
	_player = TakeScriptPlayer.new()
	add_child(_player)
	_player.setup(home, _balloon, _screen_cut)
	_player.step_started.connect(_on_step_started)
	_player.finished.connect(_on_player_finished)
	return true


func _show_prompter(text: String, stays_seconds: float) -> void:
	_prompter_label.text = text
	_prompter.show()
	# Placed again once the label has measured its new text: the panel only hugs it then.
	_place_prompter.call_deferred()
	_prompter_timer.stop()
	if stays_seconds > 0.0:
		_prompter_timer.start(stays_seconds)


func _place_prompter() -> void:
	_prompter.reset_size()
	_prompter.set_anchors_and_offsets_preset(Control.PRESET_TOP_RIGHT, Control.PRESET_MODE_MINSIZE, SCREEN_MARGIN)
	_prompter.offset_top = _prompter_top


func _build_prompter(top: float) -> void:
	_prompter_top = top
	_prompter = PanelContainer.new()
	var box: StyleBoxFlat = StyleBoxFlat.new()
	box.bg_color = PROMPTER_COLOR
	box.set_corner_radius_all(10)
	box.set_content_margin_all(14)
	_prompter.add_theme_stylebox_override("panel", box)
	_prompter.grow_horizontal = Control.GROW_DIRECTION_BEGIN
	_prompter.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_prompter_label = Label.new()
	_prompter_label.custom_minimum_size.x = PROMPTER_WIDTH
	_prompter_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_prompter_label.add_theme_font_size_override("font_size", PROMPTER_FONT_SIZE)
	_prompter_label.add_theme_color_override("font_color", TEXT_COLOR)
	_prompter.add_child(_prompter_label)
	_prompter.hide()
	add_child(_prompter)
	_prompter_timer = Timer.new()
	_prompter_timer.one_shot = true
	_prompter_timer.timeout.connect(_prompter.hide)
	add_child(_prompter_timer)
