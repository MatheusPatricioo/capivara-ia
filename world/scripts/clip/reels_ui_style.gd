class_name ReelsUiStyle
extends RefCounted

## The look of the Reels panels built in code (import panel, sound controls): the same
## warm dark brown and cream as the review screen, in one place.

const FONT_SIZE: int = 15
const TITLE_FONT_SIZE: int = 22
const TEXT_COLOR: Color = Color(0.98, 0.95, 0.88)
const HINT_COLOR: Color = Color(0.98, 0.95, 0.88, 0.65)
const BACKDROP_COLOR: Color = Color(0.0, 0.0, 0.0, 0.72)
const PANEL_COLOR: Color = Color(0.12, 0.09, 0.07, 0.96)
const BUTTON_COLOR: Color = Color(0.3, 0.24, 0.2)
const BUTTON_HOVER_COLOR: Color = Color(0.4, 0.32, 0.26)
const MAIN_COLOR: Color = Color(0.16, 0.5, 0.27)
const MAIN_HOVER_COLOR: Color = Color(0.2, 0.6, 0.33)
const DISABLED_TEXT_ALPHA: float = 0.35


static func label(text: String, color: Color = TEXT_COLOR, font_size: int = FONT_SIZE) -> Label:
	var new_label: Label = Label.new()
	new_label.text = text
	new_label.add_theme_font_size_override("font_size", font_size)
	new_label.add_theme_color_override("font_color", color)
	return new_label


static func button(text: String, color: Color = BUTTON_COLOR, hover_color: Color = BUTTON_HOVER_COLOR) -> Button:
	var new_button: Button = Button.new()
	new_button.text = text
	# A click must not leave the focus on it: Enter would press it again.
	new_button.focus_mode = Control.FOCUS_NONE
	new_button.add_theme_font_size_override("font_size", FONT_SIZE)
	for state: String in ["font_color", "font_hover_color", "font_pressed_color"]:
		new_button.add_theme_color_override(state, TEXT_COLOR)
	# A switched-off button fades out, so it does not look clickable.
	new_button.add_theme_color_override("font_disabled_color", Color(TEXT_COLOR, DISABLED_TEXT_ALPHA))
	new_button.add_theme_stylebox_override("normal", box(color, 8))
	new_button.add_theme_stylebox_override("hover", box(hover_color, 8))
	new_button.add_theme_stylebox_override("pressed", box(hover_color, 8))
	new_button.add_theme_stylebox_override("disabled", box(color.darkened(0.5), 8))
	return new_button


static func box(color: Color, padding: int) -> StyleBoxFlat:
	var style: StyleBoxFlat = StyleBoxFlat.new()
	style.bg_color = color
	style.set_corner_radius_all(10)
	style.content_margin_left = padding + 6
	style.content_margin_right = padding + 6
	style.content_margin_top = padding
	style.content_margin_bottom = padding
	return style
