class_name ReelsReview
extends CanvasLayer

## The review of a captioned Reels take, before anything is posted: the video plays in a
## loop on the left; on the right, the post caption and hashtags she suggests (asked to the
## brain, which writes them in her voice) wait in editable fields. "Postar" approves the
## post as edited, "Descartar" closes without posting. Nothing here posts by itself.
## The ruler under the video (TrimRuler) chooses how much of the start and the end to cut;
## the preview loops over what stays. A click on the video pauses it, another plays it.
##
## The form has two tabs: "Post" (what goes with the video on Instagram) and "Edição" (the
## video's captions and its sound: the music and the volume of each sound). "Aplicar
## edição" sends both to the studio at once.
##
## The suggestion is only a starting point: with the brain offline, the fields open empty
## and her creator writes them.

## Her creator approved this post, with the caption and hashtags as they were left.
signal post_approved(take: EditedTake, caption: String, hashtags: String, start_cut_seconds: float, end_cut_seconds: float)
signal discarded(take: EditedTake)
## Her creator applied the "Edição" tab: the video's captions (legenda.srt is saved) and,
## when touched, the sound (null when not). The studio should edit the take again, then
## show_recaptioned() or show_recaption_failed() comes back.
signal captions_edited(take: EditedTake, sound: ReelsSoundChoice)
## Her creator wants the take shorter (pauses cut, a little faster): show_tightened() or
## show_tighten_failed() comes back with the shortened take.
signal tighten_requested(take: EditedTake)

## Above the chat (5): the review covers the whole screen while open.
const LAYER: int = 6
## Her model writes the post on the brain's machine: a local model can take a while.
const SUGGESTION_TIMEOUT_SECONDS: float = 120.0
const VIDEO_MAX_HEIGHT: float = 720.0
## Room for the panel's padding, the ruler, its label and the download button below the video.
const SCREEN_MARGIN: float = 300.0
## A cut this small is no cut: the ruler's handles are never that precise.
const NO_CUT_SECONDS: float = 0.01
const NO_CUT_TEMPLATE: String = "Sem corte · %s s"
const CUT_TEMPLATE: String = "Corta %s s do começo e %s s do fim · fica %s s"
const FORM_WIDTH: float = 520.0
## The form fits the default 648-pixel-tall window, with the post buttons in view.
const CAPTION_HEIGHT: float = 90.0
## Shorter than before the "Som" section shared the tab: the blocks scroll.
const VIDEO_CAPTIONS_HEIGHT: float = 120.0
const POST_TAB_TITLE: String = "Post"
const EDIT_TAB_TITLE: String = "Edição"
const SOUND_TITLE: String = "Som"
const FORM_SEPARATION: int = 8
const TIME_WIDTH: float = 52.0
const VIDEO_CAPTIONS_HINT: String = "Legenda do vídeo · clique num bloco para ver o trecho"
const NO_VIDEO_CAPTIONS_TEXT: String = "Não achei a legenda.srt deste take."
## Elapsed time and the estimate: the studio takes about twice the video's length.
const APPLYING_TEMPLATE: String = "Aplicando a edição no vídeo… %s (vídeo de %d s: uns %s). A prévia nova aparece sozinha."
const APPLY_SECONDS_PER_VIDEO_SECOND: float = 2.0
## The preview plays a copy in the game's own folder, so the studio can write a new
## revisao.ogv meanwhile (Windows locks a file that is being played). Two names take
## turns: the new copy never overwrites the one on screen.
const PREVIEW_COPY_TEMPLATE: String = "user://reels_preview_%d.ogv"
const APPLIED_TEXT: String = "Edição aplicada! Confira na prévia."
const TIGHTENING_TEMPLATE: String = "Encurtando o take (pausas e velocidade)… %s (vídeo de %d s: uns %s). O take curto aparece sozinho."
const TIGHTENED_TEXT: String = "Take encurtado! Confira na prévia (o original continua na pasta)."
const TIGHTEN_FAILED_TEMPLATE: String = "Não consegui encurtar o take: %s"
const DISABLED_TEXT_ALPHA: float = 0.35
## The studio names a shortened take reels-<moment>-curto: it cannot be shortened again.
const TIGHT_SUFFIX: String = "-curto"
const APPLY_FAILED_TEMPLATE: String = "Não consegui aplicar a legenda: %s"
const SAVE_FAILED_TEXT: String = "Não consegui salvar a legenda.srt."
const LIVE_MIX_TEXT: String = "Ouvindo o novo som ao vivo (aproximado: sem o abaixar da música sob a voz nem o volume final). Aperte Aplicar para gravar no vídeo."
const LIVE_MIX_UNPLAYABLE_TEXT: String = "Não consigo tocar essa música aqui antes de aplicar (só wav, ogg e mp3); os volumes você ouve ao vivo. Aperte Aplicar para gravar no vídeo."
## The preview video's own sound, muted while the live mix plays.
const MUTED_DB: float = -80.0
const DOWNLOAD_TEXT: String = "Baixar vídeo"
## The ruler only cuts when posting: the copy is the whole edited video.
const DOWNLOAD_TOOLTIP: String = "Salva uma cópia do vídeo editado (sem o corte da régua)"
const DOWNLOADED_TEMPLATE: String = "Vídeo salvo em %s"
const DOWNLOAD_FAILED_TEMPLATE: String = "Não consegui salvar o vídeo: %s"
const TITLE_FONT_SIZE: int = 22
const FONT_SIZE: int = 15
const BACKDROP_COLOR: Color = Color(0.0, 0.0, 0.0, 0.72)
const PANEL_COLOR: Color = Color(0.12, 0.09, 0.07, 0.96)
const TEXT_COLOR: Color = Color(0.98, 0.95, 0.88)
const HINT_COLOR: Color = Color(0.98, 0.95, 0.88, 0.65)
const POST_COLOR: Color = Color(0.16, 0.5, 0.27)
const POST_HOVER_COLOR: Color = Color(0.2, 0.6, 0.33)
const DISCARD_COLOR: Color = Color(0.3, 0.24, 0.2)
const DISCARD_HOVER_COLOR: Color = Color(0.4, 0.32, 0.26)
const TITLE_TEMPLATE: String = "Revisar o post · %s"
const ASKING_TEXT: String = "A capivara está escrevendo a legenda…"
const SUGGESTED_TEXT: String = "Sugestão da capivara: edite à vontade antes de postar."
const KEPT_TEXT: String = "A legenda que já estava no campo foi mantida."
const NOT_SUGGESTED_TEMPLATE: String = "A capivara não conseguiu sugerir (%s). Escreva você."
const CHECK_WARNING_TEXT: String = "Atenção: a conferência achou um quadro com a legenda fora do lugar. Veja a pasta verificacao."
const FAILURE_REASONS: Dictionary = {
	"offline": "cérebro desligado",
	"timeout": "demorou demais",
	"unavailable": "o modelo dela não está pronto",
}

