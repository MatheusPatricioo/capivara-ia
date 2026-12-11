class_name ReelsTimeline
extends Control

## The Reels editor's timeline, as in a phone or desktop video editor: a ruler and three
## tracks on one clock. Videos are blocks showing their frames, one after the other;
## dragging a block's edge cuts it, and dragging its middle moves it to another place on its
## track (a line shows where it will go; the others close up behind it). The narration's recordings are blocks too, one after the
## other, showing their waveforms and cut the same way; the music shows its waveform;
## the music block's edges cut the song as a video's do, and dragging its middle slides
## the song under it (which part of it plays, the chorus say). Where
## the narration goes on with no video, the track is striped and says how much is
## missing. A click or a drag on the ruler (or on empty space) moves the cursor.
##
## With only_music on (the review screen), it shows just the ruler and the music track: the
## take is already made, and only the piece of its song is chosen there.

## The project was edited (a cut, the music slid): measure and save it again.
signal changed
## The cursor moved, by hand or while cutting: the preview should show this second.
signal playhead_moved(seconds: float)
signal clip_selected(track: ReelsTimelineProject.Track, index: int)

const LABEL_WIDTH: float = 100.0
const RULER_HEIGHT: float = 24.0
const VIDEO_TRACK_HEIGHT: float = 64.0
const SOUND_TRACK_HEIGHT: float = 44.0
const TRACK_GAP: float = 8.0
## How close to a block's edge a press grabs the edge instead of the block.
const EDGE_GRAB: float = 10.0
## Pixels a press on a block's middle must travel before it moves the block: less is a
## click (it selects the block and puts the cursor there).
const MOVE_THRESHOLD: float = 6.0
## Never zoomed in further than this many seconds across, so a short take is not huge.
const MIN_SECONDS_SHOWN: float = 10.0
## Room after the take's end, so its last edge can be grabbed.
const END_ROOM: float = 24.0
const MIN_LABEL_SPACING: float = 40.0
const FONT_SIZE: int = 13

const TRACK_COLOR: Color = Color(1.0, 1.0, 1.0, 0.06)
const VIDEO_BORDER_COLOR: Color = Color(0.98, 0.95, 0.88, 0.85)
const SELECTED_COLOR: Color = Color(1.0, 0.82, 0.2)
const NARRATION_COLOR: Color = Color(0.36, 0.62, 0.95, 0.35)
const MUSIC_COLOR: Color = Color(0.72, 0.45, 0.9, 0.35)
const MISSING_COLOR: Color = Color(1.0, 0.82, 0.2, 0.18)
const MISSING_STRIPE_COLOR: Color = Color(1.0, 0.82, 0.2, 0.55)
const PLAYHEAD_COLOR: Color = Color(1.0, 0.3, 0.3)
const TEXT_COLOR: Color = Color(0.98, 0.95, 0.88)
const HINT_COLOR: Color = Color(0.98, 0.95, 0.88, 0.6)
const LABEL_SHADOW_COLOR: Color = Color(0.0, 0.0, 0.0, 0.7)
const STRIPE_SPACING: float = 10.0
## While a block moves: its old place darkens, and a line shows where it will go.
const MOVE_HOLE_COLOR: Color = Color(0.0, 0.0, 0.0, 0.55)
const MOVE_MARKER_WIDTH: float = 3.0

## CLIP_PRESSED: a block's middle was pressed, not yet dragged far enough to move it.
## CLIP_MOVE: the block follows the mouse and goes to its new place on release.
enum Drag { NONE, PLAYHEAD, CLIP_START, CLIP_END, MUSIC, MUSIC_START, MUSIC_END, CLIP_PRESSED, CLIP_MOVE }

var project: ReelsTimelineProject = ReelsTimelineProject.new()
var playhead_seconds: float = 0.0:
	set(value):
		playhead_seconds = clampf(value, 0.0, project.seconds())
		queue_redraw()
## The block picked for ✂ and 🗑: its track and its place on it (-1: none).
var selected_track: ReelsTimelineProject.Track = ReelsTimelineProject.Track.VIDEO
var selected_clip: int = -1

