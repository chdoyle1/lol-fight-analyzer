"""
Generate diagrams for 'Breaking the Arc' section.
Style: Horizontal strip with sequential panels, matching 01_arc_defense_formation.png
"""
import matplotlib.pyplot as plt
import matplotlib.patches as patches
import numpy as np
from pathlib import Path

# Dark theme colors
COLORS = {
    'bg': '#0d1117',
    'text': '#e6edf3',
    'text_dim': '#8b949e',
    'accent': '#58a6ff',
    'green': '#3fb950',
    'red': '#f85149',
    'yellow': '#d29922',
    'purple': '#a371f7',
}

def draw_player(ax, x, y, color, size=180, edge='white', lw=1.5):
    """Draw a player marker."""
    ax.scatter(x, y, s=size, c=color, edgecolors=edge, linewidths=lw, zorder=5)

def draw_arc_defenders(ax, cx, cy, scale=1.0):
    """Draw 5 defenders in arc formation."""
    positions = [
        (cx, cy + 1.2*scale),           # D1 tip
        (cx - 0.8*scale, cy + 0.6*scale),  # D2
        (cx + 0.8*scale, cy + 0.6*scale),  # D3
        (cx - 1.4*scale, cy),              # D4
        (cx + 1.4*scale, cy),              # D5
    ]
    for px, py in positions:
        draw_player(ax, px, py, COLORS['red'])
    return positions

def draw_arrow(ax, start, end, color, lw=1.5, head_width=0.08):
    """Draw arrow."""
    ax.annotate('', xy=end, xytext=start,
                arrowprops=dict(arrowstyle='->', color=color, lw=lw))