var _take: EditedTake
var _title: Label
var _video: PausableVideo
## The new volumes, heard at once (the video's own sound is the mix already rendered).
var _live_mix: ReelsLiveMix
var _music_editor: ReelsReviewMusic
var _ruler: TrimRuler
var _cut_label: Label
var _caption_field: TextEdit
var _hashtags_field: LineEdit
var _status: Label
var _post_button: Button
var _discard_button: Button
var _caption_rows: VBoxContainer
var _captions_scroll: ScrollContainer
var _caption_blocks: Array[CaptionFile.Block] = []
var _caption_edits: Array[LineEdit] = []
var _apply_button: Button
var _tighten_button: Button
var _download_button: Button
var _download: ReelsVideoDownload = ReelsVideoDownload.new()
var _tabs: TabContainer
var _sound: ReelsSoundControls
## What the status says while the studio works: applying captions or shortening.
var _busy_template: String = ""
var _is_applying: bool = false
var _applying_started_msec: int = 0
var _applying_estimate: String = ""
var _video_seconds: int = 0
var _preview_copy_index: int = 0
## Each open gets a number, so a suggestion that arrives after the screen was closed or
## opened for another take is ignored.
var _open_count: int = 0


func _ready() -> void:
	layer = LAYER
	_build()
	hide()


func is_open() -> bool:
	return visible


