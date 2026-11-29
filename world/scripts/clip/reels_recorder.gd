class_name ReelsRecorder
extends Node

## Records the clean vertical picture of Reels mode, with the game's sound, into an MP4.
##
## Video: every frame the SubViewport's image is read from the video card and its raw
## pixels are piped into ffmpeg, which encodes H.264 while the game runs. Frames follow a
## real-time clock at FPS: when the game draws slower, the last image is repeated, so the
## video keeps the real pace and stays in sync with the sound. A thread writes to the pipe,
## so the game does not wait for ffmpeg on every frame.
## Sound: an AudioEffectRecord on the Master bus, saved as a WAV when the recording stops.
## Then ffmpeg joins both into the final MP4 (in another thread) and the parts are deleted.
##
## The folder comes from CAPYBARA_CLIPS_DIR (D:/clipes by default, like record_clip.ps1)
## and ffmpeg from FFMPEG_PATH (the PATH by default).

## The file is ready (output_path), or the recording could not be made (reason, in Portuguese).
signal saved(output_path: String)
signal failed(reason: String)

const FPS: int = 30
const CLIPS_DIR_ENVIRONMENT_VARIABLE: String = "CAPYBARA_CLIPS_DIR"
const DEFAULT_CLIPS_DIR: String = "D:/clipes"
const FFMPEG_ENVIRONMENT_VARIABLE: String = "FFMPEG_PATH"
const DEFAULT_FFMPEG: String = "ffmpeg"
const MASTER_BUS: int = 0
## Raw frames waiting for the pipe. Each one is about 6 MB (1080x1920 RGB): past this the
## game waits for ffmpeg instead of filling the memory.
const MAX_QUEUED_FRAMES: int = 8
## After a long hitch, at most this many copies of one image, so a freeze is not a flood.
const MAX_REPEATED_FRAMES: int = 5
const PROCESS_POLL_MSEC: int = 50
const MICROSECONDS_PER_SECOND: float = 1_000_000.0

var _viewport: SubViewport = null
var _is_recording: bool = false
var _started_at_usec: int = 0
var _frames_sent: int = 0
var _ffmpeg_pid: int = -1
var _pipe: FileAccess = null
var _audio_recorder: AudioEffectRecord = null
var _part_paths: Dictionary = {}

var _writer: Thread = null
var _finisher: Thread = null
var _queue: Array[PackedByteArray] = []
var _queue_mutex: Mutex = Mutex.new()
var _frame_ready: Semaphore = Semaphore.new()
var _is_stopping: bool = false


func is_recording() -> bool:
	return _is_recording


## True while ffmpeg joins the video and the sound of the last recording.
func is_saving() -> bool:
	return _finisher != null and _finisher.is_alive()


## Starts recording the picture of viewport. ffmpeg starts with the first frame, when the
## image's pixel format is known.
func start(viewport: SubViewport) -> void:
	if _is_recording or is_saving():
		return
	var clips_dir: String = _clips_dir()
	if DirAccess.make_dir_recursive_absolute(clips_dir) != OK:
		failed.emit("Não consegui criar a pasta %s" % clips_dir)
		return
	_part_paths = _paths_for_new_clip(clips_dir)
	_viewport = viewport
	_frames_sent = 0
	_ffmpeg_pid = -1
	_pipe = null
	_start_audio()
	_started_at_usec = Time.get_ticks_usec()
	_is_recording = true


## Stops recording; saved or failed is emitted when the MP4 is ready.
func stop() -> void:
	if not _is_recording:
		return
	_is_recording = false
	var audio_path: String = _save_audio()
	_close_video()
	if _ffmpeg_pid == -1:
		failed.emit("Nenhum quadro foi gravado")
		return
	_finisher = Thread.new()
	_finisher.start(_finish.bind(_ffmpeg_pid, audio_path, _part_paths))


func _process(_delta: float) -> void:
	if not _is_recording:
		return
	var elapsed_seconds: float = (Time.get_ticks_usec() - _started_at_usec) / MICROSECONDS_PER_SECOND
	var frames_due: int = mini(int(elapsed_seconds * FPS) + 1 - _frames_sent, MAX_REPEATED_FRAMES)
	if frames_due <= 0:
		return
	var image: Image = _viewport.get_texture().get_image()
	if _pipe == null and not _start_video(image):
		_is_recording = false
		_discard_audio()
		failed.emit("Não encontrei o ffmpeg (instale ou defina %s)" % FFMPEG_ENVIRONMENT_VARIABLE)
		return
	var pixels: PackedByteArray = image.get_data()
	for _copy: int in frames_due:
		_queue_frame(pixels)
	_frames_sent += frames_due


## Closing the game while recording still saves the clip, before the game goes away.
func _exit_tree() -> void:
	if _is_recording:
		stop()
	_join_finisher()


func _start_video(first_image: Image) -> bool:
	var pixel_format: String = "rgba" if first_image.get_format() == Image.FORMAT_RGBA8 else "rgb24"
	if first_image.get_format() not in [Image.FORMAT_RGBA8, Image.FORMAT_RGB8]:
		push_warning("Unexpected viewport image format: %d" % first_image.get_format())
		return false
	var arguments: PackedStringArray = [
		"-y", "-loglevel", "error", "-nostats",
		"-f", "rawvideo",
		"-pixel_format", pixel_format,
		"-video_size", "%dx%d" % [first_image.get_width(), first_image.get_height()],
		"-framerate", str(FPS),
		"-i", "-",
		"-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
		_part_paths["video"],
	]
	var process: Dictionary = OS.execute_with_pipe(_ffmpeg_path(), arguments, false)
	if process.is_empty():
		return false
	_pipe = process["stdio"]
	_ffmpeg_pid = process["pid"]
	_is_stopping = false
	_queue.clear()
	_writer = Thread.new()
	_writer.start(_write_frames)
	return true


