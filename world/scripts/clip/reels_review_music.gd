class_name ReelsReviewMusic
extends VBoxContainer

## The music track of the review screen: the take's song as a block over the take's
## length, cut as on the import timeline (the edges cut its start and end, the middle
## slides the song under it). It shows the whole song kept next to the take
## (reels-<moment>.music-full.wav) and the piece chosen last time (musica.json), or a new
## song chosen on the screen. It only chooses: "Aplicar edição" sends the piece to the
## studio (python -m studio.edit_reels --musica-de/--musica-ate/--musica-em).

## The piece was moved by hand.
signal changed
## The cursor was moved on the track: the preview should go there.
signal playhead_moved(seconds: float)

const FULL_MUSIC_SUFFIX: String = ".music-full.wav"
const MUSIC_SUFFIX: String = ".music.wav"
const MUSIC_CUT_FILE_NAME: String = "musica.json"
const HINT_TEXT: String = "Trecho da música · as bordas cortam, o meio escolhe o trecho"
const PREPARING_TEXT: String = "Preparando a música para cortar…"
const PREPARE_FAILED_TEMPLATE: String = "Não consegui abrir a música para cortar: %s"
## Moves smaller than this are not a change (the song's length is rounded by ffprobe).
const SAME_SECONDS: float = 0.01

var _proxies: ReelsClipProxies
var _timeline: ReelsTimeline
var _hint: Label
var _project: ReelsTimelineProject = ReelsTimelineProject.new()
var _take_path: String = ""
var _take_seconds: float = 0.0
## The song shown, and the piece it had when it was loaded.
var _song_path: String = ""
var _loaded_piece: Vector3 = Vector3.ZERO
## The piece saved by the studio, applied once the song is prepared.
var _saved_piece: Dictionary = {}


func _init() -> void:
	add_theme_constant_override("separation", 4)
	_hint = ReelsUiStyle.label(HINT_TEXT, ReelsUiStyle.HINT_COLOR)
	add_child(_hint)
	_timeline = ReelsTimeline.new()
	_timeline.only_music = true
	_timeline.changed.connect(func() -> void: changed.emit())
	_timeline.playhead_moved.connect(func(seconds: float) -> void: playhead_moved.emit(seconds))
	add_child(_timeline)
	_proxies = ReelsClipProxies.new()
	_proxies.prepared.connect(_on_prepared)
	_proxies.prepare_failed.connect(_on_prepare_failed)
	add_child(_proxies)
	hide()


## The take on screen (reels-<moment>.mp4) and its length: shows its song, if it has one.
func load_take(take_path: String, take_seconds: float) -> void:
	_take_path = take_path
	_take_seconds = take_seconds
	_saved_piece = _read_saved_piece(take_path.get_basename().path_join(MUSIC_CUT_FILE_NAME))
	_show_song(_take_song_path())


## Follows the music chosen on the screen: a new song, no song, or the take's again.
func follow(choice: ReelsSoundChoice) -> void:
	var song_path: String = choice.music_path
	if song_path.is_empty():
		song_path = "" if choice.removes_music else _take_song_path()
	if song_path == _song_path:
		return
	_saved_piece = {}
	_show_song(song_path)


func has_song() -> bool:
	return _project.music_seconds > 0.0


## True when the piece differs from the one loaded with the song.
func has_changes() -> bool:
	return has_song() and not _current_piece().is_equal_approx(_loaded_piece)


## The piece as the studio takes it: x the start in the song, y its end, z where it comes in.
func piece() -> Vector3:
	return _current_piece()


## The light Ogg copy of the song, to hear the piece live; "" while it is not ready.
func playable_path() -> String:
	var proxy: ReelsClipProxies.Proxy = _proxies.proxy_of(_song_path, true)
	return proxy.proxy_path if proxy != null else ""


## Where the preview is, to move the cursor along.
func set_playhead(seconds: float) -> void:
	if visible:
		_timeline.playhead_seconds = seconds


func set_enabled(is_enabled: bool) -> void:
	_timeline.mouse_filter = Control.MOUSE_FILTER_STOP if is_enabled else Control.MOUSE_FILTER_IGNORE


## The whole song kept next to the take, or the take's music when there is none (a take
## made before the whole song was kept), or "".
func _take_song_path() -> String:
	var base_path: String = _take_path.get_basename()
	for path: String in [base_path + FULL_MUSIC_SUFFIX, base_path + MUSIC_SUFFIX]:
		if FileAccess.file_exists(path):
			return path
	return ""


func _show_song(song_path: String) -> void:
	_song_path = song_path
	_project = ReelsTimelineProject.new()
	# The take as one block: it gives the music track the take's length.
	_project.add_clip(ReelsTimelineProject.Track.VIDEO, _take_path, _take_seconds, null)
	_timeline.set_project(_project)
	visible = not song_path.is_empty()
	if song_path.is_empty():
		return
	_hint.text = PREPARING_TEXT
	_proxies.request(song_path, true)
	_apply_proxy()


func _on_prepared(path: String, _is_sound: bool) -> void:
	if path == _song_path:
		_apply_proxy()


func _on_prepare_failed(path: String, _is_sound: bool, reason: String) -> void:
	if path == _song_path:
		_hint.text = PREPARE_FAILED_TEMPLATE % reason


## The song's length and waveform, and the saved piece, once its copy is ready.
func _apply_proxy() -> void:
	var proxy: ReelsClipProxies.Proxy = _proxies.proxy_of(_song_path, true)
	if proxy == null or has_song():
		return
	_project.set_music(_song_path, proxy.seconds)
	_project.music_waveform = proxy.picture
	if not _saved_piece.is_empty():
		_project.trim_music_end(float(_saved_piece.get("ate", proxy.seconds)))
		_project.music_start_seconds = clampf(float(_saved_piece.get("de", 0.0)), 0.0, _project.music_end_seconds - ReelsTimelineProject.MIN_CLIP_SECONDS)
		_project.music_delay_seconds = clampf(float(_saved_piece.get("em", 0.0)), 0.0, _take_seconds)
	_loaded_piece = _current_piece()
	_hint.text = HINT_TEXT
	_timeline.queue_redraw()
	changed.emit()


func _current_piece() -> Vector3:
	return Vector3(_project.music_start_seconds, _project.music_end_seconds, _project.music_delay_seconds)


static func _read_saved_piece(path: String) -> Dictionary:
	if not FileAccess.file_exists(path):
		return {}
	var parsed: Variant = JSON.parse_string(FileAccess.get_file_as_string(path))
	return parsed if parsed is Dictionary else {}
