class_name GardenThoughtPanel
extends CanvasLayer

## The garden society's thought panel: the simulated clock, whether the society's brain is
## connected, and the latest steps of each agent's mind as the brain sends them (what it
## perceived, planned, said, or was refused), newest at the bottom. It only shows; nothing
## here decides.

const MAX_LINES: int = 14
## Memory bookkeeping, too noisy to read live (the brain's log keeps it); verdicts come as
## society_action instead, so only a blocked one is shown, in red.
const HIDDEN_STAGES: PackedStringArray = ["memoria", "lembranca usada", "validacao"]
const AGENT_NAMES: Dictionary[String, String] = {
	"mae": "Mãe", "filhote": "Filhote", "eva": "Eva", "predador": "Predador",
	"antonio": "Antônio", "carlinhos": "Carlinhos", "jurema": "Jully", "peninha": "Peninha",
	"emily": "Emily",
}
const AGENT_COLORS: Dictionary[String, String] = {
	"mae": "#f2c879", "filhote": "#9fe0a0", "eva": "#8fc8ff", "predador": "#ff9a7a",
	"antonio": "#f4f1d0", "carlinhos": "#ffb3c8", "jurema": "#ffb070", "peninha": "#e6d5a8",
	"emily": "#d9b3ff",
}
const WORLD_COLOR: String = "#c9c9c9"
const BLOCKED_COLOR: String = "#ff6b6b"
const HINT: String = "F6 abre a cerca  ·  F7 o lobo ataca  ·  F8 mostra ou esconde\nF9 solta os bichos  ·  F10 recolhe os bichos no cercadinho"

var _status: Label
var _clock: Label
var _log: RichTextLabel
var _lines: PackedStringArray = []


func _ready() -> void:
	var panel: PanelContainer = PanelContainer.new()
	panel.position = Vector2(16, 16)
	panel.custom_minimum_size = Vector2(520, 0)
	var style: StyleBoxFlat = StyleBoxFlat.new()
	style.bg_color = Color(0.05, 0.06, 0.08, 0.78)
	style.set_corner_radius_all(10)
	style.set_content_margin_all(14)
	panel.add_theme_stylebox_override("panel", style)
	add_child(panel)
	var column: VBoxContainer = VBoxContainer.new()
	column.add_theme_constant_override("separation", 6)
	panel.add_child(column)
	_clock = Label.new()
	_clock.add_theme_font_size_override("font_size", 22)
	column.add_child(_clock)
	_status = Label.new()
	column.add_child(_status)
	_log = RichTextLabel.new()
	_log.bbcode_enabled = true
	_log.fit_content = true
	_log.scroll_active = false
	_log.custom_minimum_size = Vector2(492, 0)
	column.add_child(_log)
	var hint: Label = Label.new()
	hint.text = HINT
	hint.modulate = Color(1, 1, 1, 0.6)
	column.add_child(hint)
	show_clock(1, 6 * 60 - 1)
	show_connection(false)


func show_clock(day: int, minute: int) -> void:
	_clock.text = "Dia %d  ·  %s" % [day, _time_label(minute)]


func show_connection(is_connected: bool) -> void:
	_status.text = "Cérebro da sociedade: conectado" if is_connected else "Cérebro da sociedade: ligando…"
	_status.modulate = Color(0.6, 0.95, 0.6) if is_connected else Color(1, 0.8, 0.4)


## What the creator or the world just did, shown at once, before the brain answers.
func add_world_event(description: String) -> void:
	_add_line("[color=%s]Mundo: %s[/color]" % [WORLD_COLOR, description])


## One society_thought message from the brain.
func add_thought(thought: Dictionary) -> void:
	var stage: String = str(thought.get("stage", ""))
	if stage in HIDDEN_STAGES:
		return
	var agent: String = str(thought.get("agent", ""))
	var text: String = str(thought.get("text", "")).replace("[", "(").replace("]", ")")
	var color: String = AGENT_COLORS.get(agent, WORLD_COLOR)
	var who: String = AGENT_NAMES.get(agent, "Mundo")
	var time: String = _time_label(int(thought.get("minute", 0)))
	_add_line("[color=%s]%s  %s · %s: %s[/color]" % [color, time, who, stage, text])


## An action the rules refused.
func add_blocked(agent: String, reason: String) -> void:
	var who: String = AGENT_NAMES.get(agent, agent)
	_add_line("[color=%s]%s bloqueado: %s[/color]" % [BLOCKED_COLOR, who, reason.replace("[", "(")])


func _add_line(line: String) -> void:
	_lines.append(line)
	if _lines.size() > MAX_LINES:
		_lines = _lines.slice(_lines.size() - MAX_LINES)
	_log.text = "\n".join(_lines)


func _time_label(minute: int) -> String:
	return "%02d:%02d" % [minute / 60, minute % 60]
