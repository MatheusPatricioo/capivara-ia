class_name ReelsImportChoice
extends RefCounted

## Everything chosen in the Reels editor: the videos and the narration's recordings (each
## with its piece) and the sound. It only carries them to the studio's command line, which python -m
## studio.import_reels, studio.plan_import and studio.preview_import all take the same way.


## One video or recording and the piece of it that goes into the take.
class Piece:
	extends RefCounted

	var path: String = ""
	## As typed, in seconds ("12", "12,5"); "" is from the start / to the end. The studio
	## reads and checks them.
	var start_text: String = ""
	var end_text: String = ""

	func is_cut() -> bool:
		return not start_text.strip_edges().is_empty() or not end_text.strip_edges().is_empty()


## The videos, in the order they play.
var pieces: Array[Piece] = []
## The narration recorded apart, in the order its recordings play; none: the video's own
## sound is the narration.
var voice_pieces: Array[Piece] = []
var sound: ReelsSoundChoice = ReelsSoundChoice.new()
## Where in the song the music starts (only for an import: --musica-de).
var music_start_seconds: float = 0.0
## Where in the song it stops, fading out (--musica-ate); negative: it plays on.
var music_end_seconds: float = -1.0
## How far into the take it comes in (--musica-em).
var music_delay_seconds: float = 0.0


## Everything, for the import and the preview.
func to_arguments() -> PackedStringArray:
	var arguments: PackedStringArray = plan_arguments()
	arguments.append_array(sound.to_arguments())
	if not sound.music_path.is_empty():
		if music_start_seconds > 0.0:
			arguments.append_array(["--musica-de", "%.3f" % music_start_seconds])
		if music_end_seconds >= 0.0:
			arguments.append_array(["--musica-ate", "%.3f" % music_end_seconds])
		if music_delay_seconds > 0.0:
			arguments.append_array(["--musica-em", "%.3f" % music_delay_seconds])
	return arguments


## Only what changes the take's length: the videos first, then "--trecho N DE-ATE" for
## each cut one (counted from 1), then each recording ("--audio") and its cut
## ("--trecho-audio N DE-ATE"). The music and the volumes do not.
func plan_arguments() -> PackedStringArray:
	var arguments: PackedStringArray = []
	for piece: Piece in pieces:
		arguments.append(piece.path)
	arguments.append_array(_range_arguments(pieces, "--trecho"))
	for piece: Piece in voice_pieces:
		arguments.append_array(["--audio", piece.path])
	arguments.append_array(_range_arguments(voice_pieces, "--trecho-audio"))
	return arguments


static func _range_arguments(cut_pieces: Array[Piece], flag: String) -> PackedStringArray:
	var arguments: PackedStringArray = []
	for index: int in cut_pieces.size():
		var piece: Piece = cut_pieces[index]
		if piece.is_cut():
			var piece_range: String = "%s-%s" % [piece.start_text.strip_edges(), piece.end_text.strip_edges()]
			arguments.append_array([flag, str(index + 1), piece_range])
	return arguments
