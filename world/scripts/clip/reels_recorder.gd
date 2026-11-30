class_name ReelsRecorder
extends Node

## Records the clean vertical picture of Reels mode, with the game's sound and her
## creator's voice, into an MP4.
##
## Video: every frame the SubViewport's image is read from the video card and its raw
## pixels are piped into ffmpeg, which encodes H.264 while the game runs. Frames follow a
## real-time clock at FPS: when the game draws slower, the last image is repeated, so the
## video keeps the real pace and stays in sync with the sound. A thread writes to the pipe,
## so the game does not wait for ffmpeg on every frame.
## Sound: an AudioEffectRecord on the Master bus (the game) and one on the microphone bus
## (ReelsMicrophone, the voice). Both start and stop in the same frame as the video clock,
## so the three parts share the same zero and the same end.
## Then ffmpeg joins them into the final MP4 (in another thread): a shorter sound is only
## padded with silence at its end, never at its start, and the voice can be moved by
## MIC_OFFSET_MS to undo the microphone's input delay. The parts are kept next to the MP4.
##
## The click of the button (or the key) that starts or stops a take is left out: the take
## begins CLICK_GUARD_SECONDS after the press, and its last CLICK_GUARD_SECONDS are cut on
## stop (the last frames are held back from ffmpeg, and the same stretch is cut from the
## end of both sounds), so the parts kept for the studio are clean too.
##
## The folder comes from CLIPS_DIR (D:/clipes by default, like record_clip.ps1 and the studio)
## and ffmpeg from FFMPEG_PATH (the PATH by default).

## The file is ready (output_path), or the recording could not be made (reason, in Portuguese).
signal saved(output_path: String)
signal failed(reason: String)
## A take thrown away with discard() is gone (in the Recycle Bin): a new one may start.
signal discarded

const FPS: int = 30
const CLIPS_DIR_ENVIRONMENT_VARIABLE: String = "CLIPS_DIR"
const DEFAULT_CLIPS_DIR: String = "D:/clipes"
const FFMPEG_ENVIRONMENT_VARIABLE: String = "FFMPEG_PATH"
const DEFAULT_FFMPEG: String = "ffmpeg"
const MIC_OFFSET_ENVIRONMENT_VARIABLE: String = "MIC_OFFSET_MS"
const MASTER_BUS: int = 0
## The game sound sits under the voice, so the narration leads.
const GAME_UNDER_VOICE_DB: float = -8.0
## A sound whose length differs from the video by more than this is reported in the log.
const MAX_LENGTH_MISMATCH_SECONDS: float = 0.1
const MILLISECONDS_PER_SECOND: float = 1000.0
## Long enough for the sound of a mouse click or a key press to pass.
const CLICK_GUARD_SECONDS: float = 0.1
const CLICK_GUARD_FRAMES: int = 3
## Raw frames waiting for the pipe. Each one is about 6 MB (1080x1920 RGB): past this the
## game waits for ffmpeg instead of filling the memory.
const MAX_QUEUED_FRAMES: int = 8
const PROCESS_POLL_MSEC: int = 50
const MICROSECONDS_PER_SECOND: float = 1_000_000.0

var _viewport: SubViewport = null
var _is_recording: bool = false
## Between the press and the real start, CLICK_GUARD_SECONDS later.
var _is_waiting_to_start: bool = false
## The newest frames, held back from ffmpeg until CLICK_GUARD_FRAMES newer ones exist:
## on stop, the ones still held (the press of the stop) are dropped.
var _held_frames: Array[PackedByteArray] = []
var _frames_written: int = 0
var _started_at_usec: int = 0
var _frames_sent: int = 0
var _ffmpeg_pid: int = -1
var _pipe: FileAccess = null
var _audio_recorder: AudioEffectRecord = null
## Optional: without it the take has only the game sound.
var microphone: ReelsMicrophone = null
var _part_paths: Dictionary = {}

