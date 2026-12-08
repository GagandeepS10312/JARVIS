"""
Unit II Class Activity: Build PickBot's Brain
================================================
PickBot is a one-joint robotic arm on an assembly line.
You already solved these exact numbers on paper (Problems 1, 2, 4, 5).
Today you'll write the code that makes them run.

Fill in every TODO block below, in order. Each one feeds into the next,
just like the solved-problems deck.
"""

import math
import numpy as np
import matplotlib.pyplot as plt

# Styling for modern, clean plots
plt.rcParams.update({
    'font.size': 11,
    'axes.labelsize': 12,
    'axes.titlesize': 13,
    'xtick.labelsize': 10,
    'ytick.labelsize': 10,
    'legend.fontsize': 10,
    'figure.titlesize': 14,
    'lines.linewidth': 2.2
})


# =====================================================================
# TODO 1 — Open- vs Closed-Loop Control (Problem 1)
# =====================================================================
# PickBot's proportional controller: u = Kp * error
# Fill in the function below so it returns the correction signal u.
def proportional_control(desired_speed, measured_speed, Kp):
    error = desired_speed - measured_speed
    u = Kp * error
    return u

# Quick check -- this should print 4 (same as Problem 1's hand solution)
u_check = proportional_control(desired_speed=10, measured_speed=8, Kp=2)
print("TODO 1 check -- u =", u_check)

# Plot for TODO 1: Control Signal vs Measured Speed & Dynamic Tracking
fig1, (ax1a, ax1b) = plt.subplots(1, 2, figsize=(12, 4.5))

# Plot 1A: Controller characteristic curve u vs measured speed
speeds = np.linspace(0, 15, 200)
desired_speed = 10
Kp = 2
u_signals = [proportional_control(desired_speed, s, Kp) for s in speeds]

ax1a.plot(speeds, u_signals, color='#1f77b4', label=r'$u = K_p(v_{des} - v_{meas})$')
ax1a.axvline(desired_speed, color='green', linestyle=':', label=f'Desired Speed ({desired_speed} rad/s)')
ax1a.axhline(0, color='gray', linestyle='--', linewidth=0.8)
ax1a.scatter([8], [u_check], color='red', zorder=5, s=60, label=f'Operating Point: v=8, u={u_check}')
ax1a.set_xlabel('Measured Speed $v_{meas}$ (rad/s)')
ax1a.set_ylabel('Control Effort $u$')
ax1a.set_title('TODO 1: P-Controller Characteristic')
ax1a.grid(True, linestyle='--', alpha=0.6)
ax1a.legend()

# Plot 1B: Closed-Loop vs Open-Loop Speed Response over time
t_sim = np.linspace(0, 3, 300)
# Simple 1st-order motor dynamic: dv/dt = -v + u; Closed loop: dv/dt = -v + Kp(v_des - v) = -(1+Kp)v + Kp*v_des
v_closed_loop = desired_speed * (Kp / (1 + Kp)) * (1 - np.exp(-(1 + Kp) * t_sim))
v_open_loop = desired_speed * (1 - np.exp(-t_sim))  # without feedback correction

ax1b.plot(t_sim, v_closed_loop, color='#2ca02c', label='Closed-Loop (with P-Control)')
ax1b.plot(t_sim, v_open_loop, color='#ff7f0e', linestyle='--', label='Open-Loop')
ax1b.axhline(desired_speed, color='gray', linestyle=':', label=f'Target ({desired_speed} rad/s)')
ax1b.set_xlabel('Time (s)')
ax1b.set_ylabel('Joint Speed $v(t)$ (rad/s)')
ax1b.set_title('TODO 1: Closed-Loop vs Open-Loop Response')
ax1b.grid(True, linestyle='--', alpha=0.6)
ax1b.legend()

plt.tight_layout()
plt.savefig("todo1_proportional_control.png", dpi=300)
plt.close()
print("Saved todo1_proportional_control.png")


# =====================================================================
# TODO 2 — Time-Domain Response (Problem 2)
# =====================================================================
# PickBot's closed loop behaves like a first-order system:
#     y(t) = 1 - exp(-t / tau)
# with tau = 0.5 seconds (PickBot's measured time constant).
#
# Store (t, y) pairs, then find the time at which y first reaches 0.63 (63% of final value).