## Waits while the queue is full: then ffmpeg is slower than the game, and the game slows
## down instead of losing frames (lost frames would push the sound out of sync).
func _queue_frame(pixels: PackedByteArray) -> void:
	while _queued_frame_count() >= MAX_QUEUED_FRAMES:
		OS.delay_msec(1)
	_queue_mutex.lock()
	_queue.append(pixels)
	_queue_mutex.unlock()
	_frame_ready.post()


func _queued_frame_count() -> int:
	_queue_mutex.lock()
	var count: int = _queue.size()
	_queue_mutex.unlock()
	return count


## Runs in the writer thread until stop: every queued frame is written before it ends.
func _write_frames() -> void:
	while true:
		_frame_ready.wait()
		_queue_mutex.lock()
		var has_frame: bool = not _queue.is_empty()
		var pixels: PackedByteArray = _queue.pop_front() if has_frame else PackedByteArray()
		var is_done: bool = _is_stopping and not has_frame
		_queue_mutex.unlock()
		if is_done:
			return
		if has_frame:
			_pipe.store_buffer(pixels)


## Lets the writer empty the queue, then closes the pipe: ffmpeg sees the end of the video.
func _close_video() -> void:
	if _writer == null:
		return
	_queue_mutex.lock()
	_is_stopping = true
	_queue_mutex.unlock()
	_frame_ready.post()
	_writer.wait_to_finish()
	_writer = null
	_pipe.close()
	_pipe = null


## Runs in the finisher thread: waits for the video, joins the sound and cleans up.
func _finish(ffmpeg_pid: int, audio_path: String, part_paths: Dictionary) -> void:
	while OS.is_process_running(ffmpeg_pid):
		OS.delay_msec(PROCESS_POLL_MSEC)
	var video_path: String = part_paths["video"]
	var output_path: String = part_paths["output"]
	if not FileAccess.file_exists(video_path):
		_report_failure.call_deferred("O ffmpeg não gerou o vídeo")
		return
	var exit_code: int = OS.execute(_ffmpeg_path(), _join_arguments(video_path, audio_path, output_path))
	DirAccess.remove_absolute(video_path)
	if not audio_path.is_empty():
		DirAccess.remove_absolute(audio_path)
	if exit_code != 0:
		_report_failure.call_deferred("O ffmpeg não conseguiu juntar vídeo e som")
		return
	_report_saved.call_deferred(output_path)


## Without sound, the video is only moved into an MP4 ready for the phone.
func _join_arguments(video_path: String, audio_path: String, output_path: String) -> PackedStringArray:
	var arguments: PackedStringArray = ["-y", "-loglevel", "error", "-i", video_path]
	if not audio_path.is_empty():
		arguments.append_array(["-i", audio_path, "-c:a", "aac", "-b:a", "192k", "-shortest"])
	arguments.append_array(["-c:v", "copy", "-movflags", "+faststart", output_path])
	return arguments


func _report_saved(output_path: String) -> void:
	_join_finisher()
	saved.emit(output_path)


func _report_failure(reason: String) -> void:
	_join_finisher()
	failed.emit(reason)


## Waits for the finisher thread, if one was started and not joined yet.
func _join_finisher() -> void:
	if _finisher != null and _finisher.is_started():
		_finisher.wait_to_finish()
	_finisher = null


func _start_audio() -> void:
	_audio_recorder = AudioEffectRecord.new()
	AudioServer.add_bus_effect(MASTER_BUS, _audio_recorder)
	_audio_recorder.set_recording_active(true)


## The path of the WAV, or "" when no sound was recorded.
func _save_audio() -> String:
	if _audio_recorder == null:
		return ""
	_audio_recorder.set_recording_active(false)
	var recording: AudioStreamWAV = _audio_recorder.get_recording()
	_discard_audio()
	if recording == null:
		return ""
	var audio_path: String = _part_paths["audio"]
	if recording.save_to_wav(audio_path) != OK:
		push_warning("Could not save the clip's sound to %s" % audio_path)
		return ""
	return audio_path


func _discard_audio() -> void:
	if _audio_recorder == null:
		return
	_audio_recorder.set_recording_active(false)
	for effect_index: int in AudioServer.get_bus_effect_count(MASTER_BUS):
		if AudioServer.get_bus_effect(MASTER_BUS, effect_index) == _audio_recorder:
			AudioServer.remove_bus_effect(MASTER_BUS, effect_index)
			break
	_audio_recorder = null


static func _clips_dir() -> String:
	var custom_dir: String = OS.get_environment(CLIPS_DIR_ENVIRONMENT_VARIABLE)
	return custom_dir if not custom_dir.is_empty() else DEFAULT_CLIPS_DIR


static func _ffmpeg_path() -> String:
	var custom_path: String = OS.get_environment(FFMPEG_ENVIRONMENT_VARIABLE)
	return custom_path if not custom_path.is_empty() else DEFAULT_FFMPEG


## Named after the moment it starts, like reels-2026-11-29-153012.mp4. The parts sit next
## to it until ffmpeg joins them.
static func _paths_for_new_clip(clips_dir: String) -> Dictionary:
	var moment: String = Time.get_datetime_string_from_system().replace("T", "-").replace(":", "")
	var base_path: String = clips_dir.path_join("reels-%s" % moment)
	return {
		"video": base_path + ".video.part.mp4",
		"audio": base_path + ".audio.part.wav",
		"output": base_path + ".mp4",
	}
