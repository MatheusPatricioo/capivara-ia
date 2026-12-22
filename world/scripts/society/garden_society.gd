class_name GardenSociety
extends Node3D

## The garden society's body in the world. It only reports what happens (an agent entering
## a place, dawn, nightfall, the creator opening the fence, the predator showing up) and
## carries out what the brain's rules decided: an allowed move or crossing walks the agent
## to that place, an allowed speech shows its words, a blocked action shows a red mark and
## the reason. No AI logic lives here: who perceives, what each agent wants and what the
## rules allow are all decided by the brain (python -m src.run_society_world).

## Agent id (one per sheet: "mae", "filhote", "eva", "antonio"...) to its body in the scene.
@export var agents: Dictionary[String, NodePath] = {}
## Place id ("jardim", "margem_do_lago", "dentro_do_lago", "abrigo", "galho_alto", "cerca", ...) to the Marker3D an
## agent walks to.
@export var places: Dictionary[String, NodePath] = {}
## Place id to the Area3D that tells when an agent body enters that place.
@export var zones: Dictionary[String, NodePath] = {}
## Simulated minutes that pass in one real second.
@export var minutes_per_second: float = 2.0
@export var walk_seconds: float = 2.0
@export var label_seconds: float = 4.0

const DAWN_MINUTE: int = 6 * 60
const NIGHTFALL_MINUTE: int = 18 * 60 + 30
const MINUTES_PER_DAY: int = 24 * 60
## Every so many simulated minutes the world tells the brain time passed, so each agent
## can act on its own (hunger, tiredness, going home, talking) without any event.
const TICK_MINUTES: int = 30
const BLOCKED_COLOR: Color = Color(0.9, 0.2, 0.2)
const SPEECH_COLOR: Color = Color(1, 1, 1)
const LABEL_HEIGHT: float = 1.6

## The society's own brain (python -m src.run_society_world), not the capybara's.
const SOCIETY_URL: String = "ws://127.0.0.1:8798"
const START_SCRIPT_RELATIVE_PATH: String = "../start-society.ps1"
## Longer than one reconnection attempt (3 s), so a society already running connects first.
const START_GRACE_SECONDS: float = 4.0

var day: int = 1
var minute: float = DAWN_MINUTE - 1.0
var _event_count: int = 0
var _connected: bool = false
var _panel: GardenThoughtPanel
## The first society_state after connecting restores the clock and places; later ones follow
## the brain's own actions, which the world already shows.
var _restored: bool = false
## Bodies put back at their places enter areas; those entries are not news to the brain.
var _quiet_until_msec: int = 0


func _ready() -> void:
	_panel = GardenThoughtPanel.new()
	add_child(_panel)
	_use_society_brain()
	Brain.society_action_received.connect(_on_society_action)
	Brain.society_thought_received.connect(_panel.add_thought)
	Brain.society_state_received.connect(_on_society_state)
	for place: String in zones:
		var zone: Area3D = get_node(zones[place]) as Area3D
		zone.body_entered.connect(_on_body_entered.bind(place))


## Played from the editor, the scene points the world at the society's brain, keeps the
## capybara's brain (and its model) from starting, and starts the society if none answers.
func _use_society_brain() -> void:
	BrainLauncher.stand_down()
	Brain.connection_changed.connect(_on_connection_changed)
	var custom_url: String = OS.get_environment(Brain.URL_ENVIRONMENT_VARIABLE)
	Brain.use_url(SOCIETY_URL if custom_url.is_empty() else custom_url)
	if OS.has_feature("editor") and OS.get_name() == "Windows" and custom_url.is_empty():
		get_tree().create_timer(START_GRACE_SECONDS).timeout.connect(_start_society_if_absent)


func _on_connection_changed(is_connected: bool) -> void:
	_connected = is_connected
	_restored = _restored and is_connected
	_panel.show_connection(is_connected)


func _start_society_if_absent() -> void:
	var script_path: String = ProjectSettings.globalize_path("res://").path_join(START_SCRIPT_RELATIVE_PATH).simplify_path()
	if _connected or not FileAccess.file_exists(script_path):
		return
	var arguments: PackedStringArray = ["-NoProfile", "-ExecutionPolicy", "Bypass", "-File", script_path, "-SkipWorld"]
	var process_id: int = OS.create_process("powershell.exe", arguments)
	print("Starting the garden society: %s -SkipWorld (process %d)" % [script_path, process_id])


