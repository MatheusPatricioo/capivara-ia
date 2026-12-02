class_name ReelsClipProxies
extends Node

## Prepares, in the background, what the editor needs from each chosen file (python -m
## studio.make_clip_proxy, which caches them): from a video, a light copy to play and a
## strip of its frames; from a sound (is_sound), an Ogg copy and its waveform. A file is
## asked for as soon as it is chosen. One file at a time, in the order asked.

signal prepared(path: String, is_sound: bool)
signal prepare_failed(path: String, is_sound: bool, reason: String)

const PROXY_PREFIX: String = "CLIP_PROXY="
const FILMSTRIP_PREFIX: String = "CLIP_FILMSTRIP="
const SECONDS_PREFIX: String = "CLIP_SECONDS="


## What the studio made for one file.
class Proxy:
	extends RefCounted

	## The .ogv of a video, the .ogg of a sound.
	var proxy_path: String = ""
	## The frames of a video, the waveform of a sound.
	var filmstrip_path: String = ""
	var seconds: float = 0.0
	## Loaded once, for the timeline.
	var picture: Texture2D = null


var _worker: Thread = null
## Keys: "video:<path>" or "sound:<path>".
var _waiting_keys: PackedStringArray = []
var _proxy_by_key: Dictionary = {}


## Starts preparing the file, unless it is ready or on its way.
func request(path: String, is_sound: bool = false) -> void:
	var key: String = _key(path, is_sound)
	if path.is_empty() or _proxy_by_key.has(key) or key in _waiting_keys:
		return
	_waiting_keys.append(key)
	_start_next()


## The file's proxy, or null while it is not ready.
func proxy_of(path: String, is_sound: bool = false) -> Proxy:
	return _proxy_by_key.get(_key(path, is_sound))


static func _key(path: String, is_sound: bool) -> String:
	return ("sound:" if is_sound else "video:") + path


func _start_next() -> void:
	if _worker != null or _waiting_keys.is_empty():
		return
	var key: String = _waiting_keys[0]
	_worker = Thread.new()
	_worker.start(_run_prepare.bind(key))


## Runs in the worker thread.
func _run_prepare(key: String) -> void:
	var is_sound: bool = key.begins_with("sound:")
	var path: String = key.trim_prefix("sound:").trim_prefix("video:")
	var arguments: PackedStringArray = ["--som", path] if is_sound else [path]
	var result: Dictionary = StudioProcess.run("studio.make_clip_proxy", arguments)
	var printed: String = result["printed"]
	var proxy: Proxy = Proxy.new()
	proxy.proxy_path = StudioProcess.printed_after(printed, PROXY_PREFIX)
	proxy.filmstrip_path = StudioProcess.printed_after(printed, FILMSTRIP_PREFIX)
	proxy.seconds = StudioProcess.printed_after(printed, SECONDS_PREFIX).to_float()
	var reason: String = "" if not proxy.proxy_path.is_empty() else StudioProcess.error_of(result)
	_finish.call_deferred(key, proxy, reason)


func _finish(key: String, proxy: Proxy, reason: String) -> void:
	_worker.wait_to_finish()
	_worker = null
	_waiting_keys.remove_at(_waiting_keys.find(key))
	var is_sound: bool = key.begins_with("sound:")
	var path: String = key.trim_prefix("sound:").trim_prefix("video:")
	if reason.is_empty():
		var image: Image = Image.load_from_file(proxy.filmstrip_path)
		proxy.picture = ImageTexture.create_from_image(image) if image != null else null
		_proxy_by_key[key] = proxy
		prepared.emit(path, is_sound)
	else:
		prepare_failed.emit(path, is_sound, reason)
	_start_next()


func _exit_tree() -> void:
	if _worker != null and _worker.is_started():
		_worker.wait_to_finish()
