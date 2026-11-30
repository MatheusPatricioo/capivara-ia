class_name ReelsScreenCut
extends CanvasLayer

## A cut to her computer's screen in the Reels picture, like an editor cutting to a screen
## recording: a copy of the computer screen (the same tabs, with what the brain sends) is
## drawn in its own small SubViewport and, during the cut, its image covers the whole
## vertical picture, twice as big, so text and drawings read well on a phone.
##
## Lives inside the Reels SubViewport, above her speech balloon, so a recording takes it.
## The copy shows nothing private: no folder path, no buttons. The computer screen of the
## game is not touched.

const SCREEN_SCENE: PackedScene = preload("res://scenes/ui/computer_screen.tscn")
## Half the clip's 1080x1920: drawn twice as big in the video.
const SCREEN_SIZE: Vector2i = Vector2i(540, 960)
const LAYER_ABOVE_BALLOON: int = 50
const HIDDEN_NODE_NAMES: PackedStringArray = ["CloseButton", "FolderLabel", "OpenFolderButton"]
## The tab stays still for a moment at the start and at the end of its slow scroll.
const SCROLL_HOLD_SECONDS: float = 1.0
## Slow enough to see each drawing or line: a long tab shows its start calmly instead of
## racing to its end.
const SCROLL_PIXELS_PER_SECOND: float = 90.0

var _screen_viewport: SubViewport
var _screen: ComputerScreen
var _scroll_tween: Tween


func _ready() -> void:
	layer = LAYER_ABOVE_BALLOON
	visible = false
	_screen_viewport = SubViewport.new()
	_screen_viewport.size = SCREEN_SIZE
	_screen_viewport.gui_disable_input = true
	_screen_viewport.render_target_update_mode = SubViewport.UPDATE_DISABLED
	add_child(_screen_viewport)
	_screen = SCREEN_SCENE.instantiate() as ComputerScreen
	_screen_viewport.add_child(_screen)
	_fit_for_video()
	var picture: TextureRect = TextureRect.new()
	picture.texture = _screen_viewport.get_texture()
	picture.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	picture.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	picture.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
	picture.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(picture)


## Asks the brain for her saved things now, so the tabs are filled when the cut comes.
func prepare() -> void:
	_screen_viewport.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	_screen.open()


## Cuts to the tab and scrolls it slowly over seconds, to show more of it.
func show_tab(tab_index: int, seconds: float) -> void:
	_screen_viewport.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	_screen.select_tab(tab_index)
	visible = true
	_scroll_slowly.call_deferred(seconds)


## Back to her. The copy stays open (only not drawn), ready for the next cut.
func cut_back() -> void:
	visible = false
	if _scroll_tween != null:
		_scroll_tween.kill()
	_screen_viewport.render_target_update_mode = SubViewport.UPDATE_DISABLED


func _scroll_slowly(seconds: float) -> void:
	if _scroll_tween != null:
		_scroll_tween.kill()
	var bar: ScrollBar = _longest_scroll_bar(_screen.current_tab())
	if bar == null:
		return
	bar.value = 0.0
	var scroll_seconds: float = seconds - 2.0 * SCROLL_HOLD_SECONDS
	if scroll_seconds <= 0.0:
		return
	_scroll_tween = create_tween()
	_scroll_tween.tween_interval(SCROLL_HOLD_SECONDS)
	# The end is read on every frame: a tab just shown (or drawings still arriving) is
	# measured only after a few frames.
	_scroll_tween.tween_method(
		func(progress: float) -> void:
			var end: float = minf(bar.max_value - bar.page, SCROLL_PIXELS_PER_SECOND * scroll_seconds)
			bar.value = progress * end,
		0.0, 1.0, scroll_seconds
	)


## The tab's scroll bar with the most to show (the note's text, the drawings, the history).
static func _longest_scroll_bar(tab: Control) -> ScrollBar:
	var longest: ScrollBar = null
	var scrollables: Array[Node] = tab.find_children("*", "ScrollContainer", true, false)
	scrollables.append_array(tab.find_children("*", "RichTextLabel", true, false))
	for scrollable: Node in scrollables:
		var bar: ScrollBar = scrollable.call("get_v_scroll_bar") as ScrollBar
		if bar != null and (longest == null or bar.max_value - bar.page > longest.max_value - longest.page):
			longest = bar
	return longest


func _fit_for_video() -> void:
	for node_name: String in HIDDEN_NODE_NAMES:
		var node: Node = _screen.find_child(node_name, true, false)
		if node is CanvasItem:
			(node as CanvasItem).hide()
	# Side by side, the note list and its text are too narrow in a vertical picture: the
	# video shows only the text of the newest note (the one each tab selects first).
	for split: Node in _screen.find_children("*", "SplitContainer", true, false):
		var note_list: Node = split.get_child(0)
		if note_list is ItemList:
			(note_list as ItemList).hide()
