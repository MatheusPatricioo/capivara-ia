class_name TakeScript
extends RefCounted

## A take's script, written by her creator in roteiro.txt: one step per line, as
## "command: argument". Blank lines and lines starting with # are ignored.
##
##     ir: lago                  walks to a place (computador, lago, comedouro, casa,
##                               correio, coreto)
##     esperar: 3                stands still for some seconds
##     passear: 8                strolls freely for some seconds
##     emote: curiosidade        pops a feeling's symbol above her head
##     falar: Olha só que lindo! shows the words in her speech balloon
##     pesquisar: vaga-lumes     walks to the computer and shows she is researching it
##     tela: desenhos, 6         walks to the computer and the picture switches to its screen,
##                               on that tab (historico, descobertas, desenhos, sugestoes),
##                               for some seconds (5 when left out)
##
## Only reads and checks the text: TakeScriptPlayer makes her do it.

const PLACES: Dictionary[String, StringName] = {
	"computador": &"computer",
	"lago": &"pond",
	"comedouro": &"food_bowl",
	"casa": &"dog_house",
	"casinha": &"dog_house",
	"correio": &"mailbox",
	"caixa de correio": &"mailbox",
	"coreto": &"gazebo",
}
## Feeling names in Portuguese (without accents), to the feelings CapybaraEmote draws.
const FEELINGS: Dictionary[String, String] = {
	"alegria": "joy",
	"feliz": "joy",
	"curiosidade": "curiosity",
	"curiosa": "curiosity",
	"entusiasmo": "enthusiasm",
	"animada": "enthusiasm",
	"surpresa": "surprise",
	"orgulho": "pride",
	"carinho": "gratitude",
	"amor": "gratitude",
	"alivio": "relief",
	"determinacao": "determination",
	"tristeza": "sadness",
	"triste": "sadness",
	"sono": "apathy",
	"tedio": "boredom",
	"raiva": "irritation",
	"brava": "irritation",
}
## Tab names, to their place among the computer screen's tabs (ComputerScreen.TAB_TITLES).
const SCREEN_TABS: Dictionary[String, int] = {
	"historico": 0,
	"descobertas": 1,
	"desenhos": 2,
	"sugestoes": 3,
}
const DEFAULT_SCREEN_SECONDS: float = 5.0
const COMMANDS: PackedStringArray = ["ir", "esperar", "passear", "emote", "falar", "pesquisar", "tela"]
const MAX_SECONDS: float = 60.0
const ACCENTS: Dictionary[String, String] = {
	"á": "a", "à": "a", "â": "a", "ã": "a", "é": "e", "ê": "e", "í": "i",
	"ó": "o", "ô": "o", "õ": "o", "ú": "u", "ç": "c",
}


class Step:
	var command: String = ""
	## For ir and pesquisar: the interaction point she walks to.
	var place_id: StringName = &""
	## For esperar, passear and tela.
	var seconds: float = 0.0
	## For tela: which tab of the computer screen.
	var tab_index: int = -1
	## For falar and pesquisar: the words; for emote: the feeling.
	var text: String = ""
	## The line as her creator wrote it, for the step panel.
	var written: String = ""


var steps: Array[Step] = []
## One message per wrong line, in Portuguese, like "Linha 3: não conheço o lugar 'lagoa'".
var errors: PackedStringArray = []


static func parse(script_text: String) -> TakeScript:
	var take_script: TakeScript = TakeScript.new()
	var lines: PackedStringArray = script_text.replace("\r", "").split("\n")
	for index: int in lines.size():
		var line: String = lines[index].strip_edges()
		if line.is_empty() or line.begins_with("#"):
			continue
		var problem: String = take_script._add_step(line)
		if not problem.is_empty():
			take_script.errors.append("Linha %d: %s" % [index + 1, problem])
	if take_script.errors.is_empty() and take_script.steps.is_empty():
		take_script.errors.append("O roteiro está vazio: escreva um passo por linha, como \"ir: lago\".")
	return take_script


func is_valid() -> bool:
	return errors.is_empty()


## Adds the step written on line, or returns what is wrong with it.
func _add_step(line: String) -> String:
	var separator: int = line.find(":")
	if separator == -1:
		return "falta o \":\" (escreva \"comando: valor\", como \"ir: lago\")."
	var step: Step = Step.new()
	step.command = plain(line.substr(0, separator))
	step.written = line
	var argument: String = line.substr(separator + 1).strip_edges()
	if step.command not in COMMANDS:
		return "não conheço o comando '%s'. Use: %s." % [step.command, ", ".join(COMMANDS)]
	var problem: String = _read_argument(step, argument)
	if problem.is_empty():
		steps.append(step)
	return problem


func _read_argument(step: Step, argument: String) -> String:
	match step.command:
		"ir":
			step.place_id = PLACES.get(plain(argument), &"")
			if step.place_id.is_empty():
				return "não conheço o lugar '%s'. Use: %s." % [argument, ", ".join(PLACES.keys())]
		"esperar", "passear":
			step.seconds = _seconds_of(argument)
			if step.seconds <= 0.0 or step.seconds > MAX_SECONDS:
				return "'%s' não é um tempo válido (escreva segundos, de 0,5 a %d)." % [argument, int(MAX_SECONDS)]
		"emote":
			step.text = FEELINGS.get(plain(argument), "")
			if step.text.is_empty():
				return "não conheço o sentimento '%s'. Use: %s." % [argument, ", ".join(FEELINGS.keys())]
		"tela":
			return _read_screen_step(step, argument)
		"falar", "pesquisar":
			step.text = argument.trim_prefix("\"").trim_suffix("\"").strip_edges()
			if step.text.is_empty():
				return "escreva o que ela vai %s depois do \":\"." % step.command
			if step.command == "pesquisar":
				step.place_id = PLACES["computador"]
	return ""


## "desenhos, 6" or "desenhos": a tab and, optionally, for how many seconds.
func _read_screen_step(step: Step, argument: String) -> String:
	var comma: int = argument.rfind(",")
	var tab_name: String = plain(argument.substr(0, comma) if comma != -1 else argument)
	step.tab_index = SCREEN_TABS.get(tab_name, -1)
	if step.tab_index == -1:
		return "não conheço a aba '%s'. Use: %s." % [tab_name, ", ".join(SCREEN_TABS.keys())]
	step.place_id = PLACES["computador"]
	step.seconds = DEFAULT_SCREEN_SECONDS
	if comma != -1:
		var seconds_text: String = argument.substr(comma + 1)
		step.seconds = _seconds_of(seconds_text)
		if step.seconds <= 0.0 or step.seconds > MAX_SECONDS:
			return "'%s' não é um tempo válido (escreva segundos, de 0,5 a %d)." % [seconds_text.strip_edges(), int(MAX_SECONDS)]
	return ""


## "3", "3s", "2,5 segundos" → seconds; 0 when it is not a number.
static func _seconds_of(argument: String) -> float:
	var number: String = plain(argument).replace("segundos", "").replace("segundo", "").replace("s", "")
	number = number.replace(",", ".").strip_edges()
	return number.to_float() if number.is_valid_float() else 0.0


## Lower case, without accents and surrounding spaces: "Lagoa " and "lagoa" are the same.
static func plain(word: String) -> String:
	var lowered: String = word.strip_edges().to_lower()
	for accented: String in ACCENTS:
		lowered = lowered.replace(accented, ACCENTS[accented])
	return lowered
