class_name ReelsImportStudio
extends Node

## Asks the studio about an import before it is made, in a thread so the game keeps
## running: how long everything is (python -m studio.plan_import) and a quick preview
## without captions (python -m studio.preview_import). One question at a time: one asked
## while the studio is busy waits, and only the latest waiting one is asked.

signal planned(plan: Dictionary)
signal plan_failed(reason: String)
signal previewed(preview_path: String)
signal preview_failed(reason: String)

const IMPORT_PLAN_PREFIX: String = "IMPORT_PLAN="
const PREVIEW_VIDEO_PREFIX: String = "PREVIEW_VIDEO="

var _worker: Thread = null
var _waiting_plan: ReelsImportChoice = null
var _waiting_preview: ReelsImportChoice = null


func is_busy() -> bool:
	return _worker != null and _worker.is_alive()


func plan(choice: ReelsImportChoice) -> void:
	if is_busy():
		_waiting_plan = choice
		return
	_start(_run_plan.bind(choice.to_arguments()))


## A preview always wins over a plan that waits: it measures the files too.
func preview(choice: ReelsImportChoice) -> void:
	_waiting_plan = null
	if is_busy():
		_waiting_preview = choice
		return
	_start(_run_preview.bind(choice.to_arguments()))


func _start(work: Callable) -> void:
	_join_worker()
	_worker = Thread.new()
	_worker.start(work)


## Runs in the worker thread.
func _run_plan(arguments: PackedStringArray) -> void:
	var result: Dictionary = _run_studio("studio.plan_import", arguments)
	var plan_json: String = _printed_after(result["printed"], IMPORT_PLAN_PREFIX)
	var plan: Variant = JSON.parse_string(plan_json) if not plan_json.is_empty() else null
	if plan is Dictionary:
		_finish.call_deferred(planned, plan)
	else:
		_finish.call_deferred(plan_failed, _error_of(result))


## Runs in the worker thread.
func _run_preview(arguments: PackedStringArray) -> void:
	var result: Dictionary = _run_studio("studio.preview_import", arguments)
	var preview_path: String = _printed_after(result["printed"], PREVIEW_VIDEO_PREFIX)
	if preview_path.is_empty():
		_finish.call_deferred(preview_failed, _error_of(result))
	else:
		_finish.call_deferred(previewed, preview_path)


func _finish(finished: Signal, value: Variant) -> void:
	_join_worker()
	finished.emit(value)
	if _waiting_preview != null:
		var choice: ReelsImportChoice = _waiting_preview
		_waiting_preview = null
		preview(choice)
	elif _waiting_plan != null:
		var choice: ReelsImportChoice = _waiting_plan
		_waiting_plan = null
		plan(choice)


## Runs in the worker thread: blocks until the studio's Python ends.
static func _run_studio(module: String, arguments: PackedStringArray) -> Dictionary:
	var project_root: String = ProjectSettings.globalize_path("res://").path_join("..").simplify_path()
	# The same environment as ReelsEditor: the studio package and its accented messages.
	OS.set_environment("PYTHONPATH", project_root)
	OS.set_environment("PYTHONIOENCODING", "utf-8")
	var full_arguments: PackedStringArray = ["-m", module]
	full_arguments.append_array(arguments)
	var output: Array = []
	var exit_code: int = OS.execute(ReelsEditor.studio_python_path(project_root), full_arguments, output, true)
	return {"exit_code": exit_code, "printed": "\n".join(output)}


static func _printed_after(printed: String, prefix: String) -> String:
	for line: String in printed.split("\n"):
		var trimmed: String = line.strip_edges()
		if trimmed.begins_with(prefix):
			return trimmed.trim_prefix(prefix)
	return ""


## The studio's "Erro: ..." line, or what went wrong running it.
static func _error_of(result: Dictionary) -> String:
	var error_line: String = _printed_after(result["printed"], ReelsEditor.ERROR_PREFIX)
	if not error_line.is_empty():
		return error_line.strip_edges()
	if result["exit_code"] == -1:
		return "Não consegui rodar o Python do estúdio (defina %s)" % ReelsEditor.PYTHON_ENVIRONMENT_VARIABLE
	return "O estúdio não respondeu (código %d)" % result["exit_code"]


func _join_worker() -> void:
	if _worker != null and _worker.is_started() and not _worker.is_alive():
		_worker.wait_to_finish()
		_worker = null


func _exit_tree() -> void:
	if _worker != null and _worker.is_started():
		_worker.wait_to_finish()