func open(take: EditedTake) -> void:
	_take = take
	_open_count += 1
	_title.text = TITLE_TEMPLATE % take.folder_name()
	_caption_field.text = ""
	_hashtags_field.text = ""
	_is_applying = false
	_tabs.current_tab = 0
	_play(take.review_video_path)
	_load_video_captions(take)
	_tighten_button.disabled = _is_tight(take)
	_post_button.disabled = false
	_download_button.disabled = false
	show()
	_caption_field.grab_focus()
	_ask_for_suggestion(take, _open_count)


## The studio burned the corrected captions in: the new preview plays, the cut stays.
func show_recaptioned(take: EditedTake) -> void:
	if not visible:
		return
	_take = take
	var start_cut: float = _ruler.start_cut()
	var end_cut: float = _ruler.end_cut()
	_play(take.review_video_path)
	_ruler.set_cuts(start_cut, end_cut)
	_show_cut()
	_load_video_captions(take)
	_finish_applying(APPLIED_TEXT)


## The shortened take replaces the one on screen: a new video, so the ruler starts over.
func show_tightened(take: EditedTake) -> void:
	if not visible:
		return
	_take = take
	_title.text = TITLE_TEMPLATE % take.folder_name()
	_play(take.review_video_path)
	_load_video_captions(take)
	_finish_applying(TIGHTENED_TEXT)


func show_tighten_failed(reason: String) -> void:
	if not visible:
		return
	_finish_applying(TIGHTEN_FAILED_TEMPLATE % reason)


static func _is_tight(take: EditedTake) -> bool:
	return take.folder_name().ends_with(TIGHT_SUFFIX)


func show_recaption_failed(reason: String) -> void:
	if not visible:
		return
	_finish_applying(APPLY_FAILED_TEMPLATE % reason)


func _close() -> void:
	_stop_live_mix()
	_video.stop()
	_video.stream = null
	_caption_field.release_focus()
	_hashtags_field.release_focus()
	hide()


## While open, no key reaches the world (Reels shortcuts, the chat's Enter) unless a field
## of this screen is being typed in: then the field takes it, as it should.
func _input(event: InputEvent) -> void:
	if visible and event is InputEventKey and not KeyboardFocus.is_typing(get_viewport()):
		get_viewport().set_input_as_handled()


func _play(review_video_path: String) -> void:
	var stream: VideoStreamTheora = VideoStreamTheora.new()
	stream.file = _preview_copy_of(review_video_path)
	_video.stream = stream
	_video.play_from_start()
	_ruler.reset(_video.get_stream_length())
	_show_cut()


## The preview plays only what stays: from the start handle to the end handle, in a loop.
## The path to play: a fresh copy of the studio's preview, or the preview itself when the
## copy cannot be made.
func _preview_copy_of(review_video_path: String) -> String:
	# Stopped before it lets go of its file: dropping a stream that is playing crashes Godot.
	_video.stop()
	_video.stream = null
	_preview_copy_index = 1 - _preview_copy_index
	var copy_path: String = ProjectSettings.globalize_path(PREVIEW_COPY_TEMPLATE % _preview_copy_index)
	if DirAccess.copy_absolute(review_video_path, copy_path) != OK:
		push_warning("Could not copy the preview to %s; playing it in place" % copy_path)
		return review_video_path
	return copy_path


func _process(_delta: float) -> void:
	if _is_applying and visible:
		_show_applying_progress()
	_live_mix.follow(_video.stream_position, visible and _video.is_playing() and not _video.paused)
	_music_editor.set_playhead(_video.stream_position)
	if not visible or not _video.is_playing():
		return
	var position: float = _video.stream_position
	_ruler.playhead_seconds = position
	if position >= _ruler.end_seconds or position < _ruler.start_seconds - NO_CUT_SECONDS:
		_video.stream_position = _ruler.start_seconds


func _on_handle_moved(seconds: float) -> void:
	_video.stream_position = seconds
	_show_cut()


func _show_cut() -> void:
	var kept: String = _seconds_text(_ruler.end_seconds - _ruler.start_seconds)
	if _ruler.start_cut() < NO_CUT_SECONDS and _ruler.end_cut() < NO_CUT_SECONDS:
		_cut_label.text = NO_CUT_TEMPLATE % kept
	else:
		_cut_label.text = CUT_TEMPLATE % [_seconds_text(_ruler.start_cut()), _seconds_text(_ruler.end_cut()), kept]


## "0,3", the Brazilian way.
static func _seconds_text(seconds: float) -> String:
	return ("%.1f" % seconds).replace(".", ",")


