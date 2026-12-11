class_name ReelsTimelineProject
extends RefCounted

## What the Reels editor is making, all on one clock (the take's, from 0): the videos one
## after the other, each a piece of its file; the narration the same way (recorded in one
## go or bit by bit), from 0; and the music, the piece of the song chosen, coming in when
## chosen. The take lasts as long as the videos or the narration, whichever is longer:
## when the narration is longer, video is missing at the end (the last frame would hold
## still). It becomes a ReelsImportChoice for the studio.

const MIN_CLIP_SECONDS: float = 0.5

## The two tracks made of pieces of files; both are cut, split and emptied the same way.
enum Track { VIDEO, NARRATION }


## One piece on a track: the part [start_seconds, end_seconds] of its file.
class Clip:
	extends RefCounted

	var path: String = ""
	## The whole file's length.
	var source_seconds: float = 0.0
	var start_seconds: float = 0.0
	var end_seconds: float = 0.0
	## The whole file's frames (a video) or waveform (a narration); null until prepared.
	var picture: Texture2D = null

	func seconds() -> float:
		return end_seconds - start_seconds


var clips: Array[Clip] = []
var narrations: Array[Clip] = []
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


func track(which: Track) -> Array[Clip]:
	return clips if which == Track.VIDEO else narrations


func track_seconds(which: Track) -> float:
	var total: float = 0.0
	for clip: Clip in track(which):
		total += clip.seconds()
	return total


func video_seconds() -> float:
	return track_seconds(Track.VIDEO)


func narration_seconds() -> float:
	return track_seconds(Track.NARRATION)


## The take's length.
func seconds() -> float:
	return maxf(video_seconds(), narration_seconds())


func missing_video_seconds() -> float:
	return seconds() - video_seconds()


## Where the piece starts on the take's clock.
func clip_start(which: Track, index: int) -> float:
	var pieces: Array[Clip] = track(which)
	var start: float = 0.0
	for clip_index: int in index:
		start += pieces[clip_index].seconds()
	return start


## The piece playing at this second of the take, or -1 past the last one.
func clip_index_at(which: Track, seconds_in_take: float) -> int:
	var pieces: Array[Clip] = track(which)
	var clip_end: float = 0.0
	for index: int in pieces.size():
		clip_end += pieces[index].seconds()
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


## Adds a whole file at the end of the track.
func add_clip(which: Track, path: String, source_seconds: float, picture: Texture2D) -> Clip:
	var clip: Clip = Clip.new()
	clip.path = path
	clip.source_seconds = source_seconds
	clip.end_seconds = source_seconds
	clip.picture = picture
	track(which).append(clip)
	return clip


## Cuts the piece under this second in two, both long enough. False when it cannot.
func split_at(which: Track, seconds_in_take: float) -> bool:
	var index: int = clip_index_at(which, seconds_in_take)
	if index < 0:
		return false
	var pieces: Array[Clip] = track(which)
	var clip: Clip = pieces[index]
	var cut_in_file: float = clip.start_seconds + seconds_in_take - clip_start(which, index)
	if cut_in_file - clip.start_seconds < MIN_CLIP_SECONDS or clip.end_seconds - cut_in_file < MIN_CLIP_SECONDS:
		return false
	var second_half: Clip = Clip.new()
	second_half.path = clip.path
	second_half.source_seconds = clip.source_seconds
	second_half.start_seconds = cut_in_file
	second_half.end_seconds = clip.end_seconds
	second_half.picture = clip.picture
	clip.end_seconds = cut_in_file
	pieces.insert(index + 1, second_half)
	return true


func remove_clip(which: Track, index: int) -> void:
	var pieces: Array[Clip] = track(which)
	if index >= 0 and index < pieces.size():
		pieces.remove_at(index)


## Takes the piece at from_index out and puts it back so it ends up at to_index; the
## pieces after it follow, still one after the other. False when nothing moves.
func move_clip(which: Track, from_index: int, to_index: int) -> bool:
	var pieces: Array[Clip] = track(which)
	if from_index < 0 or from_index >= pieces.size():
		return false
	var target_index: int = clampi(to_index, 0, pieces.size() - 1)
	if target_index == from_index:
		return false
	var moved: Clip = pieces[from_index]
	pieces.remove_at(from_index)
	pieces.insert(target_index, moved)
	return true


## Where the piece at index would end up if it were dropped with its middle at this
## second of the take: after every other piece whose middle comes before.
func drop_index(which: Track, index: int, middle_seconds: float) -> int:
	var pieces: Array[Clip] = track(which)
	var target_index: int = 0
	for other_index: int in pieces.size():
		if other_index == index:
			continue
		var other_middle: float = clip_start(which, other_index) + pieces[other_index].seconds() / 2.0
		if other_middle < middle_seconds:
			target_index += 1
	return target_index


## Moves one edge of a piece, keeping it at least MIN_CLIP_SECONDS long and inside its file.
func trim_clip_start(which: Track, index: int, start_in_file: float) -> void:
	var clip: Clip = track(which)[index]
	clip.start_seconds = clampf(start_in_file, 0.0, clip.end_seconds - MIN_CLIP_SECONDS)


func trim_clip_end(which: Track, index: int, end_in_file: float) -> void:
	var clip: Clip = track(which)[index]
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


## What the studio imports: each piece in seconds with a dot ("12.500").
func to_choice() -> ReelsImportChoice:
	var choice: ReelsImportChoice = ReelsImportChoice.new()
	choice.pieces = _pieces_of(clips)
	choice.voice_pieces = _pieces_of(narrations)
	choice.sound = sound
	choice.sound.music_path = music_path
	choice.music_start_seconds = music_start_seconds
	# The whole rest of the song needs no end (the studio plays it to the take's end).
	choice.music_end_seconds = music_end_seconds if music_end_seconds < music_seconds - 0.01 else -1.0
	choice.music_delay_seconds = music_delay_seconds
	return choice


static func _pieces_of(pieces: Array[Clip]) -> Array[ReelsImportChoice.Piece]:
	var chosen: Array[ReelsImportChoice.Piece] = []
	for clip: Clip in pieces:
		var piece: ReelsImportChoice.Piece = ReelsImportChoice.Piece.new()
		piece.path = clip.path
		piece.start_text = "%.3f" % clip.start_seconds
		piece.end_text = "%.3f" % clip.end_seconds
		chosen.append(piece)
	return chosen
