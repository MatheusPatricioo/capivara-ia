from collections.abc import Callable
from datetime import time

from src.application.world_sky import SkyView
from src.domain.rest import Rest
from src.domain.weather import Sky, Weather

TIME_PLACEHOLDER = "{time}"
PERIOD_PLACEHOLDER = "{period}"
WEATHER_PLACEHOLDER = "{weather}"
HOME_PLACEHOLDER = "{home}"

# Where she is while resting, said to her in every cycle and every chat message.
HOME_SENTENCES = {
    Rest.AWAKE: "",
    Rest.NIGHT_OWL: (
        " É noite, mas você está sem sono e continua acordada, aproveitando a calmaria."
    ),
    Rest.SLEEPING: " Você estava dormindo na sua casinha, quentinha e com sono.",
    Rest.SHELTERING: (
        " Você está abrigada na sua casinha, olhando a chuva pela porta, pensativa:"
        " é um bom momento para refletir e escrever, não para sair."
    ),
    Rest.AT_WINDOW: (
        " Está chovendo e você está na janela da sua casinha, vendo as gotas escorrerem:"
        " um bom momento para refletir e escrever, não para sair."
    ),
    Rest.IN_GAZEBO: (
        " Está chovendo e você está sentada no coreto, ouvindo a chuva no telhado e vendo"
        " tudo molhado ao redor: um bom momento para refletir e escrever, não para sair."
    ),
}

SKY_NAMES = {
    Sky.CLEAR: "céu limpo",
    Sky.CLOUDY: "nublado",
    Sky.FOG: "neblina",
    Sky.RAIN: "chovendo",
    Sky.STORM: "tempestade",
}
# Where each part of the day starts, latest first: the first start not after the time wins.
PERIOD_STARTS = (
    (time(18, 0), "de noite"),
    (time(12, 0), "de tarde"),
    (time(6, 0), "de manhã"),
    (time(0, 0), "de madrugada"),
)


class WorldNow:
    """What she sees around her right now: the time of day and the weather of her world.

    Without it she only knew what she remembered, so at night she said she wished to see
    the night sky. Read on every call: the time changes while she thinks and talks.
    """

    def __init__(
        self,
        look: Callable[[], SkyView],
        template: str,
        rest: Callable[[], Rest] | None = None,
    ) -> None:
        self._look = look
        self._template = template
        self._rest = rest

    def compose(self) -> str:
        view = self._look()
        time_of_day = view.world_time.time_of_day
        return (
            self._template.replace(TIME_PLACEHOLDER, f"{time_of_day:%H:%M}")
            .replace(PERIOD_PLACEHOLDER, day_period(time_of_day))
            .replace(WEATHER_PLACEHOLDER, _weather_part(view.weather))
            .replace(HOME_PLACEHOLDER, HOME_SENTENCES[self._rest() if self._rest else Rest.AWAKE])
            .strip()
        )


def day_period(time_of_day: time) -> str:
    return next(name for start, name in PERIOD_STARTS if time_of_day >= start)


def _weather_part(weather: Weather | None) -> str:
    """Left out while the weather was never read: better silent than a made-up sky."""
    if weather is None:
        return ""
    return f", {SKY_NAMES[weather.sky]}, {weather.temperature_celsius:.0f} °C"
