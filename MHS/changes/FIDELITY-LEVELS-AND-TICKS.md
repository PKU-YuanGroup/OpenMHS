# FIDELITY-LEVELS-AND-TICKS — what F1 means and what `timestep_ms` names

Two sentences of MHS-005 could not be applied to simulators that exist. An independent
review of twenty-eight simulator packages (2026-11-29) read both literally and held
eighteen packages back: nine because no fidelity level fitted the model, nine because no
value of `timestep_ms` satisfied FID-015. This change settles both readings. It changes
text only: no field, no schema, no SDK behaviour.

## F1 is integrated dynamics

Before: F0 "no dynamics", F1 "rigid-body dynamics with contacts". A cart-pole, a
free-flying vehicle, an orbital propagator, a point-mass world with collisions switched
off and a deformable-body solver integrate equations of motion, so they are not F0; none
of them is rigid-body dynamics with contacts, so by the letter they were not F1 either.
A device without a level does not load (`fidelity.fidelity_level must be F0..F3`).

Now: F1 is integrated dynamics, with or without contact resolution. The requirements
column already asked for "at least one gap about contact or actuator fidelity"; a model
that resolves no contacts must say so in `gaps`. The level names what the model
computes, not how accurate it is. The project's own reference example has always
declared Gymnasium's cart-pole F1 (`MHS/changes/WP-11.md`).

Not chosen: F0 with a gap that names the dynamics (the level would then say "no
dynamics" about a model whose whole point is its dynamics), and a new level (the level
field is an enumeration in the schema of a published preview).

## `timestep_ms` is what one tick advances

Before: FID-015 said that `timestep_ms` defines the unit of `ticks`, that the simulated
duration is `ticks × timestep_ms`, and that `timestep_ms` MUST name the physics timestep
when the model separates it from the control period. All three hold only for an adapter
whose ticks are physics steps (the reference SDK's `physics_ticks_v1`). An adapter whose
tick is one environment call of five physics steps, and that cannot read a physics clock,
could not satisfy them: with the physics timestep the product understates the duration
five times.

Now the first sentence decides. `timestep_ms` names the interval advanced by the tick
unit that the step binding exposes:

- the physics timestep, when the binding accepts `ticks` in physics steps; the adapter
  then accounts for the physics steps each native call completes;
- the duration of one native call, when a tick is one call of fixed simulated duration.
  When the call integrates several physics steps that is the control period, and `gaps`
  say that a tick is a control step, how many physics steps it integrates, and that the
  adapter does not count them;
- `0`, when a tick is an event of varying simulated duration. The table entry no longer
  says "analytic": an event-bounded propagation of integrated dynamics is event-driven
  too. The notes describe the event, and no duration is computed from a tick count.

Both numbers, and the steps per call, stay in `operating_notes` and the binding notes.
The receipt requirement is stated for the count that is known: the command-local count
of completed ticks, a duration only for a positive `timestep_ms`, an unresolved count
identified as such.

Not chosen: holding every simulator of the second kind back until its adapter can count
physics steps (most Gymnasium environments expose no clock to count with), and keeping
the physics timestep with the mismatch stated as a gap (a client that multiplies would
be wrong, and nothing machine-readable would tell it so).

## What this does not settle

- **Receipts of a backend without a timing declaration.** FID-015 also asks a step
  receipt for the command-local count of completed ticks and the simulated duration.
  The reference SDK reports them only with `physics_ticks_v1`. A stock Gymnasium backend
  without that declaration returns the episode's `tick` in the step output (it restarts
  at an autoreset) and no simulated duration. This change makes the manifest value of
  such a backend right; its receipts still fall short of the rule, as they did before,
  and `MHS/sdk/docs/simulation-timing.md` says so.
- **The capability catalogue's wording.** `cap.world.step.v1` is summarised as advancing
  "a bounded number of fixed timesteps", which does not describe an event-driven tick
  (`timestep_ms: 0`, allowed before this change for analytic models and now for any
  event-driven model). The catalogue text is part of the catalogue digest that every
  package's `reference.json` records, so it is reworded with the next catalogue
  revision and not here.

## What this does to packages already recorded

A package that follows the old wording, and names the physics timestep although its
tick is a control call of several physics steps, does not meet the new wording. It did
not meet the old one either (its product was wrong). Such packages are corrected with
the per-backend fidelity declarations, package by package against the pinned source.

## Decision record

Decided on 2026-11-29 by the orchestrating model under the owner's standing
authorisation for this program; not a human review. The owner can reverse either
reading by reverting this change; packages corrected under it state the numbers of both
readings in their notes.