tau = 0.5
t_values = [i * 0.01 for i in range(0, 301)]   # 0 to 3 seconds
response = []   # will hold (t, y) tuples

for t in t_values:
    y = 1 - math.exp(-t / tau)
    response.append((t, y))

t_63 = None
y_63 = None
for t, y in response:
    if y >= 0.63:
        t_63, y_63 = t, y
        print(f"TODO 2 -- y first reaches 0.63 at t = {t:.2f} s (y = {y:.4f})")
        break

# Plot the response for TODO 2
ts = [pt[0] for pt in response]
ys = [pt[1] for pt in response]

plt.figure(figsize=(7, 4.5))
plt.plot(ts, ys, color='#1f77b4', label=r'$y(t) = 1 - e^{-t/\tau}\ (\tau=0.5s)$')
plt.axhline(1.0, linestyle=':', color='black', label='Steady State Value ($y=1.0$)')
plt.axhline(0.63, linestyle='--', color='gray', label='63% Threshold ($y=0.63$)')
plt.axvline(tau, linestyle='--', color='purple', alpha=0.7, label=r'Time Constant $\tau = 0.5$ s')
if t_63 is not None:
    plt.scatter([t_63], [y_63], color='red', s=60, zorder=5, label=f'Reach 63% at $t={t_63:.2f}$ s')

plt.xlabel("Time $t$ (s)")
plt.ylabel("PickBot Joint Response $y(t)$")
plt.title("TODO 2: PickBot's Step Response (Time-Domain)")
plt.grid(True, linestyle='--', alpha=0.6)
plt.legend(loc='lower right')
plt.tight_layout()
plt.savefig("todo2_step_response.png", dpi=300)
plt.close()
print("Saved todo2_step_response.png")


# =====================================================================
# TODO 3 — Stability Check via Routh-Hurwitz (Problem 4)
# =====================================================================
# PickBot's closed-loop characteristic equation:
#     D(s) = s^3 + 6 s^2 + 11 s + 6 = 0
# coefficients, highest power first: [1, 6, 11, 6]
#
# Recall the row-alignment rule:
#   row s^3 -> coefficients of s^3 and s^1   -> [1, 11]
#   row s^2 -> coefficients of s^2 and s^0   -> [6, 6]
#   row s^1 -> computed via the cross-multiply rule
#   row s^0 -> the last coefficient

def routh_hurwitz_cubic(coeffs):
    # coeffs = [a3, a2, a1, a0] for a3*s^3 + a2*s^2 + a1*s + a0
    row_s3 = [coeffs[0], coeffs[2]]     # matches the alignment rule above
    row_s2 = [coeffs[1], coeffs[3]]

    # compute the s^1 row entry using the cross-multiply rule:
    #   (row_s2[0]*row_s3[1] - row_s3[0]*row_s2[1]) / row_s2[0]
    val = (row_s2[0] * row_s3[1] - row_s3[0] * row_s2[1]) / row_s2[0]
    row_s1 = [val, 0]

    row_s0 = [coeffs[3]]

    first_column = [row_s3[0], row_s2[0], row_s1[0], row_s0[0]]
    return first_column

coeffs = [1, 6, 11, 6]
first_col = routh_hurwitz_cubic(coeffs)
print("TODO 3 -- first column:", first_col)

# check if every value in first_col is > 0.
is_stable = all(x > 0 for x in first_col)
if is_stable:
    print("STABLE -- safe to deploy PickBot's controller")
else:
    print("UNSTABLE -- do not deploy")

# Plot for TODO 3: S-Plane Pole Locations (Complex Plane Stability)
# D(s) = s^3 + 6s^2 + 11s + 6 = (s+1)(s+2)(s+3) = 0 -> roots: s = -1, -2, -3
roots = np.roots(coeffs)

plt.figure(figsize=(7, 4.5))
# Shade Left Half Plane (Stable Region)
plt.axvspan(-5, 0, color='#e8f5e9', alpha=0.8, label='Stable Region (LHP: Re(s) < 0)')
plt.axvspan(0, 2, color='#ffebee', alpha=0.5, label='Unstable Region (RHP: Re(s) > 0)')

