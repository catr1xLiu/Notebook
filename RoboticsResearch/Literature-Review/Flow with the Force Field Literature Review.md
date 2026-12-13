# Flow with the Force Field — 3D Compliant Flow Matching Policies from Force- and Demonstration-Guided Simulation Data

> arXiv: [2510.02738](https://arxiv.org/abs/2510.02738) · Tianyu L. et al. · venue not stated · 2025-10-03 (v3 2026-04-16)
> [Project](https://flow-with-the-force-field.github.io/webpage/) · Read from: [arXiv HTML v3](https://arxiv.org/html/2510.02738v3) · No code listed

> [!abstract] TL;DR
> ## One sim demo → force-informed virtual targets → policy predicts reference pose, virtual pose and a compliance gain

The paper trains a compliant visuomotor policy with **no real demonstrations**.
One FACTR-teleoperated demonstration in IsaacGym is split into free-space and in-contact segments, warped to randomized object and robot poses (Laplacian editing for free space, object-centric transforms for contact), and pushed along the recorded force to form **force-informed virtual targets**, $\mathbf{X}^{cv} = \mathbf{X}^{c} + k_f F$.
A DP3-style flow-matching policy on point cloud + force + EE pose predicts three things per step: a **reference pose** $X_{ref}$, a **virtual pose** $X_{vt}$ and a scalar **impedance gain** $d$.
At execution these are turned into a desired velocity direction that blends "follow the reference" with "press toward the virtual target", executed by a passive velocity-field impedance controller.
Zero-shot on real Franka arms, the full model flips blocks 24/27 (spatial) and 10/12 (unseen objects), where point-cloud-only variants score 0.
Caveat: two tasks, small trial counts, no comparison with any other force-aware method, and several gains are unreported.

---

> [!fact] Methodology
> ## Force-guided data generation + compliant action space

<!-- TODO: embed Fig. 2 (full framework) from the arXiv PDF as media/fff-pipeline.png -->

#### <u>1. Scope</u>

Two contact-rich tasks on Franka arms, both requiring sustained contact force rather than precise position alone:

| Task | Contact signature |
| :--- | :--- |
| Block flipping (1 arm) | Non-prehensile pivot of a block from flat to ≈85° upright, held stable against a wall |
| Bimanual moving (2 arms) | Squeeze a large object between two arms and place it on a goal platform |

Demonstration $D_h = (o_h^{(i)}, a_h^{(i)})_{i=1}^T$ has observations = EE pose, EE force, object pose, and action = next EE pose.
The policy is $\pi: \mathcal{O}\to\mathcal{A}$ with $\mathcal{O} = (o_{pc}, o_{ee}, o_f)$ and $\mathcal{A} = (a_{ee}, d)$.

#### <u>2. Data generation from one demonstration</u>

<!-- TODO: embed Fig. 3 (original demo / virtual-target trajectory / warped / warped with force) from the arXiv PDF -->

The single demo is split at first contact into $D_f$ (zero force) and $D_c$ (nonzero force).
Robot EE pose, object pose, mass $[0.1, 0.8]$ kg and friction $[0.2, 1.0]$ are randomized (Table I).

**Free-space warping.** Anchor the first $n_{cs}$ waypoints to the new EE start and the last $n_{ce}$ to the new object pose:

$$
\begin{aligned}
\mathbf{P}_{ee_{w}}^{f}(t) &= \mathbf{P}_{ee_{w}}^{f}(0) + \left(\mathbf{P}_{ee}^{f}(t) - \mathbf{P}_{ee}^{f}(0)\right), && t = 0:n_{cs} - 1 \\
\mathbf{P}_{ee_{w}}^{f}(t) &= \mathbf{P}_{obj}^{new}(0) + \left(\mathbf{P}_{ee}^{f}(t) - \mathbf{P}_{ee_{w}}^{f}(T_{f})\right), && t = T_{f} - n_{ce}:T_{f}
\end{aligned}
$$

The interior is filled by Laplacian editing, which preserves local shape through the Laplacian coordinates $\Delta = L\mathbf{r}$:

$$
L_{ij} = \begin{cases} 1, & i = j \\ -\frac{w_{ij}}{\sum_{j \in \mathcal{N}_i} w_{ij}}, & j \in \mathcal{N}_i \\ 0, & \text{otherwise} \end{cases}
$$

$$ \boldsymbol{\delta}_{i} = \sum_{j \in \mathcal{N}_{i}} \frac{w_{ij}}{\sum_{j \in \mathcal{N}_{i}} w_{ij}} \left( \mathbf{r}_{i} - \mathbf{r}_{j} \right) $$

Solving for waypoints that keep $\Delta$ while satisfying the anchors gives the warped path; rotations are blended with SLERP.

**In-contact warping.** Everything is moved rigidly with the object, including the force vector, so the EE–object relation and the contact force direction are preserved:

$$ \mathbf{P}_{ee_{w}}^{c}(t) = \mathbf{P}_{obj}^{new}(0) + \Delta \mathbf{Q}_{obj}(t) \left( \mathbf{P}_{ee}^{c}(t) - \mathbf{P}_{obj}^{c}(t) \right) $$

$$ \mathbf{Q}_{ee_w}^c(t) = \Delta \mathbf{Q}_{obj}(t)\, \mathbf{Q}_{ee}^c(t), \qquad F_w(t) = \Delta \mathbf{Q}_{obj}(t)\, F(t) $$

$$ \Delta \mathbf{Q}_{obj}(t) = \mathbf{Q}_{obj}^{new}(0)\, \mathbf{Q}_{obj}^c(t)^{-1} $$

**Force-informed virtual target.** A position-replayed contact trajectory loses contact as soon as geometry or friction changes, so each contact waypoint is pushed along the (warped) measured force:

$$ \mathbf{X}_{ee_w}^{cv}(t) = \mathbf{X}_{ee_w}^c(t) + k_f F_w(t) $$

| $\mathbf{P}, \mathbf{Q}, \mathbf{X}$ | $F_w$ | $k_f$ | $\mathbf{r}, \mathcal{N}_i, w_{ij}$ | $n_{cs}, n_{ce}, T_f$ |
| --- | --- | --- | --- | --- |
| Position, orientation, pose | Warped contact force | Hand-tuned force-to-offset gain | Waypoints, neighbours, weights ($w_{ij}=1$) | Anchor lengths, free-segment end |

This is the same spring idea as admittance control (offset ∝ force, see [[Admittance Control Literature Review]]), applied offline to manufacture targets that "push through" the surface.
Generated datasets: 303 trajectories (block flipping, 97.6 % generation success) and 210 (bimanual, 82.9 %).
Removing either Laplacian editing or the virtual-target offset drops generation success to **0 %** on both tasks.

#### <u>3. Policy: compliant action space</u>

Over horizon $H = 16$ the policy outputs $X_{ref}^{t\ldots t+H}$, $X_{vt}^{t\ldots t+H}$ and $d^{t\ldots t+H}$.
The supervision target for $d$ is scheduled from the simulated force magnitude, high gain in free space and low gain under large force:

$$
d = \begin{cases} d_{\uparrow}, & |\mathcal{F}| < \mathcal{F}_{\downarrow} \\ d_{\uparrow} - (d_{\uparrow} - d_{\downarrow}) \frac{|\mathcal{F}| - \mathcal{F}_{\downarrow}}{\mathcal{F}_{\uparrow} - \mathcal{F}_{\downarrow}}, & \mathcal{F}_{\downarrow} \leq |\mathcal{F}| \leq \mathcal{F}_{\uparrow} \\ d_{\downarrow}, & |\mathcal{F}| > \mathcal{F}_{\uparrow} \end{cases}
$$

The generator is standard [flow matching](https://arxiv.org/abs/2210.02747) (linear path $z_t = t z_1 + (1-t) z_0$, target $u = z_1 - z_0$), sampled with Euler steps $\delta = 0.1$:

$$ \min_{\boldsymbol{v}} \mathbb{E}_{z_0 \sim p_0, z_1 \sim p_1} \left[ \int_0^1 \| \boldsymbol{u}(z_1, z_0) - \boldsymbol{v}_{\theta}(z_t, t) \|_2^2 \, dt \right] $$

$$ A_{t+\delta} = A_t + \delta\, v_{\theta}(A_t, \mathcal{O}) $$

Encoders: [DP3](https://3d-diffusion-policy.github.io/) point-cloud encoder (single view, FPS to 1024 points, cropped), 3-layer MLP for force (64-D), 3-layer MLP for EE pose; features concatenated as the condition of a DP3 conditional U-Net with the widened output.

#### <u>4. Execution: velocity field + passive impedance</u>

Instead of tracking $X_{ref}$ with a stiff position loop, the chunk becomes a desired velocity $f(x)$ executed by the passive-DS impedance controller of Kronander & Billard:

$$ F_c = G_x(x) - D(x)\left(\dot{x} - f(x)\right), \qquad D(x) = V(x)\Lambda V(x)^\top $$

with $v_1$, the first column of $V(x)$, aligned with $f(x)$, so the desired force term is $F_d = D(x) f(x)$.
Only the direction of $f(x) = k\hat{u}$ ($k = 0.1$) is modulated, by blending the reference tangent and the pull toward the virtual target with weight $d$:

$$ \hat{t} = X_{ref}^{t+1} - X_{ref}^{t}, \qquad \hat{n} = X_{vt}^{t} - x_{curr} $$

$$ \hat{u} = \frac{d\,\hat{n} + \hat{t}}{\lVert d\,\hat{n} + \hat{t} \rVert} $$

| $X_{ref}$ | $X_{vt}$ | $d$ | $f(x)$ | $D, \Lambda, V$ | $k$ |
| --- | --- | --- | --- | --- | --- |
| Reference pose | Virtual pose | Compliance gain | Desired velocity | Damping, its gains, eigenbasis | Desired speed |

```python
def control_step(x: Vec3, x_dot: Vec3,
                 x_ref_next: Vec3, x_ref: Vec3,
                 x_vt: Vec3, d: float,
                 lam: Mat3, k: float) -> Vec3:
    '''
    One Cartesian step of the rollout (gravity term omitted).
    Returns the commanded force F_c.
    '''
    t_hat = x_ref_next - x_ref
    n_hat = x_vt - x
    u = d * n_hat + t_hat
    u_hat = u / np.linalg.norm(u)
    f = k * u_hat
    # Damping eigenbasis: first axis along f.
    v = orthonormal_basis(first=u_hat)
    damping = v @ lam @ v.T
    return -damping @ (x_dot - f)
```

Design rationale given by the authors: fixed damping magnitude with only the direction modulated avoids tuning directional gains, and the velocity-field form allows a human to interrupt safely in contact, at the cost of not being strictly passive.

> [!info] Implementation Details
> ## Sim-to-real and unreported values

- **Sim-to-real for perception:** simulated point clouds get injected flying pixels and occlusion shadows to look like L515 data.
- **Sim-to-real for force:** simulated force is normalized, and real force is normalized the same way at deployment; Fig. 6 shows sim vs scaled-real force and $d$ profiles following the same trend ($d$ drops at first contact, then recovers).
- **Sensing:** RealSense L515; no dedicated F/T sensor is named, so the force input is presumably Franka's estimated external wrench (inference, not stated).
- **Training:** 3000 epochs on simulated data only; inference on an RTX 3090 Ti.
- **Not reported:** $k_f$, $d_\uparrow, d_\downarrow$, $\mathcal{F}_\uparrow, \mathcal{F}_\downarrow$, $\Lambda$, control rate.

---

> [!hint] Experiments & Findings
> ## Compliance and force input are complementary on the contact-dominant task

#### <u>Protocol</u>

| Item | Setting |
| :--- | :--- |
| Data | 303 / 210 simulated trajectories from one demo each; zero real demonstrations |
| Spatial test | Block flipping 9 positions × 3 = 27; bimanual 5 positions × 2 = 10 |
| Object test | Block flipping 6 objects × 2 = 12; bimanual 3 objects × 3 = 9 |
| Baselines | Own ablations only, all DP3-style flow matching |

#### <u>Q1 — What does each component buy? (Table II)</u>

| Method | Force in | Compliant out | Flip spatial | Flip object | Bimanual spatial | Bimanual object |
| :--- | :---: | :---: | ---: | ---: | ---: | ---: |
| 3D FM | – | – | 0/27 | 0/12 | 6/10 | 3/9 |
| 3D FM Comp | – | ✓ | 0/27 | 0/12 | 8/10 | 7/9 |
| 3D FM Force | ✓ | – | 16/27 | 4/12 | 7/10 | 6/9 |
| **3D FM Comp + Force** | ✓ | ✓ | **24/27** | **10/12** | **8/10** | **7/9** |

- **Block flipping:** compliance alone does nothing (0/27); force input alone gets 16/27; both together 24/27. The authors read this as the policy needing force feedback to know when to lower $d$, and compliance to make that decision safe.
- **Bimanual moving:** compliant output already saturates (8/10, 7/9) and force input adds nothing, so the force channel matters only where contact state is not visible in the point cloud.

#### <u>Q2 — Controller (Table III, 6 objects × 2)</u>

| Controller | Success | Mean energy (J) |
| :--- | ---: | ---: |
| Classical impedance | 8/12 | 0.835 |
| Passive (velocity-field) impedance | 10/12 | 0.734 |

#### <u>Limitations</u>

- **Authors:** building a simulation scene costs effort for complex tasks; no adaptation to objects with very different physical properties; point clouds cannot carry colour cues; the rollout may break passivity.
- **Review — no external baseline:** Compliance policies such as [ACP](https://arxiv.org/abs/2410.09309) and other force-aware methods are discussed but never run; every comparison is an ablation of the same model.
- **Review — small $n$:** bimanual differences (6–8/10) are within sampling noise; only block flipping separates the variants.
- **Review — tuning burden hidden:** $k_f$ and the $d$ schedule bounds are hand-set and unreported, yet they define both the training targets and the deployed stiffness.
- **Review — $d$ is a schedule of force, not learned behaviour:** supervision for $d$ is a fixed piecewise-linear function of $|\mathcal{F}|$, so the "learned compliance" is the policy reproducing that schedule from its force input.
- **Review — reproducibility:** no code, generated data or simulation assets are listed.

---

> [!fact] Reflection
> ## My Read