## Only the ruler and the music: see the top.
var only_music: bool = false:
	set(value):
		only_music = value
		custom_minimum_size.y = _music_top() + SOUND_TRACK_HEIGHT
		queue_redraw()

var _drag: Drag = Drag.NONE
var _drag_track: ReelsTimelineProject.Track = ReelsTimelineProject.Track.VIDEO
var _drag_clip: int = -1
var _drag_origin_x: float = 0.0
var _drag_origin_value: float = 0.0
## Where the music came in when its left edge was grabbed.
var _drag_origin_delay: float = 0.0
## The scale when the drag began: the take's length changes while a block is cut, and the
## mouse must keep meaning the same seconds.
var _drag_pixels_per_second: float = 1.0
## Where the mouse is during a drag, to draw the moving block under it.
var _drag_mouse_x: float = 0.0


func _init() -> void:
	custom_minimum_size.y = _music_top() + SOUND_TRACK_HEIGHT
	mouse_filter = Control.MOUSE_FILTER_STOP


func set_project(new_project: ReelsTimelineProject) -> void:
	project = new_project
	selected_clip = -1
	playhead_seconds = 0.0
	queue_redraw()


# Layout ---------------------------------------------------------------------------------

func _video_top() -> float:
	return RULER_HEIGHT + TRACK_GAP


func _narration_top() -> float:
	return _video_top() + VIDEO_TRACK_HEIGHT + TRACK_GAP


func _music_top() -> float:
	if only_music:
		return RULER_HEIGHT + TRACK_GAP
	return _narration_top() + SOUND_TRACK_HEIGHT + TRACK_GAP


## Room for the track names; none with only the music (its title is above it).
func _label_width() -> float:
	return 0.0 if only_music else LABEL_WIDTH


func _pixels_per_second() -> float:
	var width: float = maxf(size.x - _label_width() - END_ROOM, 1.0)
	return width / maxf(project.seconds(), MIN_SECONDS_SHOWN)


func _x_of(seconds: float) -> float:
	return _label_width() + seconds * _pixels_per_second()


func _seconds_at(x: float) -> float:
	return (x - _label_width()) / _pixels_per_second()


func _track_top(which: ReelsTimelineProject.Track) -> float:
	return _video_top() if which == ReelsTimelineProject.Track.VIDEO else _narration_top()


func _track_height(which: ReelsTimelineProject.Track) -> float:
	return VIDEO_TRACK_HEIGHT if which == ReelsTimelineProject.Track.VIDEO else SOUND_TRACK_HEIGHT


func _clip_rect(which: ReelsTimelineProject.Track, index: int) -> Rect2:
	var left: float = _x_of(project.clip_start(which, index))
	var width: float = project.track(which)[index].seconds() * _pixels_per_second()
	return Rect2(left, _track_top(which), width, _track_height(which))


func _music_rect() -> Rect2:
	var left: float = _x_of(project.music_delay_seconds)
	return Rect2(left, _music_top(), project.music_shown_seconds() * _pixels_per_second(), SOUND_TRACK_HEIGHT)


# Drawing --------------------------------------------------------------------------------

func _draw() -> void:
	var font: Font = get_theme_default_font()
	_draw_ruler(font)
	if only_music:
		draw_rect(Rect2(_label_width(), _music_top(), size.x - _label_width(), SOUND_TRACK_HEIGHT), TRACK_COLOR)
		_draw_music(font)
		_draw_playhead()
		return
	_draw_track_label(font, "Vídeo", _video_top(), VIDEO_TRACK_HEIGHT)
	_draw_track_label(font, "Narração", _narration_top(), SOUND_TRACK_HEIGHT)
	_draw_track_label(font, "Música", _music_top(), SOUND_TRACK_HEIGHT)
	for top_and_height: Vector2 in [
		Vector2(_video_top(), VIDEO_TRACK_HEIGHT),
		Vector2(_narration_top(), SOUND_TRACK_HEIGHT),
		Vector2(_music_top(), SOUND_TRACK_HEIGHT),
	]:
		draw_rect(Rect2(_label_width(), top_and_height.x, size.x - _label_width(), top_and_height.y), TRACK_COLOR)
	for which: ReelsTimelineProject.Track in [ReelsTimelineProject.Track.VIDEO, ReelsTimelineProject.Track.NARRATION]:
		for index: int in project.track(which).size():
			_draw_clip(font, which, index)
	_draw_missing(font)
	if _drag == Drag.CLIP_MOVE:
		_draw_moving_clip(font)
	if project.narrations.is_empty():
		_draw_label_on(font, "sem narração (o som do vídeo vira a narração) · + Narração", Vector2(_label_width() + 6.0, _narration_top() + 27.0), size.x)
	_draw_music(font)
	_draw_playhead()


