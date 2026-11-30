class_name ReelsEditor
extends Node

## Edits a narrated Reels take right after it is saved: runs the studio's workflow
## (python -m studio.edit_reels, outside the brain) in a thread, so the game keeps running
## while Whisper writes the captions and ffmpeg burns them in. Takes without her creator's
## voice are not edited: there is nothing to caption.
##
## The studio runs with the project's .venv, or STUDIO_PYTHON when set. It only launches
## the tool and reads its result: the editing itself lives in studio/.

## The edited video is ready, with what the review screen needs next to it.
signal edited(take: EditedTake)
## The edit could not be made; reason is in Portuguese.
signal edit_failed(reason: String)

const PYTHON_ENVIRONMENT_VARIABLE: String = "STUDIO_PYTHON"
const VENV_PYTHON_RELATIVE_PATH: String = ".venv/Scripts/python.exe"
const VOICE_SUFFIX: String = ".voice.wav"
## The studio's last lines, for programs: <name>=<path>.
const FINAL_VIDEO_PREFIX: String = "FINAL_VIDEO="
const REVIEW_VIDEO_PREFIX: String = "REVIEW_VIDEO="
const NARRATION_TEXT_PREFIX: String = "NARRATION_TEXT="
const ERROR_PREFIX: String = "Erro:"
## studio.edit_reels: 0 is done, 2 is done with a failed caption check.
const EXIT_DONE: int = 0
const EXIT_CHECK_FAILED: int = 2

var _worker: Thread = null


func is_editing() -> bool:
	return _worker != null and _worker.is_alive()


## True when the take has her creator's voice next to it, so there is something to caption.
static func has_voice(take_path: String) -> bool:
	return FileAccess.file_exists(take_path.get_basename() + VOICE_SUFFIX)


## Starts editing the take in the background; edited or edit_failed comes later.
func edit(take_path: String) -> void:
	if is_editing():
		edit_failed.emit("Ainda estou legendando o take anterior")
		return
	_join_worker()
	_worker = Thread.new()
	_worker.start(_run_studio.bind(take_path))


## Runs in the worker thread.
func _run_studio(take_path: String) -> void:
	var project_root: String = ProjectSettings.globalize_path("res://").path_join("..").simplify_path()
	# The studio is a package at the project root, and its messages have accents and arrows:
	# without UTF-8, Python on Windows fails to print them into the pipe.
	OS.set_environment("PYTHONPATH", project_root)
	OS.set_environment("PYTHONIOENCODING", "utf-8")
	var output: Array = []
	var arguments: PackedStringArray = ["-m", "studio.edit_reels", take_path]
	var exit_code: int = OS.execute(_python_path(project_root), arguments, output, true)
	# Godot reads a program's output byte by byte (as Latin-1): turned back into the bytes
	# the studio wrote, they are read again as the UTF-8 they are.
	var printed: String = _read_as_utf8("\n".join(output))
	if exit_code == EXIT_DONE or exit_code == EXIT_CHECK_FAILED:
		var take: EditedTake = _edited_take(printed, exit_code == EXIT_DONE)
		if take != null:
			_report_edited.call_deferred(take)
			return
	push_warning("studio.edit_reels exited with %d:\n%s" % [exit_code, printed])
	_report_failure.call_deferred(_error_of(printed, exit_code))


## Each character read as Latin-1 is exactly one byte of what the program wrote.
static func _read_as_utf8(latin1_text: String) -> String:
	var bytes: PackedByteArray = PackedByteArray()
	bytes.resize(latin1_text.length())
	for index: int in latin1_text.length():
		bytes[index] = latin1_text.unicode_at(index) & 0xFF
	return bytes.get_string_from_utf8()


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