## The form stays usable while her suggestion is on its way: her model can be slow, or
## never answer. The suggestion only fills the fields that are still empty.
func _ask_for_suggestion(take: EditedTake, open_number: int) -> void:
	_status.text = ASKING_TEXT
	var request: Dictionary = {"type": "suggest_post", "narration": take.narration()}
	var reply: Dictionary = await BrainQuestion.ask(request, SUGGESTION_TIMEOUT_SECONDS)
	if open_number != _open_count or not visible:
		return
	if str(reply.get("type", "")) == "post_suggestion":
		_status.text = SUGGESTED_TEXT if _fill_empty_fields(reply) else KEPT_TEXT
	else:
		var reason: String = str(reply.get("reason", ""))
		_status.text = NOT_SUGGESTED_TEMPLATE % FAILURE_REASONS.get(reason, reason)
	if not take.passed:
		_status.text += "\n" + CHECK_WARNING_TEXT


## True when the caption was empty and got her suggestion.
func _fill_empty_fields(suggestion: Dictionary) -> bool:
	if _hashtags_field.text.strip_edges().is_empty():
		_hashtags_field.text = " ".join(PackedStringArray(suggestion.get("hashtags", [])))
	if not _caption_field.text.strip_edges().is_empty():
		return false
	_caption_field.text = str(suggestion.get("caption", ""))
	return true


## One field per caption block, with the time it shows up in the video.
func _load_video_captions(take: EditedTake) -> void:
	for row: Node in _caption_rows.get_children():
		row.queue_free()
	_caption_edits.clear()
	_caption_blocks = CaptionFile.read(CaptionFile.path_in(take.folder_path()))
	if _caption_blocks.is_empty():
		_caption_rows.add_child(_label(NO_VIDEO_CAPTIONS_TEXT, FONT_SIZE, HINT_COLOR))
	for block: CaptionFile.Block in _caption_blocks:
		_caption_rows.add_child(_caption_row(block))
	_sound.load_take(take.folder_path() + ".mp4")
	_stop_live_mix()
	_live_mix.load_take(take.folder_path() + ".mp4")
	_music_editor.load_take(take.folder_path() + ".mp4", _video.get_stream_length())
	_apply_button.disabled = true
	_captions_scroll.scroll_vertical = 0


func _caption_row(block: CaptionFile.Block) -> HBoxContainer:
	var row: HBoxContainer = HBoxContainer.new()
	var time: Label = _label(_clock_text(block.start_seconds), FONT_SIZE, HINT_COLOR)
	time.custom_minimum_size.x = TIME_WIDTH
	row.add_child(time)
	var edit: LineEdit = LineEdit.new()
	edit.text = block.text
	edit.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	edit.add_theme_font_size_override("font_size", FONT_SIZE)
	edit.text_changed.connect(func(_text: String) -> void: _apply_button.disabled = _is_applying)
	edit.focus_entered.connect(_on_caption_focused.bind(block))
	row.add_child(edit)
	_caption_edits.append(edit)
	return row


## The preview jumps to the block being fixed, so her creator hears what was said.
func _on_caption_focused(block: CaptionFile.Block) -> void:
	if _video.stream == null:
		return
	var seconds: float = clampf(block.start_seconds, _ruler.start_seconds, _ruler.end_seconds)
	_video.stream_position = seconds


func _on_apply_pressed() -> void:
	if not _save_video_captions():
		return
	_start_busy(APPLYING_TEMPLATE)
	var has_sound_changes: bool = _sound.has_changes() or _music_editor.has_changes()
	captions_edited.emit(_take, _sound_choice() if has_sound_changes else null)


## Fixes not applied yet go along: the shortened take carries the take's legenda.srt.
func _on_tighten_pressed() -> void:
	if not _save_video_captions():
		return
	_start_busy(TIGHTENING_TEMPLATE)
	tighten_requested.emit(_take)


func _save_video_captions() -> bool:
	for index: int in _caption_blocks.size():
		_caption_blocks[index].text = _caption_edits[index].text
	if CaptionFile.write(CaptionFile.path_in(_take.folder_path()), _caption_blocks) != OK:
		_status.text = SAVE_FAILED_TEXT
		return false
	return true


