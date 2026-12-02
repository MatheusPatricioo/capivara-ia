class_name ReelsTrimmer
extends CanvasLayer

## Cuts one video to the piece wanted, by dragging, as in a phone's video editor: the
## video plays on top (a click pauses it) and, under it, the strip of its frames with two
## handles. Dragging a handle shows that frame; the video loops over what stays. "Pronto"
## gives back where the piece starts and ends.

signal trimmed(start_seconds: float, end_seconds: float)

## Above the import panel (6), which stays open behind it.
const LAYER: int = 7
const TITLE_TEMPLATE: String = "Cortar · %s"
const HINT_TEXT: String = "Arraste as alças da tira para escolher o pedaço. Clique na tira para ir a um ponto e no vídeo para pausar."
const PIECE_TEMPLATE: String = "%s – %s · fica %s"
const VIDEO_MAX_SIZE: float = 560.0
const RULER_WIDTH: float = 760.0
const FILMSTRIP_HEIGHT: float = 64.0
## Room for the panel's padding, the texts, the strip and the buttons.
const SCREEN_MARGIN: float = 330.0
## A joined piece may be short: just the seconds a narration was missing.
const MIN_PIECE_SECONDS: float = 0.5

var _video: PausableVideo
var _ruler: TrimRuler
var _title: Label
var _piece_label: Label


func _ready() -> void:
	layer = LAYER
	_build()
	hide()


func is_open() -> bool:
	return visible


## end_seconds < 0 is the end of the video.
func open(video_path: String, proxy: ReelsClipProxies.Proxy, start_seconds: float, end_seconds: float) -> void:
	_title.text = TITLE_TEMPLATE % video_path.get_file()
	var stream: VideoStreamTheora = VideoStreamTheora.new()
	stream.file = proxy.proxy_path
	_video.stream = stream
	_fit_video(9.0 / 16.0)
	var filmstrip: Texture2D = _load_filmstrip(proxy.filmstrip_path)
	_ruler.use_filmstrip(filmstrip, FILMSTRIP_HEIGHT, MIN_PIECE_SECONDS)
	_ruler.reset(proxy.seconds)
	var end: float = proxy.seconds if end_seconds < 0.0 else minf(end_seconds, proxy.seconds)
	_ruler.set_cuts(maxf(start_seconds, 0.0), proxy.seconds - end)
	_video.play_from_start()
	_video.stream_position = _ruler.start_seconds
	_show_piece()
	show()
	# The video's own shape is known once its first frame is decoded.
	await get_tree().process_frame
	var frame: Texture2D = _video.get_video_texture()
	if frame != null and frame.get_height() > 0:
		_fit_video(float(frame.get_width()) / frame.get_height())


func close() -> void:
	# Stopped before it lets go of its file: dropping a stream that is playing crashes Godot.
	_video.stop()
	_video.stream = null
	hide()


## While open, no key reaches what is behind; Esc cancels.
func _input(event: InputEvent) -> void:
	if not visible or not event is InputEventKey:
		return
	if event.is_action_pressed("ui_cancel"):
		close()
	get_viewport().set_input_as_handled()


## The video loops over the piece that stays.
func _process(_delta: float) -> void:
	if not visible or not _video.is_playing():
		return
	var position: float = _video.stream_position
	_ruler.playhead_seconds = position
	if position >= _ruler.end_seconds or position < _ruler.start_seconds - 0.05:
		_video.stream_position = _ruler.start_seconds


func _on_handle_moved(seconds: float) -> void:
	_video.stream_position = seconds
	_show_piece()


func _on_done_pressed() -> void:
	var start_seconds: float = _ruler.start_seconds
	var end_seconds: float = _ruler.end_seconds
	close()
	trimmed.emit(start_seconds, end_seconds)


func _show_piece() -> void:
	var kept: float = _ruler.end_seconds - _ruler.start_seconds
	_piece_label.text = PIECE_TEMPLATE % [_clock_text(_ruler.start_seconds), _clock_text(_ruler.end_seconds), _seconds_text(kept)]


## "0:07,4".
static func _clock_text(seconds: float) -> String:
	var minutes: int = int(seconds / 60.0)
	var rest: float = seconds - minutes * 60.0
	return ("%d:%04.1f" % [minutes, rest]).replace(".", ",")


static func _seconds_text(seconds: float) -> String:
	return ("%.1f s" % seconds).replace(".", ",")


static func _load_filmstrip(filmstrip_path: String) -> Texture2D:
	var image: Image = Image.load_from_file(filmstrip_path)
	return ImageTexture.create_from_image(image) if image != null else null


## The video in its own shape (a phone video lies down or stands up), as large as fits:
## never taller than the window leaves, never wider than the strip.
func _fit_video(aspect: float) -> void:
	var height: float = minf(VIDEO_MAX_SIZE, get_viewport().get_visible_rect().size.y - SCREEN_MARGIN)
	var width: float = minf(height * aspect, RULER_WIDTH)
	_video.custom_minimum_size = Vector2(width, width / aspect)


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

	var column: VBoxContainer = VBoxContainer.new()
	column.add_theme_constant_override("separation", 10)
	panel.add_child(column)

	_title = ReelsUiStyle.label("", ReelsUiStyle.TEXT_COLOR, ReelsUiStyle.TITLE_FONT_SIZE)
	column.add_child(_title)
	var hint: Label = ReelsUiStyle.label(HINT_TEXT, ReelsUiStyle.HINT_COLOR)
	hint.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	hint.custom_minimum_size.x = RULER_WIDTH
	column.add_child(hint)

	_video = PausableVideo.new()
	_video.expand = true
	_video.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
	_video.finished.connect(func() -> void:
		_video.play()
		_video.stream_position = _ruler.start_seconds)
	column.add_child(_video)

	_ruler = TrimRuler.new()
	_ruler.custom_minimum_size.x = RULER_WIDTH
	_ruler.handle_moved.connect(_on_handle_moved)
	column.add_child(_ruler)

	_piece_label = ReelsUiStyle.label("", ReelsUiStyle.TEXT_COLOR)
	_piece_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	column.add_child(_piece_label)

	var buttons: HBoxContainer = HBoxContainer.new()
	buttons.alignment = BoxContainer.ALIGNMENT_END
	buttons.add_theme_constant_override("separation", 12)
	var cancel_button: Button = ReelsUiStyle.button("Cancelar")
	cancel_button.pressed.connect(close)
	buttons.add_child(cancel_button)
	var done_button: Button = ReelsUiStyle.button("Pronto", ReelsUiStyle.MAIN_COLOR, ReelsUiStyle.MAIN_HOVER_COLOR)
	done_button.pressed.connect(_on_done_pressed)
	buttons.add_child(done_button)
	column.add_child(buttons)