plt.axvline(0, color='black', linewidth=1.2, linestyle='-')
plt.axhline(0, color='black', linewidth=1.2, linestyle='-')

# Plot poles
plt.scatter(roots.real, roots.imag, marker='x', color='red', s=120, linewidth=3, zorder=5, label='Closed-Loop Poles ($s=-1, -2, -3$)')

for r in roots:
    plt.annotate(f'$s = {r.real:.0f}$', (r.real, r.imag), textcoords="offset points", xytext=(0, 12), ha='center', fontweight='bold')

plt.xlim(-4.5, 1.5)
plt.ylim(-2, 2)
plt.xlabel(r'Real Axis $\sigma$ ($s^{-1}$)')
plt.ylabel(r'Imaginary Axis $j\omega$ (rad/s)')
plt.title(r'TODO 3: S-Plane Stability of $D(s) = s^3 + 6s^2 + 11s + 6$')
plt.grid(True, linestyle='--', alpha=0.6)
plt.legend(loc='lower right')
plt.tight_layout()
plt.savefig("todo3_routh_hurwitz_stability.png", dpi=300)
plt.close()
print("Saved todo3_routh_hurwitz_stability.png")


# =====================================================================
# TODO 4 — Closed-Form Path Planning (Problem 5)
# =====================================================================
# PickBot's gripper trajectory (already solved by hand):
#     x(t) = 3*t^2 - 2*t^3        for t in [0, 1]
#
# Position, Velocity, Acceleration:
#     x(t) = 3t^2 - 2t^3
#     v(t) = dx/dt = 6t - 6t^2
#     a(t) = d2x/dt2 = 6 - 12t

def gripper_trajectory(t):
    x = 3 * (t ** 2) - 2 * (t ** 3)
    return x

def gripper_velocity(t):
    return 6 * t - 6 * (t ** 2)

def gripper_acceleration(t):
    return 6 - 12 * t

t_path = [i * 0.01 for i in range(0, 101)]   # 0 to 1 second
x_path = [gripper_trajectory(t) for t in t_path]
v_path = [gripper_velocity(t) for t in t_path]
a_path = [gripper_acceleration(t) for t in t_path]

# Plot 1: Standard PickBot Gripper Position Path
plt.figure(figsize=(7, 4.5))
plt.plot(t_path, x_path, color='#1f77b4', label=r'Position $x(t) = 3t^2 - 2t^3$')
plt.scatter([0, 1], [0, 1], color='green', s=60, zorder=5, label='Start (0,0) & Goal (1,1)')
plt.xlabel("Time $t$ (s)")
plt.ylabel("Gripper Position $x(t)$ (m)")
plt.title("TODO 4: PickBot's Smooth Pick-Up Path")
plt.grid(True, linestyle='--', alpha=0.6)
plt.legend(loc='upper left')
plt.tight_layout()
plt.savefig("todo4_gripper_path.png", dpi=300)
plt.close()
print("Saved todo4_gripper_path.png")

# Comprehensive Trajectory Profiles (Position, Velocity, Acceleration)
fig4, axs = plt.subplots(3, 1, figsize=(7.5, 7.5), sharex=True)

axs[0].plot(t_path, x_path, color='#1f77b4')
axs[0].set_ylabel('Position $x(t)$ (m)')
axs[0].set_title('PickBot Trajectory: Position, Velocity & Acceleration')
axs[0].grid(True, linestyle='--', alpha=0.6)

axs[1].plot(t_path, v_path, color='#ff7f0e')
axs[1].set_ylabel('Velocity $v(t)$ (m/s)')
axs[1].grid(True, linestyle='--', alpha=0.6)

axs[2].plot(t_path, a_path, color='#2ca02c')
axs[2].set_ylabel('Accel $a(t)$ (m/s$^2$)')
axs[2].set_xlabel('Time $t$ (s)')
axs[2].grid(True, linestyle='--', alpha=0.6)

plt.tight_layout()
plt.savefig("todo4_trajectory_profiles.png", dpi=300)
plt.close()
print("Saved todo4_trajectory_profiles.png")


