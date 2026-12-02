class_name TrimRuler
extends Control

## A ruler under the review video to choose what stays: drag the left handle to cut the
## start, the right one to cut the end. A small mark every second and a number only every
## few seconds, as many as fit without touching; the line shows where the video is playing. At least MIN_KEPT_SECONDS always stay (Instagram refuses shorter Reels).

## A handle moved: the video should show this second.
signal handle_moved(seconds: float)

const MIN_KEPT_SECONDS: float = 3.0
const HEIGHT: float = 44.0
const BAR_TOP: float = 6.0
const BAR_HEIGHT: float = 22.0
const HANDLE_WIDTH: float = 10.0
## How close, in pixels, a press must be to take a handle.
const GRAB_DISTANCE: float = 24.0
const TICK_FONT_SIZE: int = 11
## The numbered marks: the smallest step whose numbers keep this much room between them.
const LABEL_STEPS_SECONDS: Array[int] = [1, 2, 5, 10, 15, 30, 60]
const MIN_LABEL_SPACING: float = 30.0
const SMALL_TICK_HEIGHT: float = 3.0
const LABELED_TICK_HEIGHT: float = 6.0
const BAR_COLOR: Color = Color(1.0, 1.0, 1.0, 0.12)
const KEPT_COLOR: Color = Color(0.16, 0.5, 0.27, 0.75)
const HANDLE_COLOR: Color = Color(0.98, 0.95, 0.88)
const TICK_COLOR: Color = Color(0.98, 0.95, 0.88, 0.55)
const PLAYHEAD_COLOR: Color = Color(1.0, 0.82, 0.2)

enum Handle { NONE, START, END }

var duration: float = 0.0
## The first and the last second kept.
var start_seconds: float = 0.0
var end_seconds: float = 0.0
## Where the video is, drawn as a line.
var playhead_seconds: float = 0.0:
	set(value):
		playhead_seconds = value
		queue_redraw()

var _dragged: Handle = Handle.NONE


func _init() -> void:
	custom_minimum_size.y = HEIGHT
	mouse_filter = Control.MOUSE_FILTER_STOP


## A new video: nothing cut.
func reset(video_seconds: float) -> void:
	duration = maxf(video_seconds, 0.0)
	start_seconds = 0.0
	end_seconds = duration
	queue_redraw()


## Puts back cuts chosen before (the video was made again with the same length), keeping
## at least MIN_KEPT_SECONDS.
func set_cuts(start_cut_seconds: float, end_cut_seconds: float) -> void:
	start_seconds = clampf(start_cut_seconds, 0.0, maxf(duration - MIN_KEPT_SECONDS, 0.0))
	end_seconds = clampf(duration - end_cut_seconds, minf(start_seconds + MIN_KEPT_SECONDS, duration), duration)
	queue_redraw()


func start_cut() -> float:
	return start_seconds


func end_cut() -> float:
	return maxf(duration - end_seconds, 0.0)


func _gui_input(event: InputEvent) -> void:
	if duration <= 0.0:
		return
	var mouse_button: InputEventMouseButton = event as InputEventMouseButton
	if mouse_button != null and mouse_button.button_index == MOUSE_BUTTON_LEFT:
		_dragged = _handle_near(mouse_button.position.x) if mouse_button.pressed else Handle.NONE
		accept_event()
	elif event is InputEventMouseMotion and _dragged != Handle.NONE:
		_move_dragged_to((event as InputEventMouseMotion).position.x)
		accept_event()


func _handle_near(x: float) -> Handle:
	var to_start: float = absf(x - _x_of(start_seconds))
	var to_end: float = absf(x - _x_of(end_seconds))
	if minf(to_start, to_end) > GRAB_DISTANCE:
		return Handle.NONE
	return Handle.START if to_start <= to_end else Handle.END


func _move_dragged_to(x: float) -> void:
	var seconds: float = _seconds_at(x)
	if _dragged == Handle.START:
		start_seconds = clampf(seconds, 0.0, end_seconds - MIN_KEPT_SECONDS)
		handle_moved.emit(start_seconds)
	else:
		end_seconds = clampf(seconds, start_seconds + MIN_KEPT_SECONDS, duration)
		handle_moved.emit(end_seconds)
	queue_redraw()


func _draw() -> void:
	draw_rect(Rect2(0.0, BAR_TOP, size.x, BAR_HEIGHT), BAR_COLOR)
	if duration <= 0.0:
		return
	var kept_left: float = _x_of(start_seconds)
	draw_rect(Rect2(kept_left, BAR_TOP, _x_of(end_seconds) - kept_left, BAR_HEIGHT), KEPT_COLOR)
	_draw_ticks()
	for seconds: float in [start_seconds, end_seconds]:
		var handle_left: float = clampf(_x_of(seconds) - HANDLE_WIDTH / 2.0, 0.0, size.x - HANDLE_WIDTH)
		draw_rect(Rect2(handle_left, BAR_TOP - 3.0, HANDLE_WIDTH, BAR_HEIGHT + 6.0), HANDLE_COLOR)
	var playhead_x: float = _x_of(playhead_seconds)
	draw_line(Vector2(playhead_x, BAR_TOP - 4.0), Vector2(playhead_x, BAR_TOP + BAR_HEIGHT + 4.0), PLAYHEAD_COLOR, 2.0)


func _draw_ticks() -> void:
	var font: Font = get_theme_default_font()
	var label_step: int = _label_step()
	for second: int in range(0, int(duration) + 1):
		var x: float = _x_of(second)
		var is_labeled: bool = second % label_step == 0
		var tick_height: float = LABELED_TICK_HEIGHT if is_labeled else SMALL_TICK_HEIGHT
		draw_line(Vector2(x, BAR_TOP + BAR_HEIGHT), Vector2(x, BAR_TOP + BAR_HEIGHT + tick_height), TICK_COLOR)
		if not is_labeled:
			continue
		var label: String = str(second)
		var label_width: float = font.get_string_size(label, HORIZONTAL_ALIGNMENT_LEFT, -1, TICK_FONT_SIZE).x
		var label_x: float = clampf(x - label_width / 2.0, 0.0, size.x - label_width)
		draw_string(font, Vector2(label_x, HEIGHT - 2.0), label, HORIZONTAL_ALIGNMENT_LEFT, -1, TICK_FONT_SIZE, TICK_COLOR)


## 1, 2, 5, 10... seconds between numbers: the first that leaves them room.
func _label_step() -> int:
	var pixels_per_second: float = size.x / maxf(duration, 1.0)
	for step: int in LABEL_STEPS_SECONDS:
		if step * pixels_per_second >= MIN_LABEL_SPACING:
			return step
	return LABEL_STEPS_SECONDS[-1]


func _x_of(seconds: float) -> float:
	return 0.0 if duration <= 0.0 else seconds / duration * size.x


func _seconds_at(x: float) -> float:
	return clampf(x / maxf(size.x, 1.0), 0.0, 1.0) * duration
