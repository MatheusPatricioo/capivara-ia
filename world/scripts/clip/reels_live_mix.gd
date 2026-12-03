class_name ReelsLiveMix
extends Node

## Lets the review screen hear new volumes at once, before "Aplicar" renders them: it plays
## the take's parts (the voice, the video's or game's own sound and the music) in step with
## the preview video, each at its chosen level, while the video itself is muted. A new
## song chosen on the screen plays from its start, as the studio would put it in, and a
## piece of a song (use_music_piece) plays only over its block, from its point in the song. It is
## close to the final sound, not the same: the final one also ducks the music under the
## voice and brings the whole mix to the posting loudness.

## Silence for a volume of 0%.
const SILENT_DB: float = -80.0
## The studio plays the game's sound this much lower under the voice (GAME_VOLUME_DB).
const SCENE_BASE_DB: float = -6.0
## How far a part may drift from the video before it is put back in step.
const MAX_DRIFT_SECONDS: float = 0.2
const VOICE_SUFFIX: String = ".voice.wav"
const SCENE_SUFFIX: String = ".game.wav"
const MUSIC_SUFFIX: String = ".music.wav"

var _voice: AudioStreamPlayer
var _scene: AudioStreamPlayer
var _music: AudioStreamPlayer
var _take_music: AudioStream = null
var _chosen_music_path: String = ""
var _chosen_music_stream: AudioStream = null
var _is_active: bool = false
## The music's place on the take's clock: from delay seconds into the take, the song plays
## from start, up to end (in the song). The take's own music part is already in place.
var _music_delay: float = 0.0
var _music_start: float = 0.0
var _music_end: float = INF


func _ready() -> void:
	_voice = _new_player()
	_scene = _new_player()
	_music = _new_player()


func is_active() -> bool:
	return _is_active


## The parts of the take at take_path (reels-<moment>.mp4). Stops any live mix.
func load_take(take_path: String) -> void:
	stop()
	var base_path: String = take_path.get_basename()
	_voice.stream = _sound_at(base_path + VOICE_SUFFIX)
	_scene.stream = _sound_at(base_path + SCENE_SUFFIX)
	_take_music = _sound_at(base_path + MUSIC_SUFFIX)
	_music.stream = _take_music


## Starts or updates the live mix with these choices; follow() then keeps it in step.
func use(choice: ReelsSoundChoice) -> void:
	_is_active = true
	_voice.volume_db = _decibels(choice.voice_percent)
	_scene.volume_db = _decibels(choice.scene_percent) + SCENE_BASE_DB
	_music.volume_db = _decibels(choice.music_percent)
	var music: AudioStream = _take_music
	if not choice.music_path.is_empty():
		music = _chosen_music(choice.music_path)
	elif choice.removes_music:
		music = null
	_set_music_stream(music)
	_music_delay = 0.0
	_music_start = 0.0
	_music_end = INF


## Plays only this piece of a song (an Ogg or WAV copy of it) under the take: from start
## to end in the song, coming in delay seconds into the take. Call it after use().
func use_music_piece(song_path: String, start: float, end: float, delay: float) -> void:
	_set_music_stream(_chosen_music(song_path))
	_music_start = start
	_music_end = end
	_music_delay = delay


func _set_music_stream(music: AudioStream) -> void:
	if music != _music.stream:
		_music.stop()
		_music.stream = music


## True when a new song was chosen that cannot be played here (m4a, aac...): the studio
## still imports it, it is only not heard before "Aplicar".
func cannot_play(choice: ReelsSoundChoice) -> bool:
	return not choice.music_path.is_empty() and _chosen_music(choice.music_path) == null


## A new song, read from disk only once however often the volumes move.
func _chosen_music(path: String) -> AudioStream:
	if path != _chosen_music_path:
		_chosen_music_path = path
		_chosen_music_stream = _sound_at(path)
	return _chosen_music_stream


## Called every frame with where the video is: plays each part from there, puts it back
## when it drifts (or the video looped), stops it while the video is paused.
func follow(video_seconds: float, is_playing: bool) -> void:
	if not _is_active:
		return
	_follow_one(_voice, video_seconds, is_playing)
	_follow_one(_scene, video_seconds, is_playing)
	var seconds_in_song: float = video_seconds - _music_delay + _music_start
	var is_music_time: bool = video_seconds >= _music_delay and seconds_in_song < _music_end
	_follow_one(_music, seconds_in_song, is_playing and is_music_time)


func stop() -> void:
	_is_active = false
	for player: AudioStreamPlayer in [_voice, _scene, _music]:
		player.stop()


## Plays the sound from this second of it, puts it back when it drifts, stops it when it
## should be quiet.
func _follow_one(player: AudioStreamPlayer, seconds_in_sound: float, is_playing: bool) -> void:
	if player.stream == null or not is_playing or seconds_in_sound >= player.stream.get_length():
		if player.playing:
			player.stop()
		return
	if not player.playing or absf(player.get_playback_position() - seconds_in_sound) > MAX_DRIFT_SECONDS:
		player.play(seconds_in_sound)


func _new_player() -> AudioStreamPlayer:
	var player: AudioStreamPlayer = AudioStreamPlayer.new()
	add_child(player)
	return player


## The sound file as a stream Godot plays, or null when it is missing or of a kind Godot
## cannot open.
static func _sound_at(path: String) -> AudioStream:
	if not FileAccess.file_exists(path):
		return null
	match path.get_extension().to_lower():
		"wav":
			return AudioStreamWAV.load_from_file(path)
		"ogg":
			return AudioStreamOggVorbis.load_from_file(path)
		"mp3":
			return AudioStreamMP3.load_from_file(path)
	return null


static func _decibels(percent: int) -> float:
	return SILENT_DB if percent <= 0 else linear_to_db(percent / 100.0)
