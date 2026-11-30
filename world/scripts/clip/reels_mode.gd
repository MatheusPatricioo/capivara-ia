class_name ReelsMode
extends CanvasLayer

## Reels mode, in the live game: a preview of how a clip of this very moment looks. The
## "Reels" button at the top right, or the R key, turns it on and off. On, the vertical
## stage covers the screen and the clip director films her up close with its automatic
## cuts; her speech balloon moves into the vertical picture. Off, everything is as before.
## The chat stays on top, so her creator can keep talking with her.
##
## While it is on, the "Gravar" button below it, or the G key, records the take for real
## (ReelsRecorder): the clean vertical picture with the game's sound, into an MP4 in the
## clips folder. Pressing again stops; turning Reels off also stops and saves.
##
## The "Microfone" button below it, or the P key, turns the capture of her creator's voice
## on and off (ReelsMicrophone), also shown by the microphone icon over the picture. During
## a take, a paused stretch is silence. A saved take with the creator's voice is captioned at once
## by the studio (ReelsEditor), with its progress shown below the buttons. When it is
## ready, that line becomes the "Revisar post" button: the review screen (ReelsReview)
## shows the video with the post caption she suggests, to post or discard. "Postar" asks
## the brain to publish it on Instagram (in the background, the game goes on); the line
## then shows the link to open the post, or why it failed.
##
## It is a thing of the world, like the camera: the brain knows nothing about it. It does
## not exist in the Movie Maker clips, which already film with the clip camera.

## Below the chat (5), so the bar stays usable over the vertical picture.
const LAYER: int = 3
const TOGGLE_ACTION: StringName = &"toggle_reels_mode"
const RECORD_ACTION: StringName = &"toggle_reels_recording"
const MICROPHONE_ACTION: StringName = &"toggle_reels_microphone"
const RECORD_BUTTON_TOP: float = 60.0
const MICROPHONE_BUTTON_TOP: float = 104.0
const EDIT_STATUS_TOP: float = 148.0
const MICROPHONE_OFF_TEXT: String = "Microfone  (P)"
const MICROPHONE_ON_TEXT: String = "●  Microfone ligado  (P)"
const EDITING_TEXT: String = "Legendando o take…"
const REVIEW_TEMPLATE: String = "Revisar post: %s"
const PUBLISHING_TEXT: String = "Publicando no Instagram…"
const PUBLISHED_TEXT: String = "Publicado! Abrir o post"
const PUBLISH_FAILED_TEMPLATE: String = "Não publicou: %s"
const PUBLISH_QUESTION_FAILURES: Dictionary = {
	"offline": "o cérebro está desligado",
	"timeout": "o Instagram demorou demais (confira no app antes de tentar de novo)",
	"unreadable": "erro inesperado no cérebro (veja o log dele)",
}
## The upload and Instagram's processing of the video can take minutes.
const PUBLISH_TIMEOUT_SECONDS: float = 600.0
const PUBLISH_MESSAGE_SECONDS: float = 30.0
## Saved next to final.mp4 once the post is live: the link.
const PUBLISHED_FILE_NAME: String = "publicado.txt"
const DISCARDED_TEMPLATE: String = "Post descartado: %s (o vídeo continua na pasta)"
## Saved next to final.mp4 when a post is approved: the caption, a blank line, the hashtags.
const POST_FILE_NAME: String = "post.txt"
const EDIT_FAILED_TEMPLATE: String = "Legenda falhou: %s"
## How long the result of the captioning stays on screen.
const EDIT_MESSAGE_SECONDS: float = 10.0
const RECORD_TEXT: String = "●  Gravar  (G)"
const STOP_TEXT: String = "■  Parar  (G)"
const SAVING_TEXT: String = "Salvando…"
const SAVED_TEMPLATE: String = "Salvo: %s"
## How long the "Salvo" or error message stays on the button.
const MESSAGE_SECONDS: float = 5.0
const RECORDING_COLOR: Color = Color(0.75, 0.13, 0.13, 0.9)
const RECORDING_HOVER_COLOR: Color = Color(0.85, 0.18, 0.18, 0.95)
const BUTTON_MARGIN: float = 16.0
const FONT_SIZE: int = 15
const OFF_TEXT: String = "Reels  (R)"
const ON_TEXT: String = "Sair do Reels  (R)"
const BUTTON_COLOR: Color = Color(0.12, 0.09, 0.07, 0.82)
const BUTTON_HOVER_COLOR: Color = Color(0.2, 0.15, 0.11, 0.9)
const TEXT_COLOR: Color = Color(0.98, 0.95, 0.88)

