class_name ReelsTimelineProject
extends RefCounted

## What the Reels editor is making, all on one clock (the take's, from 0): the videos one
## after the other, each a piece of its file; the narration, from 0; and the music, from
## the piece of the song chosen, coming in when chosen. The take lasts as long as the videos or the narration,
## whichever is longer: when the narration is longer, video is missing at the end (the
## last frame would hold still). It becomes a ReelsImportChoice for the studio.

const MIN_CLIP_SECONDS: float = 0.5


## One video on the timeline: the piece [start_seconds, end_seconds] of its file.
class Clip:
	extends RefCounted

	var video_path: String = ""
	## The whole file's length.
	var source_seconds: float = 0.0
	var start_seconds: float = 0.0
	var end_seconds: float = 0.0
	## The file's frames, side by side; null until prepared.
	var filmstrip: Texture2D = null

	func seconds() -> float:
		return end_seconds - start_seconds


var clips: Array[Clip] = []
var narration_path: String = ""
var narration_seconds: float = 0.0
var narration_waveform: Texture2D = null
var music_path: String = ""
## The whole song's length.
var music_seconds: float = 0.0
## The piece of the song that plays: [music_start_seconds, music_end_seconds].
var music_start_seconds: float = 0.0
var music_end_seconds: float = 0.0
## Where in the take the music comes in.
var music_delay_seconds: float = 0.0
var music_waveform: Texture2D = null
## The volumes (its music_path is set from music_path when the choice is made).
var sound: ReelsSoundChoice = ReelsSoundChoice.new()


func video_seconds() -> float:
	var total: float = 0.0
	for clip: Clip in clips:
		total += clip.seconds()
	return total


## The take's length.
func seconds() -> float:
	return maxf(video_seconds(), narration_seconds)


func missing_video_seconds() -> float:
	return seconds() - video_seconds()


## Where the clip starts on the take's clock.
func clip_start(index: int) -> float:
	var start: float = 0.0
	for clip_index: int in index:
		start += clips[clip_index].seconds()
	return start


## The clip playing at this second of the take, or -1 past the last one.
func clip_index_at(seconds_in_take: float) -> int:
	var clip_end: float = 0.0
	for index: int in clips.size():
		clip_end += clips[index].seconds()
		if seconds_in_take < clip_end:
			return index
	return -1


## How long the music plays: its piece, or less when the take ends first.
func music_shown_seconds() -> float:
	return clampf(music_end_seconds - music_start_seconds, 0.0, maxf(seconds() - music_delay_seconds, 0.0))


## A new song: all of it, from the take's start.
func set_music(path: String, song_seconds: float) -> void:
	music_path = path
	music_seconds = song_seconds
	music_start_seconds = 0.0
	music_end_seconds = song_seconds
	music_delay_seconds = 0.0


## Adds a whole video at the end.
func add_clip(video_path: String, source_seconds: float, filmstrip: Texture2D) -> Clip:
	var clip: Clip = Clip.new()
	clip.video_path = video_path
	clip.source_seconds = source_seconds
	clip.end_seconds = source_seconds
	clip.filmstrip = filmstrip
	clips.append(clip)
	return clip


## Cuts the clip under this second in two, both long enough. False when it cannot.
func split_at(seconds_in_take: float) -> bool:
	var index: int = clip_index_at(seconds_in_take)
	if index < 0:
		return false
	var clip: Clip = clips[index]
	var cut_in_file: float = clip.start_seconds + seconds_in_take - clip_start(index)
	if cut_in_file - clip.start_seconds < MIN_CLIP_SECONDS or clip.end_seconds - cut_in_file < MIN_CLIP_SECONDS:
		return false
	var second_half: Clip = Clip.new()
	second_half.video_path = clip.video_path
	second_half.source_seconds = clip.source_seconds
	second_half.start_seconds = cut_in_file
	second_half.end_seconds = clip.end_seconds
	second_half.filmstrip = clip.filmstrip
	clip.end_seconds = cut_in_file
	clips.insert(index + 1, second_half)
	return true


func remove_clip(index: int) -> void:
	if index >= 0 and index < clips.size():
		clips.remove_at(index)


## Moves one edge of a clip, keeping it at least MIN_CLIP_SECONDS long and inside its file.
func trim_clip_start(index: int, start_in_file: float) -> void:
	var clip: Clip = clips[index]
	clip.start_seconds = clampf(start_in_file, 0.0, clip.end_seconds - MIN_CLIP_SECONDS)


func trim_clip_end(index: int, end_in_file: float) -> void:
	var clip: Clip = clips[index]
	clip.end_seconds = clampf(end_in_file, clip.start_seconds + MIN_CLIP_SECONDS, clip.source_seconds)


## Slides the song under its block: another part of it plays, as long as before.
func slide_music(start_in_song: float) -> void:
	var piece_seconds: float = music_end_seconds - music_start_seconds
	music_start_seconds = clampf(start_in_song, 0.0, maxf(music_seconds - piece_seconds, 0.0))
	music_end_seconds = music_start_seconds + piece_seconds


## Moves the music block's left edge, as with a video: its start in the song moves, and
## where it comes in moves with it, so its right edge stays put. It cannot come in before
## the take's start nor before the song's start.
func trim_music_start(start_in_song: float, origin_start: float, origin_delay: float) -> void:
	var lowest: float = maxf(0.0, origin_start - origin_delay)
	music_start_seconds = clampf(start_in_song, lowest, music_end_seconds - MIN_CLIP_SECONDS)
	music_delay_seconds = origin_delay + music_start_seconds - origin_start


## Moves the music block's right edge: where in the song it stops.
func trim_music_end(end_in_song: float) -> void:
	music_end_seconds = clampf(end_in_song, music_start_seconds + MIN_CLIP_SECONDS, music_seconds)


## What the studio imports: each clip as a piece, in seconds with a dot ("12.500").
func to_choice() -> ReelsImportChoice:
	var choice: ReelsImportChoice = ReelsImportChoice.new()
	for clip: Clip in clips:
		var piece: ReelsImportChoice.Piece = ReelsImportChoice.Piece.new()
		piece.video_path = clip.video_path
		piece.start_text = "%.3f" % clip.start_seconds
		piece.end_text = "%.3f" % clip.end_seconds
		choice.pieces.append(piece)
	choice.voice_path = narration_path
	choice.sound = sound
	choice.sound.music_path = music_path
	choice.music_start_seconds = music_start_seconds
	# The whole rest of the song needs no end (the studio plays it to the take's end).
	choice.music_end_seconds = music_end_seconds if music_end_seconds < music_seconds - 0.01 else -1.0
	choice.music_delay_seconds = music_delay_seconds
	return choice
