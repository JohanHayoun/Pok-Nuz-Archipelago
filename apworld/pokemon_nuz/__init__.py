from .client import PokemonFRLGClient
from .world import PokemonFRLGSettings, PokemonFRLGWebWorld, PokemonNuzWorld

# One-button play launcher (Archipelago Launcher card "Pokemon Nuz'"); see play.py.
def _run_play(*args):
    from worlds.LauncherComponents import launch
    from .play import main
    launch(main, name="PokemonNuzPlay", args=args)


try:
    from worlds.LauncherComponents import Component, SuffixIdentifier, Type, components
    components.append(Component("Pokemon Nuz'", func=_run_play, component_type=Type.CLIENT,
                                file_identifier=SuffixIdentifier(".apnuzleafgreen"),
                                description="Solo, host or join a Pokemon Nuz' game / Jouer en solo, heberger ou rejoindre"))
except ImportError:  # unit tests load modules without Archipelago
    pass