@export var clip_director: ClipDirector
@export var clip_camera: ClipCamera
@export var speech_balloon: CapybaraSpeechBalloon

var _is_on: bool = false
var _stage: ReelsStage
var _button: Button
var _record_button: Button
var _recorder: ReelsRecorder
var _microphone: ReelsMicrophone
var _microphone_button: Button
var _editor: ReelsEditor
var _edit_status: Button
var _edit_status_timer: Timer
var _review: ReelsReview
## The last take the studio edited, waiting for its review.
var _take_to_review: EditedTake
## The link of the last post published, opened by the status line while it shows it.
var _published_url: String = ""
var _message_timer: Timer


func _ready() -> void:
	layer = LAYER
	if ClipMode.is_on():
		set_process_unhandled_input(false)
		return
	_build()


func _unhandled_input(event: InputEvent) -> void:
	if KeyboardFocus.is_typing(get_viewport()) or _review.is_open():
		return
	if event.is_action_pressed(TOGGLE_ACTION):
		toggle()
	elif event.is_action_pressed(RECORD_ACTION) and _is_on:
		toggle_recording()
	elif event.is_action_pressed(MICROPHONE_ACTION) and _is_on:
		_microphone.toggle_capture()
	else:
		return
	get_viewport().set_input_as_handled()


func toggle() -> void:
	if _is_on:
		_turn_off()
	else:
		_turn_on()


## Starts recording the take, or stops and saves it. Ignored while the last one is saving.
func toggle_recording() -> void:
	if _recorder.is_recording():
		_recorder.stop()
		_stage.show_recording(false)
		_show_saving()
	elif not _recorder.is_saving():
		_recorder.start(_stage.viewport())
		_stage.show_recording(true)
		_show_recording_button()


func _turn_on() -> void:
	_is_on = true
	_stage.turn_on(clip_camera)
	clip_director.start_live()
	speech_balloon.draw_in(_stage.viewport())
	# The main window's 3D is hidden behind the stage: not drawing it spares the video card.
	get_viewport().disable_3d = true
	# The brain warning would cover the REC label; the Reels picture is about her, not the brain.
	BrainStatus.hide()
	_button.text = ON_TEXT
	_record_button.show()
	_microphone_button.show()
	_microphone.open()


func _turn_off() -> void:
	if _recorder.is_recording():
		toggle_recording()
	_microphone.close()
	_microphone_button.hide()
	_is_on = false
	clip_director.stop()
	_stage.turn_off()
	speech_balloon.draw_on_screen()
	get_viewport().disable_3d = false
	BrainStatus.show()
	_button.text = OFF_TEXT
	if not _recorder.is_saving():
		_record_button.hide()


func _build() -> void:
	_stage = ReelsStage.new()
	add_child(_stage)

	_button = Button.new()
	_button.text = OFF_TEXT
	# A click must not leave the focus on it: Enter would press it again instead of
	# opening the chat.
	_button.focus_mode = Control.FOCUS_NONE
	_button.add_theme_font_size_override("font_size", FONT_SIZE)
	for state: String in ["font_color", "font_hover_color", "font_pressed_color"]:
		_button.add_theme_color_override(state, TEXT_COLOR)
	_button.add_theme_stylebox_override("normal", _button_style(BUTTON_COLOR))
	_button.add_theme_stylebox_override("hover", _button_style(BUTTON_HOVER_COLOR))
	_button.add_theme_stylebox_override("pressed", _button_style(BUTTON_HOVER_COLOR))
	_button.set_anchors_and_offsets_preset(Control.PRESET_TOP_RIGHT, Control.PRESET_MODE_MINSIZE, int(BUTTON_MARGIN))
	_button.grow_horizontal = Control.GROW_DIRECTION_BEGIN
	_button.pressed.connect(toggle)
	add_child(_button)
	_build_recording()


