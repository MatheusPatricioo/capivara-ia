class_name ReelsClipProxies
extends Node

## Prepares, in the background, what the trimmer needs from each chosen video: a light copy
## to play and a strip of its frames (python -m studio.make_clip_proxy, which caches them).
## A video is asked for as soon as it is chosen, so it is usually ready by the time
## "Cortar" is pressed. One video at a time, in the order asked.

signal prepared(video_path: String)
signal prepare_failed(video_path: String, reason: String)

const PROXY_PREFIX: String = "CLIP_PROXY="
const FILMSTRIP_PREFIX: String = "CLIP_FILMSTRIP="
const SECONDS_PREFIX: String = "CLIP_SECONDS="


## What the studio made for one video.
class Proxy:
	extends RefCounted

	var proxy_path: String = ""
	var filmstrip_path: String = ""
	var seconds: float = 0.0


var _worker: Thread = null
var _waiting_paths: PackedStringArray = []
var _proxy_by_path: Dictionary = {}


## Starts preparing the video, unless it is ready or on its way.
func request(video_path: String) -> void:
	if video_path.is_empty() or _proxy_by_path.has(video_path) or video_path in _waiting_paths:
		return
	_waiting_paths.append(video_path)
	_start_next()


## The video's proxy, or null while it is not ready.
func proxy_of(video_path: String) -> Proxy:
	return _proxy_by_path.get(video_path)


func _start_next() -> void:
	if _worker != null or _waiting_paths.is_empty():
		return
	var video_path: String = _waiting_paths[0]
	_worker = Thread.new()
	_worker.start(_run_prepare.bind(video_path))


## Runs in the worker thread.
func _run_prepare(video_path: String) -> void:
	var result: Dictionary = StudioProcess.run("studio.make_clip_proxy", [video_path])
	var printed: String = result["printed"]
	var proxy: Proxy = Proxy.new()
	proxy.proxy_path = StudioProcess.printed_after(printed, PROXY_PREFIX)
	proxy.filmstrip_path = StudioProcess.printed_after(printed, FILMSTRIP_PREFIX)
	proxy.seconds = StudioProcess.printed_after(printed, SECONDS_PREFIX).to_float()
	var reason: String = "" if not proxy.proxy_path.is_empty() else StudioProcess.error_of(result)
	_finish.call_deferred(video_path, proxy, reason)


func _finish(video_path: String, proxy: Proxy, reason: String) -> void:
	_worker.wait_to_finish()
	_worker = null
	_waiting_paths.remove_at(_waiting_paths.find(video_path))
	if reason.is_empty():
		_proxy_by_path[video_path] = proxy
		prepared.emit(video_path)
	else:
		prepare_failed.emit(video_path, reason)
	_start_next()


func _exit_tree() -> void:
	if _worker != null and _worker.is_started():
		_worker.wait_to_finish()
