class_name ReelsReview
extends CanvasLayer

## The review of a captioned Reels take, before anything is posted: the video plays in a
## loop on the left; on the right, the post caption and hashtags she suggests (asked to the
## brain, which writes them in her voice) wait in editable fields. "Postar" approves the
## post as edited, "Descartar" closes without posting. Nothing here posts by itself.
##
## The suggestion is only a starting point: with the brain offline, the fields open empty
## and her creator writes them.

## Her creator approved this post, with the caption and hashtags as they were left.
signal post_approved(take: EditedTake, caption: String, hashtags: String)
signal discarded(take: EditedTake)

## Above the chat (5): the review covers the whole screen while open.
const LAYER: int = 6
## Her model writes the post on the brain's machine: a local model can take a while.
const SUGGESTION_TIMEOUT_SECONDS: float = 120.0
const VIDEO_MAX_HEIGHT: float = 720.0
const SCREEN_MARGIN: float = 160.0
const FORM_WIDTH: float = 520.0
const CAPTION_HEIGHT: float = 200.0
const TITLE_FONT_SIZE: int = 22
const FONT_SIZE: int = 15
const BACKDROP_COLOR: Color = Color(0.0, 0.0, 0.0, 0.72)
const PANEL_COLOR: Color = Color(0.12, 0.09, 0.07, 0.96)
const TEXT_COLOR: Color = Color(0.98, 0.95, 0.88)
const HINT_COLOR: Color = Color(0.98, 0.95, 0.88, 0.65)
const POST_COLOR: Color = Color(0.16, 0.5, 0.27)
const POST_HOVER_COLOR: Color = Color(0.2, 0.6, 0.33)
const DISCARD_COLOR: Color = Color(0.3, 0.24, 0.2)
const DISCARD_HOVER_COLOR: Color = Color(0.4, 0.32, 0.26)
const TITLE_TEMPLATE: String = "Revisar o post · %s"
const ASKING_TEXT: String = "A capivara está escrevendo a legenda…"
const SUGGESTED_TEXT: String = "Sugestão da capivara: edite à vontade antes de postar."
const NOT_SUGGESTED_TEMPLATE: String = "A capivara não conseguiu sugerir (%s). Escreva você."
const CHECK_WARNING_TEXT: String = "Atenção: a conferência achou um quadro com a legenda fora do lugar. Veja a pasta verificacao."
const FAILURE_REASONS: Dictionary = {
	"offline": "cérebro desligado",
	"timeout": "demorou demais",
	"unavailable": "o modelo dela não está pronto",
}

var _take: EditedTake
var _title: Label
var _video: VideoStreamPlayer
var _caption_field: TextEdit
var _hashtags_field: LineEdit
var _status: Label
var _post_button: Button
## Each open gets a number, so a suggestion that arrives after the screen was closed or
## opened for another take is ignored.
var _open_count: int = 0


func _ready() -> void:
	layer = LAYER
	_build()
	hide()


func is_open() -> bool:
	return visible


func open(take: EditedTake) -> void:
	_take = take
	_open_count += 1
	_title.text = TITLE_TEMPLATE % take.folder_name()
	_caption_field.text = ""
	_hashtags_field.text = ""
	_play(take.review_video_path)
	show()
	_ask_for_suggestion(take, _open_count)


func _close() -> void:
	_video.stop()
	_video.stream = null
	_caption_field.release_focus()
	_hashtags_field.release_focus()
	hide()


## While open, no key reaches the world (Reels shortcuts, the chat's Enter) unless a field
## of this screen is being typed in: then the field takes it, as it should.
func _input(event: InputEvent) -> void:
	if visible and event is InputEventKey and not KeyboardFocus.is_typing(get_viewport()):
		get_viewport().set_input_as_handled()


func _play(review_video_path: String) -> void:
	var stream: VideoStreamTheora = VideoStreamTheora.new()
	stream.file = review_video_path
	_video.stream = stream
	_video.play()


func _ask_for_suggestion(take: EditedTake, open_number: int) -> void:
	_set_form_enabled(false)
	_status.text = ASKING_TEXT
	var request: Dictionary = {"type": "suggest_post", "narration": take.narration()}
	var reply: Dictionary = await BrainQuestion.ask(request, SUGGESTION_TIMEOUT_SECONDS)
	if open_number != _open_count or not visible:
		return
	if str(reply.get("type", "")) == "post_suggestion":
		_caption_field.text = str(reply.get("caption", ""))
		_hashtags_field.text = " ".join(PackedStringArray(reply.get("hashtags", [])))
		_status.text = SUGGESTED_TEXT
	else:
		var reason: String = str(reply.get("reason", ""))
		_status.text = NOT_SUGGESTED_TEMPLATE % FAILURE_REASONS.get(reason, reason)
	if not take.passed:
		_status.text += "\n" + CHECK_WARNING_TEXT
	_set_form_enabled(true)
	_caption_field.grab_focus()


