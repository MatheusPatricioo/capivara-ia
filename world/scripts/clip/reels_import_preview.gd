class_name ReelsImportPreview
extends CanvasLayer

## The quick preview of an import, before it is captioned: the joined video with the
## narration and the music mixed (no captions), playing in a loop. A click pauses it.
## "Editar" goes back to the import panel with everything as it was; "Importar e
## legendar" goes on.

signal edit_requested
signal import_requested

## Above the chat (5), where the import panel was.
const LAYER: int = 6
const TITLE_TEXT: String = "Prévia (sem legenda)"
const HINT_TEXT: String = "Confira se a narração e a música casaram com o vídeo. A legenda entra na próxima etapa."
const VIDEO_MAX_HEIGHT: float = 720.0
## Room for the panel's padding, the title and the buttons.
const SCREEN_MARGIN: float = 220.0
const FORM_WIDTH: float = 340.0
## Played from a copy in the game's own folder: the studio rewrites its preview the next
## time, and Windows locks a file that is being played. Two names take turns.
const PREVIEW_COPY_TEMPLATE: String = "user://import_preview_%d.ogv"

var _video: PausableVideo
var _summary: Label
var _preview_copy_index: int = 0


func _ready() -> void:
	layer = LAYER
	_build()
	hide()


func is_open() -> bool:
	return visible


## summary: how long the video and the narration are, as the panel shows it.
func open(preview_path: String, summary: String) -> void:
	var stream: VideoStreamTheora = VideoStreamTheora.new()
	stream.file = _copy_of(preview_path)
	_video.stream = stream
	_video.play_from_start()
	_summary.text = summary
	show()


func close() -> void:
	# Stopped before it lets go of its file: dropping a stream that is playing crashes Godot.
	_video.stop()
	_video.stream = null
	hide()


## While open, no key reaches the world; Esc goes back to editing.
func _input(event: InputEvent) -> void:
	if not visible or not event is InputEventKey:
		return
	if event.is_action_pressed("ui_cancel"):
		_on_edit_pressed()
	get_viewport().set_input_as_handled()


func _copy_of(preview_path: String) -> String:
	_video.stop()
	_video.stream = null
	_preview_copy_index = 1 - _preview_copy_index
	var copy_path: String = ProjectSettings.globalize_path(PREVIEW_COPY_TEMPLATE % _preview_copy_index)
	if DirAccess.copy_absolute(preview_path, copy_path) != OK:
		push_warning("Could not copy the import preview to %s; playing it in place" % copy_path)
		return preview_path
	return copy_path


func _on_edit_pressed() -> void:
	close()
	edit_requested.emit()


func _on_import_pressed() -> void:
	close()
	import_requested.emit()


func _build() -> void:
	var backdrop: ColorRect = ColorRect.new()
	backdrop.color = ReelsUiStyle.BACKDROP_COLOR
	backdrop.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	backdrop.mouse_filter = Control.MOUSE_FILTER_STOP
	add_child(backdrop)

	var center: CenterContainer = CenterContainer.new()
	center.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	backdrop.add_child(center)

	var panel: PanelContainer = PanelContainer.new()
	panel.add_theme_stylebox_override("panel", ReelsUiStyle.box(ReelsUiStyle.PANEL_COLOR, 20))
	center.add_child(panel)

	var columns: HBoxContainer = HBoxContainer.new()
	columns.add_theme_constant_override("separation", 24)
	panel.add_child(columns)

	_video = PausableVideo.new()
	_video.expand = true
	_video.finished.connect(_video.play)
	columns.add_child(_video)
	_fit_video()
	get_viewport().size_changed.connect(_fit_video)

	var form: VBoxContainer = VBoxContainer.new()
	form.custom_minimum_size.x = FORM_WIDTH
	form.add_theme_constant_override("separation", 12)
	columns.add_child(form)
	form.add_child(ReelsUiStyle.label(TITLE_TEXT, ReelsUiStyle.TEXT_COLOR, ReelsUiStyle.TITLE_FONT_SIZE))
	form.add_child(_wrapped_label(HINT_TEXT, ReelsUiStyle.HINT_COLOR))
	_summary = _wrapped_label("", ReelsUiStyle.TEXT_COLOR)
	form.add_child(_summary)
	form.add_child(_wrapped_label("Clique no vídeo para pausar.", ReelsUiStyle.HINT_COLOR))

	var spacer: Control = Control.new()
	spacer.size_flags_vertical = Control.SIZE_EXPAND_FILL
	form.add_child(spacer)

	var buttons: HBoxContainer = HBoxContainer.new()
	buttons.alignment = BoxContainer.ALIGNMENT_END
	buttons.add_theme_constant_override("separation", 12)
	var edit_button: Button = ReelsUiStyle.button("Editar")
	edit_button.pressed.connect(_on_edit_pressed)
	buttons.add_child(edit_button)
	var import_button: Button = ReelsUiStyle.button("Importar e legendar", ReelsUiStyle.MAIN_COLOR, ReelsUiStyle.MAIN_HOVER_COLOR)
	import_button.pressed.connect(_on_import_pressed)
	buttons.add_child(import_button)
	form.add_child(buttons)


## 9:16, as tall as the window allows.
func _fit_video() -> void:
	var height: float = minf(VIDEO_MAX_HEIGHT, get_viewport().get_visible_rect().size.y - SCREEN_MARGIN)
	_video.custom_minimum_size = Vector2(height * 9.0 / 16.0, height)


func _wrapped_label(text: String, color: Color) -> Label:
	var label: Label = ReelsUiStyle.label(text, color)
	label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	label.custom_minimum_size.x = FORM_WIDTH
	return label
