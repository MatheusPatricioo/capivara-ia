class_name DayCounter
extends Label

## How many days her world has lived, in a corner of the picture: "Dia 1" on the first day
## the world ran on this computer. A take's script can show another day ("dia: 7").

const GROUP_NAME: StringName = &"day_counter"
const TEMPLATE: String = "Dia %d"
const SAVE_PATH: String = "user://day_counter.cfg"
const SECONDS_PER_DAY: int = 86400


func _ready() -> void:
	add_to_group(GROUP_NAME)
	# shortcut: counted once at start, so a world left running past midnight shows the
	# day it started on until it restarts.
	show_day(_days_lived())


func show_day(day: int) -> void:
	text = TEMPLATE % day


## Days since the first day saved in SAVE_PATH, counting that day as 1.
func _days_lived() -> int:
	var today: int = _local_day_number()
	var config: ConfigFile = ConfigFile.new()
	config.load(SAVE_PATH)
	if not config.has_section_key("days", "first_day"):
		config.set_value("days", "first_day", today)
		config.save(SAVE_PATH)
	return today - int(config.get_value("days", "first_day")) + 1


## The local date as a whole number of days, so a new day starts at local midnight.
static func _local_day_number() -> int:
	var local_date: Dictionary = Time.get_date_dict_from_system()
	return int(Time.get_unix_time_from_datetime_dict(local_date) / SECONDS_PER_DAY)