func _draw_ruler(font: Font) -> void:
	var pixels_per_second: float = _pixels_per_second()
	# TrimRuler spaces plain numbers; "0:05" needs MIN_LABEL_SPACING.
	var label_step: int = TrimRuler.label_step_for(pixels_per_second * TrimRuler.MIN_LABEL_SPACING / MIN_LABEL_SPACING)
	var last_second: int = int(_seconds_at(size.x))
	for second: int in range(0, last_second + 1):
		var x: float = _x_of(second)
		var is_labeled: bool = second % label_step == 0
		var tick_height: float = 8.0 if is_labeled else 4.0
		draw_line(Vector2(x, RULER_HEIGHT - tick_height), Vector2(x, RULER_HEIGHT), HINT_COLOR)
		if is_labeled:
			draw_string(font, Vector2(x + 3.0, RULER_HEIGHT - 9.0), _clock_text(second), HORIZONTAL_ALIGNMENT_LEFT, -1, FONT_SIZE, HINT_COLOR)


func _draw_track_label(font: Font, text: String, top: float, height: float) -> void:
	draw_string(font, Vector2(0.0, top + height / 2.0 + FONT_SIZE / 2.0 - 2.0), text, HORIZONTAL_ALIGNMENT_LEFT, _label_width() - 8.0, FONT_SIZE + 1, TEXT_COLOR)


## A video shows its frames, a recording its waveform over blue: only the piece kept.
## offset_x moves the drawing sideways (the block being moved, under the mouse).
func _draw_clip(font: Font, which: ReelsTimelineProject.Track, index: int, offset_x: float = 0.0) -> void:
	var clip: ReelsTimelineProject.Clip = project.track(which)[index]
	var rect: Rect2 = _clip_rect(which, index)
	rect.position.x += offset_x
	var is_video: bool = which == ReelsTimelineProject.Track.VIDEO
	draw_rect(rect, ReelsUiStyle.BUTTON_COLOR if is_video else NARRATION_COLOR)
	if clip.picture != null and clip.source_seconds > 0.0:
		var texture_width: float = clip.picture.get_width()
		var source_left: float = clip.start_seconds / clip.source_seconds * texture_width
		var source_width: float = clip.seconds() / clip.source_seconds * texture_width
		draw_texture_rect_region(clip.picture, rect, Rect2(source_left, 0.0, source_width, clip.picture.get_height()))
	var is_selected: bool = which == selected_track and index == selected_clip
	draw_rect(rect, SELECTED_COLOR if is_selected else VIDEO_BORDER_COLOR, false, 3.0 if is_selected else 1.5)
	var name_text: String = "%d · %s" % [index + 1, _seconds_text(clip.seconds())]
	_draw_label_on(font, name_text, rect.position + Vector2(6.0, 16.0), rect.size.x - 10.0)


## The block being moved: its old place darkened, a line where it would go if dropped
## now, and the block itself under the mouse.
func _draw_moving_clip(font: Font) -> void:
	draw_rect(_clip_rect(_drag_track, _drag_clip), MOVE_HOLE_COLOR)
	_draw_clip(font, _drag_track, _drag_clip, _drag_mouse_x - _drag_origin_x)
	# Over the moving block, which often covers the seam it would drop into.
	var marker_x: float = _x_of(_drop_seconds(_drop_target_index()))
	var top: float = _track_top(_drag_track)
	var bottom: float = top + _track_height(_drag_track)
	draw_line(Vector2(marker_x, top - 4.0), Vector2(marker_x, bottom + 4.0), SELECTED_COLOR, MOVE_MARKER_WIDTH)
	draw_colored_polygon(PackedVector2Array([
		Vector2(marker_x - 6.0, top - 8.0), Vector2(marker_x + 6.0, top - 8.0), Vector2(marker_x, top - 1.0)]), SELECTED_COLOR)


