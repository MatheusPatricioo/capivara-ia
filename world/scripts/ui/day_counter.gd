class_name DayCounter
extends Node

## How many whole days her world has lived, as a plain, small "Dia 7" in the top left
## corner, out of the way of the middle of the picture. It shows on the screen, or inside
## the vertical picture while it is drawn there (draw_in), and so also in clips.
## Day 1 is the day the world first ran on this computer. A day is one whole turn of her
## sky, as long as WorldSky says (24 real hours, or less with the brain's fast clock): the
## number goes up at her midnight, when a day and a night are over. A take's script can
## show another day ("dia: 7"), and then the number stays as it said.

const GROUP_NAME: StringName = &"day_counter"
const SAVE_PATH: String = "user://day_counter.cfg"
const SECONDS_PER_DAY: int = 86400
const TEMPLATE: String = "Dia %d"
const FONT: FontFile = preload("res://assets/fonts/Nunito-Black.ttf")
## Above the 3D world, below the brain banner and the chat.
const LAYER: int = 2
## White with a soft dark edge: readable on the sky and on the grass, without a box.
const TEXT_COLOR: Color = Color(1.0, 1.0, 1.0, 0.85)
const OUTLINE_COLOR: Color = Color(0.0, 0.0, 0.0, 0.35)
const OUTLINE_SIZE: int = 4
const FONT_SIZE: int = 16
const SCREEN_MARGIN: float = 14.0
## In the vertical picture the text is this many times bigger, as the picture is tall.
const PICTURE_SCALE: float = 2.0
## Gap below the picture's top band, as a fraction of its height.
const PICTURE_GAP_FRACTION: float = 0.01

var _layer: CanvasLayer
var _label: Label
var _is_day_set_by_script: bool = false
## Local seconds of the moment the world first ran, from SAVE_PATH.
var _started_at: float = 0.0


func _ready() -> void:
	add_to_group(GROUP_NAME)
	_build()
	_started_at = _load_start()
	if ClipMode.is_on():
		_place_in_picture(get_viewport().get_visible_rect().size)
	else:
		_place_on_screen()


func show_day(day: int) -> void:
	_is_day_set_by_script = true
	_label.text = TEMPLATE % day


## Draws the text inside target_viewport (the vertical picture), in its top left corner.
func draw_in(target_viewport: SubViewport) -> void:
	_move_layer_to(target_viewport)
	_place_in_picture(Vector2(target_viewport.size))


## Back to the main window, in its top left corner.
func draw_on_screen() -> void:
	# Godot refuses null here: the main window is given by name.
	_move_layer_to(get_viewport())
	_place_on_screen()


func _process(_delta: float) -> void:
	if _is_day_set_by_script:
		return
	var sky: WorldSky = get_tree().get_first_node_in_group(WorldSky.GROUP_NAME) as WorldSky
	var day_length: float = sky.day_length_seconds() if sky != null else float(SECONDS_PER_DAY)
	_label.text = TEMPLATE % days_lived(_started_at, _local_seconds(), day_length)


## Like CapybaraSpeechBalloon: a layer changes viewport out of the tree, or Godot 4.7
## disconnects a signal twice on the second change.
func _move_layer_to(target_viewport: Viewport) -> void:
	remove_child(_layer)
	_layer.custom_viewport = target_viewport
	add_child(_layer)


func _place_on_screen() -> void:
	_layer.scale = Vector2.ONE
	_label.position = Vector2.ONE * SCREEN_MARGIN


## In the corner just below the overlay's top band, which the app's own buttons cover,
## inside its side margin.
func _place_in_picture(picture_size: Vector2) -> void:
	_layer.scale = Vector2.ONE * PICTURE_SCALE
	_label.position = Vector2(
		picture_size.x * ReelsOverlay.SIDE_MARGIN_FRACTION,
		picture_size.y * (ReelsOverlay.TOP_BAND_FRACTION + PICTURE_GAP_FRACTION)
	) / PICTURE_SCALE


func _build() -> void:
	_layer = CanvasLayer.new()
	_layer.layer = LAYER
	add_child(_layer)
	_label = Label.new()
	_label.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_label.add_theme_font_override("font", FONT)
	_label.add_theme_font_size_override("font_size", FONT_SIZE)
	_label.add_theme_color_override("font_color", TEXT_COLOR)
	_label.add_theme_color_override("font_outline_color", OUTLINE_COLOR)
	_label.add_theme_constant_override("outline_size", OUTLINE_SIZE)
	_layer.add_child(_label)


## Her midnights passed from started_at to now, plus 1 for the day she started on. Her
## days start at local midnight and follow each other, as in the brain's clock.
static func days_lived(started_at: float, now: float, day_length: float) -> int:
	return int(floorf(now / day_length) - floorf(started_at / day_length)) + 1


## The moment the world first ran, saved the first time. An older save kept only the day
## (first_day): its local midnight stands for the moment.
func _load_start() -> float:
	var config: ConfigFile = ConfigFile.new()
	config.load(SAVE_PATH)
	if config.has_section_key("days", "started_at"):
		return float(config.get_value("days", "started_at"))
	var started_at: float = _local_seconds()
	if config.has_section_key("days", "first_day"):
		started_at = float(config.get_value("days", "first_day")) * SECONDS_PER_DAY
	config.set_value("days", "started_at", started_at)
	config.save(SAVE_PATH)
	return started_at


## Seconds since 1970 on the local clock, so a local midnight is a whole number of days.
static func _local_seconds() -> float:
	return Time.get_unix_time_from_system() + Time.get_time_zone_from_system()["bias"] * 60.0
