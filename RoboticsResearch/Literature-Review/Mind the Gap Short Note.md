# Mind the Gap: dual-state I/O for contact-rich imitation

> arXiv: [2602.08776](https://arxiv.org/abs/2602.08776) · Cuijie X. et al. · CoRL 2026 · 2026-02-09 (v2 2026-09-15)
> Short note (about 10 minutes); markdown copy of the Claude Doc version.

[Mind the Gap](https://arxiv.org/abs/2602.08776) shows that a policy given both the leader's command and the follower's executed pose, and trained to predict the command (EC2C), can apply and sense contact force with no force sensor.
With π0 on a low-cost ARX arm, strict wiping rises from 4/20 to 18/20 and blind plug insertion from 8/20 to 16/20 over a command-only policy (E2C).

## The idea

On a position-controlled teleop rig the leader command and the follower's executed pose differ, and that gap carries contact, payload, lag and the operator's compensation.
Which signals the policy reads and predicts decides whether the gap survives imitation.

<div align="center"><img src="media/mind-the-gap-io.png" alt="The three I/O designs: E2E reads and predicts execution, E2C reads and predicts commands, EC2C reads both and predicts commands" width="100%"></div>

*The three I/O designs compared in the paper (redrawn from the text; Fig. 2 of the paper).*

The controller is treated as a black box, and the gap is the command minus the execution:

$$
\mathbf{x}_{t+1}^e = \mathcal{B}(\mathbf{x}_t^e, \mathbf{x}_t^c; \theta_t), \qquad \boldsymbol{\epsilon}_t = \mathbf{x}_t^c \ominus \mathbf{x}_t^e
$$

Under quasi-static contact with a stable position loop, the gap tracks the external force through a pose-dependent stiffness:

$$
\mathbf{F}_{ext} \approx K_x(\mathbf{x}_t^e)\, \boldsymbol{\epsilon}_t
$$

The proposed policy reads both histories and predicts the command:

$$
\pi_{\theta}^{\text{EC2C}}(I_t, \mathbf{X}_{t-L:t}^{e}, \mathbf{X}_{t-L:t}^{c}) \to \mathbf{X}_{t+1:t+H}^{c}
$$

Only the proprio input and the output target change; Diffusion Policy and π0 keep their losses and samplers.
For moving targets, an inpainting variant (EC2C-IP) conditions on the commands already sent during inference latency and executes only the new suffix.

## Results

EC2C helps most where force must be regulated or sensed; grasping and placing barely change.
Successes per trial on two ARX-R5 arms (60 Hz position control, no force, tactile or current input):

| Test | Policy | E2E | E2C | EC2C |
| --- | --- | --- | --- | --- |
| Microwave: press door button | π0 | 0/20 | 18/20 | 20/20 |
| Plug insertion, socket hidden | π0 | 0/20 | 8/20 | 16/20 |
| Wiping, strict (no ink left) | π0 | 1/20 | 4/20 | 18/20 |
| Wiping, strict (no ink left) | DP | 0/20 | 4/20 | 13/20 |
| Sorting 50 g vs 350 g on a conveyor (sort stage) | π0 | 16/32 | 28/45 | 48/49 |
| Microwave with an unseen 500 g payload | π0 | not run | 0/10 | 8/10 |

- **Gap vs force:** against a scale, the gap fits measured force with R² > 0.95, but effective stiffness changes 60% laterally and 81% vertically between two poses.
- **History length:** 9 observation steps instead of 1 cut hidden-socket insertion from 16/20 to 12/20 (the policy copies past commands), but sorting needs it (18/30 to 48/49).
- **Latency:** at 400 ms inference delay, inpainting sorts 45/50 against 40/50 for plain asynchronous execution, with smoother motion (jerk 0.88 vs 1.28 m/s³).

## Relation to other work

EC2C is the only method here that needs neither a force sensor nor joint torques; the price is a contact signal mixed with lag, friction and payload.

| Method | Contact signal | Policy predicts | Strength | Weakness | Key result |
| --- | --- | --- | --- | --- | --- |
| [Mind the Gap](https://arxiv.org/abs/2602.08776) (EC2C) | Leader–follower gap only | Future leader commands | Works on a sensorless low-cost arm with any backbone | Gap is a composite; tied to one teleop device and controller | π0 strict wiping 18/20 vs 4/20 for E2C |
| E2E, UMI-style | None | Future executed poses | Simplest; fits handheld data | Cannot reproduce the offset that presses | 0/20 on the door button in Mind the Gap |
| [Beyond Implicit Force](https://arxiv.org/abs/2607.14578) | Leader–follower gap, or a joint-torque proxy from motor current | ACT joint actions | Torque proxy still works when the teleop gap is removed | Needs motor current or joint effort | Torque proxies match or beat the gap on 4 real tasks (abstract) |
| [Compliance for Free](https://arxiv.org/abs/2609.19976) | Leader equilibrium + follower joint torques (bilateral teleop) | Pose + per-axis stiffness (fine-tuned VLA) | Stiffness labels at no annotation cost | Needs four-channel bilateral teleop | Only policy of 5 to press harder when told: 6.4 to 9.1 N RMS |
| [Adaptive Compliance Policy](https://arxiv.org/abs/2410.09309) | Wrist F/T sensor + RGB | Reference pose, virtual target, stiffness | Explicit compliance from a spring model | Needs an F/T sensor; stiffness is a heuristic label | Item flipping 96% vs 23% (compliant) and 14% (stiff) |
| [[Flow with the Force Field Short Note\|Flow with the Force Field]] | Force input + point cloud | Reference pose, virtual pose, compliance gain | No real demos: one sim demo is warped into ~300 | Needs a sim scene per task; 2 tasks only | Block flipping 24/27 vs 0/27 without force |

## Caveats

- There is no baseline with a wrist force sensor or torque proxy, so the paper shows EC2C beats E2E and E2C, not that it matches explicit force input.
- Controller gains and the number of demonstrations per task are not reported, which makes the R² > 0.95 force fit hard to reproduce.
- The gap mixes contact force with lag, friction and payload; the force fit is shown only for slow, near-static pressing.
- A few table entries are odd: sorting is scored out of 30 or 32 for some rows and 49 for others, one column for the toss task is unlabeled, and synchronized grasping is 0/50 for π0 in every design.
- The payload and recombination tests use 10 trials each.
- No code or data is released.
- The paper's own figures could not be fetched (arXiv was unreachable from the tools used), so the diagram above is redrawn from the text.

## Sources

- Mind the Gap, [arXiv 2602.08776](https://arxiv.org/abs/2602.08776) (v2, Sept 2026), read in the arXiv HTML version.
- [Adaptive Compliance Policy](https://arxiv.org/abs/2410.09309), [Beyond Implicit Force](https://arxiv.org/abs/2607.14578), [Compliance for Free](https://arxiv.org/abs/2609.19976) and [Flow with the Force Field](https://arxiv.org/abs/2510.02738), read on arXiv for the comparison table.
