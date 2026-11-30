# FIDELITY-LEVELS-AND-TICKS — what F1 means and what `timestep_ms` names

Two sentences of MHS-005 could not be applied to simulators that exist: no fidelity
level fitted a model that integrates dynamics without resolving contacts, and no value
of `timestep_ms` satisfied FID-015 for an adapter whose tick is a control call of
several physics steps. This change settles both readings in the text. No field, schema,
catalogue entry or SDK behaviour changes.

This record follows the content list of MHS-010 GOV-006. Its status is at the end.

## Problem

An independent review of twenty-eight simulator packages (2026-11-29) read MHS-005
literally and held eighteen back.

- **Level.** §2.3 had F0 "no dynamics" and F1 "rigid-body dynamics with contacts". A
  cart-pole, a free-flying vehicle, a point-mass world with collisions switched off and
  a deformable-body solver integrate equations of motion, so they are not F0; none is
  rigid-body dynamics with contacts, so by the letter none was F1. A device without a
  level does not load (`fidelity.fidelity_level must be F0..F3`). The specification's
  own examples disagreed: the architecture chapter's cart-pole manifest said F0, the
  reference package for the same environment has always said F1 (`MHS/changes/WP-11.md`).
  The F1 row also began "F0 requirements plus", which inherits "no claim about forces"
  and "gaps MUST mention absence of dynamics".
