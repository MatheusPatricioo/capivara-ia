class_name ReelsTimelineEditor
extends CanvasLayer

## The Reels editor for videos recorded outside the world, as in a video editing app: the
## preview on top (a click plays or pauses), a toolbar, and the timeline with the videos,
## the narration and the music on one clock. "+ Vídeo" joins a video at the end and
## "+ Narração" a recording (a narration recorded bit by bit is several); dragging
## a block's edge cuts it, and dragging its middle moves it to another place on its track;
## "✂ Dividir" cuts the block under the cursor in two; "🗑" takes
## the selected block out; "Completar" joins just the video the narration still needs.
## ▶ plays it all live from the light copies (ReelsTimelinePlayer). "Prévia final"
## renders it as the take will be (no captions yet); "Importar e legendar" hands it to the
## studio, which makes the take and captions it.
##
## Keys, while nothing is being typed: Space plays or pauses, S splits, Delete takes the
## selected block out, Alt+←/→ moves it one place, Esc closes.

signal import_requested(choice: ReelsImportChoice)

## Above the chat (5), like the review screen.
const LAYER: int = 6
const PANEL_WIDTH: float = 1080.0
const PREVIEW_HEIGHT: float = 300.0
const SIDE_WIDTH: float = 560.0
const TITLE_TEXT: String = "Editar vídeo do Reels"
const VIDEO_FILTERS: PackedStringArray = ["*.mp4, *.mov, *.m4v, *.mkv, *.webm, *.avi ; Vídeos"]
const AUDIO_FILTERS: PackedStringArray = ["*.wav, *.mp3, *.m4a, *.ogg, *.flac, *.aac ; Áudios"]
const PLAY_TEXT: String = "▶"
const PAUSE_TEXT: String = "❚❚"
const EMPTY_TEXT: String = "Comece com + Vídeo. Depois + Narração (uma ou várias gravações) e a música."
const PREPARING_TEMPLATE: String = "Preparando %s (uns segundos na primeira vez)…"
const PREPARE_FAILED_TEMPLATE: String = "Não consegui abrir %s: %s"
const NO_SPLIT_TEXT: String = "Selecione um bloco e ponha o cursor no meio dele para dividir (cada parte com pelo menos 0,5 s)."
const SELECT_FIRST_TEXT: String = "Clique num bloco da linha do tempo (vídeo ou narração) para escolher qual excluir."
const PREVIEWING_TEXT: String = "Montando a prévia final (uns segundos)…"
const PREVIEW_FAILED_TEMPLATE: String = "Não consegui montar a prévia: %s"
const COVERED_TEMPLATE: String = "Vídeo %s · Narração %s · o vídeo cobre a narração."
const MISSING_TEMPLATE: String = "Vídeo %s · Narração %s · falta %s de vídeo (a última imagem fica parada). Use Completar ou + Vídeo."
const VIDEO_ONLY_TEMPLATE: String = "Vídeo %s · sem narração à parte: o som do vídeo vira a legenda."
const MISSING_COLOR: Color = Color(1.0, 0.82, 0.2)
const MISSING_TOLERANCE_SECONDS: float = 0.05


## A file chosen and still being prepared, and the track it joins.
class WaitingFile:
	extends RefCounted

	var track: ReelsTimelineProject.Track
	var path: String

	func _init(file_track: ReelsTimelineProject.Track, file_path: String) -> void:
		track = file_track
		path = file_path

	func is_sound() -> bool:
		return track == ReelsTimelineProject.Track.NARRATION


var _project: ReelsTimelineProject = ReelsTimelineProject.new()
var _proxies: ReelsClipProxies
var _player: ReelsTimelinePlayer
var _studio: ReelsImportStudio
var _preview_screen: ReelsImportPreview
var _video: PausableVideo
var _timeline: ReelsTimeline
var _play_button: Button
var _time_label: Label
var _split_button: Button
var _remove_button: Button
var _complete_button: Button
var _sound: ReelsSoundControls
var _status: Label
var _preview_button: Button
var _import_button: Button
## Files chosen with "+ Vídeo" or "+ Narração" still being prepared, in the order chosen.
var _waiting_files: Array[WaitingFile] = []
var _last_directory: String = ""