## The clock waits for the society's brain: an event nobody receives is lost.
func _process(delta: float) -> void:
	if not _connected:
		return
	var before: int = int(minute)
	minute += delta * minutes_per_second
	if before < DAWN_MINUTE and int(minute) >= DAWN_MINUTE:
		report("day_started", "world", "jardim", "amanheceu no jardim")
	if before < NIGHTFALL_MINUTE and int(minute) >= NIGHTFALL_MINUTE:
		report("night_fell", "world", "jardim", "anoiteceu")
	if before / TICK_MINUTES != int(minute) / TICK_MINUTES:
		report("tick", "world", "jardim", "o tempo passa", "", true)
	if minute >= MINUTES_PER_DAY:
		minute -= MINUTES_PER_DAY
		day += 1
	_panel.show_clock(day, int(minute))


## Test keys for the creator's own acts: F6 opens the fence, F7 brings the predator.
func _unhandled_key_input(event: InputEvent) -> void:
	var key: InputEventKey = event as InputEventKey
	if key == null or not key.pressed or key.echo:
		return
	match key.keycode:
		KEY_F6:
			report("fence_opened", "creator", "cerca", "a cerca se abriu")
		KEY_F7:
			_place_body("predador", "passagem")
			report("predator_appeared", "predador", "passagem", "o predador apareceu na passagem")


## Sends one event to the brain, stamped with the simulated day and minute.
## quiet: time passing is not shown in the panel or printed, only sent.
func report(kind: String, origin: String, place: String, description: String, target: String = "", quiet: bool = false) -> void:
	_event_count += 1
	if not quiet:
		print("Garden event: %s (%s em %s)" % [kind, origin, place])
		_panel.add_world_event(description)
	var sent: bool = Brain.report_society_event({
		"event_id": "w%d" % _event_count,
		"kind": kind,
		"origin": origin,
		"place": place,
		"day": day,
		"minute": int(minute) % MINUTES_PER_DAY,
		"description": description,
		"target": target,
	})
	if not sent:
		push_warning("The garden society's brain is offline: %s was not perceived" % kind)


func _on_body_entered(body: Node3D, place: String) -> void:
	var agent: String = _agent_of(body)
	# Before the brain connects, the agents are where the brain already starts them.
	if agent.is_empty() or not _connected or Time.get_ticks_msec() < _quiet_until_msec:
		return
	report("entered_area", agent, place, "%s chegou em %s" % [agent, place])


## A brain that kept its history (it was restarted, or the world was reopened) is ahead of
## the world's fresh clock: the world takes the brain's day, time and places.
func _on_society_state(state: Dictionary) -> void:
	if _restored:
		return
	_restored = true
	var brain_day: int = int(state.get("day", 1))
	var brain_minute: int = int(state.get("minute", 0))
	if brain_day * MINUTES_PER_DAY + brain_minute <= day * MINUTES_PER_DAY + int(minute):
		return
	day = brain_day
	minute = brain_minute
	_quiet_until_msec = Time.get_ticks_msec() + 1000
	var positions: Dictionary = state.get("positions", {})
	for agent: String in positions:
		_place_body(agent, str(positions[agent]))
	_panel.show_clock(day, brain_minute)
	_panel.add_world_event("o cérebro retomou o dia %d com a história guardada" % day)


func _agent_of(body: Node) -> String:
	for agent: String in agents:
		var agent_body: Node = get_node(agents[agent])
		if agent_body == body or agent_body.is_ancestor_of(body):
			return agent
	return ""


func _on_society_action(action: Dictionary) -> void:
	var agent: String = str(action.get("agent", ""))
	if not agents.has(agent):
		return
	var target: String = str(action.get("target", ""))
	if not bool(action.get("allowed", false)):
		_panel.add_blocked(agent, str(action.get("reason", "")))
		_show_label(agent, "x " + str(action.get("reason", "")), BLOCKED_COLOR)
		return
	match str(action.get("action", "")):
		"move", "cross":
			_walk(agent, target)
		"speak":
			_show_label(agent, str(action.get("words", "")), SPEECH_COLOR)


func _walk(agent: String, place: String) -> void:
	if not places.has(place):
		return
	var body: Node3D = get_node(agents[agent]) as Node3D
	var marker: Node3D = get_node(places[place]) as Node3D
	create_tween().tween_property(body, "global_position", marker.global_position, walk_seconds)


func _place_body(agent: String, place: String) -> void:
	if agents.has(agent) and places.has(place):
		var body: Node3D = get_node(agents[agent]) as Node3D
		body.global_position = (get_node(places[place]) as Node3D).global_position


func _show_label(agent: String, text: String, color: Color) -> void:
	var body: Node3D = get_node(agents[agent]) as Node3D
	var label: Label3D = Label3D.new()
	label.text = text
	label.modulate = color
	label.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	label.position = Vector3(0, LABEL_HEIGHT, 0)
	body.add_child(label)
	get_tree().create_timer(label_seconds).timeout.connect(label.queue_free)
