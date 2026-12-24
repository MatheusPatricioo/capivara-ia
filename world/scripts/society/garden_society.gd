class_name GardenSociety
extends Node3D

## The garden society's body in the world. It only reports what happens (an agent entering
## a place, dawn, nightfall, the creator opening the fence, the predator showing up) and
## carries out what the brain's rules decided: an allowed move or crossing walks the agent
## to that place, an allowed speech shows its words, a blocked action shows a red mark and
## the reason. No AI logic lives here: who perceives, what each agent wants and what the
## rules allow are all decided by the brain (python -m src.run_society_world).
##
## It talks to that brain on its own line (SocietyLink), so the same node lives in the
## garden test scene (stand_alone) and in the main world, next to the capybara's brain.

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
## The scene is the whole world (the garden test scene): it keeps the capybara's brain from
## starting and, in the editor, starts the society if none answers. Off in the main world.
@export var stand_alone: bool = true
## Agents whose body another brain moves (in the main world the mother is the capybara):
## the world shows what the society says and decides for them, but never walks them.
@export var driven_elsewhere: PackedStringArray = []
## The thought panel starts open; F8 shows or hides it.
@export var show_panel: bool = true
## The animals wait in a pen, one spot each (pen_spots, in the order of agents), until the
## creator lets them out with F9: meanwhile the world never walks or places them, whatever
## the society decides. Animals driven elsewhere (the mother) are never penned.
@export var penned: bool = false
@export var pen_spots: Array[NodePath] = []

const DAWN_MINUTE: int = 6 * 60
const NIGHTFALL_MINUTE: int = 18 * 60 + 30
const MINUTES_PER_DAY: int = 24 * 60
## Every so many simulated minutes the world tells the brain time passed, so each agent
## can act on its own (hunger, tiredness, going home, talking) without any event.
const TICK_MINUTES: int = 30
const BLOCKED_COLOR: Color = Color(0.9, 0.2, 0.2)
const SPEECH_COLOR: Color = Color(1, 1, 1)
const LABEL_HEIGHT: float = 1.6

const START_SCRIPT_RELATIVE_PATH: String = "../start-society.ps1"
## Longer than one reconnection attempt (3 s), so a society already running connects first.
const START_GRACE_SECONDS: float = 4.0

var day: int = 1
var minute: float = DAWN_MINUTE - 1.0
var _event_count: int = 0
var _connected: bool = false
var _panel: GardenThoughtPanel
var _link: SocietyLink
## Agent to the place it is walking to: zones it only passes through on the way are not news.
var _walking: Dictionary[String, String] = {}
## The first society_state after connecting restores the clock and places; later ones follow
## the brain's own actions, which the world already shows.
var _restored: bool = false
## Bodies put back at their places enter areas; those entries are not news to the brain.
var _quiet_until_msec: int = 0
## Where each penned animal stood before the pen: where it walks back to when let out.
var _before_pen: Dictionary[String, Vector3] = {}


func _ready() -> void:
	_panel = GardenThoughtPanel.new()
	_panel.visible = show_panel
	add_child(_panel)
	_link = SocietyLink.new()
	add_child(_link)
	_link.connection_changed.connect(_on_connection_changed)
	_link.action_received.connect(_on_society_action)
	_link.thought_received.connect(_panel.add_thought)
	_link.state_received.connect(_on_society_state)
	if stand_alone:
		_stand_alone()
	# Played from the editor, the society's brain starts if none answers, in the main world too.
	if OS.has_feature("editor") and OS.get_name() == "Windows" and OS.get_environment(SocietyLink.URL_ENVIRONMENT_VARIABLE).is_empty():
		get_tree().create_timer(START_GRACE_SECONDS).timeout.connect(_start_society_if_absent)
	for place: String in zones:
		var zone: Area3D = get_node(zones[place]) as Area3D
		zone.body_entered.connect(_on_body_entered.bind(place))
	if penned:
		_pen_animals(0.0)


## Puts each penned animal at its pen spot, walking there in seconds (0: at once).
func _pen_animals(seconds: float) -> void:
	var spot_index: int = 0
	for agent: String in agents:
		var body: Node3D = get_node_or_null(agents[agent]) as Node3D
		if body == null or agent in driven_elsewhere or spot_index >= pen_spots.size():
			continue
		_before_pen[agent] = body.global_position
		var spot: Vector3 = (get_node(pen_spots[spot_index]) as Node3D).global_position
		spot_index += 1
		_walking.erase(agent)
		if seconds <= 0.0:
			body.global_position = spot
		else:
			create_tween().tween_property(body, "global_position", spot, seconds)


## Brings the animals F9 let out back to the pen (F10); they stay there until F9 again.
func recall_animals() -> void:
	if penned:
		return
	penned = true
	_quiet_until_msec = Time.get_ticks_msec() + int(walk_seconds * 1000.0) + 500
	_pen_animals(walk_seconds)
	_panel.add_world_event("os bichos voltaram pro cercadinho")
	print("The animals are back in the pen.")