func _build_recording() -> void:
	_microphone = ReelsMicrophone.new()
	_microphone.capture_changed.connect(_stage.show_microphone_live)
	_microphone.capture_changed.connect(_show_microphone_button)
	add_child(_microphone)

	_editor = ReelsEditor.new()
	_editor.edited.connect(_on_edited)
	_editor.edit_failed.connect(_on_edit_failed)
	add_child(_editor)

	_review = ReelsReview.new()
	_review.post_approved.connect(_on_post_approved)
	_review.discarded.connect(_on_post_discarded)
	add_child(_review)

	_recorder = ReelsRecorder.new()
	_recorder.microphone = _microphone
	_recorder.saved.connect(_on_saved)
	_recorder.failed.connect(_on_failed)
	add_child(_recorder)

	_message_timer = Timer.new()
	_message_timer.one_shot = true
	_message_timer.timeout.connect(_show_idle_button)
	add_child(_message_timer)

	_record_button = Button.new()
	_record_button.focus_mode = Control.FOCUS_NONE
	_record_button.add_theme_font_size_override("font_size", FONT_SIZE)
	for state: String in ["font_color", "font_hover_color", "font_pressed_color", "font_disabled_color"]:
		_record_button.add_theme_color_override(state, TEXT_COLOR)
	_record_button.set_anchors_and_offsets_preset(Control.PRESET_TOP_RIGHT, Control.PRESET_MODE_MINSIZE, int(BUTTON_MARGIN))
	_record_button.offset_top = RECORD_BUTTON_TOP
	_record_button.grow_horizontal = Control.GROW_DIRECTION_BEGIN
	_record_button.pressed.connect(toggle_recording)
	_record_button.hide()
	add_child(_record_button)
	_show_idle_button()
	_build_microphone_button()
	_build_edit_status()


func _build_microphone_button() -> void:
	_microphone_button = _side_button(MICROPHONE_BUTTON_TOP)
	_microphone_button.pressed.connect(_microphone.toggle_capture)
	_microphone_button.hide()
	add_child(_microphone_button)
	_show_microphone_button(false)


## Shows the captioning's progress; it can only be pressed when a take awaits its review.
func _build_edit_status() -> void:
	_edit_status = _side_button(EDIT_STATUS_TOP)
	_edit_status.disabled = true
	_edit_status.add_theme_stylebox_override("disabled", _button_style(BUTTON_COLOR))
	_edit_status.add_theme_stylebox_override("normal", _button_style(RECORDING_COLOR))
	_edit_status.add_theme_stylebox_override("hover", _button_style(RECORDING_HOVER_COLOR))
	_edit_status.add_theme_stylebox_override("pressed", _button_style(RECORDING_HOVER_COLOR))
	_edit_status.pressed.connect(_on_status_pressed)
	_edit_status.hide()
	add_child(_edit_status)
	_edit_status_timer = Timer.new()
	_edit_status_timer.one_shot = true
	_edit_status_timer.timeout.connect(_edit_status.hide)
	add_child(_edit_status_timer)


## A button in the column at the top right, below the others.
func _side_button(top: float) -> Button:
	var button: Button = Button.new()
	button.focus_mode = Control.FOCUS_NONE
	button.add_theme_font_size_override("font_size", FONT_SIZE)
	for state: String in ["font_color", "font_hover_color", "font_pressed_color", "font_disabled_color"]:
		button.add_theme_color_override(state, TEXT_COLOR)
	button.set_anchors_and_offsets_preset(Control.PRESET_TOP_RIGHT, Control.PRESET_MODE_MINSIZE, int(BUTTON_MARGIN))
	button.offset_top = top
	button.grow_horizontal = Control.GROW_DIRECTION_BEGIN
	return button


func _show_microphone_button(is_live: bool) -> void:
	_microphone_button.text = MICROPHONE_ON_TEXT if is_live else MICROPHONE_OFF_TEXT
	var color: Color = RECORDING_COLOR if is_live else BUTTON_COLOR
	var hover_color: Color = RECORDING_HOVER_COLOR if is_live else BUTTON_HOVER_COLOR
	_microphone_button.add_theme_stylebox_override("normal", _button_style(color))
	_microphone_button.add_theme_stylebox_override("hover", _button_style(hover_color))
	_microphone_button.add_theme_stylebox_override("pressed", _button_style(hover_color))


func _show_edit_status(text: String, stays_seconds: float) -> void:
	_edit_status.text = text
	_edit_status.disabled = true
	_published_url = ""
	_edit_status.show()
	_edit_status_timer.stop()
	if stays_seconds > 0.0:
		_edit_status_timer.start(stays_seconds)


func _on_edited(take: EditedTake) -> void:
	print("Reels take captioned: %s" % take.final_path)
	_take_to_review = take
	_show_edit_status(REVIEW_TEMPLATE % take.folder_name(), 0.0)
	_edit_status.disabled = false


func _on_status_pressed() -> void:
	if not _published_url.is_empty():
		OS.shell_open(_published_url)
	elif _take_to_review != null:
		_edit_status.hide()
		_review.open(_take_to_review)