## The studio works in the background: the preview keeps playing, the form waits.
func _start_busy(template: String) -> void:
	_busy_template = template
	_is_applying = true
	_applying_started_msec = Time.get_ticks_msec()
	_video_seconds = int(_video.get_stream_length())
	_applying_estimate = _duration_text(_video_seconds * APPLY_SECONDS_PER_VIDEO_SECOND)
	_apply_button.disabled = true
	_tighten_button.disabled = true
	_discard_button.disabled = true
	_post_button.disabled = true
	# The studio is rewriting the final MP4: a copy now could be half written.
	_download_button.disabled = true
	for edit: LineEdit in _caption_edits:
		edit.editable = false
	_sound.set_enabled(false)
	_music_editor.set_enabled(false)
	_show_applying_progress()


func _show_applying_progress() -> void:
	var elapsed_seconds: float = (Time.get_ticks_msec() - _applying_started_msec) / 1000.0
	_status.text = _busy_template % [_clock_text(elapsed_seconds), _video_seconds, _applying_estimate]


## "40 s", "2 min".
static func _duration_text(seconds: float) -> String:
	if seconds < 60.0:
		return "%d s" % int(seconds)
	return "%d min" % roundi(seconds / 60.0)


func _finish_applying(message: String) -> void:
	_is_applying = false
	_discard_button.disabled = false
	_download_button.disabled = false
	_tighten_button.disabled = _is_tight(_take)
	_post_button.disabled = false
	for edit: LineEdit in _caption_edits:
		edit.editable = true
	_sound.set_enabled(true)
	_music_editor.set_enabled(true)
	_status.text = message


## "0:07" for 7.4 s.
static func _clock_text(seconds: float) -> String:
	var whole_seconds: int = int(seconds)
	@warning_ignore("integer_division")
	return "%d:%02d" % [whole_seconds / 60, whole_seconds % 60]


func _on_post_pressed() -> void:
	var take: EditedTake = _take
	var caption: String = _caption_field.text.strip_edges()
	var hashtags: String = _hashtags_field.text.strip_edges()
	var start_cut: float = _ruler.start_cut() if _ruler.start_cut() >= NO_CUT_SECONDS else 0.0
	var end_cut: float = _ruler.end_cut() if _ruler.end_cut() >= NO_CUT_SECONDS else 0.0
	_close()
	post_approved.emit(take, caption, hashtags, start_cut, end_cut)


func _on_discard_pressed() -> void:
	var take: EditedTake = _take
	_close()
	discarded.emit(take)


func _build() -> void:
	var backdrop: ColorRect = ColorRect.new()
	backdrop.color = BACKDROP_COLOR
	backdrop.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	backdrop.mouse_filter = Control.MOUSE_FILTER_STOP
	add_child(backdrop)

	var center: CenterContainer = CenterContainer.new()
	center.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	backdrop.add_child(center)

	var panel: PanelContainer = PanelContainer.new()
	panel.add_theme_stylebox_override("panel", _box(PANEL_COLOR, 20))
	center.add_child(panel)

	var columns: HBoxContainer = HBoxContainer.new()
	columns.add_theme_constant_override("separation", 24)
	panel.add_child(columns)

	var preview: VBoxContainer = VBoxContainer.new()
	preview.add_theme_constant_override("separation", 8)
	columns.add_child(preview)

	_video = PausableVideo.new()
	_video.expand = true
	# Its own 9:16 width, whatever the ruler's label needs.
	_video.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
	_video.finished.connect(_video.play)
	preview.add_child(_video)
	_live_mix = ReelsLiveMix.new()
	add_child(_live_mix)

	_ruler = TrimRuler.new()
	_ruler.handle_moved.connect(_on_handle_moved)
	preview.add_child(_ruler)

	_cut_label = _label("", FONT_SIZE, HINT_COLOR)
	_cut_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_cut_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	preview.add_child(_cut_label)

	_download_button = _button(DOWNLOAD_TEXT, DISCARD_COLOR, DISCARD_HOVER_COLOR)
	_download_button.tooltip_text = DOWNLOAD_TOOLTIP
	_download_button.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
	_download_button.pressed.connect(func() -> void:
		_download.choose_destination(self, _take.final_path))
	preview.add_child(_download_button)
	_download.saved.connect(func(destination_path: String) -> void:
		_status.text = DOWNLOADED_TEMPLATE % destination_path)
	_download.failed.connect(func(reason: String) -> void:
		_status.text = DOWNLOAD_FAILED_TEMPLATE % reason)
	_fit_video()
	get_viewport().size_changed.connect(_fit_video)

	columns.add_child(_build_form())


