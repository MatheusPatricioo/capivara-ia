class_name PausableVideo
extends VideoStreamPlayer

## A video that pauses and plays again with a click on it, showing "pausado" while
## stopped. Used by the review screen and the import preview. The timeline editor plays
## more than this video at once: there, toggles_on_click is off and it only says clicked.

signal clicked

const PAUSED_TEXT: String = "▶  pausado"
const PAUSED_FONT_SIZE: int = 15
const PAUSED_TEXT_COLOR: Color = Color(0.98, 0.95, 0.88)
const PAUSED_BACKDROP_COLOR: Color = Color(0.0, 0.0, 0.0, 0.55)

## Off: a click only emits clicked, and whoever listens pauses.
var toggles_on_click: bool = true
var _paused_label: Label


func _init() -> void:
	mouse_filter = Control.MOUSE_FILTER_STOP
	mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
	_paused_label = Label.new()
	_paused_label.text = PAUSED_TEXT
	_paused_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_paused_label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	_paused_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_paused_label.add_theme_font_size_override("font_size", PAUSED_FONT_SIZE)
	_paused_label.add_theme_color_override("font_color", PAUSED_TEXT_COLOR)
	var backdrop: StyleBoxFlat = StyleBoxFlat.new()
	backdrop.bg_color = PAUSED_BACKDROP_COLOR
	_paused_label.add_theme_stylebox_override("normal", backdrop)
	_paused_label.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_paused_label.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_paused_label.hide()
	add_child(_paused_label)


## Plays from the start, never left paused by an earlier click.
func play_from_start() -> void:
	set_paused_state(false)
	play()


func set_paused_state(is_paused: bool) -> void:
	paused = is_paused
	_paused_label.visible = is_paused


func _gui_input(event: InputEvent) -> void:
	var mouse_button: InputEventMouseButton = event as InputEventMouseButton
	if mouse_button == null or not mouse_button.pressed or mouse_button.button_index != MOUSE_BUTTON_LEFT:
		return
	accept_event()
	clicked.emit()
	if toggles_on_click and stream != null:
		set_paused_state(not paused)