- **Tick.** FID-015 said that `timestep_ms` defines the unit of `ticks`, that the
  simulated duration is `ticks × timestep_ms`, and that `timestep_ms` MUST name the
  physics timestep when the model separates it from the control period. The three hold
  together only when ticks are physics steps (the reference SDK's `physics_ticks_v1`).
  An adapter whose tick is one environment call of five physics steps, and that cannot
  read a physics clock, could not satisfy them: with the physics timestep the product
  understates the duration five times.

## Use cases

Gymnasium and PhysX environments with a fixed decimation and no readable physics clock
(nine of the held packages); cart-poles, quadrotors, fixed-wing and point-mass models
without contact resolution (eight of the held packages).

## Normative text

- **§2.3, F1.** "Integrated dynamics. The state evolves under forces or torques through
  equations of motion that an engine or an integrator steps (rigid bodies, point masses,
  vehicles, deformable bodies), with or without contact resolution." Its requirements
  are stated in full: the deployed engine or integrator, `timestep_ms` under FID-015, at
  least one gap about contact or actuator fidelity, and, if the model resolves no
  contacts, that statement in `gaps`. A paragraph under the table says that the level
  names what the model computes, with examples of F1 and F0.
- **§2.3, F3.** Its `gaps` follow FID-040 and FID-041 (the row inherited a mandatory
  gap that FID-041 lets a validated model omit).
- **FID-015.** The sentence "`timestep_ms` MUST name the physics timestep; a client that
  needs the control period reads the notes" is replaced by: `timestep_ms` MUST equal the
  simulated time advanced by one exposed tick, regardless of native call boundaries; a
  binding that exposes physics steps names the physics timestep and MUST account for
  completed physics steps; a binding that exposes control ticks names the control
  period, MUST disclose in `gaps` the number of physics steps in a tick or how it
  varies, and MUST state which unit its receipts count. Both numbers stay in
  `operating_notes` and the binding notes, as before. The rest of the rule is unchanged.
- **§2.1, `timestep_ms`.** The table entry says what the field is under FID-015.

## Requirement ids

Changed: FID-015. No id is added or removed. The level table has no id.

## Schema and catalogue

None. `fidelity_level` stays the enumeration F0 to F3; `timestep_ms` stays a number.

## Conformance tests

**Missing, and required before acceptance** (GOV-006, GOV-007). FID-015 and the meaning
of a level have no executable check in suite 1.4.1 (`applicability.json`:
`not_verified`); the generated inventory here is refreshed for the moved lines only.
The change alters what a conforming manifest declares, so it needs a check that covers a
decimated physics-tick binding and a fixed control-tick binding, including the duration
each reports. An untimed stock Gymnasium backend would fail such a check today (see
"What this does not settle").

## Compatibility and migration

- A manifest that declared a contact-free integrated model F1 was the practice of the
  reference packages and is now what the text says. A manifest that declared one F0
  (the architecture chapter's cart-pole example, and its shipped copy
  `MHS/schema/examples/adapter.gymnasium-cartpole.json`) is corrected to F1 with a
  no-contact gap.
- A package that follows the old wording and names the physics timestep, although its
  tick is a control call of several physics steps, does not meet the new wording. It did
  not meet the old one either: its `ticks × timestep_ms` was wrong. Such packages are
  corrected with the per-backend fidelity declarations, package by package against the
  pinned source.

## Security and safety

A simulated device has no physical effect. The change removes a way to mislead a client
about simulated time (a product that understates it). It adds no way to claim more than
a model does: F1 is the lowest level above "no dynamics", the no-contact statement is
mandatory, F2 continues to inherit F1, and F3's gap disclosure follows FID-040 and
FID-041.

## Alternatives not chosen

- *F0 with a gap that names the dynamics*: the level would say "no dynamics" about a
  model whose point is its dynamics. *A new level*: the level is an enumeration in the
  schema of a published preview.
- *Hold every simulator back until its adapter counts physics steps*: most Gymnasium
  environments expose no clock to count with. *Keep the physics timestep and state the
  mismatch as a gap*: a client that multiplies would be wrong, and nothing
  machine-readable would tell it so.

## What this does not settle

- **Event-driven models that are not analytic.** The `timestep_ms` entry still allows
  `0` "only for event-driven analytic models". A model that integrates dynamics up to an
  event of varying length has no valid declaration (no recorded package is one today; the
  orbital propagator first counted as one turned out to be a control call of a nominal
  period): `cap.world.step.v1` is catalogued as advancing "a bounded number of fixed
  timesteps", the catalogue has precedence over this chapter (GOV-005), and its text is
  part of the catalogue digest that every package's `reference.json` records. That needs
  its own proposal with a catalogue revision.
- **Receipts of a backend without a timing declaration.** FID-015 also asks a step
  receipt for `ticks` and the simulated duration. The reference SDK reports a
  command-local count and a duration only with `physics_ticks_v1`. A stock Gymnasium
  backend without that declaration returns the episode's `tick` in the step output (it
  restarts at an autoreset) and no simulated duration. This change allows its author to
  declare the correct `timestep_ms`; its receipts fall short of the rule as they did
  before, and `MHS/sdk/docs/simulation-timing.md` says so.
- **The requested and the completed count.** FID-015's receipt sentence says `ticks`
  for both. The SDK's timed backends distinguish them; the sentence is unchanged here.
- **A fake that integrates its own simplified dynamics.** CORE-111 and the profile
  summary say a fake is F0; the authoring guide excepts a fake that runs the upstream's
  own step. This change states the level of the `sim` backend only.

## Review

Three rounds by an independent model reviewer (reports kept by the orchestrator). The
first found that F1 inherited F0's requirements and that the first draft's event-driven
case contradicted the duration rule and the catalogue; the second found the catalogue's
precedence and proposed the duration-first wording used here. The event-driven case was
then removed from this change.

## Status and decision record

This is a draft on `spec/fidelity-levels-ticks` (proposal: issue 30). It was written on
2026-11-29 by the model that orchestrates this program; three review rounds by an
independent model are summarised above. Acceptance requires a public decision record
reflecting the editors' rough consensus under GOV-003, and the conformance update named
above. Neither exists. The draft is not to be merged by its author.

Until the editors decide, simulator packages follow what recorded packages on main
already declare: F1 with a gap that says what of "rigid-body dynamics with contacts"
the model does not do, and, where a tick is a control call, the control period in
`timestep_ms` with both numbers in the notes. Each such package says so in its notes.