func _draw_missing(font: Font) -> void:
	var missing: float = project.missing_video_seconds()
	if missing <= 0.05:
		return
	var left: float = _x_of(project.video_seconds())
	var rect: Rect2 = Rect2(left, _video_top(), missing * _pixels_per_second(), VIDEO_TRACK_HEIGHT)
	draw_rect(rect, MISSING_COLOR)
	var stripe_x: float = rect.position.x
	while stripe_x < rect.end.x:
		var top_x: float = minf(stripe_x + rect.size.y, rect.end.x)
		var bottom_y: float = rect.end.y - (top_x - stripe_x)
		draw_line(Vector2(stripe_x, rect.end.y), Vector2(top_x, bottom_y), MISSING_STRIPE_COLOR, 1.5)
		stripe_x += STRIPE_SPACING
	_draw_label_on(font, "falta %s de vídeo" % _seconds_text(missing), rect.position + Vector2(6.0, rect.size.y / 2.0 + 5.0), rect.size.x - 10.0)


func _draw_music(font: Font) -> void:
	if project.music_path.is_empty():
		_draw_label_on(font, "sem música", Vector2(_label_width() + 6.0, _music_top() + 27.0), size.x)
		return
	var rect: Rect2 = _music_rect()
	draw_rect(rect, MUSIC_COLOR)
	draw_rect(rect, VIDEO_BORDER_COLOR, false, 1.5)
	var waveform: Texture2D = project.music_waveform
	if waveform != null and project.music_seconds > 0.0:
		var texture_width: float = waveform.get_width()
		var source_left: float = project.music_start_seconds / project.music_seconds * texture_width
		var source_width: float = project.music_shown_seconds() / project.music_seconds * texture_width
		draw_texture_rect_region(waveform, rect, Rect2(source_left, 0.0, source_width, waveform.get_height()))
	var start_text: String = "♪ %s a %s da música · bordas cortam, meio escolhe o trecho" % [
		_clock_text(project.music_start_seconds), _clock_text(project.music_start_seconds + project.music_shown_seconds())]
	_draw_label_on(font, start_text, rect.position + Vector2(6.0, 16.0), rect.size.x - 10.0)


func _draw_playhead() -> void:
	var x: float = _x_of(playhead_seconds)
	draw_line(Vector2(x, 0.0), Vector2(x, size.y), PLAYHEAD_COLOR, 2.0)
	draw_colored_polygon(PackedVector2Array([Vector2(x - 6.0, 0.0), Vector2(x + 6.0, 0.0), Vector2(x, 8.0)]), PLAYHEAD_COLOR)


## Text over a picture, readable on any frame: a dark shadow under it.
func _draw_label_on(font: Font, text: String, position: Vector2, max_width: float) -> void:
	if max_width < 20.0:
		return
	draw_string(font, position + Vector2(1.0, 1.0), text, HORIZONTAL_ALIGNMENT_LEFT, max_width, FONT_SIZE, LABEL_SHADOW_COLOR)
	draw_string(font, position, text, HORIZONTAL_ALIGNMENT_LEFT, max_width, FONT_SIZE, TEXT_COLOR)


# Mouse ----------------------------------------------------------------------------------

func _gui_input(event: InputEvent) -> void:
	var mouse_button: InputEventMouseButton = event as InputEventMouseButton
	if mouse_button != null and mouse_button.button_index == MOUSE_BUTTON_LEFT:
		if mouse_button.pressed:
			_start_drag(mouse_button.position)
		else:
			_end_drag()
		accept_event()
	elif event is InputEventMouseMotion and _drag != Drag.NONE:
		_move_drag((event as InputEventMouseMotion).position.x)
		accept_event()


