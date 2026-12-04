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
	_start(_run_plan.bind(choice.plan_arguments()))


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
	var result: Dictionary = StudioProcess.run("studio.plan_import", arguments)
	var plan_json: String = StudioProcess.printed_after(result["printed"], IMPORT_PLAN_PREFIX)
	var plan: Variant = JSON.parse_string(plan_json) if not plan_json.is_empty() else null
	if plan is Dictionary:
		_finish.call_deferred(planned, plan)
	else:
		_finish.call_deferred(plan_failed, StudioProcess.error_of(result))


## Runs in the worker thread.
func _run_preview(arguments: PackedStringArray) -> void:
	var result: Dictionary = StudioProcess.run("studio.preview_import", arguments)
	var preview_path: String = StudioProcess.printed_after(result["printed"], PREVIEW_VIDEO_PREFIX)
	if preview_path.is_empty():
		_finish.call_deferred(preview_failed, StudioProcess.error_of(result))
	else:
		_finish.call_deferred(previewed, preview_path)


## Called deferred by the worker as its last step: it may still be alive for an instant,
## so it is always waited for here, or is_busy() would hold the next question forever.
func _finish(finished: Signal, value: Variant) -> void:
	_worker.wait_to_finish()
	_worker = null
	finished.emit(value)
	if _waiting_preview != null:
		var choice: ReelsImportChoice = _waiting_preview
		_waiting_preview = null
		preview(choice)
	elif _waiting_plan != null:
		var choice: ReelsImportChoice = _waiting_plan
		_waiting_plan = null
		plan(choice)


func _join_worker() -> void:
	if _worker != null and _worker.is_started() and not _worker.is_alive():
		_worker.wait_to_finish()
		_worker = null


func _exit_tree() -> void:
	if _worker != null and _worker.is_started():
		_worker.wait_to_finish()
