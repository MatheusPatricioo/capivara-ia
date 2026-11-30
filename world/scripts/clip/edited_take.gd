class_name EditedTake
extends RefCounted

## What the studio made from a narrated Reels take, all in the take's clip folder.

## The captioned MP4: the video that is posted.
var final_path: String = ""
## The same video in Ogg Theora, the format Godot plays, for the review screen.
var review_video_path: String = ""
## What her creator said in the take, for her post suggestion.
var narration_text_path: String = ""
## False when a caption check failed: the video exists, but its frames deserve a look.
var passed: bool = true


func folder_path() -> String:
	return final_path.get_base_dir()


func folder_name() -> String:
	return folder_path().get_file()


## The narration, or "" when its file cannot be read.
func narration() -> String:
	if not FileAccess.file_exists(narration_text_path):
		return ""
	return FileAccess.get_file_as_string(narration_text_path).strip_edges()
