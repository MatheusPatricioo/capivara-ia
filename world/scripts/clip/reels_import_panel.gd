class_name ReelsImportPanel
extends CanvasLayer

## Brings in videos recorded outside the world, from the "Importar" button of Reels mode:
## one or more videos joined one after the other (each cut to a piece, if wanted), the
## narration recorded apart (optional), the music (optional) and the volume of each sound.
## "Prévia" shows them joined and mixed, without captions (ReelsImportPreview), to check
## that they fit; "Editar" there comes back here with everything as it was. "Importar e
## legendar" hands them to the studio, which makes a take of them and captions it like one
## recorded here; then the review screen opens as usual.
##
## Each change measures the files (ReelsImportStudio): the panel shows how long the video
## and the narration are and, when the narration is longer, how many seconds of video are
## missing, with "Completar com vídeo" to join exactly that much of the first video.
## "✂ Cortar" opens the trimmer (ReelsTrimmer) to choose a video's piece by dragging; the
## light copy it plays is prepared as soon as the video is chosen (ReelsClipProxies).

signal import_requested(choice: ReelsImportChoice)

## Above the chat (5), like the review screen.
const LAYER: int = 6
const PANEL_WIDTH: float = 860.0
## Three videos fit; more scroll, so the buttons stay on screen.
const PIECES_MAX_HEIGHT: float = 170.0
const TITLE_TEXT: String = "Importar vídeo"
const HINT_TEXT: String = "A narração gravada à parte vira a legenda, e o som do vídeo fica por baixo; sem ela, o som do próprio vídeo vira a narração. De/Até usa só um pedaço de cada vídeo."
const AUDIO_FILTERS: PackedStringArray = ["*.wav, *.mp3, *.m4a, *.ogg, *.flac, *.aac ; Áudios"]
const JOIN_TEXT: String = "+ Emendar vídeo"
const COMPLETE_TEXT: String = "Completar com vídeo"
const COMPLETE_TOOLTIP: String = "Emenda de novo o vídeo 1, só com os segundos que faltam (ajuste o De/Até se quiser outro pedaço)"
const NO_VIDEO_TEXT: String = "Escolha o vídeo para importar."
const MISSING_VIDEO_TEMPLATE: String = "Escolha o vídeo %d ou tire a linha dele."
const READY_WITH_VOICE_TEXT: String = "A legenda vem do áudio da narração."
const READY_WITHOUT_VOICE_TEXT: String = "A legenda vem do som do próprio vídeo."
const MEASURING_TEXT: String = "Medindo…"
const VIDEO_ONLY_TEMPLATE: String = "Vídeo: %s"
const COVERED_TEMPLATE: String = "Vídeo: %s · Narração: %s · O vídeo cobre a narração."
const MISSING_TEMPLATE: String = "Vídeo: %s · Narração: %s · Faltam %s de vídeo: a última imagem fica parada até a narração acabar."
const PLAN_FAILED_TEMPLATE: String = "⚠ %s"
const PREVIEWING_TEXT: String = "Montando a prévia (uns segundos)…"
const PREPARING_TRIM_TEXT: String = "Preparando o vídeo para cortar (uns segundos)…"
const PREPARE_FAILED_TEMPLATE: String = "Não consegui preparar %s para cortar: %s"
const PREVIEW_FAILED_TEMPLATE: String = "Não consegui montar a prévia: %s"
## Less than this missing is a rounding, not a gap.
const MISSING_TOLERANCE_SECONDS: float = 0.05
const PLAN_COLOR: Color = Color(0.98, 0.95, 0.88)
const MISSING_COLOR: Color = Color(1.0, 0.82, 0.2)
const PLAN_FAILED_COLOR: Color = Color(1.0, 0.55, 0.45)

var _pieces_box: VBoxContainer
var _piece_rows: Array[ReelsVideoPieceRow] = []
var _voice_row: ReelsFileRow
var _sound: ReelsSoundControls
var _plan_label: Label
var _complete_button: Button
var _status: Label
var _import_button: Button
var _preview_button: Button
var _studio: ReelsImportStudio
var _preview_screen: ReelsImportPreview
var _proxies: ReelsClipProxies
var _trimmer: ReelsTrimmer
## The row whose "Cortar" waits for its video to be prepared, or the one being cut.
var _trimmed_row: ReelsVideoPieceRow = null
var _is_trim_waiting: bool = false
var _missing_seconds: float = 0.0
## The plan in the panel is for these arguments; a plan for older ones is ignored.
var _planned_arguments: PackedStringArray = []


