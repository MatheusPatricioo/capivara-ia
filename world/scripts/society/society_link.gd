class_name SocietyLink
extends Node

## The world's own line to the garden society's brain (python -m src.run_society_world),
## apart from the capybara's brain (the Brain autoload): both run side by side, so the
## society can live in the main world without taking the capybara's connection.
## It only carries messages; nothing here decides.

signal connection_changed(is_connected: bool)
## agent, action, target, words, allowed, reason and consequence, already judged by the rules.
signal action_received(action: Dictionary)
## One step of an agent's mind (agent, stage, text, day, minute), for the thought panel.
signal thought_received(thought: Dictionary)
## Where the society stands (day, minute, positions, fence_open).
signal state_received(state: Dictionary)

const DEFAULT_URL: String = "ws://127.0.0.1:8798"
## Set it to reach a society brain elsewhere, like a test's own server.
const URL_ENVIRONMENT_VARIABLE: String = "CAPYBARA_SOCIETY_URL"
const RECONNECT_DELAY_SECONDS: float = 3.0
## The society's state carries every agent's place; well above what it sends today.
const INBOUND_BUFFER_BYTES: int = 1 << 22

var url: String = DEFAULT_URL
var online: bool = false
var _socket: WebSocketPeer = WebSocketPeer.new()
var _seconds_until_reconnect: float = 0.0


func _ready() -> void:
	var custom_url: String = OS.get_environment(URL_ENVIRONMENT_VARIABLE)
	if not custom_url.is_empty():
		url = custom_url
	_connect()


func _process(delta: float) -> void:
	_socket.poll()
	match _socket.get_ready_state():
		WebSocketPeer.STATE_OPEN:
			_set_connected(true)
			while _socket.get_available_packet_count() > 0:
				_handle(_socket.get_packet().get_string_from_utf8())
		WebSocketPeer.STATE_CLOSED:
			_set_connected(false)
			_seconds_until_reconnect -= delta
			if _seconds_until_reconnect <= 0.0:
				_connect()


## Sends one world event. False while the society's brain is offline: nobody perceived it.
func report(event: Dictionary) -> bool:
	if not online:
		return false
	var message: Dictionary = event.duplicate()
	message["type"] = "society_event"
	_socket.send_text(JSON.stringify(message))
	return true


## A fresh peer per attempt: a closed WebSocketPeer is not reused.
func _connect() -> void:
	_seconds_until_reconnect = RECONNECT_DELAY_SECONDS
	_socket = WebSocketPeer.new()
	_socket.inbound_buffer_size = INBOUND_BUFFER_BYTES
	var error: Error = _socket.connect_to_url(url)
	if error != OK:
		push_warning("Could not start a connection to the society at %s (error %d)" % [url, error])


func _set_connected(value: bool) -> void:
	if value == online:
		return
	online = value
	connection_changed.emit(value)


func _handle(text: String) -> void:
	var message: Variant = JSON.parse_string(text)
	if not message is Dictionary:
		push_warning("Unreadable message from the society: %s" % text.left(80))
		return
	match str(message.get("type", "")):
		"society_action":
			action_received.emit(message)
		"society_thought":
			thought_received.emit(message)
		"society_state":
			state_received.emit(message)
