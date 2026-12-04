class_name ReelsTimelinePlayer
extends Node

## Plays the editor's timeline live, as a video editor does, from the light copies the
## studio prepared: the videos one after the other in one player (switching to the next
## copy where a block ends; each copy brings the video's own sound), the narration the
## same way in a sound player (its recordings one after the other), and the music in
## another, each at its volume. Where video is missing, the last frame
## holds still while the narration goes on. The mix is close to the final one, not the
## same: the music does not duck under the voice here (the rendered preview does).

signal position_changed(seconds: float)
signal playing_changed(is_playing: bool)

## Silence for a volume of 0%.
const SILENT_DB: float = -80.0
## How far the video may drift from the clock before it is put back.
const MAX_DRIFT_SECONDS: float = 0.25

var project: ReelsTimelineProject = ReelsTimelineProject.new()
var proxies: ReelsClipProxies
var video: PausableVideo

var _narration: AudioStreamPlayer
var _music: AudioStreamPlayer
var _seconds: float = 0.0
var _is_playing: bool = false
var _clip_index: int = -1
var _narration_index: int = -1
var _loaded_video_path: String = ""
var _loaded_narration_path: String = ""
var _loaded_music_path: String = ""


func _ready() -> void:
	_narration = AudioStreamPlayer.new()
	add_child(_narration)
	_music = AudioStreamPlayer.new()
	add_child(_music)


func is_playing() -> bool:
	return _is_playing


func position_seconds() -> float:
	return _seconds


func toggle() -> void:
	if _is_playing:
		pause()
	else:
		play()


## From where the cursor is; from the start when it is at the end.
func play() -> void:
	if project.seconds() <= 0.0:
		return
	if _seconds >= project.seconds() - 0.05:
		_seconds = 0.0
	_is_playing = true
	_sync_everything()
	playing_changed.emit(true)


func pause() -> void:
	_is_playing = false
	_narration.stream_paused = true
	_music.stream_paused = true
	if video.stream != null:
		video.set_paused_state(true)
	playing_changed.emit(false)


## Puts everything at this second; while paused, shows its frame.
func seek(seconds: float) -> void:
	_seconds = clampf(seconds, 0.0, project.seconds())
	_sync_everything()


## Stops and lets go of every file (before the screen closes, or the studio rewrites one).
func stop() -> void:
	_is_playing = false
	video.stop()
	video.stream = null
	_narration.stop()
	_music.stop()
	_loaded_video_path = ""
	_loaded_narration_path = ""
	_loaded_music_path = ""
	_clip_index = -1
	_narration_index = -1


## The volumes chosen in the editor, in percent of each sound's normal level. Without a
## separate narration the videos' own sound is the voice (as the studio imports it), so it
## plays at the voice's volume.
func apply_volumes() -> void:
	var video_percent: int = project.sound.scene_percent
	if project.narrations.is_empty():
		video_percent = project.sound.voice_percent
	video.volume_db = _decibels(video_percent)
	_narration.volume_db = _decibels(project.sound.voice_percent)
	_music.volume_db = _decibels(project.sound.music_percent)


func _process(delta: float) -> void:
	if not _is_playing:
		return
	_seconds += delta
	if _seconds >= project.seconds():
		_seconds = project.seconds()
		pause()
		position_changed.emit(_seconds)
		return
	var index: int = project.clip_index_at(ReelsTimelineProject.Track.VIDEO, _seconds)
	if index != _clip_index or _video_drifted(index):
		_sync_video()
	var narration_index: int = project.clip_index_at(ReelsTimelineProject.Track.NARRATION, _seconds)
	if narration_index != _narration_index or _narration_drifted(narration_index):
		_sync_narration()
	if _music.playing != _is_music_time():
		_sync_music()
	position_changed.emit(_seconds)


func _sync_everything() -> void:
	apply_volumes()
	_sync_video()
	_sync_narration()
	_sync_music()
	position_changed.emit(_seconds)


