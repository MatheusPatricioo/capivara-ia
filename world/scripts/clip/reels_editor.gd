class_name ReelsEditor
extends Node

## Edits a narrated Reels take right after it is saved: runs the studio's workflow
## (python -m studio.edit_reels, outside the brain) in a thread, so the game keeps running
## while Whisper writes the captions and ffmpeg burns them in. Takes without her creator's
## voice are not edited: there is nothing to caption.
##
## The studio runs with the project's .venv, or STUDIO_PYTHON when set. It only launches
## the tool and reads its result: the editing itself lives in studio/.
##
## A take her creator will not use can be thrown away while it is captioned (cancel()):
## the studio's Python and what it started (Whisper, ffmpeg) are killed and the take goes
## to the Recycle Bin.

## The edited video is ready, with what the review screen needs next to it.
signal edited(take: EditedTake)
## The edit could not be made; reason is in Portuguese.
signal edit_failed(reason: String)
## The take's final.mp4 was cut as asked (python -m studio.trim_reels).
signal trimmed(take: EditedTake)
signal trim_failed(reason: String)
## The captioning was cancelled and the take (take_path) went to the Recycle Bin.
signal edit_cancelled(take_path: String)
## An imported video became a take (take_path): its captioning starts now, and can be
## cancelled from here on.
signal imported(take_path: String)

const PYTHON_ENVIRONMENT_VARIABLE: String = "STUDIO_PYTHON"
const VENV_PYTHON_RELATIVE_PATH: String = ".venv/Scripts/python.exe"
const VOICE_SUFFIX: String = ".voice.wav"
## The studio's last lines, for programs: <name>=<path>.
const FINAL_VIDEO_PREFIX: String = "FINAL_VIDEO="
const REVIEW_VIDEO_PREFIX: String = "REVIEW_VIDEO="
const NARRATION_TEXT_PREFIX: String = "NARRATION_TEXT="
const TIGHT_TAKE_PREFIX: String = "TIGHT_TAKE="
const IMPORTED_TAKE_PREFIX: String = "IMPORTED_TAKE="
const ERROR_PREFIX: String = "Erro:"
## studio.edit_reels: 0 is done, 2 is done with a failed caption check.
const EXIT_DONE: int = 0
const EXIT_CHECK_FAILED: int = 2
const PROCESS_POLL_MSEC: int = 50
const PIPE_CHUNK_BYTES: int = 4096

var _worker: Thread = null
var _is_captioning: bool = false
## Set by cancel() on the main thread, read by the worker while the studio runs.
var _is_cancel_wanted: bool = false


func is_editing() -> bool:
	return _worker != null and _worker.is_alive()


## True while a take is being captioned (not while one is cut): only that can be cancelled.
func is_captioning() -> bool:
	return is_editing() and _is_captioning


## Throws away the take being captioned: edit_cancelled comes once it is in the Recycle Bin.
func cancel() -> void:
	if is_captioning():
		_is_cancel_wanted = true


## True when the take has her creator's voice next to it, so there is something to caption.
static func has_voice(take_path: String) -> bool:
	return FileAccess.file_exists(take_path.get_basename() + VOICE_SUFFIX)


## Starts editing the take in the background; edited or edit_failed comes later. sound,
## when given, changes the take's music and volumes first (from the review screen).
func edit(take_path: String, sound: ReelsSoundChoice = null) -> void:
	if is_editing():
		edit_failed.emit("Ainda estou legendando o take anterior")
		return
	_join_worker()
	_is_captioning = true
	_is_cancel_wanted = false
	_worker = Thread.new()
	var sound_arguments: PackedStringArray = sound.to_arguments() if sound != null else PackedStringArray()
	_worker.start(_run_studio.bind(take_path, sound_arguments))


## Makes a take of a video recorded elsewhere (python -m studio.import_reels) and captions
## it: imported comes once the take exists, then edited or edit_failed. voice_path is a
## narration recorded apart, or "" to caption the video's own sound.
func import_take(video_path: String, voice_path: String, sound: ReelsSoundChoice) -> void:
	if is_editing():
		edit_failed.emit("Ainda estou editando outro take")
		return
	_join_worker()
	# Not cancellable while the take is written: a half-written take would stay behind.
	_is_captioning = false
	_is_cancel_wanted = false
	var arguments: PackedStringArray = ["-m", "studio.import_reels", video_path]
	if not voice_path.is_empty():
		arguments.append_array(["--audio", voice_path])
	arguments.append_array(sound.to_arguments())
	_worker = Thread.new()
	_worker.start(_run_import.bind(arguments))


