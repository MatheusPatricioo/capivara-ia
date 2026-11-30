class_name ReelsMicrophone
extends Node

## Her creator's voice for the Reels takes, recorded by Godot itself so it shares the
## video's clock.
##
## A bus of its own carries the microphone (AudioStreamMicrophone) through three steps:
##   1. a gate (AudioEffectAmplify): 0 dB while capturing, the quietest setting (-80 dB)
##      while paused. The P key only moves this gate;
##   2. the recorder (AudioEffectRecord), after the gate: a paused stretch is recorded as
##      silence, with its real length, so the speech after it is not pulled earlier;
##   3. the bus fader at -80 dB: the voice never plays on the speakers (no echo) and never
##      leaks into the game sound recorded on the Master bus.
## The microphone keeps streaming while Reels is on, even paused: a bus without sound may
## be skipped by the mixer, and skipped samples would break the timing of the recording.

## Captured (true) or paused (false), for the microphone icon.
signal capture_changed(is_capturing: bool)

const BUS_NAME: StringName = &"ReelsMicrophone"
const OPEN_GATE_DB: float = 0.0
## The lowest value AudioEffectAmplify accepts: about 0.0001 of the sound, inaudible.
const CLOSED_GATE_DB: float = -80.0
const SILENT_FADER_DB: float = -80.0
const GATE_EFFECT_INDEX: int = 0
const RECORD_EFFECT_INDEX: int = 1

var _is_capturing: bool = false
var _was_captured_in_take: bool = false
var _bus_index: int = -1
var _gate: AudioEffectAmplify = null
var _recorder: AudioEffectRecord = null
var _player: AudioStreamPlayer = null


func _ready() -> void:
	_build_bus()
	_player = AudioStreamPlayer.new()
	_player.stream = AudioStreamMicrophone.new()
	_player.bus = BUS_NAME
	add_child(_player)


func is_capturing() -> bool:
	return _is_capturing


## Starts listening to the microphone (still paused until P). Called when Reels turns on.
func open() -> void:
	if not _player.playing:
		_player.play()


## Stops listening and pauses the capture. Called when Reels turns off.
func close() -> void:
	_player.stop()
	set_capturing(false)


func toggle_capture() -> void:
	set_capturing(not _is_capturing)


func set_capturing(is_capturing: bool) -> void:
	if is_capturing == _is_capturing:
		return
	_is_capturing = is_capturing
	_gate.volume_db = OPEN_GATE_DB if is_capturing else CLOSED_GATE_DB
	if is_capturing and _recorder.is_recording_active():
		_was_captured_in_take = true
	capture_changed.emit(is_capturing)


## Called in the same frame the video starts its clock.
func start_take() -> void:
	_was_captured_in_take = _is_capturing
	_recorder.set_recording_active(true)


## The voice of the take, or null when the microphone stayed paused the whole time (then
## there is no voice to keep). Called in the same frame the video stops.
func finish_take() -> AudioStreamWAV:
	_recorder.set_recording_active(false)
	if not _was_captured_in_take:
		return null
	return _recorder.get_recording()


func _build_bus() -> void:
	AudioServer.add_bus()
	_bus_index = AudioServer.bus_count - 1
	AudioServer.set_bus_name(_bus_index, BUS_NAME)
	AudioServer.set_bus_send(_bus_index, AudioServer.get_bus_name(0))
	AudioServer.set_bus_volume_db(_bus_index, SILENT_FADER_DB)
	_gate = AudioEffectAmplify.new()
	_gate.volume_db = CLOSED_GATE_DB
	AudioServer.add_bus_effect(_bus_index, _gate, GATE_EFFECT_INDEX)
	_recorder = AudioEffectRecord.new()
	AudioServer.add_bus_effect(_bus_index, _recorder, RECORD_EFFECT_INDEX)


func _exit_tree() -> void:
	if _bus_index != -1:
		AudioServer.remove_bus(AudioServer.get_bus_index(BUS_NAME))
		_bus_index = -1