var _writer: Thread = null
var _finisher: Thread = null
var _queue: Array[PackedByteArray] = []
var _queue_mutex: Mutex = Mutex.new()
var _frame_ready: Semaphore = Semaphore.new()
var _is_stopping: bool = false


## True from the press that starts a take until the press that stops it.
func is_recording() -> bool:
	return _is_recording or _is_waiting_to_start


## True while ffmpeg joins the video and the sound of the last recording.
func is_saving() -> bool:
	return _finisher != null and _finisher.is_alive()


## Starts recording the picture of viewport, CLICK_GUARD_SECONDS from now. ffmpeg starts
## with the first frame, when the image's pixel format is known.
func start(viewport: SubViewport) -> void:
	if is_recording() or is_saving():
		return
	_is_waiting_to_start = true
	get_tree().create_timer(CLICK_GUARD_SECONDS).timeout.connect(_begin.bind(viewport))


func _begin(viewport: SubViewport) -> void:
	if not _is_waiting_to_start:
		return
	_is_waiting_to_start = false
	var clips_dir: String = _clips_dir()
	if DirAccess.make_dir_recursive_absolute(clips_dir) != OK:
		failed.emit("Não consegui criar a pasta %s" % clips_dir)
		return
	_part_paths = _paths_for_new_clip(clips_dir)
	_viewport = viewport
	_frames_sent = 0
	_frames_written = 0
	_held_frames.clear()
	_ffmpeg_pid = -1
	_pipe = null
	_start_audio()
	if microphone != null:
		microphone.start_take()
	_started_at_usec = Time.get_ticks_usec()
	_is_recording = true


## Stops recording; saved or failed is emitted when the MP4 is ready.
func stop() -> void:
	if _is_waiting_to_start:
		_is_waiting_to_start = false
		# Deferred: the caller shows "Salvando…" right after stop(), and this must come after it.
		failed.emit.call_deferred("Gravação curta demais")
		return
	if not _is_recording:
		return
	_is_recording = false
	var voice: AudioStreamWAV = microphone.finish_take() if microphone != null else null
	var cut_seconds: float = float(_held_frames.size()) / FPS
	_held_frames.clear()
	var game_audio_path: String = _save_audio(cut_seconds)
	var video_seconds: float = float(_frames_written) / FPS
	var voice_path: String = _save_wav(without_end(voice, cut_seconds), _part_paths["voice"], video_seconds)
	_close_video()
	if _ffmpeg_pid == -1:
		failed.emit("Nenhum quadro foi gravado")
		return
	var sounds: Dictionary = {"game": game_audio_path, "voice": voice_path}
	_finisher = Thread.new()
	_finisher.start(_finish.bind(_ffmpeg_pid, sounds, video_seconds, _part_paths))


## Stops recording without saving: the parts written so far go to the Recycle Bin and
## discarded is emitted when they are gone. For a take her creator will not use.
func discard() -> void:
	if _is_waiting_to_start:
		_is_waiting_to_start = false
		discarded.emit.call_deferred()
		return
	if not _is_recording:
		return
	_is_recording = false
	if microphone != null:
		microphone.finish_take()
	_held_frames.clear()
	_discard_audio()
	_close_video()
	_finisher = Thread.new()
	_finisher.start(_throw_away.bind(_ffmpeg_pid, _part_paths["output"]))


## Runs in the finisher thread: ffmpeg closes the silent video first, then it can go.
func _throw_away(ffmpeg_pid: int, output_path: String) -> void:
	while ffmpeg_pid != -1 and OS.is_process_running(ffmpeg_pid):
		OS.delay_msec(PROCESS_POLL_MSEC)
	ReelsTakeFiles.move_to_trash(output_path)
	_report_discarded.call_deferred()


func _report_discarded() -> void:
	_join_finisher()
	discarded.emit()


