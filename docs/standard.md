# Project standard

Every repository this project owns (`bof3`, `bof3-decomp`, `bof3-status`, `bof3-tools`, `bof3-player`, `bof3-wiki`) meets the same bar. Third-party submodules keep their owners' terms and are not changed.

- **Notice.** Public repositories state: fan project, not affiliated with or endorsed by Capcom; *Breath of Fire* is Capcom's trademark; no game data is included; bring your own disc.
- **License.** `bof3-decomp` uses CC0 1.0; all other repositories use MIT, with `LICENSE` at the root and in each standalone package.
- **Game data.** No retail bytes, retail text, or extracted assets in the tree or history. Tests that need the disc skip without it; fixtures are synthetic.
- **Tools.** `--help` states a one-line purpose, every switch and default, and runnable examples; shared switches stay consistent (`-i/--input`, `-o/--output`, `--list`, `--json`, `-q`); errors name what failed and the next action.
- **Speed & test output.** No-change runs stay near instant; measure with `time` before optimizing. Inspection artifacts go under the build folder (`CARGO_TARGET_TMPDIR` for Rust), never into the source tree.

## Writing

Docs, comments, commit messages, and pull requests follow one standard.

- **Current.** Present tense; no history, hedging, or filler.
- **What, not how.** Say what a thing does and why. The code shows how.
- **Developer voice.** Write as the game's own programmers would: use the game's names (Ryu, Dragon genes, faeries, the fishing minigame) and standard game-development terms (actor, sprite, ordering table, update, draw, spawn, state). Short sentences, active voice, one term per concept.
- **Orwell's six rules** ("Politics and the English Language", 1946):
  1. Never use a metaphor, simile, or other figure of speech that you are used to seeing in print.
  2. Never use a long word where a short one will do.
  3. If it is possible to cut a word out, always cut it out.
  4. Never use the passive where you can use the active.
  5. Never use a foreign phrase, a scientific word, or a jargon word if you can think of an everyday English equivalent.
  6. Break any of these rules sooner than say anything outright barbarous.

Rule 5 never replaces a game or game-development term; those are the everyday words here.

## Comments

A comment is minimal and exists only to say what a name or type cannot:

- what the thing is or does, in one line;
- its source (game function and address, Sony manual chapter, or `psx-spx` section);
- a constraint the next editor must keep (a fixed size, a byte order).

Write in the game's terms, describing behavior rather than mechanism: `/* Orbits the effect around its battler while its timer runs. */`, not "Turns the orbiting effect one step around its battler and ages its timers."

Delete anything else: comments that retell code, history, evidence, tools, rationale, or section banners. Public doc comments state the contract (return value, failure conditions, units) in one line when possible. Evidence for a decomp name goes in the commit body and in `config/symbols/<image>.toml` `source`.

Standing exceptions: legal text, tool directives, `@bug`, and the decomp exceptions in [decomp conventions](https://github.com/raulcorreia7/bof3-decomp/blob/main/docs/conventions.md#comments).
