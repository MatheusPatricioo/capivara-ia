class_name ReelsTakeFiles
extends RefCounted

## Every file of a Reels take on disk, given its MP4 (reels-<moment>.mp4): the parts the
## recorder keeps next to it (silent video, game sound, voice), the music an imported take
## may have, and the folder the studio makes when it captions it (reels-<moment>/).

const PART_SUFFIXES: PackedStringArray = [
	".mp4", ".video.mp4", ".game.wav", ".voice.wav", ".music.wav"
]
## A process that was just killed may still hold its files for a moment.
const TRASH_ATTEMPTS: int = 5
const TRASH_RETRY_MSEC: int = 200


## The take's files and folder that exist now.
static func paths_of(take_path: String) -> PackedStringArray:
	var base_path: String = take_path.get_basename()
	var paths: PackedStringArray = []
	for suffix: String in PART_SUFFIXES:
		if FileAccess.file_exists(base_path + suffix):
			paths.append(base_path + suffix)
	if DirAccess.dir_exists_absolute(base_path):
		paths.append(base_path)
	return paths


## Moves the whole take to the Recycle Bin (it can be brought back from there). Returns how
## many files or folders could not be moved. Safe to call from a thread.
static func move_to_trash(take_path: String) -> int:
	var left_behind: int = 0
	for path: String in paths_of(take_path):
		if not _trash_with_retries(path):
			push_warning("Could not move %s to the Recycle Bin" % path)
			left_behind += 1
	return left_behind


static func _trash_with_retries(path: String) -> bool:
	for attempt: int in TRASH_ATTEMPTS:
		if OS.move_to_trash(path) == OK:
			return true
		OS.delay_msec(TRASH_RETRY_MSEC)
	return false