def diagram_fixing_demonstration():
    """4-panel strip: Fixing Demonstration - Tank baits and RETREATS."""
    fig, axes = plt.subplots(1, 4, figsize=(14, 3.5), facecolor=COLORS['bg'])

    # Title
    fig.suptitle('FIXING DEMONSTRATION: Tank Baits & Retreats',
                 fontsize=14, fontweight='bold', color=COLORS['accent'], y=0.98)

    panels = [
        ('1. BAIT', 'Tank threatens aggressively'),
        ('2. RETREAT', 'Tank kites back, draws D4/D5'),
        ('3. STRIKE', '4-man hits exposed D3'),
        ('4. BROKEN', 'Arc split, 5v3 on right'),
    ]

    for idx, (ax, (title, subtitle)) in enumerate(zip(axes, panels)):
        ax.set_facecolor(COLORS['bg'])
        ax.set_aspect('equal')
        ax.axis('off')
        ax.set_xlim(-2.5, 2.5)
        ax.set_ylim(-2, 2.5)

        # Panel title
        ax.text(0, 2.3, title, ha='center', va='top', fontsize=10,
                fontweight='bold', color=COLORS['green'] if idx > 0 else COLORS['text'])
        ax.text(0, 1.9, subtitle, ha='center', va='top', fontsize=7,
                color=COLORS['text_dim'])

        if idx == 0:  # Bait - Tank pushes aggressively, 4-man feints behind
            # Draw arc defenders
            draw_arc_defenders(ax, 0, 0.8, scale=0.8)
            # Tank pushing aggressively toward D4/D5
            draw_player(ax, -1.3, 0.3, COLORS['yellow'], size=220)
            draw_arrow(ax, (-1.3, 0.3), (-1.1, 0.7), COLORS['yellow'], lw=2.5)
            ax.text(-1.9, 0.5, 'BAIT', ha='center', fontsize=8, color=COLORS['yellow'], fontweight='bold')
            # 4-man BEHIND tank, appearing to follow (the feint)
            phalanx_pos = [(-1.0, -0.4), (-0.6, -0.6), (-0.3, -0.3), (0.0, -0.5)]
            for x, y in phalanx_pos:
                draw_player(ax, x, y, COLORS['green'], size=150)
            # Arrow showing they appear to follow tank
            draw_arrow(ax, (-0.5, -0.4), (-0.8, 0.1), COLORS['green'], lw=1.5, head_width=0.1)
            ax.text(-0.2, -1.0, 'FEINT LEFT', ha='center', fontsize=7, color=COLORS['green'], fontweight='bold')
            ax.text(-0.2, -1.3, '(appear to follow)', ha='center', fontsize=6, color=COLORS['text_dim'])

        elif idx == 1:  # Retreat - Tank kites back, D4/D5 chase, 4-man breaks right
            # D1, D2, D3 stay in position
            draw_player(ax, 0, 1.76, COLORS['red'], size=180)       # D1
            draw_player(ax, -0.64, 1.28, COLORS['red'], size=180)   # D2
            draw_player(ax, 0.64, 1.28, COLORS['red'], size=180)    # D3
            # D4/D5 pulled forward chasing tank
            draw_player(ax, -1.4, 0.2, COLORS['red'], size=180)     # D4 pulled
            draw_player(ax, -0.9, 0.0, COLORS['red'], size=180)     # D5 pulled
            # Tank retreating/kiting
            draw_player(ax, -1.5, -0.6, COLORS['yellow'], size=220)
            draw_arrow(ax, (-1.3, 0.0), (-1.5, -0.5), COLORS['yellow'], lw=2)
            ax.text(-2.0, -0.6, 'KITE', ha='center', fontsize=8, color=COLORS['yellow'], fontweight='bold')
            # Show D4/D5 being pulled (arrows showing their movement)
            draw_arrow(ax, (-1.12, 0.8), (-1.3, 0.3), COLORS['red'], lw=1.5)
            ax.text(-1.8, 0.5, 'DRAWN\nOUT', ha='center', fontsize=6, color=COLORS['red'])
            # 4-man HALFWAY between panel 1 (behind tank) and panel 3 (attacking D3)
            # Panel 1 positions: (-1.0, -0.4), (-0.6, -0.6), (-0.3, -0.3), (0.0, -0.5)
            # Panel 3 positions: (0.3, 0.6), (0.6, 0.4), (0.9, 0.8), (1.1, 0.5)
            # Halfway: roughly (-0.35, 0.1), (0.0, -0.1), (0.3, 0.25), (0.55, 0.0)
            phalanx_pos = [(-0.3, 0.0), (0.1, -0.15), (0.4, 0.15), (0.65, -0.05)]
            for x, y in phalanx_pos:
                draw_player(ax, x, y, COLORS['green'], size=150)
            # Arrow showing they break to the right
            draw_arrow(ax, (0.1, 0.0), (0.6, 0.3), COLORS['green'], lw=2)
            ax.text(0.9, 0.1, 'BREAK\nRIGHT', ha='center', fontsize=7, color=COLORS['green'], fontweight='bold')
            # Gap opening up
            ax.plot([0, 0], [0.5, 1.5], '--', color=COLORS['accent'], lw=1.5, alpha=0.6)
            ax.text(-0.3, 0.8, 'GAP', ha='center', fontsize=7, color=COLORS['accent'], fontweight='bold')

        elif idx == 2:  # Strike - 4-man hits exposed D3
            # D1, D2 still in center-left
            draw_player(ax, 0, 1.76, COLORS['red'], size=180)       # D1
            draw_player(ax, -0.64, 1.28, COLORS['red'], size=180)   # D2
            # D3 exposed on right
            draw_player(ax, 0.64, 1.28, COLORS['red'], size=180)    # D3 - TARGET
            # D4/D5 way out of position chasing tank
            draw_player(ax, -1.8, -0.3, COLORS['red'], size=160, edge=COLORS['text_dim'])  # D4 far
            draw_player(ax, -1.4, -0.5, COLORS['red'], size=160, edge=COLORS['text_dim'])  # D5 far
            ax.text(-1.6, -1.0, 'OUT OF\nPOSITION', ha='center', fontsize=6, color=COLORS['text_dim'])
            # Tank still kiting, keeping them busy
            draw_player(ax, -1.8, -0.8, COLORS['yellow'], size=200)
            # 4-man striking D3
            attack_pos = [(0.3, 0.6), (0.6, 0.4), (0.9, 0.8), (1.1, 0.5)]
            for x, y in attack_pos:
                draw_player(ax, x, y, COLORS['green'], size=150)
            draw_arrow(ax, (0.7, 0.6), (0.64, 1.1), COLORS['green'], lw=2.5)
            # Target circle on D3
            circle = plt.Circle((0.64, 1.28), 0.3, fill=False, color=COLORS['green'], lw=2)
            ax.add_patch(circle)
            ax.text(1.2, 1.4, '4v1', fontsize=9, color=COLORS['green'], fontweight='bold')
            # Line showing the split
            ax.plot([-0.3, -0.3], [-0.2, 1.6], '--', color=COLORS['yellow'], lw=1.5, alpha=0.6)

        elif idx == 3:  # Broken - D3 dead, tank still holding D4/D5, green collapses left
            # D1, D2 still in center-left (targets)
            draw_player(ax, 0, 1.76, COLORS['red'], size=180)       # D1
            draw_player(ax, -0.64, 1.28, COLORS['red'], size=180)   # D2
            # D3 DEAD
            ax.text(0.64, 1.28, 'X', ha='center', va='center', fontsize=18,
                   color=COLORS['red'], fontweight='bold', alpha=0.9)
            ax.text(0.64, 0.9, 'DEAD', ha='center', fontsize=7,
                   color=COLORS['red'], fontweight='bold')
            # D4/D5 still on far left, stuck near tank (like panel 3)
            draw_player(ax, -1.7, -0.2, COLORS['red'], size=160)    # D4
            draw_player(ax, -1.4, -0.4, COLORS['red'], size=160)    # D5
            # Tank still holding/kiting D4/D5 on far left
            draw_player(ax, -1.7, -0.7, COLORS['yellow'], size=200)
            ax.text(-1.7, -1.1, 'HOLDS', ha='center', fontsize=7, color=COLORS['yellow'], fontweight='bold')
            # Line showing the split - tank separates D4/D5 from the fight
            ax.plot([-1.0, -1.0], [-0.8, 1.6], '--', color=COLORS['yellow'], lw=2, alpha=0.7)
            ax.text(-1.0, -1.2, 'CUT OFF', ha='center', fontsize=6, color=COLORS['yellow'])
            # 4-man now rotating LEFT to attack D1/D2
            collapse_pos = [(0.1, 0.7), (0.4, 0.5), (0.3, 0.9), (-0.1, 0.5)]
            for x, y in collapse_pos:
                draw_player(ax, x, y, COLORS['green'], size=150)
            # Arrow showing rotation to attack left
            draw_arrow(ax, (0.3, 0.6), (0, 1.5), COLORS['accent'], lw=2)
            draw_arrow(ax, (0.1, 0.6), (-0.5, 1.1), COLORS['accent'], lw=2)
            ax.text(0.7, 0.2, 'COLLAPSE\nLEFT', ha='center', fontsize=7, color=COLORS['green'], fontweight='bold')
            # Clear indication - it's 4v2 on D1/D2, D4/D5 can't help
            ax.text(0.2, -0.6, '4v2', ha='center', fontsize=12,
                   color=COLORS['green'], fontweight='bold')
            ax.text(0.2, -1.0, 'D4/D5 CAN\'T HELP', ha='center', fontsize=7,
                   color=COLORS['accent'], fontweight='bold')

    plt.tight_layout(rect=[0, 0, 1, 0.92])
    return fig