func _process(_delta: float) -> void:
	if not _is_recording:
		return
	var elapsed_seconds: float = (Time.get_ticks_usec() - _started_at_usec) / MICROSECONDS_PER_SECOND
	# Every frame due is sent, even after a long hitch (the frozen image repeats, like a
	# phone recording): dropping some would make the video shorter than the sound.
	var frames_due: int = int(elapsed_seconds * FPS) + 1 - _frames_sent
	if frames_due <= 0:
		return
	var image: Image = _viewport.get_texture().get_image()
	if _pipe == null and not _start_video(image):
		_is_recording = false
		_discard_audio()
		if microphone != null:
			microphone.finish_take()
		failed.emit("Não encontrei o ffmpeg (instale ou defina %s)" % FFMPEG_ENVIRONMENT_VARIABLE)
		return
	var pixels: PackedByteArray = image.get_data()
	for _copy: int in frames_due:
		_hold_frame(pixels)
	_frames_sent += frames_due


func _hold_frame(pixels: PackedByteArray) -> void:
	_held_frames.append(pixels)
	while _held_frames.size() > CLICK_GUARD_FRAMES:
		_queue_frame(_held_frames.pop_front())
		_frames_written += 1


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
	# A blocking pipe: when ffmpeg falls behind, the writer thread waits for it. A
	# non-blocking pipe returns at once without writing, and that frame is lost.
	var process: Dictionary = OS.execute_with_pipe(_ffmpeg_path(), arguments, true)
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


## Runs in the finisher thread: waits for the video, then joins it with the sounds. The
## parts (video, game sound, voice) stay next to the MP4.
func _finish(ffmpeg_pid: int, sounds: Dictionary, video_seconds: float, part_paths: Dictionary) -> void:
	while OS.is_process_running(ffmpeg_pid):
		OS.delay_msec(PROCESS_POLL_MSEC)
	var video_path: String = part_paths["video"]
	var output_path: String = part_paths["output"]
	if not FileAccess.file_exists(video_path):
		_report_failure.call_deferred("O ffmpeg não gerou o vídeo")
		return
	var arguments: PackedStringArray = join_arguments(
		video_path, sounds["game"], sounds["voice"], output_path, video_seconds, _mic_offset_ms()
	)
	var ffmpeg_output: Array = []
	var exit_code: int = OS.execute(_ffmpeg_path(), arguments, ffmpeg_output, true)
	if exit_code != 0:
		push_warning("ffmpeg could not join the parts: %s" % str(ffmpeg_output))
		_report_failure.call_deferred("O ffmpeg não conseguiu juntar vídeo e som")
		return
	_report_saved.call_deferred(output_path)


## The ffmpeg command that joins the parts into the final MP4. Each sound is padded with
## silence at its end up to the video's length, and the output is cut at that length.
## voice_offset_ms > 0 moves the voice earlier (it arrived late from the microphone);
## < 0 moves it later. With both sounds, the game sits under the voice.
static func join_arguments(
	video_path: String,
	game_audio_path: String,
	voice_path: String,
	output_path: String,
	video_seconds: float,
	voice_offset_ms: float,
) -> PackedStringArray:
	var arguments: PackedStringArray = ["-y", "-loglevel", "error", "-i", video_path]
	var filters: PackedStringArray = []
	var labels: PackedStringArray = []
	var has_voice: bool = not voice_path.is_empty()
	var input_index: int = 1
	if not game_audio_path.is_empty():
		arguments.append_array(["-i", game_audio_path])
		var game_volume: String = "volume=%.1fdB," % GAME_UNDER_VOICE_DB if has_voice else ""
		filters.append("[%d:a]%sapad=whole_dur=%.3f[game]" % [input_index, game_volume, video_seconds])
		labels.append("[game]")
		input_index += 1
	if has_voice:
		arguments.append_array(["-i", voice_path])
		var shift: String = _voice_shift_filter(voice_offset_ms)
		filters.append("[%d:a]%sapad=whole_dur=%.3f[voice]" % [input_index, shift, video_seconds])
		labels.append("[voice]")
	if labels.size() == 2:
		filters.append("[game][voice]amix=inputs=2:duration=longest:normalize=0,alimiter=limit=0.95[sound]")
		labels = PackedStringArray(["[sound]"])
	if not labels.is_empty():
		arguments.append_array(["-filter_complex", ";".join(filters), "-map", "0:v", "-map", labels[0]])
		arguments.append_array(["-c:a", "aac", "-b:a", "192k"])
	arguments.append_array(["-c:v", "copy", "-t", "%.3f" % video_seconds, "-movflags", "+faststart", output_path])
	return arguments


