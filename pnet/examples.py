"""Reference examples from the PNet whitepaper (Appendices A and B).

Reference:
    Chay, Z. E., Goh, B. F., & Ling, M. H. T.
    "PNet: A Python Library for Petri Net Modeling and Simulation."
"""

from .engine import PNet


def build_bread_baking_model() -> PNet:
    """Create the Bread Baking model from PNet whitepaper Appendix A."""
    net = PNet()

    # The ingredients
    net.add_places("flour", {"flour": 1000})
    net.add_places("water", {"water": 500})
    net.add_places("sugar", {"sugar": 20})
    net.add_places("yeast", {"yeast": 1})

    # The "utensils"
    net.add_places(
        "mixer",
        {"flour": 0, "water": 0, "sugar": 0, "yeast": 0, "dough": 0},
    )
    net.add_places("pan", {"dough": 0})
    net.add_places("oven", {"dough": 0, "bread": 0})
    net.add_places("table", {"bread": 0, "temperature": 400})
    net.add_places("air", {"heat": 0})

    # The steps
    net.add_rules("add_flour", "step", ["flour.flour -> mixer.flour; 100"])
    net.add_rules("add_water", "step", ["water.water -> mixer.water; 50"])
    net.add_rules("add_sugar", "step", ["sugar.sugar -> mixer.sugar; 2"])
    net.add_rules("add_yeast", "delay", ["yeast.yeast -> mixer.yeast; 0.5; 5"])
    net.add_rules(
        "blend",
        "step",
        [
            "mixer.flour -> mixer.dough; 80",
            "mixer.water -> mixer.dough; 40",
            "mixer.sugar -> mixer.dough; 1.5",
            "mixer.yeast -> mixer.dough; 1",
        ],
    )
    net.add_rules(
        "rise",
        "incubate",
        [
            "10; mixer.dough -> pan.dough; "
            "mixer.flour == 0; mixer.water == 0; "
            "mixer.sugar == 0; mixer.yeast == 0"
        ],
    )
    net.add_rules("set", "incubate", ["10; pan.dough -> oven.dough; pan.dough > 0"])
    net.add_rules("bake", "ratio", ["oven.dough -> oven.bread; 0.3; oven.dough < 1; 0"])
    net.add_rules(
        "transfer",
        "incubate",
        ["1; oven.bread -> table.bread; oven.dough < 1; oven.bread > 0"],
    )

    def cooling(places):
        place = places["table"]
        temp = place.attributes["temperature"]
        if temp <= 30.0:
            return 0.0
        return 0.1 * temp

    net.add_rules(
        "cool",
        "function",
        ["table.temperature -> air.heat", cooling, "table.bread > 0"],
    )
    return net


def build_sirs_model(
    infection: float = 0.01,
    recovery: float = 0.005,
    resusceptible: float = 0.01,
) -> PNet:
    """Create the SIRS epidemiological model from PNet whitepaper Appendix B."""
    net = PNet()
    net.add_places("susceptible", {"susceptible": 100})
    net.add_places("infected", {"infected": 0})
    net.add_places("recovered", {"recovered": 0})

    def susceptible_infected(places):
        place = places["susceptible"]
        susceptible = place.attributes["susceptible"]
        return infection * susceptible

    def infected_recovered(places):
        place = places["infected"]
        infected = place.attributes["infected"]
        return recovery * infected

    def recovered_susceptible(places):
        place = places["recovered"]
        recovered = place.attributes["recovered"]
        return resusceptible * recovered

    net.add_rules(
        "infection",
        "function",
        [
            "susceptible.susceptible -> infected.infected",
            susceptible_infected,
            "susceptible.susceptible > 0",
        ],
    )
    net.add_rules(
        "recovery",
        "function",
        [
            "infected.infected -> recovered.recovered",
            infected_recovered,
            "infected.infected > 0",
        ],
    )
    net.add_rules(
        "resusceptible",
        "function",
        [
            "recovered.recovered -> susceptible.susceptible",
            recovered_susceptible,
            "recovered.recovered > 0",
        ],
    )
    return net