func _ready() -> void:
	layer = LAYER
	_proxies = ReelsClipProxies.new()
	_proxies.prepared.connect(_on_prepared)
	_proxies.prepare_failed.connect(_on_prepare_failed)
	add_child(_proxies)
	_studio = ReelsImportStudio.new()
	_studio.previewed.connect(_on_previewed)
	_studio.preview_failed.connect(_on_preview_failed)
	add_child(_studio)
	_build()
	_player = ReelsTimelinePlayer.new()
	_player.proxies = _proxies
	_player.video = _video
	_player.project = _project
	_player.position_changed.connect(_on_player_moved)
	_player.playing_changed.connect(func(is_playing: bool) -> void:
		_play_button.text = PAUSE_TEXT if is_playing else PLAY_TEXT)
	add_child(_player)
	_preview_screen = ReelsImportPreview.new()
	_preview_screen.edit_requested.connect(show)
	_preview_screen.import_requested.connect(_on_import_pressed)
	add_child(_preview_screen)
	hide()


## Open while it or its rendered preview is on screen: the world's keys wait.
func is_open() -> bool:
	return visible or _preview_screen.is_open()


## Starts a new project: nothing on the timeline.
func open() -> void:
	_player.stop()
	_project = ReelsTimelineProject.new()
	_player.project = _project
	_timeline.set_project(_project)
	_waiting_files.clear()
	_sound.reset()
	_on_sound_changed()
	_show_state()
	show()


func close() -> void:
	_player.stop()
	hide()


func _input(event: InputEvent) -> void:
	if not visible or not event is InputEventKey:
		return
	var key_event: InputEventKey = event
	if key_event.is_action_pressed("ui_cancel"):
		close()
	elif KeyboardFocus.is_typing(get_viewport()):
		return
	elif key_event.pressed and not key_event.echo:
		match key_event.keycode:
			KEY_SPACE:
				_player.toggle()
			KEY_S:
				_on_split_pressed()
			KEY_DELETE:
				_on_remove_pressed()
			KEY_LEFT when key_event.alt_pressed:
				_timeline.move_selected_clip(-1)
			KEY_RIGHT when key_event.alt_pressed:
				_timeline.move_selected_clip(1)
	get_viewport().set_input_as_handled()


# Editing --------------------------------------------------------------------------------

func _open_video_window() -> void:
	_open_files_window(ReelsTimelineProject.Track.VIDEO, VIDEO_FILTERS)


func _open_narration_window() -> void:
	_open_files_window(ReelsTimelineProject.Track.NARRATION, AUDIO_FILTERS)


## Several files may be chosen at once: they are joined in the order of their names (a
## narration recorded bit by bit is usually named voz1, voz2...).
func _open_files_window(which: ReelsTimelineProject.Track, filters: PackedStringArray) -> void:
	var file_window: FileDialog = FileDialog.new()
	file_window.use_native_dialog = true
	file_window.access = FileDialog.ACCESS_FILESYSTEM
	file_window.file_mode = FileDialog.FILE_MODE_OPEN_FILES
	file_window.filters = filters
	if not _last_directory.is_empty():
		file_window.current_dir = _last_directory
	file_window.files_selected.connect(_on_files_chosen.bind(which))
	file_window.visibility_changed.connect(func() -> void:
		if not file_window.visible:
			file_window.queue_free())
	add_child(file_window)
	file_window.popup_centered_ratio(0.6)


func _on_files_chosen(paths: PackedStringArray, which: ReelsTimelineProject.Track) -> void:
	if paths.is_empty():
		return
	_last_directory = paths[0].get_base_dir()
	var sorted_paths: Array = Array(paths)
	sorted_paths.sort_custom(func(first: String, second: String) -> bool:
		return first.get_file().naturalnocasecmp_to(second.get_file()) < 0)
	for path: String in sorted_paths:
		add_file(which, path)


func add_video(video_path: String) -> void:
	add_file(ReelsTimelineProject.Track.VIDEO, video_path)


func add_narration(narration_path: String) -> void:
	add_file(ReelsTimelineProject.Track.NARRATION, narration_path)


## Joins the whole file at the end of its track, as soon as its light copy is ready. Files
## join in the order chosen, even when a later one is ready first.
func add_file(which: ReelsTimelineProject.Track, path: String) -> void:
	var is_sound: bool = which == ReelsTimelineProject.Track.NARRATION
	_waiting_files.append(WaitingFile.new(which, path))
	_status.text = PREPARING_TEMPLATE % path.get_file()
	_proxies.request(path, is_sound)
	_append_ready_files()