func _set_form_enabled(is_enabled: bool) -> void:
	_caption_field.editable = is_enabled
	_hashtags_field.editable = is_enabled
	_post_button.disabled = not is_enabled


func _on_post_pressed() -> void:
	var take: EditedTake = _take
	var caption: String = _caption_field.text.strip_edges()
	var hashtags: String = _hashtags_field.text.strip_edges()
	_close()
	post_approved.emit(take, caption, hashtags)


func _on_discard_pressed() -> void:
	var take: EditedTake = _take
	_close()
	discarded.emit(take)


func _build() -> void:
	var backdrop: ColorRect = ColorRect.new()
	backdrop.color = BACKDROP_COLOR
	backdrop.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	backdrop.mouse_filter = Control.MOUSE_FILTER_STOP
	add_child(backdrop)

	var center: CenterContainer = CenterContainer.new()
	center.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	backdrop.add_child(center)

	var panel: PanelContainer = PanelContainer.new()
	panel.add_theme_stylebox_override("panel", _box(PANEL_COLOR, 20))
	center.add_child(panel)

	var columns: HBoxContainer = HBoxContainer.new()
	columns.add_theme_constant_override("separation", 24)
	panel.add_child(columns)

	_video = VideoStreamPlayer.new()
	_video.expand = true
	_video.finished.connect(_video.play)
	columns.add_child(_video)
	_fit_video()
	get_viewport().size_changed.connect(_fit_video)

	columns.add_child(_build_form())


func _build_form() -> VBoxContainer:
	var form: VBoxContainer = VBoxContainer.new()
	form.custom_minimum_size.x = FORM_WIDTH
	form.add_theme_constant_override("separation", 10)

	_title = _label("", TITLE_FONT_SIZE, TEXT_COLOR)
	form.add_child(_title)

	form.add_child(_label("Legenda do post", FONT_SIZE, HINT_COLOR))
	_caption_field = TextEdit.new()
	_caption_field.custom_minimum_size.y = CAPTION_HEIGHT
	_caption_field.wrap_mode = TextEdit.LINE_WRAPPING_BOUNDARY
	_caption_field.add_theme_font_size_override("font_size", FONT_SIZE)
	form.add_child(_caption_field)

	form.add_child(_label("Hashtags", FONT_SIZE, HINT_COLOR))
	_hashtags_field = LineEdit.new()
	_hashtags_field.placeholder_text = "#capivara #natureza"
	_hashtags_field.add_theme_font_size_override("font_size", FONT_SIZE)
	form.add_child(_hashtags_field)

	_status = _label("", FONT_SIZE, HINT_COLOR)
	_status.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_status.custom_minimum_size.x = FORM_WIDTH
	form.add_child(_status)

	var spacer: Control = Control.new()
	spacer.size_flags_vertical = Control.SIZE_EXPAND_FILL
	form.add_child(spacer)

	var buttons: HBoxContainer = HBoxContainer.new()
	buttons.alignment = BoxContainer.ALIGNMENT_END
	buttons.add_theme_constant_override("separation", 12)
	var discard_button: Button = _button("Descartar", DISCARD_COLOR, DISCARD_HOVER_COLOR)
	discard_button.pressed.connect(_on_discard_pressed)
	buttons.add_child(discard_button)
	_post_button = _button("Postar", POST_COLOR, POST_HOVER_COLOR)
	_post_button.pressed.connect(_on_post_pressed)
	buttons.add_child(_post_button)
	form.add_child(buttons)
	return form


## 9:16, as tall as the window allows.
func _fit_video() -> void:
	var height: float = minf(VIDEO_MAX_HEIGHT, get_viewport().get_visible_rect().size.y - SCREEN_MARGIN)
	_video.custom_minimum_size = Vector2(height * 9.0 / 16.0, height)


func _label(text: String, font_size: int, color: Color) -> Label:
	var label: Label = Label.new()
	label.text = text
	label.add_theme_font_size_override("font_size", font_size)
	label.add_theme_color_override("font_color", color)
	return label


func _button(text: String, color: Color, hover_color: Color) -> Button:
	var button: Button = Button.new()
	button.text = text
	button.focus_mode = Control.FOCUS_NONE
	button.add_theme_font_size_override("font_size", FONT_SIZE)
	for state: String in ["font_color", "font_hover_color", "font_pressed_color", "font_disabled_color"]:
		button.add_theme_color_override(state, TEXT_COLOR)
	button.add_theme_stylebox_override("normal", _box(color, 10))
	button.add_theme_stylebox_override("hover", _box(hover_color, 10))
	button.add_theme_stylebox_override("pressed", _box(hover_color, 10))
	button.add_theme_stylebox_override("disabled", _box(color.darkened(0.5), 10))
	return button


func _box(color: Color, padding: int) -> StyleBoxFlat:
	var box: StyleBoxFlat = StyleBoxFlat.new()
	box.bg_color = color
	box.set_corner_radius_all(10)
	box.content_margin_left = padding + 6
	box.content_margin_right = padding + 6
	box.content_margin_top = padding
	box.content_margin_bottom = padding
	return box
