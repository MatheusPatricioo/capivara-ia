extends SceneTree

## The garden society inside the main world, against a fake society brain (no Python, no
## model, no GPU). Run from the world folder:
##   godot --headless --audio-driver Dummy -s res://tests/society/society_in_world_test.gd
## Checks that the society talks on its own line next to the capybara's brain, that the
## capybara is the society's mother (her steps are reported, but the society never walks
## her), and that the other animals do what the brain's rules allowed.

const WORLD_SCENE: String = "res://scenes/world.tscn"
const GARDEN_SCENE: String = "res://scenes/society/garden_society.tscn"
## Nothing listens here, so the capybara's brain stays offline during the test.
const NOBODY: String = "ws://127.0.0.1:9"
const NEAR: float = 0.3

var brain: FakeSocietyBrain = FakeSocietyBrain.new()
var failures: Array[String] = []
var checks: int = 0


func _initialize() -> void:
	brain.listen()
	OS.set_environment(SocietyLink.URL_ENVIRONMENT_VARIABLE, brain.url())
	OS.set_environment("CAPYBARA_BRAIN_URL", NOBODY)
	root.get_node("BrainLauncher").stand_down()
	root.get_node("Brain").use_url(NOBODY)
	_run.call_deferred()


func _process(_delta: float) -> bool:
	brain.poll()
	return false


func _run() -> void:
	await _main_world()
	await _garden_alone()
	print("SOCIETY TEST: %d checks, %d failed" % [checks, failures.size()])
	for failure: String in failures:
		print("  FAILED: ", failure)
	quit(0 if failures.is_empty() else 1)


func _main_world() -> void:
	var world: Node = load(WORLD_SCENE).instantiate()
	root.add_child(world)
	var society: Node3D = world.get_node("Society")
	var capybara: Node3D = world.get_node("Capybara")
	await _until(brain.has_world, 10.0)
	check(brain.has_world(), "the main world connects to the society on its own line")
	check(root.get_node("Brain").get("_url") == NOBODY, "the capybara's brain keeps its own address")

	var pen: Node3D = society.get_node("Pen")
	check(_in_pen(society.get_node("Antonio"), pen) and _in_pen(society.get_node("Peninha"), pen), "the new animals wait inside their pen")
	brain.action("antonio", "move", "margem_do_lago", true)
	await create_timer(float(society.get("walk_seconds")) + 0.5).timeout
	check(_in_pen(society.get_node("Antonio"), pen), "a penned animal stays in, whatever the society decides")
	society.call("release_animals")
	await create_timer(float(society.get("walk_seconds")) + 0.7).timeout
	check(not _in_pen(society.get_node("Antonio"), pen), "letting them out (F9) walks the animals out of the pen")

	brain.send({"type": "society_state", "day": 1, "minute": 600, "fence_open": false,
		"positions": {"antonio": "jardim", "mae": "abrigo"}})
	await _frames(5)
	check(_near(society.get_node("Antonio"), society.get_node("Places/Jardim")), "a reopened world puts the animals where the brain says")
	check(not _near(capybara, society.get_node("Places/Abrigo")), "the society never places the capybara")

	# Bodies put back by a restore enter zones; for a second those entries are not news.
	await create_timer(1.2).timeout
	capybara.global_position = (society.get_node("Places/Cerca") as Node3D).global_position
	await _until(func() -> bool: return brain.reported("entered_area", "mae", "cerca"), 3.0)
	check(brain.reported("entered_area", "mae", "cerca"), "the capybara's steps are the mother's, reported to the society")

	brain.action("antonio", "move", "margem_do_lago", true)
	brain.action("mae", "move", "abrigo", true)
	brain.action("mae", "speak", "filhote", true, "fica perto de mim")
	brain.action("eva", "speak", "filhote", false, "", "eva nao fala com quem nao esta perto")
	await create_timer(float(society.get("walk_seconds")) + 0.5).timeout
	check(_near(society.get_node("Antonio"), society.get_node("Places/MargemDoLago")), "an allowed move walks the animal")
	check(not _near(capybara, society.get_node("Places/Abrigo")), "the society does not walk the capybara")
	var at_fence: Array = brain.events.filter(func(e: Dictionary) -> bool: return e.get("origin") == "mae" and e.get("place") == "cerca")
	check(at_fence.size() == 2, "after a move it skipped, the world tells the society where the capybara really is")
	check(_label(capybara) == "fica perto de mim", "the mother's words show over the capybara")
	check(_label(society.get_node("Eva")).begins_with("x eva nao fala"), "a blocked action shows its reason")
	brain.events.clear()
	brain.action("antonio", "move", "floresta", true)
	await create_timer(float(society.get("walk_seconds")) + 0.5).timeout
	var places: Array = brain.events.filter(func(e: Dictionary) -> bool: return e.get("origin") == "antonio").map(func(e: Dictionary) -> String: return e.get("place"))
	check(places == ["floresta"], "zones passed on the way are not news, only the arrival (got %s)" % [places])
	world.queue_free()
	await _frames(2)


func _garden_alone() -> void:
	brain.events.clear()
	var garden: Node3D = load(GARDEN_SCENE).instantiate()
	root.add_child(garden)
	await create_timer(4.0).timeout
	brain.action("mae", "move", "abrigo", true)
	await create_timer(float(garden.get("walk_seconds")) + 0.5).timeout
	check(_near(garden.get_node("Mae"), garden.get_node("Places/Abrigo")), "in the garden scene the society walks its own mother")
	garden.queue_free()


func check(ok: bool, what: String) -> void:
	checks += 1
	print(("ok   " if ok else "FAIL ") + what)
	if not ok:
		failures.append(what)


## Inside the 4 x 4 m pen, seen from above.
func _in_pen(body: Node3D, pen: Node3D) -> bool:
	var offset: Vector3 = body.global_position - pen.global_position
	return absf(offset.x) < 2.0 and absf(offset.z) < 2.0


func _near(body: Node3D, marker: Node3D) -> bool:
	var a: Vector3 = body.global_position
	var b: Vector3 = marker.global_position
	return Vector2(a.x, a.z).distance_to(Vector2(b.x, b.z)) < NEAR


func _label(body: Node) -> String:
	for child: Node in body.get_children():
		if child is Label3D and child.name not in ["Name", "Emote"]:
			return (child as Label3D).text
	return ""


func _until(condition: Callable, seconds: float) -> void:
	var waited: float = 0.0
	while not condition.call() and waited < seconds:
		await create_timer(0.1).timeout
		waited += 0.1


func _frames(count: int) -> void:
	for i: int in count:
		await process_frame