func _build_form() -> VBoxContainer:
	var form: VBoxContainer = VBoxContainer.new()
	form.custom_minimum_size.x = FORM_WIDTH
	form.add_theme_constant_override("separation", FORM_SEPARATION)

	_title = _label("", TITLE_FONT_SIZE, TEXT_COLOR)
	form.add_child(_title)

	_tabs = TabContainer.new()
	_tabs.add_theme_font_size_override("font_size", FONT_SIZE)
	_tabs.add_theme_stylebox_override("panel", _box(PANEL_COLOR.lightened(0.06), 10))
	# As tall as the taller tab: the status and the buttons do not jump when switching.
	_tabs.use_hidden_tabs_for_min_size = true
	form.add_child(_tabs)
	_tabs.add_child(_build_post_tab())
	_tabs.set_tab_title(0, POST_TAB_TITLE)
	_tabs.add_child(_build_edit_tab())
	_tabs.set_tab_title(1, EDIT_TAB_TITLE)

	_status = _label("", FONT_SIZE, HINT_COLOR)
	_status.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_status.custom_minimum_size.x = FORM_WIDTH
	form.add_child(_status)

	var spacer: Control = Control.new()
	spacer.size_flags_vertical = Control.SIZE_EXPAND_FILL
	form.add_child(spacer)

	var buttons: HBoxContainer = HBoxContainer.new()
	buttons.alignment = BoxContainer.ALIGNMENT_END
	buttons.add_theme_constant_override("separation", 12)
	_apply_button = _button("Aplicar edição", DISCARD_COLOR, DISCARD_HOVER_COLOR)
	_apply_button.tooltip_text = "Queima a legenda corrigida e o som escolhido no vídeo"
	_apply_button.pressed.connect(_on_apply_pressed)
	buttons.add_child(_apply_button)
	_tighten_button = _button("Encurtar take", DISCARD_COLOR, DISCARD_HOVER_COLOR)
	_tighten_button.tooltip_text = "Corta as pausas longas e acelera 10%, mantendo a legenda"
	_tighten_button.pressed.connect(_on_tighten_pressed)
	buttons.add_child(_tighten_button)
	var gap: Control = Control.new()
	gap.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	buttons.add_child(gap)
	_discard_button = _button("Descartar", DISCARD_COLOR, DISCARD_HOVER_COLOR)
	_discard_button.pressed.connect(_on_discard_pressed)
	buttons.add_child(_discard_button)
	_post_button = _button("Postar", POST_COLOR, POST_HOVER_COLOR)
	_post_button.pressed.connect(_on_post_pressed)
	buttons.add_child(_post_button)
	form.add_child(buttons)
	return form


## What goes with the video on Instagram.
func _build_post_tab() -> VBoxContainer:
	var tab: VBoxContainer = VBoxContainer.new()
	tab.add_theme_constant_override("separation", FORM_SEPARATION)
	tab.add_child(_label("Legenda do post", FONT_SIZE, HINT_COLOR))
	_caption_field = TextEdit.new()
	_caption_field.custom_minimum_size.y = CAPTION_HEIGHT
	# Takes the room the taller "Edição" tab leaves in this one.
	_caption_field.size_flags_vertical = Control.SIZE_EXPAND_FILL
	_caption_field.wrap_mode = TextEdit.LINE_WRAPPING_BOUNDARY
	_caption_field.add_theme_font_size_override("font_size", FONT_SIZE)
	tab.add_child(_caption_field)
	tab.add_child(_label("Hashtags", FONT_SIZE, HINT_COLOR))
	_hashtags_field = LineEdit.new()
	_hashtags_field.placeholder_text = "#capivara #natureza"
	_hashtags_field.add_theme_font_size_override("font_size", FONT_SIZE)
	tab.add_child(_hashtags_field)
	return tab


