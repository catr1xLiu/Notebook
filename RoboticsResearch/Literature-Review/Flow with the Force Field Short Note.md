# Flow with the Force Field: compliant flow matching from one sim demo

> arXiv: [2510.02738](https://arxiv.org/abs/2510.02738) · Tianyu L. et al. · venue not stated · 2025-10-03 (v3 2026-04-16)
> Short note (about 10 minutes); markdown copy of the Claude Doc version.

Li, Li, Zhang and Figueroa turn one teleoperated demonstration in IsaacGym into a few hundred force-annotated trajectories, then train a point-cloud flow matching policy that outputs a reference pose, a virtual target pose and an impedance parameter for a passive impedance controller on a Franka.
On real block flipping, adding force input and compliant outputs lifts success from 0/27 to 24/27; force input alone gives 16/27.

## The idea

The paper has three parts: make many contact demos from one, teach the policy where to push, and run that output on a controller that stays soft in contact.

<div align="center"><img src="media/fff-pipeline.png" alt="Full framework: one simulated demo is warped and pushed along its force into a dataset, then a point-cloud flow matching policy predicts reference pose, virtual pose and gain d for a passive impedance controller" width="100%"></div>

*Fig. 2 of the paper (from the authors' project page repository): data generation, policy and controller.*

**One demo becomes about 300.**
A single FACTR-teleoperated demo in IsaacGym is split at first contact.
The free-space part is reshaped to new start and object poses with Laplacian editing, which keeps the path's local shape.
The in-contact part, recorded force included, is moved rigidly with the object.
Object mass (0.1 to 0.8 kg), friction (0.2 to 1.0) and poses are randomized.

**Virtual targets push through the surface.**
Replaying a contact path in position loses contact as soon as geometry or friction changes, so each contact waypoint is shifted along the warped force, the same spring idea as admittance control:

$$
\mathbf{X}^{cv}_{ee_w}(t) = \mathbf{X}^{c}_{ee_w}(t) + k_f \, F_w(t)
$$

This gives 303 block-flipping trajectories (97.6% of generation attempts succeed) and 210 bimanual ones (82.9%).
Without Laplacian editing, or without the virtual-target offset, generation success drops to 0% on both tasks.

**The policy outputs three things.**
A DP3 point-cloud encoder, a force MLP and a pose MLP condition a flow matching U-Net that predicts, over 16 steps, a reference pose, a virtual target pose and a scalar gain $d$.
The label for $d$ is high in free space and falls linearly to a low value as the simulated force grows.

**A passive impedance controller runs it.**
The output becomes a desired velocity whose direction blends the reference path ($\hat{t}$) with the pull toward the virtual target ($\hat{n}$), weighted by $d$:

$$
F_c = G_x(x) - D(x)\left(\dot{x} - k\,\hat{u}\right), \qquad \hat{u} = \frac{d\,\hat{n} + \hat{t}}{\lVert d\,\hat{n} + \hat{t} \rVert}, \qquad \hat{t} = X_{ref}^{t+1} - X_{ref}^{t}, \quad \hat{n} = X_{vt}^{t} - x
$$

The damping $D$ keeps a fixed magnitude with its first axis along the desired velocity, and $k = 0.1$.
Only the direction is learned, so no directional gains need tuning, and a person can push the arm away safely in contact.

## Results

All policies are trained only on simulated data and run zero-shot on real Franka arms with a RealSense L515.
The baselines are ablations of the same model; no other force-aware method is run.

| Variant | Force in | Compliant out | Flip, 9 positions | Flip, 6 new objects | Bimanual, 5 positions | Bimanual, 3 new objects |
| --- | --- | --- | --- | --- | --- | --- |
| 3D flow matching | No | No | 0/27 | 0/12 | 6/10 | 3/9 |
| + compliant output | No | Yes | 0/27 | 0/12 | 8/10 | 7/9 |
| + force input | Yes | No | 16/27 | 4/12 | 7/10 | 6/9 |
| + both (full model) | Yes | Yes | **24/27** | **10/12** | **8/10** | **7/9** |

- On block flipping, compliance alone does nothing and force alone reaches 16/27; the two together reach 24/27. The policy seems to need force to know when to lower $d$, and compliance to make that safe.
- On bimanual moving, compliant output alone already gives the best score, so force input matters only where the point cloud cannot show the contact state.
- On the controller, passive impedance flips 10/12 new objects with 0.734 J mean energy, against 8/12 and 0.835 J for classical impedance.
- In the force and $d$ profiles below, $d$ drops at first contact and recovers after it, with simulated and real runs following the same trend.

<div align="center"><img src="media/fff-force-impedance.png" alt="Force and impedance parameter over time: d drops from about 1.5 to 0.5 at first contact and recovers; simulated runs dashed, real runs solid" width="100%"></div>

*Fig. 6 of the paper (from the authors' project page repository): force and the gain $d$ over a block flip, simulated (dashed) and real (solid).*

## Relation to other work

Flow with the Force Field shares ACP's output design (reference pose, virtual target, compliance) but replaces real demonstrations with force-warped simulation data.

| Method | Data | Contact signal | Policy predicts | Strength | Weakness | Key result |
| --- | --- | --- | --- | --- | --- | --- |
| [Flow with the Force Field](https://arxiv.org/abs/2510.02738) | 1 sim demo, warped to ~300 | Force input + point cloud | Reference pose, virtual pose, gain $d$ | No real demos; virtual targets keep contact under new geometry | Needs a sim scene per task; $d$ label is a hand-set force schedule; 2 tasks | Block flipping 24/27 vs 0/27 without force |
| [Adaptive Compliance Policy](https://arxiv.org/abs/2410.09309) | 200 to 230 real kinesthetic demos | Wrist F/T sensor + RGB | Reference pose, virtual target, stiffness | Real data; explicit spring model; bimanual | Needs an F/T sensor and many demos | Item flipping 96% vs 23% (compliant) and 14% (stiff) |
| [Compliance for Free](https://arxiv.org/abs/2609.19976) | Real bilateral teleop demos | Leader equilibrium + follower joint torques | Pose + per-axis stiffness (VLA) | Stiffness labels need no annotation | Needs four-channel bilateral teleop | Only policy of 5 to press harder when told: 6.4 to 9.1 N RMS |
| [[Mind the Gap Short Note\|Mind the Gap]] (EC2C) | Real leader–follower demos | Leader–follower gap, no force sensor | Future leader commands | Works on sensorless low-cost arms | No explicit compliance; gap mixes force with lag and friction | π0 strict wiping 18/20 vs 4/20 for E2C |
| Plain 3D flow matching (DP3-style) | Same sim data | Point cloud only | Next poses | Simple | Loses contact when geometry changes | 0/27 on block flipping |

## Caveats

- Every comparison is an ablation of the same model; ACP and other force-aware policies are discussed but never run.
- Trial counts are small, and the bimanual differences (6 to 8 out of 10) are within sampling noise. Only block flipping separates the variants.
- The force gain $k_f$, the bounds of the $d$ schedule, the damping gains and the control rate are not reported.
- The label for $d$ is a fixed function of force magnitude, so the learned compliance is the policy reproducing that schedule from its force input.
- No F/T sensor is named; the force input is presumably Franka's estimated external wrench (inference, not stated).
- No code, generated data or simulation assets are listed.

## Sources

- Flow with the Force Field, [arXiv 2510.02738](https://arxiv.org/abs/2510.02738) (v3, April 2026), read in the arXiv HTML version.
- Figures from the authors' public [project page repository](https://github.com/flow-with-the-force-field/webpage).
- [Adaptive Compliance Policy](https://arxiv.org/abs/2410.09309), [Compliance for Free](https://arxiv.org/abs/2609.19976) and [Mind the Gap](https://arxiv.org/abs/2602.08776), read on arXiv for the comparison table.