func _on_post_approved(take: EditedTake, caption: String, hashtags: String) -> void:
	_take_to_review = null
	var post_path: String = take.folder_path().path_join(POST_FILE_NAME)
	var post_file: FileAccess = FileAccess.open(post_path, FileAccess.WRITE)
	if post_file == null:
		_on_edit_failed("não consegui salvar %s" % post_path)
		return
	var post_text: String = ("%s\n\n%s" % [caption, hashtags]).strip_edges()
	post_file.store_string(post_text + "\n")
	post_file.close()
	print("Reels post approved: %s" % post_path)
	_publish(take, post_text)


## Only reached from the "Postar" button of the review screen.
func _publish(take: EditedTake, post_text: String) -> void:
	_show_edit_status(PUBLISHING_TEXT, 0.0)
	var request: Dictionary = {"type": "publish_post", "clip": take.folder_name(), "text": post_text}
	var reply: Dictionary = await BrainQuestion.ask(request, PUBLISH_TIMEOUT_SECONDS)
	if str(reply.get("type", "")) == "post_published":
		var url: String = str(reply.get("url", ""))
		print("Reels post published: %s" % url)
		_save_published_link(take, url)
		_show_edit_status(PUBLISHED_TEXT, PUBLISH_MESSAGE_SECONDS)
		_published_url = url
		_edit_status.disabled = false
		return
	var reason: String = str(reply.get("message", ""))
	if reason.is_empty():
		var failure: String = str(reply.get("reason", ""))
		reason = PUBLISH_QUESTION_FAILURES.get(failure, failure)
	push_warning("Reels post not published: %s" % reason)
	_show_edit_status(PUBLISH_FAILED_TEMPLATE % reason, PUBLISH_MESSAGE_SECONDS)


func _save_published_link(take: EditedTake, url: String) -> void:
	var link_file: FileAccess = FileAccess.open(take.folder_path().path_join(PUBLISHED_FILE_NAME), FileAccess.WRITE)
	if link_file != null:
		link_file.store_string(url + "\n")
		link_file.close()


func _on_post_discarded(take: EditedTake) -> void:
	_take_to_review = null
	_show_edit_status(DISCARDED_TEMPLATE % take.folder_name(), EDIT_MESSAGE_SECONDS)


func _on_edit_failed(reason: String) -> void:
	push_warning("Reels captioning failed: %s" % reason)
	_show_edit_status(EDIT_FAILED_TEMPLATE % reason, EDIT_MESSAGE_SECONDS)


func _show_idle_button() -> void:
	_set_record_button(RECORD_TEXT, BUTTON_COLOR, BUTTON_HOVER_COLOR)
	_record_button.disabled = false
	_record_button.visible = _is_on


func _show_recording_button() -> void:
	_message_timer.stop()
	_set_record_button(STOP_TEXT, RECORDING_COLOR, RECORDING_HOVER_COLOR)


func _show_saving() -> void:
	_set_record_button(SAVING_TEXT, BUTTON_COLOR, BUTTON_COLOR)
	_record_button.disabled = true


func _on_saved(output_path: String) -> void:
	print("Reels take saved to %s" % output_path)
	_show_message(SAVED_TEMPLATE % output_path.get_file())
	if ReelsEditor.has_voice(output_path):
		_editor.edit(output_path)
		_show_edit_status(EDITING_TEXT, 0.0)


func _on_failed(reason: String) -> void:
	push_warning("Reels recording failed: %s" % reason)
	_stage.show_recording(false)
	_show_message(reason)


## The message stays on the button for a moment, even if Reels was turned off meanwhile.
func _show_message(text: String) -> void:
	_set_record_button(text, BUTTON_COLOR, BUTTON_HOVER_COLOR)
	_record_button.disabled = true
	_record_button.show()
	_message_timer.start(MESSAGE_SECONDS)


func _set_record_button(text: String, color: Color, hover_color: Color) -> void:
	_record_button.text = text
	_record_button.add_theme_stylebox_override("normal", _button_style(color))
	_record_button.add_theme_stylebox_override("hover", _button_style(hover_color))
	_record_button.add_theme_stylebox_override("pressed", _button_style(hover_color))
	_record_button.add_theme_stylebox_override("disabled", _button_style(color))


static func _button_style(color: Color) -> StyleBoxFlat:
	var style: StyleBoxFlat = StyleBoxFlat.new()
	style.bg_color = color
	style.set_corner_radius_all(12)
	style.content_margin_left = 14.0
	style.content_margin_right = 14.0
	style.content_margin_top = 6.0
	style.content_margin_bottom = 7.0
	return style