## The files at the front of the queue whose copies are ready, in order.
func _append_ready_files() -> void:
	while not _waiting_files.is_empty():
		var waiting: WaitingFile = _waiting_files[0]
		var proxy: ReelsClipProxies.Proxy = _proxies.proxy_of(waiting.path, waiting.is_sound())
		if proxy == null:
			return
		_waiting_files.remove_at(0)
		_project.add_clip(waiting.track, waiting.path, proxy.seconds, proxy.picture)
		_after_edit()
		_timeline.selected_track = waiting.track
		_timeline.selected_clip = _project.track(waiting.track).size() - 1


## Splits the selected block's track under the cursor (the video's when none is selected).
func _on_split_pressed() -> void:
	var which: ReelsTimelineProject.Track = _timeline.selected_track if _timeline.selected_clip >= 0 else ReelsTimelineProject.Track.VIDEO
	if _project.split_at(which, _timeline.playhead_seconds):
		_after_edit()
	else:
		_status.text = NO_SPLIT_TEXT


func _on_remove_pressed() -> void:
	var which: ReelsTimelineProject.Track = _timeline.selected_track
	if _timeline.selected_clip < 0 or _timeline.selected_clip >= _project.track(which).size():
		_status.text = SELECT_FIRST_TEXT
		return
	_project.remove_clip(which, _timeline.selected_clip)
	_timeline.selected_clip = -1
	_after_edit()


## Joins exactly the video the narration still needs, from the last block's video: where
## that block stopped in its file (the scene goes on), or from its start if nothing is left.
func _on_complete_pressed() -> void:
	var missing: float = _project.missing_video_seconds()
	if missing < MISSING_TOLERANCE_SECONDS or _project.clips.is_empty():
		return
	var last: ReelsTimelineProject.Clip = _project.clips[-1]
	var start: float = last.end_seconds if last.source_seconds - last.end_seconds >= ReelsTimelineProject.MIN_CLIP_SECONDS else 0.0
	var clip: ReelsTimelineProject.Clip = _project.add_clip(ReelsTimelineProject.Track.VIDEO, last.path, last.source_seconds, last.picture)
	clip.start_seconds = start
	clip.end_seconds = minf(start + missing, last.source_seconds)
	_after_edit()
	_timeline.selected_track = ReelsTimelineProject.Track.VIDEO
	_timeline.selected_clip = _project.clips.size() - 1


func _on_sound_changed() -> void:
	var chosen: ReelsSoundChoice = _sound.choice()
	_project.sound.voice_percent = chosen.voice_percent
	_project.sound.scene_percent = chosen.scene_percent
	_project.sound.music_percent = chosen.music_percent
	if chosen.music_path != _project.music_path:
		_project.set_music(chosen.music_path, 0.0)
		_project.music_waveform = null
		if not chosen.music_path.is_empty():
			_apply_music_proxy(chosen.music_path)
			_proxies.request(chosen.music_path, true)
		_after_edit()
	_player.apply_volumes()


## Something on the timeline changed: redraw, show where the cursor is, tell what is missing.
func _after_edit() -> void:
	_timeline.queue_redraw()
	_timeline.playhead_seconds = minf(_timeline.playhead_seconds, _project.seconds())
	_player.seek(_timeline.playhead_seconds)
	_show_state()


# Proxies --------------------------------------------------------------------------------

func _on_prepared(path: String, is_sound: bool) -> void:
	if is_sound and path == _project.music_path:
		_apply_music_proxy(path)
		_after_edit()
	_append_ready_files()


func _on_prepare_failed(path: String, is_sound: bool, reason: String) -> void:
	for index: int in range(_waiting_files.size() - 1, -1, -1):
		var waiting: WaitingFile = _waiting_files[index]
		if waiting.path == path and waiting.is_sound() == is_sound:
			_waiting_files.remove_at(index)
	_status.text = PREPARE_FAILED_TEMPLATE % [path.get_file(), reason]
	_status.add_theme_color_override("font_color", MISSING_COLOR)
	_append_ready_files()