def diagram_split_arc():
    """3-panel strip: Split the Arc dilemma."""
    fig, axes = plt.subplots(1, 3, figsize=(11, 3.5), facecolor=COLORS['bg'])

    fig.suptitle('SPLIT THE ARC: Force a Lose-Lose Choice',
                 fontsize=14, fontweight='bold', color=COLORS['accent'], y=0.98)

    panels = [
        ('FORMATION', '2 left, 1 center, 2 right'),
        ('IF ARC CLUMPS LEFT', 'Right pair gets free engage'),
        ('IF ARC CLUMPS RIGHT', 'Left pair gets free engage'),
    ]

    for idx, (ax, (title, subtitle)) in enumerate(zip(axes, panels)):
        ax.set_facecolor(COLORS['bg'])
        ax.set_aspect('equal')
        ax.axis('off')
        ax.set_xlim(-2.8, 2.8)
        ax.set_ylim(-2, 2.5)

        color = COLORS['text'] if idx == 0 else COLORS['yellow']
        ax.text(0, 2.3, title, ha='center', va='top', fontsize=10,
                fontweight='bold', color=color)
        ax.text(0, 1.9, subtitle, ha='center', va='top', fontsize=7,
                color=COLORS['text_dim'])

        if idx == 0:  # Formation
            draw_arc_defenders(ax, 0, 0.8, scale=0.8)
            # Left pair
            draw_player(ax, -1.5, -0.8, COLORS['green'])
            draw_player(ax, -1.0, -1.0, COLORS['green'])
            # Center
            draw_player(ax, 0, -1.0, COLORS['purple'])
            # Right pair
            draw_player(ax, 1.0, -1.0, COLORS['green'])
            draw_player(ax, 1.5, -0.8, COLORS['green'])
            # Labels
            ax.text(-1.25, -1.5, '2', ha='center', fontsize=8, color=COLORS['green'])
            ax.text(0, -1.5, '1', ha='center', fontsize=8, color=COLORS['purple'])
            ax.text(1.25, -1.5, '2', ha='center', fontsize=8, color=COLORS['green'])

        elif idx == 1:  # Clumps left - purple reinforces left pair (holding)
            # Arc shifted left
            for i, (x, y) in enumerate([(-0.3, 1.4), (-0.9, 0.9), (-0.1, 0.8), (-1.3, 0.5), (-0.5, 0.4)]):
                draw_player(ax, x, y, COLORS['red'])
            # Left pair holding - green 1 & 2
            draw_player(ax, -1.5, -0.3, COLORS['green'])   # green 1
            draw_player(ax, -1.0, -0.5, COLORS['green'])   # green 2
            # Purple behind left pair, centered to form triangle
            draw_player(ax, -1.25, -0.9, COLORS['purple'], size=200)
            # Right pair FREE - main attack (green 3 & 4) - tighter toward red
            draw_player(ax, 0.9, -0.2, COLORS['green'], size=220)   # green 3
            draw_player(ax, 1.3, 0.0, COLORS['green'], size=220)    # green 4
            draw_arrow(ax, (1.1, 0.0), (0.2, 0.8), COLORS['green'], lw=2.5)

        elif idx == 2:  # Clumps right - purple reinforces right pair (holding)
            # Arc shifted right
            for i, (x, y) in enumerate([(0.3, 1.4), (0.9, 0.9), (0.1, 0.8), (1.3, 0.5), (0.5, 0.4)]):
                draw_player(ax, x, y, COLORS['red'])
            # Right pair holding - green 3 & 4
            draw_player(ax, 1.5, -0.3, COLORS['green'])    # green 4
            draw_player(ax, 1.0, -0.5, COLORS['green'])    # green 3
            # Purple behind right pair, centered to form triangle
            draw_player(ax, 1.25, -0.9, COLORS['purple'], size=200)
            # Left pair FREE - main attack (green 1 & 2) - tighter toward red
            draw_player(ax, -0.9, -0.2, COLORS['green'], size=220)  # green 2
            draw_player(ax, -1.3, 0.0, COLORS['green'], size=220)   # green 1
            draw_arrow(ax, (-1.1, 0.0), (-0.2, 0.8), COLORS['green'], lw=2.5)

    plt.tight_layout(rect=[0, 0, 1, 0.92])
    return fig


