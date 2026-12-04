class_name ReelsPaperCut
extends CanvasLayer

## A cut to a sheet of her writing paper in the vertical picture: the paper of the writing
## desk (PaperStyle), with the date on top and the words appearing little by little, over
## the time it takes to read them. Only a picture: nothing is written to her diary.
##
## Lives inside the Reels SubViewport, like ReelsScreenCut, so a recording takes it.

const LAYER_ABOVE_BALLOON: int = 50
## The desk under the paper, a darker shade of the paper's border.
const DESK_COLOR: Color = Color(0.36, 0.25, 0.15)
const PAPER_MARGIN: int = 90
const PAPER_PADDING: float = 70.0
## The writing desk's sizes are made for a monitor; the 1080x1920 picture needs bigger ones.
const TITLE_FONT_SIZE: int = 54
const TEXT_FONT_SIZE: int = 50
const TITLE_GAP: int = 40
## Reading time per character, like her speech balloon.
const SECONDS_PER_CHARACTER: float = 0.06
const MIN_READING_SECONDS: float = 3.0
const MAX_READING_SECONDS: float = 30.0
## The whole text stays still for a moment after its last word appears.
const HOLD_SECONDS: float = 1.0

var _title: Label
var _text: RichTextLabel
var _reveal_tween: Tween


func _ready() -> void:
	layer = LAYER_ABOVE_BALLOON
	visible = false
	var desk: ColorRect = ColorRect.new()
	desk.color = DESK_COLOR
	desk.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	desk.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(desk)
	var paper: PanelContainer = PanelContainer.new()
	paper.add_theme_stylebox_override("panel", PaperStyle.panel(PaperStyle.PAPER_COLOR, 4, PAPER_PADDING))
	paper.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT, Control.PRESET_MODE_MINSIZE, PAPER_MARGIN)
	paper.mouse_filter = Control.MOUSE_FILTER_IGNORE
	desk.add_child(paper)
	var column: VBoxContainer = VBoxContainer.new()
	column.add_theme_constant_override("separation", TITLE_GAP)
	paper.add_child(column)
	_title = Label.new()
	_title.add_theme_font_size_override("font_size", TITLE_FONT_SIZE)
	_title.add_theme_color_override("font_color", PaperStyle.INK_COLOR)
	column.add_child(_title)
	_text = PaperStyle.page_text()
	_text.selection_enabled = false
	_text.scroll_active = false
	_text.add_theme_font_size_override("normal_font_size", TEXT_FONT_SIZE)
	column.add_child(_text)


## Cuts to the paper and writes the words little by little. Returns how many seconds the
## paper should stay: the reading time plus a short hold.
func show_note(words: String) -> float:
	var reading_seconds: float = clampf(words.length() * SECONDS_PER_CHARACTER, MIN_READING_SECONDS, MAX_READING_SECONDS)
	_title.text = ReadableDates.full_day(Time.get_date_string_from_system())
	_text.text = words
	_text.visible_ratio = 0.0
	visible = true
	if _reveal_tween != null:
		_reveal_tween.kill()
	_reveal_tween = create_tween()
	_reveal_tween.tween_property(_text, "visible_ratio", 1.0, reading_seconds)
	return reading_seconds + HOLD_SECONDS


## Back to her.
func cut_back() -> void:
	visible = false
	if _reveal_tween != null:
		_reveal_tween.kill()