func _ready() -> void:
	layer = LAYER
	_studio = ReelsImportStudio.new()
	_studio.planned.connect(_on_planned)
	_studio.plan_failed.connect(_on_plan_failed)
	_studio.previewed.connect(_on_previewed)
	_studio.preview_failed.connect(_on_preview_failed)
	add_child(_studio)
	_preview_screen = ReelsImportPreview.new()
	_preview_screen.edit_requested.connect(show)
	_preview_screen.import_requested.connect(_on_import_pressed)
	add_child(_preview_screen)
	_proxies = ReelsClipProxies.new()
	_proxies.prepared.connect(_on_proxy_prepared)
	_proxies.prepare_failed.connect(_on_proxy_failed)
	add_child(_proxies)
	_trimmer = ReelsTrimmer.new()
	_trimmer.trimmed.connect(_on_trimmed)
	add_child(_trimmer)
	_build()
	hide()


## Open while it or its preview is on screen: the world's keys wait.
func is_open() -> bool:
	return visible or _preview_screen.is_open() or _trimmer.is_open()


## Starts over: one empty video, no narration, the normal sound.
func open() -> void:
	for row: ReelsVideoPieceRow in _piece_rows.duplicate():
		_remove_piece(row)
	_add_piece()
	_voice_row.reset()
	_sound.reset()
	_on_choice_changed()
	show()


func close() -> void:
	hide()


## While open, no key reaches the world (Reels shortcuts, the chat's Enter) unless a field
## is being typed in; Esc closes it.
func _input(event: InputEvent) -> void:
	if not visible or _trimmer.is_open() or not event is InputEventKey:
		return
	if event.is_action_pressed("ui_cancel"):
		close()
		get_viewport().set_input_as_handled()
	elif not KeyboardFocus.is_typing(get_viewport()):
		get_viewport().set_input_as_handled()


func choice() -> ReelsImportChoice:
	var chosen: ReelsImportChoice = ReelsImportChoice.new()
	for row: ReelsVideoPieceRow in _piece_rows:
		chosen.pieces.append(row.piece())
	chosen.voice_path = _voice_row.chosen_path()
	chosen.sound = _sound.choice()
	return chosen


## The number of the first video row with no file, or 0 when every row has one.
func _first_row_without_video() -> int:
	for index: int in _piece_rows.size():
		if _piece_rows[index].video_path().is_empty():
			return index + 1
	return 0


func _on_choice_changed() -> void:
	for row: ReelsVideoPieceRow in _piece_rows:
		_proxies.request(row.video_path())
	var row_without_video: int = _first_row_without_video()
	var has_voice: bool = not _voice_row.chosen_path().is_empty()
	_import_button.disabled = row_without_video != 0
	_preview_button.disabled = row_without_video != 0
	if row_without_video == 1:
		_status.text = NO_VIDEO_TEXT
	elif row_without_video > 1:
		_status.text = MISSING_VIDEO_TEMPLATE % row_without_video
	else:
		_status.text = READY_WITH_VOICE_TEXT if has_voice else READY_WITHOUT_VOICE_TEXT
	_complete_button.hide()
	if row_without_video != 0:
		_show_plan_text("", PLAN_COLOR)
		_planned_arguments = PackedStringArray()
		return
	var chosen: ReelsImportChoice = choice()
	_planned_arguments = chosen.plan_arguments()
	_show_plan_text(MEASURING_TEXT, ReelsUiStyle.HINT_COLOR)
	_studio.plan(chosen)


func _on_planned(plan: Dictionary) -> void:
	if not _is_current_plan():
		return
	var video_seconds: float = float(plan.get("video_seconds", 0.0))
	var narration: Variant = plan.get("narration_seconds")
	_missing_seconds = float(plan.get("missing_video_seconds", 0.0))
	if narration == null:
		_show_plan_text(VIDEO_ONLY_TEMPLATE % _seconds_text(video_seconds), PLAN_COLOR)
	elif _missing_seconds < MISSING_TOLERANCE_SECONDS:
		_show_plan_text(COVERED_TEMPLATE % [_seconds_text(video_seconds), _seconds_text(float(narration))], PLAN_COLOR)
	else:
		_show_plan_text(MISSING_TEMPLATE % [_seconds_text(video_seconds), _seconds_text(float(narration)), _seconds_text(_missing_seconds)], MISSING_COLOR)
		_complete_button.show()