## The song's length and waveform, once its copy is ready.
func _apply_music_proxy(path: String) -> void:
	var proxy: ReelsClipProxies.Proxy = _proxies.proxy_of(path, true)
	if proxy == null:
		return
	if path == _project.music_path and _project.music_seconds <= 0.0:
		_project.set_music(path, proxy.seconds)
		_project.music_waveform = proxy.picture


# Playing --------------------------------------------------------------------------------

func _on_player_moved(seconds: float) -> void:
	_timeline.playhead_seconds = seconds
	_time_label.text = "%s / %s" % [_clock_text(seconds), _clock_text(_project.seconds())]


func _on_timeline_moved(seconds: float) -> void:
	_player.seek(seconds)


# Preview and import ---------------------------------------------------------------------

func _on_preview_pressed() -> void:
	if _project.clips.is_empty():
		return
	_player.pause()
	_set_buttons_enabled(false)
	_status.text = PREVIEWING_TEXT
	_studio.preview(_project.to_choice())


func _on_previewed(preview_path: String) -> void:
	_set_buttons_enabled(true)
	_show_state()
	if not visible:
		return
	_player.stop()
	hide()
	_preview_screen.open(preview_path, _status.text)


func _on_preview_failed(reason: String) -> void:
	_set_buttons_enabled(true)
	_status.text = PREVIEW_FAILED_TEMPLATE % reason


func _on_import_pressed() -> void:
	if _project.clips.is_empty():
		return
	var choice: ReelsImportChoice = _project.to_choice()
	close()
	import_requested.emit(choice)


func _set_buttons_enabled(is_enabled: bool) -> void:
	var has_video: bool = not _project.clips.is_empty()
	_preview_button.disabled = not is_enabled or not has_video
	_import_button.disabled = not is_enabled or not has_video


# State ----------------------------------------------------------------------------------

func _show_state() -> void:
	var has_video: bool = not _project.clips.is_empty()
	_set_buttons_enabled(true)
	_split_button.disabled = not has_video
	_remove_button.disabled = not has_video
	var missing: float = _project.missing_video_seconds()
	_complete_button.visible = has_video and missing >= MISSING_TOLERANCE_SECONDS
	_status.add_theme_color_override("font_color", ReelsUiStyle.HINT_COLOR)
	_time_label.text = "%s / %s" % [_clock_text(_timeline.playhead_seconds), _clock_text(_project.seconds())]
	if not has_video:
		_status.text = EMPTY_TEXT if _waiting_files.is_empty() else _status.text
		return
	var video_text: String = _seconds_text(_project.video_seconds())
	if _project.narrations.is_empty():
		_status.text = VIDEO_ONLY_TEMPLATE % video_text
	elif missing >= MISSING_TOLERANCE_SECONDS:
		_status.text = MISSING_TEMPLATE % [video_text, _seconds_text(_project.narration_seconds()), _seconds_text(missing)]
		_status.add_theme_color_override("font_color", MISSING_COLOR)
	else:
		_status.text = COVERED_TEMPLATE % [video_text, _seconds_text(_project.narration_seconds())]


## "0:07,4".
static func _clock_text(seconds: float) -> String:
	var minutes: int = int(seconds / 60.0)
	return ("%d:%04.1f" % [minutes, seconds - minutes * 60.0]).replace(".", ",")


static func _seconds_text(seconds: float) -> String:
	return ("%.1f s" % seconds).replace(".", ",")