## Shortens the take (python -m studio.tighten_reels: long pauses cut, a little faster)
## and edits the shortened take, reels-<moment>-curto, with the take's corrected captions;
## edited (with the new take) or edit_failed comes later. The original take is kept.
func tighten(take_path: String) -> void:
	if is_editing():
		edit_failed.emit("Ainda estou editando outro take")
		return
	_join_worker()
	_is_captioning = false
	_is_cancel_wanted = false
	_worker = Thread.new()
	_worker.start(_run_tighten.bind(take_path))


## Cuts start_cut_seconds from the start and end_cut_seconds from the end of the take's
## final.mp4, in the background; trimmed or trim_failed comes later.
func trim(take: EditedTake, start_cut_seconds: float, end_cut_seconds: float) -> void:
	if is_editing():
		trim_failed.emit("Ainda estou editando outro take")
		return
	_join_worker()
	_is_captioning = false
	_is_cancel_wanted = false
	_worker = Thread.new()
	_worker.start(_run_trim.bind(take, start_cut_seconds, end_cut_seconds))


## Runs in the worker thread.
func _run_trim(take: EditedTake, start_cut_seconds: float, end_cut_seconds: float) -> void:
	var arguments: PackedStringArray = [
		"-m", "studio.trim_reels", take.folder_path(),
		"--inicio", "%.3f" % start_cut_seconds, "--fim", "%.3f" % end_cut_seconds,
	]
	var result: Dictionary = _run_python(arguments)
	var printed: String = result["printed"]
	if result["exit_code"] == EXIT_DONE and not _printed_path(printed, FINAL_VIDEO_PREFIX).is_empty():
		_report_trimmed.call_deferred(take)
		return
	push_warning("studio.trim_reels exited with %d:\n%s" % [result["exit_code"], printed])
	_report_trim_failure.call_deferred(_error_of(printed, result["exit_code"]))


## Runs in the worker thread.
func _run_tighten(take_path: String) -> void:
	var result: Dictionary = _run_python(["-m", "studio.tighten_reels", take_path])
	var printed: String = result["printed"]
	var tight_path: String = _printed_path(printed, TIGHT_TAKE_PREFIX)
	if result["exit_code"] != EXIT_DONE or tight_path.is_empty():
		push_warning("studio.tighten_reels exited with %d:\n%s" % [result["exit_code"], printed])
		_report_failure.call_deferred(_error_of(printed, result["exit_code"]))
		return
	_run_studio(tight_path)


## Runs in the worker thread.
func _run_import(arguments: PackedStringArray) -> void:
	var result: Dictionary = _run_python(arguments)
	var printed: String = result["printed"]
	var take_path: String = _printed_path(printed, IMPORTED_TAKE_PREFIX)
	if result["exit_code"] != EXIT_DONE or take_path.is_empty():
		push_warning("studio.import_reels exited with %d:\n%s" % [result["exit_code"], printed])
		_report_failure.call_deferred(_error_of(printed, result["exit_code"]))
		return
	_is_captioning = true
	_report_imported.call_deferred(take_path)
	_run_studio(take_path)


## Runs in the worker thread.
func _run_studio(take_path: String, extra_arguments: PackedStringArray = PackedStringArray()) -> void:
	var arguments: PackedStringArray = ["-m", "studio.edit_reels", take_path]
	arguments.append_array(extra_arguments)
	var result: Dictionary = _run_python(arguments)
	if result["cancelled"]:
		ReelsTakeFiles.move_to_trash(take_path)
		_report_cancelled.call_deferred(take_path)
		return
	var exit_code: int = result["exit_code"]
	var printed: String = result["printed"]
	if exit_code == EXIT_DONE or exit_code == EXIT_CHECK_FAILED:
		var take: EditedTake = _edited_take(printed, exit_code == EXIT_DONE)
		if take != null:
			_report_edited.call_deferred(take)
			return
	push_warning("studio.edit_reels exited with %d:\n%s" % [exit_code, printed])
	_report_failure.call_deferred(_error_of(printed, exit_code))