func _on_plan_failed(reason: String) -> void:
	if not _is_current_plan():
		return
	_show_plan_text(PLAN_FAILED_TEMPLATE % reason, PLAN_FAILED_COLOR)


## A plan comes back for the choice asked; if the panel changed since, a newer one follows.
func _is_current_plan() -> bool:
	return visible and not _planned_arguments.is_empty() and _planned_arguments == choice().plan_arguments()


## Joins the first video again, just long enough: from 0 to the missing seconds, rounded up.
func _on_complete_pressed() -> void:
	var first_video: String = _piece_rows[0].video_path()
	var row: ReelsVideoPieceRow = _add_piece()
	var end_seconds: float = ceilf(_missing_seconds * 10.0) / 10.0
	row.fill(first_video, "0", _number_text(end_seconds))
	_on_choice_changed()


func _add_piece() -> ReelsVideoPieceRow:
	var row: ReelsVideoPieceRow = ReelsVideoPieceRow.new(_piece_rows.size() + 1)
	row.changed.connect(_on_choice_changed)
	row.trim_requested.connect(_on_trim_requested)
	row.remove_requested.connect(func(removed: ReelsVideoPieceRow) -> void:
		_remove_piece(removed)
		_on_choice_changed())
	_pieces_box.add_child(row)
	_piece_rows.append(row)
	_renumber()
	return row


func _remove_piece(row: ReelsVideoPieceRow) -> void:
	_piece_rows.erase(row)
	_pieces_box.remove_child(row)
	row.queue_free()
	_renumber()


func _renumber() -> void:
	for index: int in _piece_rows.size():
		_piece_rows[index].set_number(index + 1)


func _on_import_pressed() -> void:
	if _first_row_without_video() != 0:
		return
	var chosen: ReelsImportChoice = choice()
	close()
	import_requested.emit(chosen)


func _on_preview_pressed() -> void:
	if _first_row_without_video() != 0:
		return
	_set_buttons_enabled(false)
	_status.text = PREVIEWING_TEXT
	_studio.preview(choice())


func _on_previewed(preview_path: String) -> void:
	_set_buttons_enabled(true)
	var has_voice: bool = not _voice_row.chosen_path().is_empty()
	_status.text = READY_WITH_VOICE_TEXT if has_voice else READY_WITHOUT_VOICE_TEXT
	if not visible:
		return
	hide()
	_preview_screen.open(preview_path, _plan_label.text)


func _on_preview_failed(reason: String) -> void:
	_set_buttons_enabled(true)
	_status.text = PREVIEW_FAILED_TEMPLATE % reason


func _set_buttons_enabled(is_enabled: bool) -> void:
	_preview_button.disabled = not is_enabled
	_import_button.disabled = not is_enabled


func _on_trim_requested(row: ReelsVideoPieceRow) -> void:
	if row.video_path().is_empty():
		_status.text = NO_VIDEO_TEXT
		return
	_trimmed_row = row
	if _proxies.proxy_of(row.video_path()) == null:
		_is_trim_waiting = true
		_status.text = PREPARING_TRIM_TEXT
		_proxies.request(row.video_path())
		return
	_open_trimmer()


func _open_trimmer() -> void:
	_is_trim_waiting = false
	var proxy: ReelsClipProxies.Proxy = _proxies.proxy_of(_trimmed_row.video_path())
	_trimmer.open(_trimmed_row.video_path(), proxy, _trimmed_row.start_seconds(), _trimmed_row.end_seconds())


func _on_proxy_prepared(video_path: String) -> void:
	if _is_trim_waiting and visible and _trimmed_row != null and _trimmed_row.video_path() == video_path:
		_on_choice_changed()
		_open_trimmer()