# Building -------------------------------------------------------------------------------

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
	panel.add_theme_stylebox_override("panel", ReelsUiStyle.box(ReelsUiStyle.PANEL_COLOR, 14))
	center.add_child(panel)

	var column: VBoxContainer = VBoxContainer.new()
	column.custom_minimum_size.x = PANEL_WIDTH
	column.add_theme_constant_override("separation", 8)
	panel.add_child(column)

	var top: HBoxContainer = HBoxContainer.new()
	top.add_theme_constant_override("separation", 18)
	column.add_child(top)

	_video = PausableVideo.new()
	_video.expand = true
	_video.toggles_on_click = false
	_video.custom_minimum_size = Vector2(PREVIEW_HEIGHT * 9.0 / 16.0, PREVIEW_HEIGHT)
	_video.clicked.connect(func() -> void: _player.toggle())
	top.add_child(_video)
	top.add_child(_build_side())

	_timeline = ReelsTimeline.new()
	_timeline.custom_minimum_size.x = PANEL_WIDTH
	_timeline.playhead_moved.connect(_on_timeline_moved)
	_timeline.changed.connect(_after_edit)
	column.add_child(_timeline)

	var buttons: HBoxContainer = HBoxContainer.new()
	buttons.alignment = BoxContainer.ALIGNMENT_END
	buttons.add_theme_constant_override("separation", 12)
	var cancel_button: Button = ReelsUiStyle.button("Cancelar")
	cancel_button.pressed.connect(close)
	buttons.add_child(cancel_button)
	_preview_button = ReelsUiStyle.button("Prévia final")
	_preview_button.tooltip_text = "Monta o vídeo como o take vai ficar (com a mixagem de verdade), ainda sem legenda"
	_preview_button.pressed.connect(_on_preview_pressed)
	buttons.add_child(_preview_button)
	_import_button = ReelsUiStyle.button("Importar e legendar", ReelsUiStyle.MAIN_COLOR, ReelsUiStyle.MAIN_HOVER_COLOR)
	_import_button.pressed.connect(_on_import_pressed)
	buttons.add_child(_import_button)
	column.add_child(buttons)


func _build_side() -> VBoxContainer:
	var side: VBoxContainer = VBoxContainer.new()
	side.custom_minimum_size.x = SIDE_WIDTH
	side.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	side.add_theme_constant_override("separation", 8)
	side.add_child(ReelsUiStyle.label(TITLE_TEXT, ReelsUiStyle.TEXT_COLOR, ReelsUiStyle.TITLE_FONT_SIZE))

	var transport: HBoxContainer = HBoxContainer.new()
	transport.add_theme_constant_override("separation", 10)
	_play_button = ReelsUiStyle.button(PLAY_TEXT, ReelsUiStyle.MAIN_COLOR, ReelsUiStyle.MAIN_HOVER_COLOR)
	_play_button.custom_minimum_size.x = 56.0
	_play_button.tooltip_text = "Tocar ou pausar (Espaço)"
	_play_button.pressed.connect(func() -> void: _player.toggle())
	transport.add_child(_play_button)
	_time_label = ReelsUiStyle.label("0:00,0 / 0:00,0", ReelsUiStyle.TEXT_COLOR)
	transport.add_child(_time_label)
	side.add_child(transport)

	var toolbar: HBoxContainer = HBoxContainer.new()
	toolbar.add_theme_constant_override("separation", 8)
	var add_button: Button = ReelsUiStyle.button("+ Vídeo")
	add_button.tooltip_text = "Emenda um vídeo no fim"
	add_button.pressed.connect(_open_video_window)
	toolbar.add_child(add_button)
	var narration_button: Button = ReelsUiStyle.button("+ Narração")
	narration_button.tooltip_text = "Emenda uma gravação da sua voz no fim (dá para escolher várias)"
	narration_button.pressed.connect(_open_narration_window)
	toolbar.add_child(narration_button)
	_split_button = ReelsUiStyle.button("✂ Dividir")
	_split_button.tooltip_text = "Divide o vídeo no cursor (S)"
	_split_button.pressed.connect(_on_split_pressed)
	toolbar.add_child(_split_button)
	_remove_button = ReelsUiStyle.button("🗑 Excluir")
	_remove_button.tooltip_text = "Tira o vídeo selecionado (Delete)"
	_remove_button.pressed.connect(_on_remove_pressed)
	toolbar.add_child(_remove_button)
	_complete_button = ReelsUiStyle.button("Completar", ReelsUiStyle.MAIN_COLOR, ReelsUiStyle.MAIN_HOVER_COLOR)
	_complete_button.tooltip_text = "Emenda só o vídeo que falta, continuando o último vídeo"
	_complete_button.pressed.connect(_on_complete_pressed)
	toolbar.add_child(_complete_button)
	side.add_child(toolbar)

	_sound = ReelsSoundControls.new()
	_sound.changed.connect(_on_sound_changed)
	side.add_child(_sound)

	_status = ReelsUiStyle.label("", ReelsUiStyle.HINT_COLOR)
	_status.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_status.custom_minimum_size.x = SIDE_WIDTH
	side.add_child(_status)
	return side
