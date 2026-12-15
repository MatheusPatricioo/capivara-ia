class_name DayCounter
extends Node

## How many whole days her world has lived, as a small "Dia 7" tag at the top of the picture,
## with a sun by day and a moon by night (from WorldSky). It shows on the screen, or inside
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
const BACKGROUND_COLOR: Color = Color(1.0, 0.96, 0.87, 0.93)
const SHADOW_COLOR: Color = Color(0.2, 0.12, 0.05, 0.3)
const TEXT_COLOR: Color = Color(0.36, 0.22, 0.12)
const FONT_SIZE: int = 22
const SCREEN_TOP_MARGIN: float = 14.0
## In the vertical picture the tag is this many times bigger, as the picture is tall.
const PICTURE_SCALE: float = 2.0
## Gap below the picture's top band, as a fraction of its height.
const PICTURE_GAP_FRACTION: float = 0.01

var _layer: CanvasLayer
var _tag: PanelContainer
var _label: Label
var _icon: SkyIcon
## Where the tag goes: the top of the screen or the top of the vertical picture.
var _top: float = SCREEN_TOP_MARGIN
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


## Draws the tag inside target_viewport (the vertical picture), centered at its top.
func draw_in(target_viewport: SubViewport) -> void:
	_move_layer_to(target_viewport)
	_place_in_picture(Vector2(target_viewport.size))


## Back to the main window, centered at its top.
func draw_on_screen() -> void:
	# Godot refuses null here: the main window is given by name.
	_move_layer_to(get_viewport())
	_place_on_screen()


func _process(_delta: float) -> void:
	var sky: WorldSky = get_tree().get_first_node_in_group(WorldSky.GROUP_NAME) as WorldSky
	if sky != null:
		_icon.set_daylight(sky.current_daylight)
	if not _is_day_set_by_script:
		var day_length: float = sky.day_length_seconds() if sky != null else float(SECONDS_PER_DAY)
		_label.text = TEMPLATE % days_lived(_started_at, _local_seconds(), day_length)
	# Centered by hand: the layer's scale and viewport change, and the text width with it.
	var area_width: float = _layer_area_width() / _layer.scale.x
	_tag.position = Vector2((area_width - _tag.size.x) / 2.0, _top)


## Like CapybaraSpeechBalloon: a layer changes viewport out of the tree, or Godot 4.7
## disconnects a signal twice on the second change.
func _move_layer_to(target_viewport: Viewport) -> void:
	remove_child(_layer)
	_layer.custom_viewport = target_viewport
	add_child(_layer)


func _place_on_screen() -> void:
	_layer.scale = Vector2.ONE
	_top = SCREEN_TOP_MARGIN


## Just below the overlay's top band, which the app's own buttons cover.
func _place_in_picture(picture_size: Vector2) -> void:
	_layer.scale = Vector2.ONE * PICTURE_SCALE
	_top = picture_size.y * (ReelsOverlay.TOP_BAND_FRACTION + PICTURE_GAP_FRACTION) / PICTURE_SCALE


func _layer_area_width() -> float:
	var target: Viewport = _layer.custom_viewport as Viewport
	if target == null:
		target = get_viewport()
	return target.get_visible_rect().size.x


func _build() -> void:
	_layer = CanvasLayer.new()
	_layer.layer = LAYER
	add_child(_layer)
	_tag = PanelContainer.new()
	_tag.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_tag.add_theme_stylebox_override("panel", _tag_style())
	_layer.add_child(_tag)
	var row: HBoxContainer = HBoxContainer.new()
	row.add_theme_constant_override("separation", 8)
	_tag.add_child(row)
	_icon = SkyIcon.new()
	row.add_child(_icon)
	_label = Label.new()
	_label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	_label.add_theme_font_override("font", FONT)
	_label.add_theme_font_size_override("font_size", FONT_SIZE)
	_label.add_theme_color_override("font_color", TEXT_COLOR)
	row.add_child(_label)


static func _tag_style() -> StyleBoxFlat:
	var style: StyleBoxFlat = StyleBoxFlat.new()
	style.bg_color = BACKGROUND_COLOR
	style.set_corner_radius_all(20)
	style.shadow_color = SHADOW_COLOR
	style.shadow_size = 6
	style.shadow_offset = Vector2(0, 2)
	style.content_margin_left = 12.0
	style.content_margin_right = 18.0
	style.content_margin_top = 3.0
	style.content_margin_bottom = 4.0
	return style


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


## A sun with short rays by day, a crescent moon by night, drawn from circles.
class SkyIcon:
	extends Control

	const SUN_COLOR: Color = Color(1.0, 0.72, 0.18)
	const MOON_COLOR: Color = Color(0.45, 0.52, 0.78)
	const ICON_SIZE: float = 24.0
	const RAY_COUNT: int = 8

	var _is_day: bool = true

	func _init() -> void:
		custom_minimum_size = Vector2.ONE * ICON_SIZE
		mouse_filter = Control.MOUSE_FILTER_IGNORE

	## Redraws only when day turns to night or back.
	func set_daylight(daylight: float) -> void:
		var is_day: bool = daylight >= 0.5
		if is_day != _is_day:
			_is_day = is_day
			queue_redraw()

	func _draw() -> void:
		var center: Vector2 = size / 2.0
		var radius: float = ICON_SIZE * 0.22
		if _is_day:
			draw_circle(center, radius, SUN_COLOR)
			for ray_index: int in RAY_COUNT:
				var direction: Vector2 = Vector2.RIGHT.rotated(TAU * ray_index / RAY_COUNT)
				draw_line(center + direction * radius * 1.45, center + direction * radius * 2.0, SUN_COLOR, 2.0, true)
			return
		# The crescent: the moon with a circle of the tag's color over its right side.
		draw_circle(center, radius * 1.5, MOON_COLOR)
		draw_circle(center + Vector2(radius * 0.8, -radius * 0.5), radius * 1.3, BACKGROUND_COLOR)