## F7: the predator (the wolf) runs at the cub, or at the animal nearest to it if the cub
## is not in the world, and the society hears it came close to that animal.
func predator_attacks() -> void:
	var wolf: Node3D = get_node_or_null(agents.get("predador", NodePath())) as Node3D
	if wolf == null:
		return
	var prey: String = _prey_for(wolf)
	if prey.is_empty():
		return
	var prey_body: Node3D = get_node(agents[prey]) as Node3D
	if wolf.has_method(&"chase"):
		wolf.call(&"chase", prey_body)
	else:
		_place_body("predador", "passagem")
	report("predator_approached", "predador", _place_of(prey_body), "o lobo tenta atacar %s" % prey, prey)


func _prey_for(wolf: Node3D) -> String:
	var cub: Node3D = get_node_or_null(agents.get("filhote", NodePath())) as Node3D
	if cub != null and cub.is_visible_in_tree():
		return "filhote"
	var nearest: String = ""
	var nearest_distance: float = INF
	for agent: String in agents:
		var body: Node3D = get_node_or_null(agents[agent]) as Node3D
		if agent == "predador" or body == null or not body.is_visible_in_tree():
			continue
		var distance: float = body.global_position.distance_to(wolf.global_position)
		if distance < nearest_distance:
			nearest = agent
			nearest_distance = distance
	return nearest


func _place_of(body: Node3D) -> String:
	for place: String in zones:
		if (get_node(zones[place]) as Area3D).overlaps_body(body):
			return place
	return "jardim"


## Opens the pen: each animal walks back to where it stood, and the society moves it again.
func release_animals() -> void:
	if not penned:
		return
	penned = false
	_quiet_until_msec = Time.get_ticks_msec() + int(walk_seconds * 1000.0) + 500
	for agent: String in _before_pen:
		var walk: Tween = create_tween()
		walk.tween_property(get_node(agents[agent]), "global_position", _before_pen[agent], walk_seconds)
	print("The pen is open: the society's animals are free.")


## The garden alone: the capybara's brain (and its model) never starts, the Brain autoload
## stops knocking on 8765 (another program holds it), and played from the editor the scene
## starts the society if none answers.
func _stand_alone() -> void:
	BrainLauncher.stand_down()
	if OS.get_environment(Brain.URL_ENVIRONMENT_VARIABLE).is_empty():
		Brain.use_url(_link.url)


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


## Test keys for the creator's own acts: F6 opens the fence, F7 sends the predator at an
## animal, F9 lets the animals out of their pen, F10 brings them back.
func _unhandled_key_input(event: InputEvent) -> void:
	var key: InputEventKey = event as InputEventKey
	if key == null or not key.pressed or key.echo:
		return
	match key.keycode:
		KEY_F6:
			report("fence_opened", "creator", "cerca", "a cerca se abriu")
		KEY_F8:
			_panel.visible = not _panel.visible
		KEY_F9:
			release_animals()
		KEY_F10:
			recall_animals()
		KEY_F7:
			predator_attacks()


## Sends one event to the brain, stamped with the simulated day and minute.
## quiet: time passing is not shown in the panel or printed, only sent.
func report(kind: String, origin: String, place: String, description: String, target: String = "", quiet: bool = false) -> void:
	_event_count += 1
	if not quiet:
		print("Garden event: %s (%s em %s)" % [kind, origin, place])
		_panel.add_world_event(description)
	var sent: bool = _link.report({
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
	if _walking.get(agent, place) != place:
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
		var agent_body: Node = get_node_or_null(agents[agent])
		if agent_body != null and (agent_body == body or agent_body.is_ancestor_of(body)):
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
			if agent in driven_elsewhere or (penned and _before_pen.has(agent)):
				_tell_where(agent)
			else:
				_walk(agent, target)
		"speak":
			_show_label(agent, str(action.get("words", "")), SPEECH_COLOR)


## Another brain moves this body, so the society's move did not happen: the world tells
## the society where the body really is, and its place stays true.
func _tell_where(agent: String) -> void:
	var body: Node3D = get_node_or_null(agents[agent]) as Node3D
	for place: String in zones:
		if body != null and (get_node(zones[place]) as Area3D).overlaps_body(body):
			report("entered_area", agent, place, "%s esta em %s" % [agent, place])
			return


func _walk(agent: String, place: String) -> void:
	var body: Node3D = get_node_or_null(agents[agent]) as Node3D
	if body == null or not places.has(place):
		return
	var marker: Node3D = get_node(places[place]) as Node3D
	_walking[agent] = place
	var walk: Tween = create_tween()
	walk.tween_property(body, "global_position", marker.global_position, walk_seconds)
	walk.finished.connect(func() -> void: if _walking.get(agent) == place: _walking.erase(agent))


func _place_body(agent: String, place: String) -> void:
	var held: bool = agent in driven_elsewhere or (penned and _before_pen.has(agent))
	if agents.has(agent) and places.has(place) and not held:
		var body: Node3D = get_node_or_null(agents[agent]) as Node3D
		if body == null:
			return
		body.global_position = (get_node(places[place]) as Node3D).global_position


func _show_label(agent: String, text: String, color: Color) -> void:
	var body: Node3D = get_node_or_null(agents[agent]) as Node3D
	if body == null:
		return
	var label: Label3D = Label3D.new()
	label.text = text
	label.modulate = color
	label.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	label.position = Vector3(0, LABEL_HEIGHT, 0)
	body.add_child(label)
	get_tree().create_timer(label_seconds).timeout.connect(label.queue_free)