## Runs the studio's Python and waits, reading what it prints as it goes:
## {"exit_code": int, "printed": String, "cancelled": bool}. A cancel() meanwhile kills it.
func _run_python(arguments: PackedStringArray) -> Dictionary:
	var project_root: String = ProjectSettings.globalize_path("res://").path_join("..").simplify_path()
	# The studio is a package at the project root, and its messages have accents and arrows:
	# without UTF-8, Python on Windows fails to print them into the pipe.
	OS.set_environment("PYTHONPATH", project_root)
	OS.set_environment("PYTHONIOENCODING", "utf-8")
	var process: Dictionary = OS.execute_with_pipe(_python_path(project_root), arguments, false)
	if process.is_empty():
		return {"exit_code": -1, "printed": "", "cancelled": false}
	var process_id: int = process["pid"]
	var output: PackedByteArray = PackedByteArray()
	var is_cancelled: bool = false
	while OS.is_process_running(process_id):
		if _is_cancel_wanted and not is_cancelled:
			is_cancelled = true
			_kill_process_tree(process_id)
		output.append_array(_read_available(process["stdio"]))
		output.append_array(_read_available(process["stderr"]))
		OS.delay_msec(PROCESS_POLL_MSEC)
	output.append_array(_read_available(process["stdio"]))
	output.append_array(_read_available(process["stderr"]))
	return {
		"exit_code": OS.get_process_exit_code(process_id),
		"printed": output.get_string_from_utf8(),
		"cancelled": is_cancelled,
	}


## What the program printed since the last read (the pipe never blocks).
static func _read_available(pipe: FileAccess) -> PackedByteArray:
	var bytes: PackedByteArray = PackedByteArray()
	while true:
		var chunk: PackedByteArray = pipe.get_buffer(PIPE_CHUNK_BYTES)
		if chunk.is_empty():
			break
		bytes.append_array(chunk)
	return bytes


## The studio starts Whisper's and ffmpeg's processes too: /T ends them with it.
static func _kill_process_tree(process_id: int) -> void:
	OS.execute("taskkill", ["/T", "/F", "/PID", str(process_id)])


static func _python_path(project_root: String) -> String:
	var custom_path: String = OS.get_environment(PYTHON_ENVIRONMENT_VARIABLE)
	return custom_path if not custom_path.is_empty() else project_root.path_join(VENV_PYTHON_RELATIVE_PATH)


## The take as the studio reported it, or null when it printed no final video.
static func _edited_take(printed: String, passed: bool) -> EditedTake:
	var take: EditedTake = EditedTake.new()
	take.final_path = _printed_path(printed, FINAL_VIDEO_PREFIX)
	take.review_video_path = _printed_path(printed, REVIEW_VIDEO_PREFIX)
	take.narration_text_path = _printed_path(printed, NARRATION_TEXT_PREFIX)
	take.passed = passed
	return take if not take.final_path.is_empty() else null


## The path the studio prints after prefix, or "" when it printed none.
static func _printed_path(printed: String, prefix: String) -> String:
	for line: String in printed.split("\n"):
		var trimmed: String = line.strip_edges()
		if trimmed.begins_with(prefix):
			return trimmed.trim_prefix(prefix)
	return ""


static func _error_of(printed: String, exit_code: int) -> String:
	for line: String in printed.split("\n"):
		if line.strip_edges().begins_with(ERROR_PREFIX):
			return line.strip_edges().trim_prefix(ERROR_PREFIX).strip_edges()
	if exit_code == -1:
		return "Não consegui rodar o Python do estúdio (defina %s)" % PYTHON_ENVIRONMENT_VARIABLE
	return "O estúdio não conseguiu legendar (código %d)" % exit_code


func _report_edited(take: EditedTake) -> void:
	_join_worker()
	edited.emit(take)


## Not _join_worker: the worker goes on, captioning the imported take.
func _report_imported(take_path: String) -> void:
	imported.emit(take_path)


func _report_cancelled(take_path: String) -> void:
	_join_worker()
	edit_cancelled.emit(take_path)


func _report_trimmed(take: EditedTake) -> void:
	_join_worker()
	trimmed.emit(take)


func _report_trim_failure(reason: String) -> void:
	_join_worker()
	trim_failed.emit(reason)


func _report_failure(reason: String) -> void:
	_join_worker()
	edit_failed.emit(reason)


func _join_worker() -> void:
	if _worker != null and _worker.is_started() and not _worker.is_alive():
		_worker.wait_to_finish()
		_worker = null


func _exit_tree() -> void:
	if _worker != null and _worker.is_started():
		_worker.wait_to_finish()
