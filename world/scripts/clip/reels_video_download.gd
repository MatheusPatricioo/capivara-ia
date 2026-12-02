class_name ReelsVideoDownload
extends RefCounted

## Saves a copy of a take's final MP4 wherever her creator chooses, from the review screen:
## to keep it, or to bring it back later through "Importar vídeo" and change it there.
## The take's own files are only read.

## The copy was saved at destination_path.
signal saved(destination_path: String)
signal failed(reason: String)

const VIDEO_FILTERS: PackedStringArray = ["*.mp4 ; Vídeo MP4"]

var _last_directory: String = ""


## Opens the Windows "save as" window; host keeps the window while it is open.
func choose_destination(host: Node, video_path: String) -> void:
	if not FileAccess.file_exists(video_path):
		failed.emit("não achei o vídeo final deste take")
		return
	var save_window: FileDialog = FileDialog.new()
	save_window.use_native_dialog = true
	save_window.access = FileDialog.ACCESS_FILESYSTEM
	save_window.file_mode = FileDialog.FILE_MODE_SAVE_FILE
	save_window.filters = VIDEO_FILTERS
	save_window.current_file = video_path.get_file()
	if not _last_directory.is_empty():
		save_window.current_dir = _last_directory
	save_window.file_selected.connect(func(destination_path: String) -> void:
		_copy(video_path, destination_path))
	# Freed when it closes, chosen or cancelled.
	save_window.visibility_changed.connect(func() -> void:
		if not save_window.visible:
			save_window.queue_free())
	host.add_child(save_window)
	save_window.popup_centered_ratio(0.6)


func _copy(video_path: String, destination_path: String) -> void:
	var destination: String = _with_mp4_extension(destination_path)
	_last_directory = destination.get_base_dir()
	var error: Error = DirAccess.copy_absolute(video_path, destination)
	if error != OK:
		failed.emit(error_string(error))
		return
	saved.emit(destination)


static func _with_mp4_extension(path: String) -> String:
	if path.get_extension().to_lower() == "mp4":
		return path
	return path + ".mp4"
