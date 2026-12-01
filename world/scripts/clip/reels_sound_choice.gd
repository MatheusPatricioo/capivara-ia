class_name ReelsSoundChoice
extends RefCounted

## What her creator chose for a take's sound: the music and how loud each sound plays, in
## percent of its normal level. The studio keeps the volumes in the take's mixagem.json;
## this only carries them to the studio's command line.

const DEFAULT_VOICE_PERCENT: int = 100
const DEFAULT_SCENE_PERCENT: int = 100
## A song is mastered much louder than a voice: at 20% it sits under the narration.
const DEFAULT_MUSIC_PERCENT: int = 20
const MAX_PERCENT: int = 200

## A new song for the take, or "" to keep what it has.
var music_path: String = ""
## Takes the take's music out (when no new song was chosen).
var removes_music: bool = false
var voice_percent: int = DEFAULT_VOICE_PERCENT
## The video's own sound, or the game's for a take recorded in the world.
var scene_percent: int = DEFAULT_SCENE_PERCENT
var music_percent: int = DEFAULT_MUSIC_PERCENT


## The options of python -m studio.edit_reels (and of studio.import_reels, which never
## removes music: a new take has none yet).
func to_arguments() -> PackedStringArray:
	var arguments: PackedStringArray = [
		"--volume-voz", str(voice_percent),
		"--volume-video", str(scene_percent),
		"--volume-musica", str(music_percent),
	]
	if not music_path.is_empty():
		arguments.append_array(["--musica", music_path])
	elif removes_music:
		arguments.append("--sem-musica")
	return arguments