## The video itself: the captions burned in and the sound.
func _build_edit_tab() -> VBoxContainer:
	var tab: VBoxContainer = VBoxContainer.new()
	tab.add_theme_constant_override("separation", FORM_SEPARATION)
	tab.add_child(_label(VIDEO_CAPTIONS_HINT, FONT_SIZE, HINT_COLOR))
	_captions_scroll = ScrollContainer.new()
	_captions_scroll.custom_minimum_size.y = VIDEO_CAPTIONS_HEIGHT
	_captions_scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	tab.add_child(_captions_scroll)
	_caption_rows = VBoxContainer.new()
	_caption_rows.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_captions_scroll.add_child(_caption_rows)
	tab.add_child(_label(SOUND_TITLE, FONT_SIZE, HINT_COLOR))
	_sound = ReelsSoundControls.new()
	_sound.changed.connect(_on_sound_changed)
	tab.add_child(_sound)
	_music_editor = ReelsReviewMusic.new()
	_music_editor.changed.connect(_on_sound_changed)
	_music_editor.playhead_moved.connect(func(seconds: float) -> void: _video.stream_position = seconds)
	tab.add_child(_music_editor)
	return tab


## A volume or the music changed: hear it at once, over the muted preview. Back to the
## rendered sound when everything is as it was.
func _on_sound_changed() -> void:
	_apply_button.disabled = _is_applying
	_music_editor.follow(_sound.choice())
	if not _sound.has_changes() and not _music_editor.has_changes():
		_stop_live_mix()
		if _status.text in [LIVE_MIX_TEXT, LIVE_MIX_UNPLAYABLE_TEXT]:
			_status.text = ""
		return
	var choice: ReelsSoundChoice = _sound_choice()
	_live_mix.use(choice)
	var song_copy_path: String = _music_editor.playable_path()
	if not song_copy_path.is_empty():
		var piece: Vector3 = _music_editor.piece()
		_live_mix.use_music_piece(song_copy_path, piece.x, piece.y, piece.z)
	_video.volume_db = MUTED_DB
	var is_unplayable: bool = song_copy_path.is_empty() and _live_mix.cannot_play(choice)
	_status.text = LIVE_MIX_UNPLAYABLE_TEXT if is_unplayable else LIVE_MIX_TEXT


## The volumes and the music chosen, with the piece of the song when it was moved (or a
## new song was cut).
func _sound_choice() -> ReelsSoundChoice:
	var choice: ReelsSoundChoice = _sound.choice()
	choice.has_music_cut = _music_editor.has_changes()
	choice.music_cut = _music_editor.piece()
	return choice


func _stop_live_mix() -> void:
	_live_mix.stop()
	_video.volume_db = 0.0


## 9:16, as tall as the window allows.
func _fit_video() -> void:
	var height: float = minf(VIDEO_MAX_HEIGHT, get_viewport().get_visible_rect().size.y - SCREEN_MARGIN)
	_video.custom_minimum_size = Vector2(height * 9.0 / 16.0, height)


func _label(text: String, font_size: int, color: Color) -> Label:
	var label: Label = Label.new()
	label.text = text
	label.add_theme_font_size_override("font_size", font_size)
	label.add_theme_color_override("font_color", color)
	return label


func _button(text: String, color: Color, hover_color: Color) -> Button:
	var button: Button = Button.new()
	button.text = text
	button.focus_mode = Control.FOCUS_NONE
	button.add_theme_font_size_override("font_size", FONT_SIZE)
	for state: String in ["font_color", "font_hover_color", "font_pressed_color"]:
		button.add_theme_color_override(state, TEXT_COLOR)
	# A switched-off button fades out, so it does not look clickable.
	button.add_theme_color_override("font_disabled_color", Color(TEXT_COLOR, DISABLED_TEXT_ALPHA))
	button.add_theme_stylebox_override("normal", _box(color, 10))
	button.add_theme_stylebox_override("hover", _box(hover_color, 10))
	button.add_theme_stylebox_override("pressed", _box(hover_color, 10))
	button.add_theme_stylebox_override("disabled", _box(color.darkened(0.5), 10))
	return button


func _box(color: Color, padding: int) -> StyleBoxFlat:
	var box: StyleBoxFlat = StyleBoxFlat.new()
	box.bg_color = color
	box.set_corner_radius_all(10)
	box.content_margin_left = padding + 6
	box.content_margin_right = padding + 6
	box.content_margin_top = padding
	box.content_margin_bottom = padding
	return box