def diagram_oblique_order():
    """4-panel strip: Oblique Order execution steps."""
    fig, axes = plt.subplots(1, 4, figsize=(14, 3.5), facecolor=COLORS['bg'])

    fig.suptitle('OBLIQUE ORDER: Recommended Attack Formation',
                 fontsize=14, fontweight='bold', color=COLORS['accent'], y=0.98)

    panels = [
        ('1. POSITION', 'Tank left, 4-man right'),
        ('2. TANK FIXES', 'Engage D4/D5 side'),
        ('3. 4-MAN BURSTS TIP', '2-3 second window'),
        ('4. CLEANUP', 'Collapse on remainder'),
    ]

    for idx, (ax, (title, subtitle)) in enumerate(zip(axes, panels)):
        ax.set_facecolor(COLORS['bg'])
        ax.set_aspect('equal')
        ax.axis('off')
        ax.set_xlim(-2.5, 2.5)
        ax.set_ylim(-2, 2.5)

        ax.text(0, 2.3, title, ha='center', va='top', fontsize=10,
                fontweight='bold', color=COLORS['green'])
        ax.text(0, 1.9, subtitle, ha='center', va='top', fontsize=7,
                color=COLORS['text_dim'])

        # Draw arc defenders (except panel 4 which has custom layout)
        if idx != 3:
            d_pos = draw_arc_defenders(ax, 0, 0.8, scale=0.8)
        # D3 is at (0.64, 1.28) - the right-side mid defender

        if idx == 0:  # Position - staggered phalanx formation
            draw_player(ax, -1.5, -0.8, COLORS['yellow'], size=220)
            ax.text(-1.5, -1.3, 'Tank', ha='center', fontsize=7, color=COLORS['yellow'])
            # Staggered 4-man formation (wedge/phalanx shape)
            phalanx_pos = [(0.4, -0.6), (0.9, -0.8), (1.3, -0.5), (1.6, -0.9)]
            for x, y in phalanx_pos:
                draw_player(ax, x, y, COLORS['green'], size=150)
            ax.text(1.0, -1.4, '4-man', ha='center', fontsize=7, color=COLORS['green'])
            # Dashed line showing separation
            ax.plot([-0.3, -0.3], [-1.5, 0.5], '--', color=COLORS['text_dim'], lw=1, alpha=0.5)

        elif idx == 1:  # Fix - staggered waiting formation
            draw_player(ax, -1.2, 0.1, COLORS['yellow'], size=220)
            draw_arrow(ax, (-1.2, 0.1), (-1.1, 0.7), COLORS['yellow'], lw=2.5)
            # Fixed zone
            ellipse = patches.Ellipse((-1.1, 0.4), 1.0, 0.8, fill=False,
                                      color=COLORS['yellow'], linestyle='--', lw=1.5)
            ax.add_patch(ellipse)
            ax.text(-2.0, 0.4, 'FIXED', fontsize=7, color=COLORS['yellow'], fontweight='bold')
            # 4-man staggered, ready to move
            phalanx_pos = [(0.5, -0.3), (0.9, -0.6), (1.3, -0.2), (1.6, -0.5)]
            for x, y in phalanx_pos:
                draw_player(ax, x, y, COLORS['green'], size=150)

        elif idx == 2:  # Burst - attacking D3 (right tip)
            # Tank holding
            draw_player(ax, -1.1, 0.3, COLORS['yellow'], size=180)
            # 4-man attacking D3 (right-side defender at ~0.64, 1.28)
            attack_pos = [(0.3, 0.7), (0.6, 0.5), (0.8, 0.9), (1.0, 0.6)]
            for x, y in attack_pos:
                draw_player(ax, x, y, COLORS['green'], size=150)
            # Arrow pointing to D3 position
            draw_arrow(ax, (0.7, 0.7), (0.64, 1.15), COLORS['green'], lw=2.5)
            # Target circle on D3
            circle = plt.Circle((0.64, 1.28), 0.3, fill=False, color=COLORS['green'], lw=2)
            ax.add_patch(circle)
            ax.text(1.2, 1.3, '4v1', fontsize=9, color=COLORS['green'], fontweight='bold')
            # Timer
            ax.text(0, -1.5, '2-3 SEC WINDOW', ha='center', fontsize=8,
                   color=COLORS['red'], fontweight='bold')

        elif idx == 3:  # Cleanup - D3 dead, D5 zoned, 5v3 on left
            # Don't draw default arc - draw custom with D3 dead and D5 zoned
            # D1 (top), D2 (left mid), D4 (far left) - still in fight
            draw_player(ax, 0, 1.76, COLORS['red'], size=180)      # D1
            draw_player(ax, -0.64, 1.28, COLORS['red'], size=180)  # D2
            draw_player(ax, -1.12, 0.8, COLORS['red'], size=180)   # D4

            # D3 DEAD - big X
            ax.text(0.64, 1.28, 'X', ha='center', va='center', fontsize=18,
                   color=COLORS['red'], fontweight='bold', alpha=0.9)
            ax.text(0.64, 0.9, 'DEAD', ha='center', fontsize=7,
                   color=COLORS['red'], fontweight='bold')

            # D5 ZONED - grayed out, isolated on right
            ax.scatter(1.12, 0.8, s=180, c=COLORS['text_dim'], edgecolors='white',
                      linewidths=1.5, zorder=5, alpha=0.4)
            ax.text(1.12, 0.4, 'ZONED', ha='center', fontsize=7,
                   color=COLORS['text_dim'], fontweight='bold')
            # Dashed line showing D5 cut off
            ax.plot([0.4, 0.4], [0.3, 1.6], '--', color=COLORS['yellow'], lw=1.5, alpha=0.6)

            # All 5 attackers collapsing on left side (D1, D2, D4)
            draw_player(ax, -0.8, 0.5, COLORS['yellow'], size=200)  # Tank rejoins
            collapse_pos = [(-0.3, 0.7), (0.0, 0.5), (-0.1, 0.9), (0.2, 0.6)]
            for x, y in collapse_pos:
                draw_player(ax, x, y, COLORS['green'], size=150)

            # Arrows showing collapse on remaining 3
            draw_arrow(ax, (-0.1, 0.7), (0, 1.5), COLORS['accent'], lw=1.5)
            draw_arrow(ax, (-0.2, 0.6), (-0.5, 1.1), COLORS['accent'], lw=1.5)
            draw_arrow(ax, (-0.6, 0.5), (-1.0, 0.75), COLORS['accent'], lw=1.5)

            # Clear indication of advantage
            ax.text(-0.4, -0.6, '5v3', ha='center', fontsize=12,
                   color=COLORS['green'], fontweight='bold')
            ax.text(-0.4, -1.0, 'LINE BROKEN', ha='center', fontsize=8,
                   color=COLORS['accent'], fontweight='bold')

    plt.tight_layout(rect=[0, 0, 1, 0.92])
    return fig


def main():
    output_dir = Path('outputs/diagrams/concept')
    output_dir.mkdir(parents=True, exist_ok=True)

    print("Generating arc-breaking diagrams (strip format)...")

    fig1 = diagram_fixing_demonstration()
    fig1.savefig(output_dir / '09_fixing_demonstration.png',
                 dpi=150, bbox_inches='tight', facecolor=COLORS['bg'])
    plt.close(fig1)
    print("  - 09_fixing_demonstration.png")

    fig2 = diagram_split_arc()
    fig2.savefig(output_dir / '10_split_arc_attack.png',
                 dpi=150, bbox_inches='tight', facecolor=COLORS['bg'])
    plt.close(fig2)
    print("  - 10_split_arc_attack.png")

    fig3 = diagram_oblique_order()
    fig3.savefig(output_dir / '11_oblique_order_formation.png',
                 dpi=150, bbox_inches='tight', facecolor=COLORS['bg'])
    plt.close(fig3)
    print("  - 11_oblique_order_formation.png")

    print("\nDone!")

if __name__ == '__main__':
    main()