static func _voice_shift_filter(voice_offset_ms: float) -> String:
	if voice_offset_ms > 0.0:
		return "atrim=start=%.3f,asetpts=PTS-STARTPTS," % (voice_offset_ms / MILLISECONDS_PER_SECOND)
	if voice_offset_ms < 0.0:
		return "adelay=%d:all=1," % int(-voice_offset_ms)
	return ""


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


## The path of the game sound's WAV without its last cut_seconds, or "" when no sound was
## recorded.
func _save_audio(cut_seconds: float) -> String:
	if _audio_recorder == null:
		return ""
	_audio_recorder.set_recording_active(false)
	var recording: AudioStreamWAV = without_end(_audio_recorder.get_recording(), cut_seconds)
	_discard_audio()
	return _save_wav(recording, _part_paths["game_audio"], float(_frames_written) / FPS)


## A copy of a recorded sound without its last seconds (null stays null).
static func without_end(recording: AudioStreamWAV, seconds: float) -> AudioStreamWAV:
	if recording == null or seconds <= 0.0:
		return recording
	var bytes_per_sample: int = 2 if recording.format == AudioStreamWAV.FORMAT_16_BITS else 1
	var bytes_per_frame: int = bytes_per_sample * (2 if recording.stereo else 1)
	var frames_to_cut: int = int(round(seconds * recording.mix_rate))
	var kept_bytes: int = maxi(0, recording.data.size() - frames_to_cut * bytes_per_frame)
	var trimmed: AudioStreamWAV = recording.duplicate() as AudioStreamWAV
	trimmed.data = recording.data.slice(0, kept_bytes)
	return trimmed


## Saves one sound of the take and reports how its length compares with the video's.
## Returns its path, or "" when there is no sound.
func _save_wav(recording: AudioStreamWAV, path: String, video_seconds: float) -> String:
	if recording == null:
		return ""
	var sound_seconds: float = recording.get_length()
	print("Reels part %s: %.3f s of sound for %.3f s of video" % [path.get_file(), sound_seconds, video_seconds])
	if absf(sound_seconds - video_seconds) > MAX_LENGTH_MISMATCH_SECONDS:
		push_warning("%s differs from the video by %.3f s" % [path.get_file(), sound_seconds - video_seconds])
	if recording.save_to_wav(path) != OK:
		push_warning("Could not save the sound to %s" % path)
		return ""
	return path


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


static func _mic_offset_ms() -> float:
	return OS.get_environment(MIC_OFFSET_ENVIRONMENT_VARIABLE).to_float()


static func _ffmpeg_path() -> String:
	var custom_path: String = OS.get_environment(FFMPEG_ENVIRONMENT_VARIABLE)
	return custom_path if not custom_path.is_empty() else DEFAULT_FFMPEG


## Named after the moment it starts, like reels-2026-11-29-153012.mp4. The parts stay next
## to it: the silent video, the game sound and the voice.
static func _paths_for_new_clip(clips_dir: String) -> Dictionary:
	var moment: String = Time.get_datetime_string_from_system().replace("T", "-").replace(":", "")
	var base_path: String = clips_dir.path_join("reels-%s" % moment)
	return {
		"video": base_path + ".video.mp4",
		"game_audio": base_path + ".game.wav",
		"voice": base_path + ".voice.wav",
		"output": base_path + ".mp4",
	}
