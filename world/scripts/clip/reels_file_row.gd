class_name ReelsFileRow
extends HBoxContainer

## One file to choose, in a row: what it is for, the chosen file's name, "Escolher…" (the
## Windows file window) and "✕" to leave it out. It can also show a file the take already
## has (its current music): "✕" then means taking it out.

## The file chosen, cleared or put back.
signal changed

const TITLE_WIDTH: float = 150.0
const CHOOSE_TEXT: String = "Escolher…"
const CLEAR_TEXT: String = "✕"
const CLEAR_TOOLTIP: String = "Tirar"
const REMOVED_TEMPLATE: String = "%s (vai sair)"
## Every row opens the window where the last file was picked: the video, its audio and
## its song usually sit in the same folder.
static var _last_directory: String = ""

var _placeholder: String
var _title_label: Label
var _filters: PackedStringArray
var _name_label: Label
var _choose_button: Button
var _clear_button: Button
var _is_enabled: bool = true
var _chosen_path: String = ""
var _existing_name: String = ""
var _is_existing_cleared: bool = false


## filters as Godot's FileDialog takes them: "*.mp4, *.mov ; Vídeos".
func _init(title: String, placeholder: String, filters: PackedStringArray) -> void:
	_placeholder = placeholder
	_filters = filters
	add_theme_constant_override("separation", 8)
	_title_label = ReelsUiStyle.label(title, ReelsUiStyle.HINT_COLOR)
	_title_label.custom_minimum_size.x = TITLE_WIDTH
	add_child(_title_label)
	_name_label = ReelsUiStyle.label("")
	_name_label.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_name_label.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	_name_label.clip_text = true
	add_child(_name_label)
	_choose_button = ReelsUiStyle.button(CHOOSE_TEXT)
	_choose_button.pressed.connect(_open_file_window)
	add_child(_choose_button)
	_clear_button = ReelsUiStyle.button(CLEAR_TEXT)
	_clear_button.tooltip_text = CLEAR_TOOLTIP
	_clear_button.pressed.connect(_clear)
	add_child(_clear_button)
	_show_state()


## A file chosen in this row, or "" when none was.
func chosen_path() -> String:
	return _chosen_path


## Chooses a file without the window (a video joined again by "Completar com vídeo").
func set_chosen_path(path: String) -> void:
	_chosen_path = path
	_show_state()


func set_title(title: String) -> void:
	_title_label.text = title


## True when the file the take already had was taken out.
func is_existing_cleared() -> bool:
	return _is_existing_cleared


## Switched off while the studio works on the take.
func set_enabled(is_enabled: bool) -> void:
	_is_enabled = is_enabled
	_show_state()


## Starts over, showing the file the take already has ("" when none).
func reset(existing_name: String = "") -> void:
	_chosen_path = ""
	_existing_name = existing_name
	_is_existing_cleared = false
	_show_state()


func _open_file_window() -> void:
	var file_window: FileDialog = FileDialog.new()
	file_window.use_native_dialog = true
	file_window.access = FileDialog.ACCESS_FILESYSTEM
	file_window.file_mode = FileDialog.FILE_MODE_OPEN_FILE
	file_window.filters = _filters
	if not _last_directory.is_empty():
		file_window.current_dir = _last_directory
	file_window.file_selected.connect(_on_file_selected)
	# Freed when it closes, chosen or cancelled.
	file_window.visibility_changed.connect(func() -> void:
		if not file_window.visible:
			file_window.queue_free())
	add_child(file_window)
	file_window.popup_centered_ratio(0.6)


func _on_file_selected(path: String) -> void:
	_chosen_path = path
	_last_directory = path.get_base_dir()
	_show_state()
	changed.emit()


func _clear() -> void:
	if not _chosen_path.is_empty():
		_chosen_path = ""
	elif not _existing_name.is_empty():
		_is_existing_cleared = true
	_show_state()
	changed.emit()


func _show_state() -> void:
	if not _chosen_path.is_empty():
		_name_label.text = _chosen_path.get_file()
		_name_label.add_theme_color_override("font_color", ReelsUiStyle.TEXT_COLOR)
		_name_label.tooltip_text = _chosen_path
	elif not _existing_name.is_empty():
		var is_kept: bool = not _is_existing_cleared
		_name_label.text = _existing_name if is_kept else REMOVED_TEMPLATE % _existing_name
		_name_label.add_theme_color_override("font_color", ReelsUiStyle.TEXT_COLOR if is_kept else ReelsUiStyle.HINT_COLOR)
		_name_label.tooltip_text = ""
	else:
		_name_label.text = _placeholder
		_name_label.add_theme_color_override("font_color", ReelsUiStyle.HINT_COLOR)
		_name_label.tooltip_text = ""
	var has_something_to_clear: bool = not _chosen_path.is_empty() or (not _existing_name.is_empty() and not _is_existing_cleared)
	_clear_button.disabled = not has_something_to_clear or not _is_enabled
	_choose_button.disabled = not _is_enabled