# =====================================================================
# ALL-IN-ONE SUMMARY DASHBOARD (Problems 1, 2, 4, 5)
# =====================================================================
fig_all, axes = plt.subplots(2, 2, figsize=(13, 9))

# Panel 1: Problem 1
axes[0, 0].plot(speeds, u_signals, color='#1f77b4', label=r'$u = 2(10 - v_{meas})$')
axes[0, 0].scatter([8], [u_check], color='red', zorder=5, label='Point: $v=8, u=4$')
axes[0, 0].axhline(0, color='gray', linestyle='--', linewidth=0.8)
axes[0, 0].set_title('Problem 1 (TODO 1): Proportional Control')
axes[0, 0].set_xlabel('Measured Speed $v_{meas}$ (rad/s)')
axes[0, 0].set_ylabel('Control Output $u$')
axes[0, 0].grid(True, linestyle='--', alpha=0.6)
axes[0, 0].legend()

# Panel 2: Problem 2
axes[0, 1].plot(ts, ys, color='#2ca02c', label=r'$y(t) = 1 - e^{-t/0.5}$')
axes[0, 1].axhline(0.63, linestyle='--', color='gray', label='63% Target ($y=0.63$)')
axes[0, 1].axvline(tau, linestyle='--', color='purple', alpha=0.7, label=r'$\tau = 0.5$ s')
if t_63 is not None:
    axes[0, 1].scatter([t_63], [y_63], color='red', zorder=5)
axes[0, 1].set_title('Problem 2 (TODO 2): Step Response')
axes[0, 1].set_xlabel('Time $t$ (s)')
axes[0, 1].set_ylabel('Joint Response $y(t)$')
axes[0, 1].grid(True, linestyle='--', alpha=0.6)
axes[0, 1].legend()

# Panel 3: Problem 4
axes[1, 0].axvspan(-4.5, 0, color='#e8f5e9', alpha=0.8, label='Stable (LHP)')
axes[1, 0].axvspan(0, 1.5, color='#ffebee', alpha=0.5, label='Unstable (RHP)')
axes[1, 0].axvline(0, color='black', linewidth=1.2)
axes[1, 0].axhline(0, color='black', linewidth=1.2)
axes[1, 0].scatter(roots.real, roots.imag, marker='x', color='red', s=100, linewidth=2.5, zorder=5, label='Poles: -1, -2, -3')
axes[1, 0].set_xlim(-4, 1)
axes[1, 0].set_ylim(-1.5, 1.5)
axes[1, 0].set_title('Problem 4 (TODO 3): Routh-Hurwitz Stability')
axes[1, 0].set_xlabel(r'Real Axis $\sigma$')
axes[1, 0].set_ylabel(r'Imag Axis $j\omega$')
axes[1, 0].grid(True, linestyle='--', alpha=0.6)
axes[1, 0].legend()

# Panel 4: Problem 5
axes[1, 1].plot(t_path, x_path, color='#ff7f0e', label=r'$x(t) = 3t^2 - 2t^3$')
axes[1, 1].scatter([0, 1], [0, 1], color='green', zorder=5, label='Endpoints (0,0) & (1,1)')
axes[1, 1].set_title('Problem 5 (TODO 4): Gripper Path Planning')
axes[1, 1].set_xlabel('Time $t$ (s)')
axes[1, 1].set_ylabel('Position $x(t)$ (m)')
axes[1, 1].grid(True, linestyle='--', alpha=0.6)
axes[1, 1].legend()

plt.suptitle("PickBot Class Activity: Brain Design & Control (Problems 1, 2, 4, 5)", fontsize=15, y=0.98)
plt.tight_layout()
plt.savefig("pickbot_all_problems_summary.png", dpi=300)
plt.close()
print("Saved pickbot_all_problems_summary.png")

print("\nAll done! All graphs successfully generated and saved:")
print(" - todo1_proportional_control.png")
print(" - todo2_step_response.png")
print(" - todo3_routh_hurwitz_stability.png")
print(" - todo4_gripper_path.png")
print(" - todo4_trajectory_profiles.png")
print(" - pickbot_all_problems_summary.png")
