class_name FakeSocietyBrain
extends RefCounted

## A stand-in for the society's brain in Godot tests: a WebSocket server on a free local
## port that records the events the world reports and sends the messages a test asks for.

var port: int = 0
var events: Array[Dictionary] = []
var _server: TCPServer = TCPServer.new()
var _peer: WebSocketPeer = null


func listen() -> void:
	var error: Error = _server.listen(0, "127.0.0.1")
	assert(error == OK, "the fake society brain could not listen")
	port = _server.get_local_port()


func url() -> String:
	return "ws://127.0.0.1:%d" % port


func has_world() -> bool:
	return _peer != null and _peer.get_ready_state() == WebSocketPeer.STATE_OPEN


## Call every frame: accepts the world's connection and reads what it sent.
func poll() -> void:
	if _server.is_connection_available() and not has_world():
		_peer = WebSocketPeer.new()
		_peer.accept_stream(_server.take_connection())
	if _peer == null:
		return
	_peer.poll()
	while _peer.get_available_packet_count() > 0:
		var message: Variant = JSON.parse_string(_peer.get_packet().get_string_from_utf8())
		if message is Dictionary and message.get("type") == "society_event":
			events.append(message)


func send(message: Dictionary) -> void:
	_peer.send_text(JSON.stringify(message))


func action(agent: String, kind: String, target: String, allowed: bool, words: String = "", reason: String = "permitido") -> void:
	send({
		"type": "society_action", "agent": agent, "action": kind, "target": target,
		"words": words, "allowed": allowed, "reason": reason, "consequence": "",
		"day": 1, "minute": 600,
	})


func reported(kind: String, origin: String, place: String) -> bool:
	return events.any(func(e: Dictionary) -> bool:
		return e.get("kind") == kind and e.get("origin") == origin and e.get("place") == place)