func _start_drag(position: Vector2) -> void:
	_drag_origin_x = position.x
	_drag_pixels_per_second = _pixels_per_second()
	var which: ReelsTimelineProject.Track = _track_at(position.y)
	var edge: Array = [] if only_music else _clip_edge_at(which, position)
	if not edge.is_empty():
		_drag_track = which
		_drag_clip = edge[0]
		_drag = edge[1]
		var clip: ReelsTimelineProject.Clip = project.track(which)[_drag_clip]
		_drag_origin_value = clip.start_seconds if _drag == Drag.CLIP_START else clip.end_seconds
		_select(which, _drag_clip)
		return
	if not project.music_path.is_empty() and _music_rect().grow(EDGE_GRAB).has_point(position):
		_drag = _music_part_at(position.x)
		_drag_origin_value = project.music_end_seconds if _drag == Drag.MUSIC_END else project.music_start_seconds
		_drag_origin_delay = project.music_delay_seconds
		return
	var clip_index: int = -1 if only_music else _clip_body_at(which, position)
	if clip_index >= 0:
		_select(which, clip_index)
		_drag_track = which
		_drag_clip = clip_index
		_drag_mouse_x = position.x
		_drag = Drag.CLIP_PRESSED
		_move_playhead_to(_seconds_at(position.x))
		return
	_drag = Drag.PLAYHEAD
	_move_playhead_to(_seconds_at(position.x))


func _move_drag(x: float) -> void:
	var moved_seconds: float = (x - _drag_origin_x) / _drag_pixels_per_second
	_drag_mouse_x = x
	match _drag:
		Drag.PLAYHEAD:
			_move_playhead_to(_seconds_at(x))
		Drag.CLIP_PRESSED:
			if absf(x - _drag_origin_x) >= MOVE_THRESHOLD:
				_drag = Drag.CLIP_MOVE
				mouse_default_cursor_shape = Control.CURSOR_DRAG
				queue_redraw()
		Drag.CLIP_MOVE:
			queue_redraw()
		Drag.CLIP_START:
			project.trim_clip_start(_drag_track, _drag_clip, _drag_origin_value + moved_seconds)
			_move_playhead_to(project.clip_start(_drag_track, _drag_clip))
		Drag.CLIP_END:
			project.trim_clip_end(_drag_track, _drag_clip, _drag_origin_value + moved_seconds)
			var clip_end: float = project.clip_start(_drag_track, _drag_clip) + project.track(_drag_track)[_drag_clip].seconds()
			_move_playhead_to(clip_end - 0.05)
		Drag.MUSIC:
			# Dragging the song to the left brings a later part of it under the block.
			project.slide_music(_drag_origin_value - moved_seconds)
			queue_redraw()
		Drag.MUSIC_START:
			project.trim_music_start(_drag_origin_value + moved_seconds, _drag_origin_value, _drag_origin_delay)
			_move_playhead_to(project.music_delay_seconds)
		Drag.MUSIC_END:
			project.trim_music_end(_drag_origin_value + moved_seconds)
			_move_playhead_to(project.music_delay_seconds + project.music_shown_seconds() - 0.05)


func _end_drag() -> void:
	var was_editing: bool = _drag in [Drag.CLIP_START, Drag.CLIP_END, Drag.MUSIC, Drag.MUSIC_START, Drag.MUSIC_END]
	if _drag == Drag.CLIP_MOVE:
		was_editing = _drop_moving_clip()
		mouse_default_cursor_shape = Control.CURSOR_ARROW
	_drag = Drag.NONE
	_drag_clip = -1
	queue_redraw()
	if was_editing:
		changed.emit()


## Puts the moving block where it was dropped, selected, with the cursor at its start.
## False when it went back to its own place.
func _drop_moving_clip() -> bool:
	var target_index: int = _drop_target_index()
	if not project.move_clip(_drag_track, _drag_clip, target_index):
		return false
	_select(_drag_track, target_index)
	_move_playhead_to(project.clip_start(_drag_track, target_index))
	return true


## Moves the selected block one place left (-1) or right (1) on its track: the keyboard's
## way of moving a block. False when it is already at that end, or nothing is selected.
func move_selected_clip(steps: int) -> bool:
	if only_music or selected_clip < 0:
		return false
	var target_index: int = selected_clip + steps
	if target_index < 0 or not project.move_clip(selected_track, selected_clip, target_index):
		return false
	_select(selected_track, target_index)
	_move_playhead_to(project.clip_start(selected_track, target_index))
	changed.emit()
	return true


