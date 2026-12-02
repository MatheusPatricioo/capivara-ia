class_name StudioProcess
extends RefCounted

## Runs one of the studio's commands (python -m studio.<module>) and reads what it printed.
## Blocks until the command ends: call it from a worker thread, never from the game's.


## {"exit_code": int, "printed": String}. exit_code is -1 when Python could not start.
static func run(module: String, arguments: PackedStringArray) -> Dictionary:
	var project_root: String = ProjectSettings.globalize_path("res://").path_join("..").simplify_path()
	# The same environment as ReelsEditor: the studio package and its accented messages.
	OS.set_environment("PYTHONPATH", project_root)
	OS.set_environment("PYTHONIOENCODING", "utf-8")
	var full_arguments: PackedStringArray = ["-m", module]
	full_arguments.append_array(arguments)
	var output: Array = []
	var exit_code: int = OS.execute(ReelsEditor.studio_python_path(project_root), full_arguments, output, true)
	return {"exit_code": exit_code, "printed": "\n".join(output)}


## What the studio printed after prefix on a line of its own ("CLIP_PROXY=..."), or "".
static func printed_after(printed: String, prefix: String) -> String:
	for line: String in printed.split("\n"):
		var trimmed: String = line.strip_edges()
		if trimmed.begins_with(prefix):
			return trimmed.trim_prefix(prefix)
	return ""


## The studio's "Erro: ..." line, or what went wrong running it.
static func error_of(result: Dictionary) -> String:
	var error_line: String = printed_after(result["printed"], ReelsEditor.ERROR_PREFIX)
	if not error_line.is_empty():
		return error_line.strip_edges()
	if result["exit_code"] == -1:
		return "Não consegui rodar o Python do estúdio (defina %s)" % ReelsEditor.PYTHON_ENVIRONMENT_VARIABLE
	return "O estúdio não respondeu (código %d)" % result["exit_code"]
