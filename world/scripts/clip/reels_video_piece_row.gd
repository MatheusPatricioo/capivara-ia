class_name ReelsVideoPieceRow
extends HBoxContainer

## One video of an import and the piece of it that goes into the take, in one row: the
## file ("Escolher…"), "✂ Cortar" (the trimmer, by dragging), then "De" and "Até" in
## seconds (empty is from the start / to the end) and, for the videos joined after the
## first, "Tirar" to take the row out.

## The video, the piece or the order changed: the import should be measured again.
signal changed
signal remove_requested(row: ReelsVideoPieceRow)
signal trim_requested(row: ReelsVideoPieceRow)

const VIDEO_FILTERS: PackedStringArray = ["*.mp4, *.mov, *.m4v, *.mkv, *.webm, *.avi ; Vídeos"]
const TITLE_TEMPLATE: String = "Vídeo %d"
const SECONDS_FIELD_WIDTH: float = 72.0
const START_PLACEHOLDER: String = "início"
const END_PLACEHOLDER: String = "fim"
const PIECE_TOOLTIP: String = "Em segundos (12 ou 12,5). Vazio: desde o começo / até o fim do vídeo."
const REMOVE_TEXT: String = "Tirar"
const TRIM_TEXT: String = "✂ Cortar"

var _file_row: ReelsFileRow
var _start_field: LineEdit
var _end_field: LineEdit
var _remove_button: Button
var _trim_button: Button
## What the fields held when last reported, so leaving a field unchanged reports nothing.
var _reported_piece: String = ""


func _init(number: int) -> void:
	add_theme_constant_override("separation", 8)
	_file_row = ReelsFileRow.new(TITLE_TEMPLATE % number, "nenhum", VIDEO_FILTERS)
	_file_row.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_file_row.changed.connect(changed.emit)
	add_child(_file_row)
	_trim_button = ReelsUiStyle.button(TRIM_TEXT, ReelsUiStyle.MAIN_COLOR, ReelsUiStyle.MAIN_HOVER_COLOR)
	_trim_button.tooltip_text = "Escolhe o pedaço do vídeo arrastando, vendo os quadros"
	_trim_button.pressed.connect(func() -> void: trim_requested.emit(self))
	add_child(_trim_button)
	add_child(ReelsUiStyle.label("De", ReelsUiStyle.HINT_COLOR))
	_start_field = _seconds_field(START_PLACEHOLDER)
	add_child(_start_field)
	add_child(ReelsUiStyle.label("Até", ReelsUiStyle.HINT_COLOR))
	_end_field = _seconds_field(END_PLACEHOLDER)
	add_child(_end_field)
	_remove_button = ReelsUiStyle.button(REMOVE_TEXT)
	_remove_button.pressed.connect(func() -> void: remove_requested.emit(self))
	add_child(_remove_button)


func set_number(number: int) -> void:
	_file_row.set_title(TITLE_TEMPLATE % number)
	# The first video is the take's base: it can be swapped, not taken out. Hidden, it
	# still keeps its room, so the fields line up in every row.
	_remove_button.modulate.a = 1.0 if number > 1 else 0.0
	_remove_button.disabled = number == 1
	_remove_button.mouse_filter = Control.MOUSE_FILTER_STOP if number > 1 else Control.MOUSE_FILTER_IGNORE


## Fills the row without the windows: a video joined by "Completar com vídeo".
func fill(video_path: String, start_text: String, end_text: String) -> void:
	_file_row.set_chosen_path(video_path)
	_start_field.text = start_text
	_end_field.text = end_text
	_reported_piece = _piece_text()


func video_path() -> String:
	return _file_row.chosen_path()


## Where the piece starts, in seconds: 0 when "De" is empty or not a number.
func start_seconds() -> float:
	return maxf(_seconds_in(_start_field), 0.0)


## Where the piece ends, in seconds: -1 (the video's end) when "Até" is empty.
func end_seconds() -> float:
	return _seconds_in(_end_field)


## The piece chosen in the trimmer, written in the fields ("12,5").
func set_piece(start: float, end: float) -> void:
	fill(video_path(), _number_text(start), _number_text(end))
	changed.emit()


static func _seconds_in(field: LineEdit) -> float:
	var text: String = field.text.strip_edges().replace(",", ".")
	return text.to_float() if text.is_valid_float() else -1.0


static func _number_text(seconds: float) -> String:
	return ("%.1f" % seconds).replace(".", ",").trim_suffix(",0")


func piece() -> ReelsImportChoice.Piece:
	var chosen: ReelsImportChoice.Piece = ReelsImportChoice.Piece.new()
	chosen.video_path = video_path()
	chosen.start_text = _start_field.text
	chosen.end_text = _end_field.text
	return chosen


func _seconds_field(placeholder: String) -> LineEdit:
	var field: LineEdit = LineEdit.new()
	field.custom_minimum_size.x = SECONDS_FIELD_WIDTH
	field.placeholder_text = placeholder
	field.tooltip_text = PIECE_TOOLTIP
	field.add_theme_font_size_override("font_size", ReelsUiStyle.FONT_SIZE)
	field.text_submitted.connect(func(_text: String) -> void: _report_piece())
	field.focus_exited.connect(_report_piece)
	return field


## Reported when a field is left or Enter is pressed, not at each key: each report
## measures the files again.
func _report_piece() -> void:
	var piece_text: String = _piece_text()
	if piece_text == _reported_piece:
		return
	_reported_piece = piece_text
	changed.emit()


func _piece_text() -> String:
	return "%s-%s" % [_start_field.text.strip_edges(), _end_field.text.strip_edges()]