## How far the moving block was dragged, in seconds of the take.
func _moved_seconds() -> float:
	return (_drag_mouse_x - _drag_origin_x) / _drag_pixels_per_second


## The place the moving block would take if dropped now (see drop_index).
func _drop_target_index() -> int:
	var clip: ReelsTimelineProject.Clip = project.track(_drag_track)[_drag_clip]
	var middle: float = project.clip_start(_drag_track, _drag_clip) + clip.seconds() / 2.0 + _moved_seconds()
	return project.drop_index(_drag_track, _drag_clip, middle)


## Where the line showing the drop goes, on the blocks as they are drawn now: at the seam
## before the other block the moving one would take the place of, or after the last one.
func _drop_seconds(target_index: int) -> float:
	var others: Array[int] = []
	for index: int in project.track(_drag_track).size():
		if index != _drag_clip:
			others.append(index)
	if others.is_empty():
		return project.clip_start(_drag_track, _drag_clip)
	if target_index < others.size():
		return project.clip_start(_drag_track, others[target_index])
	var last_index: int = others[-1]
	return project.clip_start(_drag_track, last_index) + project.track(_drag_track)[last_index].seconds()


func _move_playhead_to(seconds: float) -> void:
	playhead_seconds = seconds
	playhead_moved.emit(playhead_seconds)


func _select(which: ReelsTimelineProject.Track, index: int) -> void:
	selected_track = which
	selected_clip = index
	queue_redraw()
	clip_selected.emit(which, index)


## The narration's track for a press on it; the video's anywhere else (it has no blocks
## elsewhere, so a press there only moves the cursor).
func _track_at(y: float) -> ReelsTimelineProject.Track:
	var narration_top: float = _narration_top()
	if y >= narration_top and y <= narration_top + SOUND_TRACK_HEIGHT:
		return ReelsTimelineProject.Track.NARRATION
	return ReelsTimelineProject.Track.VIDEO


## [clip index, Drag.CLIP_START or Drag.CLIP_END] for a press near a block's edge, or [].
## Where two blocks meet, the side pressed decides: just left of the seam is the end of
## the block on the left, just right of it the start of the one on the right.
func _clip_edge_at(which: ReelsTimelineProject.Track, position: Vector2) -> Array:
	var top: float = _track_top(which)
	if position.y < top or position.y > top + _track_height(which):
		return []
	var pieces: Array[ReelsTimelineProject.Clip] = project.track(which)
	var last_index: int = pieces.size() - 1
	for index: int in pieces.size():
		var rect: Rect2 = _clip_rect(which, index)
		if position.x >= rect.position.x and position.x <= rect.position.x + EDGE_GRAB:
			return [index, Drag.CLIP_START]
		var end_reach: float = EDGE_GRAB if index == last_index else 0.0
		if position.x >= rect.end.x - EDGE_GRAB and position.x < rect.end.x + end_reach:
			return [index, Drag.CLIP_END]
	return []


## Near the music block's left or right edge cuts it there; elsewhere slides the song.
func _music_part_at(x: float) -> Drag:
	var rect: Rect2 = _music_rect()
	if absf(x - rect.position.x) <= EDGE_GRAB:
		return Drag.MUSIC_START
	if absf(x - rect.end.x) <= EDGE_GRAB:
		return Drag.MUSIC_END
	return Drag.MUSIC


func _clip_body_at(which: ReelsTimelineProject.Track, position: Vector2) -> int:
	for index: int in project.track(which).size():
		if _clip_rect(which, index).has_point(position):
			return index
	return -1


# Text -----------------------------------------------------------------------------------

## "0:07", or "1:02".
static func _clock_text(seconds: float) -> String:
	var whole: int = int(seconds)
	@warning_ignore("integer_division")
	return "%d:%02d" % [whole / 60, whole % 60]


static func _seconds_text(seconds: float) -> String:
	return ("%.1f s" % seconds).replace(".", ",")
