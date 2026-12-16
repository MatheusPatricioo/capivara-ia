class_name TakeScript
extends RefCounted

## A take's script, written by her creator in roteiro.txt: one step per line, as
## "command: argument". Blank lines and lines starting with # are ignored.
##
##     ir: lago                  walks to a place (computador, lago, comedouro, casa,
##                               correio, coreto, escrivaninha, canteiro)
##     correr: canteiro          like ir, much faster
##     esperar: 3                stands still for some seconds
##     passear: 8                strolls freely for some seconds
##     emote: curiosidade        pops a feeling's symbol above her head
##     falar: Olha só que lindo! shows the words in her speech balloon
##     pesquisar: vaga-lumes     walks to the computer and shows she is researching it
##     tela: desenhos, 6         walks to the computer and the picture switches to its screen,
##                               on that tab (historico, descobertas, desenhos, sugestoes),
##                               for some seconds (5 when left out)
##     girar: 3                  spins quickly in place, that many turns
##     fogo: acender             lights the flower bed (acender) or brings it back (resetar)
##     balde: apagar             bucket errands: pegar (picks it up), encher (fills it at the
##                               pond), apagar (waters the burning flowers, refilling until
##                               the fire is out), largar (puts it back on its spot)
##     deitar: 5                 lies down on her side, breathing slowly, for some seconds
##     chorar: 8                 her sad pose: lies down on her side with tears running
##                               from her eye, for some seconds
##     anotar: Comprar milho     walks to the writing desk and the picture switches to a
##                               paper where the words appear little by little
##     dia: 7                    shows that number on the day counter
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
	"escrivaninha": &"writing_desk",
	"canteiro": &"flower_bed",
	"flores": &"flower_bed",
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
## Action names for fogo, to what TakeScriptPlayer asks of the FlowerFire.
const FIRE_ACTIONS: Dictionary[String, String] = {
	"acender": "ignite",
	"resetar": "reset",
}
## Action names for balde, to what TakeScriptPlayer asks of the BucketCarrier.
const BUCKET_ACTIONS: Dictionary[String, String] = {
	"pegar": "pick_up",
	"encher": "fill",
	"apagar": "put_out",
	"largar": "put_back",
}
const DEFAULT_SCREEN_SECONDS: float = 5.0
const COMMANDS: PackedStringArray = [
	"ir", "correr", "esperar", "passear", "emote", "falar", "pesquisar", "tela",
	"girar", "fogo", "balde", "deitar", "chorar", "anotar", "dia",
]
const MAX_SECONDS: float = 60.0
const MAX_TURNS: int = 10
const MAX_DAY: int = 9999
const ACCENTS: Dictionary[String, String] = {
	"á": "a", "à": "a", "â": "a", "ã": "a", "é": "e", "ê": "e", "í": "i",
	"ó": "o", "ô": "o", "õ": "o", "ú": "u", "ç": "c",
}


class Step:
	var command: String = ""
	## For ir, correr, pesquisar, tela and anotar: the interaction point she walks to.
	var place_id: StringName = &""
	## For esperar, passear, tela, deitar and chorar.
	var seconds: float = 0.0
	## For tela: which tab of the computer screen.
	var tab_index: int = -1
	## For girar: how many turns; for dia: the day to show.
	var turns: int = 0
	## For falar, pesquisar and anotar: the words; for emote: the feeling; for fogo and
	## balde: the action (a value of FIRE_ACTIONS or BUCKET_ACTIONS).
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
		"ir", "correr":
			step.place_id = PLACES.get(plain(argument), &"")
			if step.place_id.is_empty():
				return "não conheço o lugar '%s'. Use: %s." % [argument, ", ".join(PLACES.keys())]
		"esperar", "passear", "deitar", "chorar":
			step.seconds = _seconds_of(argument)
			if step.seconds <= 0.0 or step.seconds > MAX_SECONDS:
				return "'%s' não é um tempo válido (escreva segundos, de 0,5 a %d)." % [argument, int(MAX_SECONDS)]
		"emote":
			step.text = FEELINGS.get(plain(argument), "")
			if step.text.is_empty():
				return "não conheço o sentimento '%s'. Use: %s." % [argument, ", ".join(FEELINGS.keys())]
		"tela":
			return _read_screen_step(step, argument)
		"girar":
			step.turns = _turns_of(argument)
			if step.turns < 1 or step.turns > MAX_TURNS:
				return "'%s' não é um número de voltas válido (escreva de 1 a %d)." % [argument, MAX_TURNS]
		"dia":
			step.turns = argument.to_int() if argument.strip_edges().is_valid_int() else 0
			if step.turns < 1 or step.turns > MAX_DAY:
				return "'%s' não é um dia válido (escreva de 1 a %d)." % [argument, MAX_DAY]
		"fogo":
			step.text = FIRE_ACTIONS.get(plain(argument), "")
			if step.text.is_empty():
				return "não conheço a ação '%s' do fogo. Use: %s." % [argument, ", ".join(FIRE_ACTIONS.keys())]
		"balde":
			step.text = BUCKET_ACTIONS.get(plain(argument), "")
			if step.text.is_empty():
				return "não conheço a ação '%s' do balde. Use: %s." % [argument, ", ".join(BUCKET_ACTIONS.keys())]
		"falar", "pesquisar", "anotar":
			step.text = argument.trim_prefix("\"").trim_suffix("\"").strip_edges()
			if step.text.is_empty():
				return "escreva o que ela vai %s depois do \":\"." % step.command
			if step.command == "pesquisar":
				step.place_id = PLACES["computador"]
			elif step.command == "anotar":
				step.place_id = PLACES["escrivaninha"]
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


## "3", "3 voltas", "1 volta" → turns; 0 when it is not a whole number.
static func _turns_of(argument: String) -> int:
	var number: String = plain(argument).replace("voltas", "").replace("volta", "").strip_edges()
	return number.to_int() if number.is_valid_int() else 0


## Lower case, without accents and surrounding spaces: "Lagoa " and "lagoa" are the same.
static func plain(word: String) -> String:
	var lowered: String = word.strip_edges().to_lower()
	for accented: String in ACCENTS:
		lowered = lowered.replace(accented, ACCENTS[accented])
	return lowered
