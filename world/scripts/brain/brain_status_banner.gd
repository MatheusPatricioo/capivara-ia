extends CanvasLayer

## A small warning over the world until the capybara is awake: while the brain (the Python
## service) is offline, while it is starting, and while it loads her model. Meanwhile she
## sleeps in her house, and nothing on screen would say why. Registered as the autoload "BrainStatus", after "Brain"
## and "BrainLauncher". It only shows the connection state: no AI logic lives here.

const OFFLINE_TEXT: String = (
	"Cérebro desconectado: a capivara está dormindo na casinha.\n"
	+ "Ligue com .\\start.ps1 ou python -m src.live_capybara"
)
const STARTING_TEXT: String = (
	"Ligando o cérebro (Ollama, memória e cérebro)...\n"
	+ "Na primeira vez pode levar um minuto."
)
const WAKING_TEXT: String = (
	"A capivara está acordando (carregando o modelo)...\n"
	+ "Ela sai da casinha assim que estiver pronta."
)
## Above the 3D world, below the computer screen (layer 10).
const DRAW_LAYER: int = 5
const SCREEN_MARGIN: Vector2 = Vector2(12, 12)
const PADDING: int = 10
const CORNER_RADIUS: int = 6
const BACKGROUND_COLOR: Color = Color(0.08, 0.08, 0.08, 0.75)
const TEXT_COLOR: Color = Color(1.0, 0.86, 0.45)

var _panel: PanelContainer
var _label: Label
var _is_connected: bool = false
var _is_launching: bool = false


## The brain starts disconnected and asleep and only signals changes, so the warning starts visible.
func _ready() -> void:
	layer = DRAW_LAYER
	_panel = _create_panel()
	add_child(_panel)
	Brain.connection_changed.connect(_on_connection_changed)
	Brain.awake_changed.connect(func(_is_awake: bool) -> void: _refresh())
	BrainLauncher.launch_started.connect(_on_launch_started)


## Once connected, the launch is over: a later disconnection is shown as offline.
func _on_connection_changed(is_connected: bool) -> void:
	_is_connected = is_connected
	if is_connected:
		_is_launching = false
	_refresh()


func _on_launch_started() -> void:
	_is_launching = true
	_refresh()


func _refresh() -> void:
	_panel.visible = not Brain.is_awake()
	if _is_connected:
		_show_text(WAKING_TEXT)
	elif _is_launching:
		_show_text(STARTING_TEXT)
	else:
		_show_text(OFFLINE_TEXT)


## reset_size shrinks the panel back to the text, which may be shorter than the last one.
func _show_text(text: String) -> void:
	_label.text = text
	_panel.reset_size()


func _create_panel() -> PanelContainer:
	var panel: PanelContainer = PanelContainer.new()
	panel.position = SCREEN_MARGIN
	panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	panel.add_theme_stylebox_override("panel", _create_background())
	_label = Label.new()
	_label.text = OFFLINE_TEXT
	_label.add_theme_color_override("font_color", TEXT_COLOR)
	panel.add_child(_label)
	return panel


func _create_background() -> StyleBoxFlat:
	var background: StyleBoxFlat = StyleBoxFlat.new()
	background.bg_color = BACKGROUND_COLOR
	background.set_corner_radius_all(CORNER_RADIUS)
	background.set_content_margin_all(PADDING)
	return background