## Plays the recording under this second from where its piece is, quiet past the last.
func _sync_narration() -> void:
	var narration: ReelsTimelineProject.Track = ReelsTimelineProject.Track.NARRATION
	var index: int = project.clip_index_at(narration, _seconds)
	_narration_index = index
	if index < 0:
		_narration.stop()
		return
	var clip: ReelsTimelineProject.Clip = project.narrations[index]
	var seconds_in_file: float = _seconds_in_file(narration, index)
	_sync_sound(_narration, clip.path, seconds_in_file, clip.end_seconds)


func _narration_drifted(index: int) -> bool:
	if index < 0 or not _narration.playing:
		return false
	var expected: float = _seconds_in_file(ReelsTimelineProject.Track.NARRATION, index)
	return absf(_narration.get_playback_position() - expected) > MAX_DRIFT_SECONDS


## The music's block covers this second of the take.
func _is_music_time() -> bool:
	var into_music: float = _seconds - project.music_delay_seconds
	return not project.music_path.is_empty() and into_music >= 0.0 and into_music < project.music_shown_seconds()


## Plays the music from where its piece is at this second, quiet outside its block.
func _sync_music() -> void:
	if not _is_music_time():
		_music.stop()
		return
	var song_seconds: float = project.music_start_seconds + _seconds - project.music_delay_seconds
	_sync_sound(_music, project.music_path, song_seconds, project.music_start_seconds + project.music_shown_seconds())


func _sync_video() -> void:
	var index: int = project.clip_index_at(ReelsTimelineProject.Track.VIDEO, _seconds)
	_clip_index = index
	if index < 0:
		# Past the last block: the last frame holds still.
		if video.stream != null:
			video.paused = true
		return
	var clip: ReelsTimelineProject.Clip = project.clips[index]
	var proxy: ReelsClipProxies.Proxy = proxies.proxy_of(clip.path)
	if proxy == null:
		return
	if proxy.proxy_path != _loaded_video_path:
		_load_video(proxy.proxy_path)
	video.stream_position = _seconds_in_file(ReelsTimelineProject.Track.VIDEO, index)
	if _is_playing:
		video.set_paused_state(false)
	else:
		video.set_paused_state(true)


func _load_video(proxy_path: String) -> void:
	# Stopped before it lets go of its file: dropping a stream that is playing crashes Godot.
	video.stop()
	var stream: VideoStreamTheora = VideoStreamTheora.new()
	stream.file = proxy_path
	video.stream = stream
	video.play()
	_loaded_video_path = proxy_path


## Where in its file the piece under the cursor is.
func _seconds_in_file(which: ReelsTimelineProject.Track, index: int) -> float:
	var clip: ReelsTimelineProject.Clip = project.track(which)[index]
	return clip.start_seconds + _seconds - project.clip_start(which, index)


func _video_drifted(index: int) -> bool:
	if index < 0 or video.stream == null:
		return false
	return absf(video.stream_position - _seconds_in_file(ReelsTimelineProject.Track.VIDEO, index)) > MAX_DRIFT_SECONDS


## Plays the sound from the second it should be at, or keeps it quiet past its end.
func _sync_sound(player: AudioStreamPlayer, path: String, seconds_in_sound: float, sound_end: float) -> void:
	var proxy: ReelsClipProxies.Proxy = proxies.proxy_of(path, true) if not path.is_empty() else null
	if proxy == null or seconds_in_sound >= sound_end:
		player.stop()
		return
	var loaded_path: String = _loaded_narration_path if player == _narration else _loaded_music_path
	if loaded_path != proxy.proxy_path:
		player.stream = AudioStreamOggVorbis.load_from_file(proxy.proxy_path)
		if player == _narration:
			_loaded_narration_path = proxy.proxy_path
		else:
			_loaded_music_path = proxy.proxy_path
	if _is_playing:
		player.stream_paused = false
		player.play(seconds_in_sound)
	else:
		player.stop()


static func _decibels(percent: int) -> float:
	return SILENT_DB if percent <= 0 else linear_to_db(percent / 100.0)
