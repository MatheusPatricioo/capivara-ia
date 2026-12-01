class_name ReelsImportPanel
extends CanvasLayer

## Brings in a video recorded outside the world, from the "Importar" button of Reels mode:
## the video, the narration recorded apart (optional), the music (optional) and the volume
## of each sound. "Importar e legendar" hands them to the studio, which makes a take of
## them and captions it like one recorded here; then the review screen opens as usual.

signal import_requested(video_path: String, voice_path: String, sound: ReelsSoundChoice)

## Above the chat (5), like the review screen.
const LAYER: int = 6
const PANEL_WIDTH: float = 620.0
const TITLE_TEXT: String = "Importar vídeo"
const HINT_TEXT: String = "Gravou a voz à parte? Escolha o áudio da narração: ele vira a legenda, e o som do vídeo fica por baixo. Sem áudio à parte, o som do próprio vídeo vira a narração."
const VIDEO_FILTERS: PackedStringArray = ["*.mp4, *.mov, *.m4v, *.mkv, *.webm, *.avi ; Vídeos"]
const AUDIO_FILTERS: PackedStringArray = ["*.wav, *.mp3, *.m4a, *.ogg, *.flac, *.aac ; Áudios"]
const NO_VIDEO_TEXT: String = "Escolha o vídeo para importar."
const READY_WITH_VOICE_TEXT: String = "A legenda vem do áudio da narração."
const READY_WITHOUT_VOICE_TEXT: String = "A legenda vem do som do próprio vídeo."

var _video_row: ReelsFileRow
var _voice_row: ReelsFileRow
var _sound: ReelsSoundControls
var _status: Label
var _import_button: Button


func _ready() -> void:
	layer = LAYER
	_build()
	hide()


func is_open() -> bool:
	return visible


func open() -> void:
	_video_row.reset()
	_voice_row.reset()
	_sound.reset()
	_show_readiness()
	show()


func close() -> void:
	hide()


## While open, no key reaches the world (Reels shortcuts, the chat's Enter); Esc closes it.
func _input(event: InputEvent) -> void:
	if not visible or not event is InputEventKey:
		return
	if event.is_action_pressed("ui_cancel"):
		close()
	get_viewport().set_input_as_handled()


func _show_readiness() -> void:
	var has_video: bool = not _video_row.chosen_path().is_empty()
	var has_voice: bool = not _voice_row.chosen_path().is_empty()
	_import_button.disabled = not has_video
	if not has_video:
		_status.text = NO_VIDEO_TEXT
	else:
		_status.text = READY_WITH_VOICE_TEXT if has_voice else READY_WITHOUT_VOICE_TEXT


func _on_import_pressed() -> void:
	var video_path: String = _video_row.chosen_path()
	if video_path.is_empty():
		return
	var voice_path: String = _voice_row.chosen_path()
	var sound: ReelsSoundChoice = _sound.choice()
	close()
	import_requested.emit(video_path, voice_path, sound)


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

	var form: VBoxContainer = VBoxContainer.new()
	form.custom_minimum_size.x = PANEL_WIDTH
	form.add_theme_constant_override("separation", 12)
	panel.add_child(form)

	form.add_child(ReelsUiStyle.label(TITLE_TEXT, ReelsUiStyle.TEXT_COLOR, ReelsUiStyle.TITLE_FONT_SIZE))
	var hint: Label = ReelsUiStyle.label(HINT_TEXT, ReelsUiStyle.HINT_COLOR)
	hint.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	hint.custom_minimum_size.x = PANEL_WIDTH
	form.add_child(hint)

	_video_row = ReelsFileRow.new("Vídeo", "nenhum", VIDEO_FILTERS)
	_video_row.changed.connect(_show_readiness)
	form.add_child(_video_row)
	_voice_row = ReelsFileRow.new("Narração", "nenhuma (opcional)", AUDIO_FILTERS)
	_voice_row.changed.connect(_show_readiness)
	form.add_child(_voice_row)
	form.add_child(HSeparator.new())
	_sound = ReelsSoundControls.new()
	form.add_child(_sound)

	_status = ReelsUiStyle.label("", ReelsUiStyle.HINT_COLOR)
	_status.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_status.custom_minimum_size.x = PANEL_WIDTH
	form.add_child(_status)

	var buttons: HBoxContainer = HBoxContainer.new()
	buttons.alignment = BoxContainer.ALIGNMENT_END
	buttons.add_theme_constant_override("separation", 12)
	var cancel_button: Button = ReelsUiStyle.button("Cancelar")
	cancel_button.pressed.connect(close)
	buttons.add_child(cancel_button)
	_import_button = ReelsUiStyle.button("Importar e legendar", ReelsUiStyle.MAIN_COLOR, ReelsUiStyle.MAIN_HOVER_COLOR)
	_import_button.pressed.connect(_on_import_pressed)
	buttons.add_child(_import_button)
	form.add_child(buttons)
