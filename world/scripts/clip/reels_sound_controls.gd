class_name ReelsSoundControls
extends VBoxContainer

## The sound of a take, to choose before importing it or to change on the review screen:
## the music (a file row) and one slider per sound, in percent of its normal level. The
## volumes are a balance: the studio still brings the whole mix to the same loudness.

## A song chosen or taken out, or a slider moved.
signal changed

const MUSIC_SUFFIX: String = ".music.wav"
## The studio keeps the volumes in the take's clip folder.
const MIX_FILE_NAME: String = "mixagem.json"
const CURRENT_MUSIC_TEXT: String = "música do take"
const SLIDER_STEP: float = 5.0
const VALUE_WIDTH: float = 52.0
const SLIDER_MIN_WIDTH: float = 200.0

var _music_row: ReelsFileRow
var _voice_slider: HSlider
var _scene_slider: HSlider
var _music_slider: HSlider
## The "100%" next to each slider.
var _value_labels: Dictionary[HSlider, Label] = {}
## The volumes as they were loaded, to tell whether anything changed.
var _loaded_levels: Array[int] = []


func _init() -> void:
	add_theme_constant_override("separation", 8)
	_music_row = ReelsFileRow.new("Música", "nenhuma (opcional)", ["*.mp3, *.wav, *.m4a, *.ogg, *.flac, *.aac ; Áudios"])
	_music_row.changed.connect(_on_changed)
	add_child(_music_row)
	var sliders: GridContainer = GridContainer.new()
	sliders.columns = 3
	sliders.add_theme_constant_override("h_separation", 8)
	add_child(sliders)
	_voice_slider = _add_slider(sliders, "Volume da voz")
	_scene_slider = _add_slider(sliders, "Volume do vídeo")
	_scene_slider.tooltip_text = "O som original do vídeo (ou do jogo), por baixo da voz"
	_music_slider = _add_slider(sliders, "Volume da música")
	reset()


## The normal volumes and no music: for a take still to be imported.
func reset() -> void:
	_music_row.reset()
	_set_levels(ReelsSoundChoice.DEFAULT_VOICE_PERCENT, ReelsSoundChoice.DEFAULT_SCENE_PERCENT, ReelsSoundChoice.DEFAULT_MUSIC_PERCENT)


## The take's current music and volumes (take_path is reels-<moment>.mp4).
func load_take(take_path: String) -> void:
	var has_music: bool = FileAccess.file_exists(take_path.get_basename() + MUSIC_SUFFIX)
	_music_row.reset(CURRENT_MUSIC_TEXT if has_music else "")
	var saved: Dictionary = _saved_levels(take_path.get_basename().path_join(MIX_FILE_NAME))
	_set_levels(
		int(saved.get("voz", ReelsSoundChoice.DEFAULT_VOICE_PERCENT)),
		int(saved.get("som_do_video", ReelsSoundChoice.DEFAULT_SCENE_PERCENT)),
		int(saved.get("musica", ReelsSoundChoice.DEFAULT_MUSIC_PERCENT)),
	)


func choice() -> ReelsSoundChoice:
	var sound: ReelsSoundChoice = ReelsSoundChoice.new()
	sound.music_path = _music_row.chosen_path()
	sound.removes_music = _music_row.is_existing_cleared()
	sound.voice_percent = int(_voice_slider.value)
	sound.scene_percent = int(_scene_slider.value)
	sound.music_percent = int(_music_slider.value)
	return sound


## True when the music or a volume differs from what was loaded.
func has_changes() -> bool:
	var sound: ReelsSoundChoice = choice()
	var levels: Array[int] = [sound.voice_percent, sound.scene_percent, sound.music_percent]
	return not sound.music_path.is_empty() or sound.removes_music or levels != _loaded_levels


func set_enabled(is_enabled: bool) -> void:
	for slider: HSlider in [_voice_slider, _scene_slider, _music_slider]:
		slider.editable = is_enabled
	_music_row.set_enabled(is_enabled)


func _set_levels(voice_percent: int, scene_percent: int, music_percent: int) -> void:
	_voice_slider.set_value_no_signal(voice_percent)
	_scene_slider.set_value_no_signal(scene_percent)
	_music_slider.set_value_no_signal(music_percent)
	_loaded_levels = [voice_percent, scene_percent, music_percent]
	for slider: HSlider in [_voice_slider, _scene_slider, _music_slider]:
		_show_value(slider)


## {} when there is no file or it cannot be read: the normal volumes are used.
static func _saved_levels(path: String) -> Dictionary:
	if not FileAccess.file_exists(path):
		return {}
	var parsed: Variant = JSON.parse_string(FileAccess.get_file_as_string(path))
	return parsed if parsed is Dictionary else {}


func _add_slider(grid: GridContainer, title: String) -> HSlider:
	grid.add_child(ReelsUiStyle.label(title, ReelsUiStyle.HINT_COLOR))
	var slider: HSlider = HSlider.new()
	slider.min_value = 0.0
	slider.max_value = ReelsSoundChoice.MAX_PERCENT
	slider.step = SLIDER_STEP
	slider.focus_mode = Control.FOCUS_NONE
	slider.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	slider.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	slider.custom_minimum_size.x = SLIDER_MIN_WIDTH
	grid.add_child(slider)
	var value_label: Label = ReelsUiStyle.label("")
	value_label.custom_minimum_size.x = VALUE_WIDTH
	value_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	grid.add_child(value_label)
	_value_labels[slider] = value_label
	slider.value_changed.connect(func(_value: float) -> void:
		_show_value(slider)
		_on_changed())
	return slider


func _show_value(slider: HSlider) -> void:
	_value_labels[slider].text = "%d%%" % int(slider.value)


func _on_changed() -> void:
	changed.emit()
