# Mind the Gap — Rethinking I/O Design for Contact-Rich Visuomotor Policy Learning

> arXiv: [2602.08776](https://arxiv.org/abs/2602.08776) · Cuijie X. et al. · CoRL 2026 · 2026-02-09 (v2 2026-09-15)
> Read from: [arXiv HTML v2](https://arxiv.org/html/2602.08776v2) · No code or project page listed

> [!abstract] TL;DR
> ## Condition on leader command *and* follower execution, predict the command (EC2C)

On a position-controlled teleoperation rig, the leader command $\mathbf{x}^c$ and the follower execution $\mathbf{x}^e$ differ, and that difference carries contact, payload, latency and operator compensation.
The paper argues the policy I/O choice decides whether this information survives imitation.
**E2E** (execution in, execution out, UMI-style) throws away the command offsets that produce contact force.
**E2C** (execution in, command out) keeps the offsets but cannot tell free tracking from resisted motion.
**EC2C** feeds both histories and predicts future commands, so the mismatch is visible at input and reproducible at output.
No force, tactile or motor-current signal is used anywhere.
On a low-cost bimanual ARX rig with Diffusion Policy and $\pi_0$, EC2C raises blind plug insertion from 8/20 to 16/20 and strict wiping from 4/20 to 18/20 over E2C ($\pi_0$), and sorts visually identical 50 g / 350 g objects 48/49.
A latency-adaptive inpainting variant (EC2C-IP) keeps asynchronous execution smooth up to 400 ms inference latency.
Caveat: there is no force-sensing baseline, and no data or code is released.

---

> [!fact] Methodology
> ## Command–execution mismatch as an implicit contact signal

#### <u>1. Scope: what the gap is</u>

The low-level controller is treated as a black box $\mathcal{B}$ under physical condition $\theta_t$ (contact, payload, friction, gains):

$$ \mathbf{x}_{t+1}^e = \mathcal{B}(\mathbf{x}_t^e, \mathbf{x}_t^c; \theta_t) $$

The operator does not command the desired follower state directly; they add compensation $\Delta_t$ for whatever the controller fails to track:

$$ \mathbf{x}_{t}^{c} = \mathbf{x}_{t+1}^{des} \oplus \Delta_{t}(\mathbf{x}_{t}^{e}, \theta_{t}), \qquad \boldsymbol{\epsilon}_{t} = \mathbf{x}_{t}^{c} \ominus \mathbf{x}_{t}^{e} $$

Under quasi-static, locally linear contact with a stable position loop, the mismatch tracks the external wrench through a configuration-dependent stiffness:

$$ \mathbf{F}_{ext} \approx \mathcal{F}(\boldsymbol{\epsilon}_t, \mathbf{x}_t^e) \approx K_x(\mathbf{x}_t^e)\, \boldsymbol{\epsilon}_t $$

| $\mathbf{x}^e_t$ | $\mathbf{x}^c_t$ | $\mathbf{x}^{des}_{t+1}$ | $\Delta_t$ | $\boldsymbol{\epsilon}_t$ | $\theta_t$ | $K_x$ |
| --- | --- | --- | --- | --- | --- | --- |
| Follower EE pose (+ gripper) | Leader command | State the operator wants | Operator compensation | Command–execution mismatch | Physical condition | Effective stiffness at $\mathbf{x}^e$ |

The key point is that $\boldsymbol{\epsilon}_t$ is a *composite*: contact force is only one of its causes, alongside tracking lag, gravity sag, friction and payload.
The paper treats this as a feature (the policy can identify the current command→execution response) rather than something to clean up.

#### <u>2. Three I/O designs</u>

<!-- TODO: embed Fig. 2 (E2E / E2C / EC2C I/O diagram) from the arXiv PDF as media/mind-the-gap-io.png -->

$$ \pi_{\theta}^{\text{E2E}}(I_{t}, \mathbf{X}_{t-L:t}^{e}) \to \mathbf{X}_{t+1:t+H}^{e} $$

$$ \pi_{\theta}^{\text{E2C}}(I_{t}, \mathbf{X}_{t-L:t}^{e}) \to \mathbf{X}_{t+1:t+H}^{c} $$

$$ \pi_{\theta}^{\text{EC2C}}(I_{t}, \mathbf{X}_{t-L:t}^{e}, \mathbf{X}_{t-L:t}^{c}) \to \mathbf{X}_{t+1:t+H}^{c} $$

| $I_t$ | $\mathbf{X}^e_{t-L:t}$ | $\mathbf{X}^c_{t-L:t}$ | $L$ | $H$ |
| --- | --- | --- | --- | --- |
| Current RGB frame(s) | Execution history | Command history | History length | Prediction horizon |

- **Why E2E fails on contact:** the follower never penetrates the surface, so executed poses contain no "push past the surface" offset; replaying them through a position controller applies almost no force (button not pressed, plug under-clamped).
- **Why E2C is not enough:** command targets carry the offset, but an execution-only input cannot distinguish "tracking freely" from "blocked by contact" or "sagging under payload".
- **Why EC2C:** with both histories in the input, $\boldsymbol{\epsilon}$ over the history window is observable, and the output is a command that the same controller will turn back into the same mismatch.

The method changes only the proprioceptive input and the output target.
Loss, sampler and backbone are unchanged.

#### <u>3. Latency-adaptive inpainting (EC2C-IP)</u>

<!-- TODO: embed Fig. 3 (naive streaming vs temporal ensembling vs inpainting) from the arXiv PDF -->

For dynamic tasks the policy runs asynchronously.
Let $d = \lceil \delta_{inf}/\Delta t \rceil$ be the number of command steps already committed during inference latency $\delta_{inf}$.
The policy is conditioned on the committed command buffer and a mask $\mathbf{M}\in\{0,1\}^H$:

$$ \pi_{\theta}^{\text{EC2C-IP}}(I_t, \mathbf{X}_{t-L:t}^e, \mathbf{X}_{t-L:t}^c, \mathbf{X}_{t+1:t+d}^{c,\text{buf}}, \mathbf{M}) \to \mathbf{X}_{t+1:t+H}^c $$

During training $d \sim \mathcal{U}[0, d_{\max}]$; at inference $d$ is measured online, the regenerated prefix is discarded and only the new suffix is executed.
For the future (buffered) tokens, the "execution" half of the dual-state vector is filled with the current follower state, since future execution is unknown.

```python
def ec2c_ip_step(policy: Policy,
                 image: Tensor,
                 hist_e: Tensor,
                 hist_c: Tensor,
                 committed_c: Tensor,
                 latency_s: float,
                 dt: float) -> Tensor:
    '''
    hist_e, hist_c: (L, D) follower / leader history
    committed_c:    (d, D) commands already sent
    returns:        (H - d, D) new command suffix
    '''
    d = math.ceil(latency_s / dt)
    mask = torch.zeros(H)
    mask[:d] = 1.0
    chunk = policy.sample(image, hist_e, hist_c,
                          committed_c[:d], mask)
    # Prefix is regenerated only for continuity.
    return chunk[d:]
```

#### <u>4. Backbones</u>

- **[Diffusion Policy](https://diffusion-policy.cs.columbia.edu/):** 1D temporal U-Net, MSE loss, DDIM.
For inpainting, noisy actions, the padded committed command and the mask are concatenated channel-wise.
The image encoder sees only the current frame; the proprio encoder sees the dual-state history.
- **$\pi_0$** ([[Pi0.5 Literature Review|π-family]]): PaliGemma-3B + 300M action expert, flow matching; one token per timestep, proprio zero-padded to 32-D.

> [!info] Implementation Details
> ## Settings that matter for reproduction

| Item | Setting |
| :--- | :--- |
| Robot | 2 × ARX-R5 followers, 2 × ARX-X5 leaders (6-DoF), position control; gains not reported |
| Rates | 60 Hz control, 20 Hz policy observation, 3× temporal interpolation of the output |
| Inputs | 2 wrist + 1 head RGB (bimanual), 1 wrist RGB (single-arm); leader + follower poses (28-D bimanual, 14-D single-arm) |
| Horizons | $T_{pred}=30$, $T_{exec}=15$ (0.75 s), $T_{img}=1$; $T_{obs}=1$ quasi-static tasks (sync), $T_{obs}=9$ dynamic tasks (inpainting) |
| Training | AdamW (0.9, 0.95), peak LR $2.5\times10^{-5}$, 1k warmup + cosine, WD $10^{-10}$, batch 16, 30k steps, bf16, 1 × A100 |
| Teleop feedback | None; operators used side views and known object mass |

- **Recovery data:** a supervisor perturbs the target or path mid-demo and the operator recovers (DAgger-inspired), to stop the policy from reading the next command off the history.
The authors call this mitigation incomplete.
- **History shortcut:** with paired leader/follower history, the future command is often predictable from past commands alone (causal confounding).
This is why quasi-static tasks use $T_{obs}=1$.

---

> [!hint] Experiments & Findings
> ## Large gains on force-producing subtasks without any force sensor

#### <u>Tasks</u>

<!-- TODO: embed Fig. 4 (task overview) from the arXiv PDF -->

| Task | What makes it contact-rich |
| :--- | :--- |
| Microwave (bimanual, long-horizon) | Press door button, move object, close door |
| Plug insertion (Clear / Blind) | Two-prong plug; Blind occludes the socket |
| Surface wiping | Erase ink on an unsecured board; needs sustained normal pressure |
| Conveyor weight sorting | Visually identical 50 g vs 350 g objects on a moving belt |
| Dynamic tossing | Throw an object into an out-of-reach bin |

#### <u>Q1 — Does the mismatch track force?</u>

Against a digital scale under quasi-static rigid contact, $\boldsymbol{\epsilon}$ vs force gives $R^2 > 0.95$ on all tested axes and in both poses.
Effective stiffness changes by 60 % laterally and 81 % vertically between the contracted and extended pose, so a single global $K$ is wrong; the policy has to learn $K_x(\mathbf{x}^e)$ implicitly.

#### <u>Q2/Q3 — Manipulation capability (Table 2, n = 20 per cell)</u>

| Arch. | I/O | MW Open | MW Grasp | MW Place | MW Close | Plug Clear | Plug Blind | Wipe Strict | Wipe Effective |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| DP | E2E | 0 | 11 | 15 | 14 | – | – | 0 | 0 |
| DP | E2C | 14 | 11 | 12 | 12 | – | – | 4 | 9 |
| DP | **EC2C** | **20** | 12 | **17** | **20** | – | – | **13** | **17** |
| $\pi_0$ | E2E | 0 | 19 | 17 | 13 | 0 | 0 | 1 | 4 |
| $\pi_0$ | E2C | 18 | 18 | 20 | 18 | 19 | 8 | 4 | 13 |
| $\pi_0$ | **EC2C** | **20** | 19 | 20 | **19** | 19 | **16** | **18** | **20** |

- E2E → E2C recovers the force-producing subtasks (MW Open 0 → 14–18): command offsets alone are enough to *apply* force.
- E2C → EC2C helps most where force must be *regulated or perceived*: blind plug (8 → 16) and strict wiping (4 → 18, $\pi_0$).
- Grasp and place, which need little force, barely move across designs.

#### <u>Dynamic tasks (Table 3)</u>

| Model | Inference | Grasp | Place | Sort | Toss |
| :--- | :--- | ---: | ---: | ---: | ---: |
| DP E2E | Naive async | 36/50 | 33/36 | 17/33 | – |
| DP E2C | Naive async | 44/50 | 36/44 | 20/36 | – |
| DP EC2C | Naive async | 46/50 | 46/46 | 41/46 | – |
| $\pi_0$ EC2C | Sync | 0/50 | – | – | 14/20 |
| $\pi_0$ E2E | Naive async | 35/50 | 32/35 | 16/32 | 17/20 |
| $\pi_0$ E2C | Naive async | 46/50 | 45/46 | 28/45 | 17/20 |
| $\pi_0$ **EC2C** | **Inpainting** | **50/50** | **49/50** | **48/49** | **18/20** |

E2E and E2C sort near chance (≈50 %), as expected: weight is invisible in RGB and in execution alone, but heavy objects produce a larger vertical mismatch peak during the lift.
Synchronous $\pi_0$ cannot grasp from the moving belt at all (0/50).

#### <u>Ablations</u>

- **$T_{obs}$ 1 → 9 (Table 4):** Plug Clear 19 → 12/20, Plug Blind 16 → 12/20 (history shortcut), but weight sorting 18/30 → 48/49 (needs the lift-time peak).
- **500 g payload shift on Microwave (Table 5):** zero-shot EC2C 8/10 vs E2C 0/10; with visual–dynamics recombination 10/10 vs 0/10.
- **Inference latency (Table 6, sorting, n = 50):** at 400 ms, inpainting 45/50 with jerk 0.88 m/s³ vs naive async 40/50 with 1.28 m/s³; identical at 100 ms.

#### <u>Limitations</u>

- **Authors:** $\boldsymbol{\epsilon}$ is composite and the force interpretation holds only near quasi-static, locally linear conditions (stick-slip, saturation and near-singular poses break it); the best $T_{obs}$ is task-dependent; learned mismatch semantics are tied to one teleop device, controller and embodiment.
- **Review — no force-aware baseline:** every comparison is among the paper's own I/O variants. No F/T-, tactile- or current-sensing policy is run, so "sensorless EC2C vs an F/T policy" is unanswered.
- **Review — controller unreported:** position-loop gains are not given, yet they set $K_x$ and therefore the meaning of $\boldsymbol{\epsilon}$. Results may not transfer to a stiffer arm or a compliance controller.
- **Review — data size unreported:** demonstrations per task are not stated, and nothing is released.
- **Review — table oddities:** Table 4's sorting column uses /30 at $T_{obs}=1$ but /49 at $T_{obs}=9$; Table 3's last column is unlabeled in the text and read here as tossing; synchronous $\pi_0$ at 0/50 grasp is not discussed.
- **Review — small dynamic-shift test:** the payload result is $n = 10$ on one task.

---

> [!fact] Reflection
> ## My Read



