class_name CaptionFile
extends RefCounted

## Reads and writes the studio's legenda.srt, so her creator can fix its words on the
## review screen. Only the text of each block changes: its times stay the ones Whisper
## heard. The studio then burns the corrected file in (studio.captions.parse_srt reads it).
##
## An SRT block: its number, "start --> end" and the text, with blank lines between blocks:
##     1
##     00:00:01,170 --> 00:00:02,970
##     Deixei uma capivara sozinha

const FILE_NAME: String = "legenda.srt"
const TIMING_PATTERN: String = "(\\d+):(\\d+):(\\d+)[,.](\\d+)\\s*-->\\s*(\\d+):(\\d+):(\\d+)[,.](\\d+)"


class Block:
	var start_seconds: float = 0.0
	var end_seconds: float = 0.0
	var text: String = ""


static func path_in(folder_path: String) -> String:
	return folder_path.path_join(FILE_NAME)


## The blocks of the file, or none when it cannot be read.
static func read(path: String) -> Array[Block]:
	if not FileAccess.file_exists(path):
		return []
	return parse(FileAccess.get_file_as_string(path))


## Tolerant like the studio: blank lines, a dot in the times, text over several lines.
static func parse(srt_text: String) -> Array[Block]:
	var timing: RegEx = RegEx.create_from_string(TIMING_PATTERN)
	var blocks: Array[Block] = []
	for entry: String in _entries_of(srt_text):
		var lines: PackedStringArray = []
		for line: String in entry.split("\n"):
			if not line.strip_edges().is_empty():
				lines.append(line.strip_edges())
		for index: int in lines.size():
			var found: RegExMatch = timing.search(lines[index])
			if found == null:
				continue
			var block: Block = Block.new()
			block.start_seconds = _seconds_of(found, 1)
			block.end_seconds = _seconds_of(found, 5)
			block.text = " ".join(lines.slice(index + 1))
			if not block.text.is_empty():
				blocks.append(block)
			break
	return blocks


## Blocks left empty are dropped: that stretch of the video goes without a caption.
static func format(blocks: Array[Block]) -> String:
	var entries: PackedStringArray = []
	for block: Block in blocks:
		var text: String = block.text.strip_edges()
		if text.is_empty():
			continue
		entries.append("%d\n%s --> %s\n%s\n" % [entries.size() + 1, _srt_time(block.start_seconds), _srt_time(block.end_seconds), text])
	return "\n".join(entries)


static func write(path: String, blocks: Array[Block]) -> Error:
	var file: FileAccess = FileAccess.open(path, FileAccess.WRITE)
	if file == null:
		return FileAccess.get_open_error()
	file.store_string(format(blocks))
	file.close()
	return OK


## "00:00:01,170" for 1.17 s.
static func _srt_time(seconds: float) -> String:
	var total_milliseconds: int = roundi(seconds * 1000.0)
	@warning_ignore("integer_division")
	var whole_seconds: int = total_milliseconds / 1000
	@warning_ignore("integer_division")
	var hours: int = whole_seconds / 3600
	@warning_ignore("integer_division")
	var minutes: int = (whole_seconds % 3600) / 60
	return "%02d:%02d:%02d,%03d" % [hours, minutes, whole_seconds % 60, total_milliseconds % 1000]


static func _seconds_of(found: RegExMatch, first_group: int) -> float:
	var hours: int = found.get_string(first_group).to_int()
	var minutes: int = found.get_string(first_group + 1).to_int()
	var seconds: int = found.get_string(first_group + 2).to_int()
	var milliseconds: int = found.get_string(first_group + 3).to_int()
	return hours * 3600.0 + minutes * 60.0 + seconds + milliseconds / 1000.0


## Blocks are separated by blank lines (spaces allowed).
static func _entries_of(srt_text: String) -> PackedStringArray:
	var entries: PackedStringArray = []
	var current: PackedStringArray = []
	for line: String in srt_text.replace("\r", "").split("\n"):
		if line.strip_edges().is_empty():
			if not current.is_empty():
				entries.append("\n".join(current))
				current.clear()
		else:
			current.append(line)
	if not current.is_empty():
		entries.append("\n".join(current))
	return entries