func _on_proxy_failed(video_path: String, reason: String) -> void:
	if _is_trim_waiting and _trimmed_row != null and _trimmed_row.video_path() == video_path:
		_is_trim_waiting = false
		_status.text = PREPARE_FAILED_TEMPLATE % [video_path.get_file(), reason]


func _on_trimmed(start_seconds: float, end_seconds: float) -> void:
	if _trimmed_row == null or not _piece_rows.has(_trimmed_row):
		return
	_trimmed_row.set_piece(start_seconds, end_seconds)


func _show_plan_text(text: String, color: Color) -> void:
	_plan_label.text = text
	_plan_label.add_theme_color_override("font_color", color)


## "6,4 s", the Brazilian way.
static func _seconds_text(seconds: float) -> String:
	return _number_text(seconds) + " s"


static func _number_text(seconds: float) -> String:
	return ("%.1f" % seconds).replace(".", ",")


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
	form.add_theme_constant_override("separation", 10)
	panel.add_child(form)

	form.add_child(ReelsUiStyle.label(TITLE_TEXT, ReelsUiStyle.TEXT_COLOR, ReelsUiStyle.TITLE_FONT_SIZE))
	form.add_child(_wrapped_label(HINT_TEXT, ReelsUiStyle.HINT_COLOR))

	var pieces_scroll: ScrollContainer = ScrollContainer.new()
	pieces_scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	pieces_scroll.custom_minimum_size.y = 0.0
	form.add_child(pieces_scroll)
	_pieces_box = VBoxContainer.new()
	_pieces_box.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_pieces_box.add_theme_constant_override("separation", 10)
	# The scroll grows with the videos up to PIECES_MAX_HEIGHT, then scrolls.
	_pieces_box.resized.connect(func() -> void:
		pieces_scroll.custom_minimum_size.y = minf(_pieces_box.size.y, PIECES_MAX_HEIGHT))
	pieces_scroll.add_child(_pieces_box)

	var join_row: HBoxContainer = HBoxContainer.new()
	join_row.add_theme_constant_override("separation", 12)
	var join_button: Button = ReelsUiStyle.button(JOIN_TEXT)
	join_button.pressed.connect(func() -> void:
		_add_piece()
		_on_choice_changed())
	join_row.add_child(join_button)
	_complete_button = ReelsUiStyle.button(COMPLETE_TEXT, ReelsUiStyle.MAIN_COLOR, ReelsUiStyle.MAIN_HOVER_COLOR)
	_complete_button.tooltip_text = COMPLETE_TOOLTIP
	_complete_button.pressed.connect(_on_complete_pressed)
	_complete_button.hide()
	join_row.add_child(_complete_button)
	form.add_child(join_row)

	_voice_row = ReelsFileRow.new("Narração", "nenhuma (opcional)", AUDIO_FILTERS)
	_voice_row.changed.connect(_on_choice_changed)
	form.add_child(_voice_row)
	_plan_label = _wrapped_label("", PLAN_COLOR)
	form.add_child(_plan_label)
	form.add_child(HSeparator.new())
	_sound = ReelsSoundControls.new()
	form.add_child(_sound)

	_status = _wrapped_label("", ReelsUiStyle.HINT_COLOR)
	form.add_child(_status)

	var buttons: HBoxContainer = HBoxContainer.new()
	buttons.alignment = BoxContainer.ALIGNMENT_END
	buttons.add_theme_constant_override("separation", 12)
	var cancel_button: Button = ReelsUiStyle.button("Cancelar")
	cancel_button.pressed.connect(close)
	buttons.add_child(cancel_button)
	_preview_button = ReelsUiStyle.button("Prévia")
	_preview_button.tooltip_text = "Monta o vídeo com a narração e a música, sem legenda, para conferir"
	_preview_button.pressed.connect(_on_preview_pressed)
	buttons.add_child(_preview_button)
	_import_button = ReelsUiStyle.button("Importar e legendar", ReelsUiStyle.MAIN_COLOR, ReelsUiStyle.MAIN_HOVER_COLOR)
	_import_button.pressed.connect(_on_import_pressed)
	buttons.add_child(_import_button)
	form.add_child(buttons)


func _wrapped_label(text: String, color: Color) -> Label:
	var label: Label = ReelsUiStyle.label(text, color)
	label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	label.custom_minimum_size.x = PANEL_WIDTH
	return label
