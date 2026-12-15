class_name DayCounter
extends Node

## How many days her world has lived, as a small "DIA 7" tag: in the bottom left corner of
## the screen, or in the top left corner of the vertical picture while it is drawn there
## (draw_in), and so also in clips. Day 1 is the first day the world ran on this computer;
## a take's script can show another day ("dia: 7").

const GROUP_NAME: StringName = &"day_counter"
const SAVE_PATH: String = "user://day_counter.cfg"
const SECONDS_PER_DAY: int = 86400
const WORD: String = "DIA"
## Above the 3D world, below the brain banner and the chat.
const LAYER: int = 2
const BACKGROUND_COLOR: Color = Color(0.12, 0.09, 0.07, 0.78)
const BORDER_COLOR: Color = Color(0.98, 0.95, 0.88, 0.25)
const WORD_COLOR: Color = Color(0.98, 0.95, 0.88, 0.7)
const NUMBER_COLOR: Color = Color(0.98, 0.95, 0.88)
const WORD_FONT_SIZE: int = 13
const NUMBER_FONT_SIZE: int = 24
const SCREEN_MARGIN: int = 16
## In the vertical picture the tag is this many times bigger, as the picture is tall.
const PICTURE_SCALE: float = 2.0
## Gap below the picture's top band, as a fraction of its height.
const PICTURE_GAP_FRACTION: float = 0.01

var _layer: CanvasLayer
var _tag: PanelContainer
var _number: Label


func _ready() -> void:
	add_to_group(GROUP_NAME)
	_build()
	# shortcut: counted once at start, so a world left running past midnight shows the
	# day it started on until it restarts.
	show_day(_days_lived())
	if ClipMode.is_on():
		_place_in_picture(get_viewport().get_visible_rect().size)
	else:
		_place_on_screen()


func show_day(day: int) -> void:
	_number.text = str(day)


## Draws the tag inside target_viewport (the vertical picture), in its top left corner.
func draw_in(target_viewport: SubViewport) -> void:
	_move_layer_to(target_viewport)
	_place_in_picture(Vector2(target_viewport.size))


## Back to the main window, in its bottom left corner.
func draw_on_screen() -> void:
	# Godot refuses null here: the main window is given by name.
	_move_layer_to(get_viewport())
	_place_on_screen()


## Like CapybaraSpeechBalloon: a layer changes viewport out of the tree, or Godot 4.7
## disconnects a signal twice on the second change.
func _move_layer_to(target_viewport: Viewport) -> void:
	remove_child(_layer)
	_layer.custom_viewport = target_viewport
	add_child(_layer)


func _place_on_screen() -> void:
	_layer.scale = Vector2.ONE
	_tag.set_anchors_and_offsets_preset(Control.PRESET_BOTTOM_LEFT, Control.PRESET_MODE_MINSIZE, SCREEN_MARGIN)


## Inside the area the overlay's top band and side margins leave clear.
func _place_in_picture(picture_size: Vector2) -> void:
	_layer.scale = Vector2.ONE * PICTURE_SCALE
	_tag.set_anchors_and_offsets_preset(Control.PRESET_TOP_LEFT)
	_tag.position = Vector2(
		picture_size.x * ReelsOverlay.SIDE_MARGIN_FRACTION,
		picture_size.y * (ReelsOverlay.TOP_BAND_FRACTION + PICTURE_GAP_FRACTION)
	) / PICTURE_SCALE


func _build() -> void:
	_layer = CanvasLayer.new()
	_layer.layer = LAYER
	add_child(_layer)
	_tag = PanelContainer.new()
	_tag.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_tag.add_theme_stylebox_override("panel", _tag_style())
	_layer.add_child(_tag)
	var row: HBoxContainer = HBoxContainer.new()
	row.add_theme_constant_override("separation", 6)
	_tag.add_child(row)
	var word: Label = _label(WORD, WORD_FONT_SIZE, WORD_COLOR)
	row.add_child(word)
	_number = _label("", NUMBER_FONT_SIZE, NUMBER_COLOR)
	row.add_child(_number)


static func _label(text: String, font_size: int, color: Color) -> Label:
	var label: Label = Label.new()
	label.text = text
	label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	label.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	label.add_theme_font_size_override("font_size", font_size)
	label.add_theme_color_override("font_color", color)
	return label


static func _tag_style() -> StyleBoxFlat:
	var style: StyleBoxFlat = StyleBoxFlat.new()
	style.bg_color = BACKGROUND_COLOR
	style.border_color = BORDER_COLOR
	style.set_border_width_all(1)
	style.set_corner_radius_all(14)
	style.content_margin_left = 14.0
	style.content_margin_right = 16.0
	style.content_margin_top = 4.0
	style.content_margin_bottom = 6.0
	return style


## Days since the first day saved in SAVE_PATH, counting that day as 1.
func _days_lived() -> int:
	var today: int = _local_day_number()
	var config: ConfigFile = ConfigFile.new()
	config.load(SAVE_PATH)
	if not config.has_section_key("days", "first_day"):
		config.set_value("days", "first_day", today)
		config.save(SAVE_PATH)
	return today - int(config.get_value("days", "first_day")) + 1


## The local date as a whole number of days, so a new day starts at local midnight.
static func _local_day_number() -> int:
	var local_date: Dictionary = Time.get_date_dict_from_system()
	return int(Time.get_unix_time_from_datetime_dict(local_date) / SECONDS_PER_DAY)
