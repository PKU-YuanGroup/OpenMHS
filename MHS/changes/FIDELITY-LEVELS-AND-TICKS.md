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

Now the first sentence decides. `timestep_ms` names the interval one tick advances:

- the physics timestep, when the adapter accepts `ticks` in physics steps and accounts
  for the physics steps each control call integrates;
- the control period, when a tick is one control call and the adapter cannot account for
  the physics steps inside it. Its `gaps` say that a tick is a control step, how many
  physics steps it integrates, and that they are not counted.

Both numbers stay in `operating_notes` and the binding notes, as before. Naming the
physics timestep while a tick advances a control period is now stated as an error. An
event-driven model keeps `timestep_ms: 0` (the table entry no longer says "analytic":
an event-bounded propagation of integrated dynamics is event-driven too) and reports no
duration computed from ticks.

Not chosen: holding every simulator of the second kind back until its adapter can count
physics steps (most Gymnasium environments expose no clock to count with), and keeping
the physics timestep with the mismatch stated as a gap (a client that multiplies would
be wrong, and nothing machine-readable would tell it so).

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
