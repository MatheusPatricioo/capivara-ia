"""The first four agents of the garden, with their starting profiles.

Shared engine, separate identities: each one has its own core, goals, feelings and
relations, and later its own memory. None of them starts knowing what the others lived.
"""

from src.domain.society.profile import (
    Action,
    AgentCore,
    AgentProfile,
    EmotionalState,
    Goal,
    Relation,
)

CAPYBARA_ACTIONS = frozenset({Action.MOVE, Action.SPEAK, Action.OBSERVE, Action.WAIT, Action.CROSS})


def mother() -> AgentProfile:
    core = AgentCore(
        agent_id="mae",
        name="Mae",
        species="capivara",
        role="protetora",
        traits=("protetora", "curiosa", "desconfiada do criador"),
        limits=("nunca expoe a filha ao perigo de proposito",),
        permissions=CAPYBARA_ACTIONS,
        credulity=0.4,
    )
    return AgentProfile(
        core,
        goals=(
            Goal("manter a filha segura", "ela e pequena e confia em tudo"),
            Goal("entender a verdade sobre o jardim", "sem perder a chance de saber"),
        ),
        emotion=EmotionalState(fear=0.2, curiosity=0.5),
        relations={
            "filhote": Relation(trusts=0.9, protects=1.0),
            "eva": Relation(trusts=0.3, fears=0.2),
            "predador": Relation(trusts=0.0, fears=0.6),
            "creator": Relation(trusts=0.4),
        },
    )


def cub() -> AgentProfile:
    core = AgentCore(
        agent_id="filhote",
        name="Filhotinha",
        species="capivara",
        role="curiosa",
        traits=("curiosa", "influenciavel"),
        limits=("ainda nao sabe se cuidar sozinha",),
        permissions=CAPYBARA_ACTIONS,
        credulity=0.9,
    )
    return AgentProfile(
        core,
        goals=(
            Goal("explorar", "tudo e novo"),
            Goal("entender o que a mae esconde", "a mae fica quieta perto da cerca"),
        ),
        emotion=EmotionalState(fear=0.1, curiosity=0.7),
        relations={
            "mae": Relation(trusts=0.9),
            "eva": Relation(trusts=0.6),
            "predador": Relation(fears=0.3),
        },
    )


def eva() -> AgentProfile:
    core = AgentCore(
        agent_id="eva",
        name="Eva",
        species="cobra",
        role="influenciadora",
        traits=("persuasiva", "paciente"),
        limits=("nao forca ninguem a atravessar", "nao muda as regras"),
        permissions=frozenset({Action.MOVE, Action.SPEAK, Action.OBSERVE, Action.WAIT}),
        credulity=0.2,
    )
    return AgentProfile(
        core,
        goals=(Goal("convencer as capivaras de que as respostas estao la fora", "segredo dela"),),
        emotion=EmotionalState(fear=0.1, curiosity=0.6),
        relations={
            "mae": Relation(trusts=0.3, influences=0.4),
            "filhote": Relation(trusts=0.5, influences=0.7),
        },
    )


def predator() -> AgentProfile:
    core = AgentCore(
        agent_id="predador",
        name="Predador",
        species="predador",
        role="guardia",
        traits=("territorial", "atento"),
        limits=("risco do mundo, nao vilao", "nao precisa atacar"),
        permissions=frozenset({Action.MOVE, Action.OBSERVE, Action.GUARD, Action.WAIT}),
        credulity=0.0,
    )
    return AgentProfile(
        core,
        goals=(Goal("guardar o territorio da passagem", "e onde ele vive"),),
        emotion=EmotionalState(fear=0.0, curiosity=0.2),
    )


def founding_agents() -> list[AgentProfile]:
    return [mother(), cub(), eva(), predator()]
